"""The public benchmark's simulator (robosuite), wrapped for this test.

Nothing here changes the benchmark's task, robot or controller.  The simulator is built from the
settings that the data file itself carries (`env_args`), as the benchmark's own code does.

What is added is one thing: a step of the simulator that is *read at every inner step*.
The benchmark gives one row every 50 ms.  Inside, the physics runs in steps of 2 ms.
`fine_step` does exactly what the simulator's own `step` does, and reads the observation after
each inner step.  So every stream is known every 2 ms, with the simulator's one clock.

Two smaller things are explained where they stand: the pace of the gripper's command in a replay
(`FilePace`), and the instant at which a try reads the simulator (`rollout`).

The data file comes from outside.  It is opened read-only and only as data.
"""
import json
import os

import h5py
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
# Where things are.  The benchmark's data file is not part of this folder: NOTES.md says where it comes
# from.  It is expected at <data folder>/lift/low_dim_v15.hdf5.  The replay (`replay.py`) is derived from it
# and goes into the cache folder.  Each of the three folders can be set by an environment variable.
DATA_DIR = os.environ.get("TRAINING_TEST_DATA", os.path.join(HERE, "data"))
CACHE = os.environ.get("TRAINING_TEST_CACHE", os.path.join(HERE, "cache"))
RESULTS = os.environ.get("TRAINING_TEST_RESULTS", os.path.join(HERE, "results"))
DATA = {"lift": os.path.join(DATA_DIR, "lift", "low_dim_v15.hdf5")}


def cache_file(task):
    return os.path.join(CACHE, f"replay_{task}.npz")

# The benchmark's own list of inputs for a model that does not see pictures.
# "object" is what a camera would have to give: where the object is, and where it is
# relative to the gripper.  The three "robot0_..." entries are the robot's own readings.
ROBOT_KEYS = ["robot0_eef_pos", "robot0_eef_quat", "robot0_gripper_qpos"]
OBJECT_KEY = "object"
OBS_KEYS = ROBOT_KEYS + [OBJECT_KEY]
HORIZON = 400            # the benchmark's own limit for one try: 400 steps of 50 ms

# Which inputs belong together (same kind of reading, same unit).  Used to scale the model's inputs.
GROUPS = {"lift": [(0, 3), (3, 7), (7, 9), (9, 12), (12, 16), (16, 19)]}


def env_args(task):
    with h5py.File(DATA[task], "r") as f:
        return json.loads(f["data"].attrs["env_args"])


def demo_names(task, which="all"):
    """Names of the demonstrations.  which: "all", or one of the file's own lists ("train", "valid")."""
    with h5py.File(DATA[task], "r") as f:
        if which == "all":
            names = list(f["data"].keys())
        else:
            names = [x.decode() if isinstance(x, bytes) else str(x) for x in f["mask"][which][:]]
    return sorted(names, key=lambda s: int(s.split("_")[1]))


def load_demo(task, name):
    with h5py.File(DATA[task], "r") as f:
        g = f["data"][name]
        d = {"states": g["states"][:], "actions": g["actions"][:], "model": g.attrs["model_file"],
             "obs": {k: g["obs"][k][:] for k in OBS_KEYS}, "next_obs": {k: g["next_obs"][k][:] for k in OBS_KEYS},
             "rewards": g["rewards"][:], "dones": g["dones"][:]}
    return d


def make_env(task):
    """The simulator with the settings stored in the data file.  No pictures are drawn."""
    import robosuite
    a = env_args(task)
    kw = dict(a["env_kwargs"])
    assert not kw["has_renderer"] and not kw["has_offscreen_renderer"] and not kw["use_camera_obs"]
    env = robosuite.make(a["env_name"], **kw)
    assert not env.lite_physics            # `fine_step` below copies the step of the full physics
    return env


def check_model_xml(xml):
    """The stored scene is loaded into the physics program.  Refuse anything that could load code."""
    low = xml.lower()
    for bad in ("<plugin", "<extension", "<include"):
        if bad in low:
            raise ValueError(f"the stored scene holds {bad}>; not loaded")


def reset_to(env, state, model_xml=None):
    """Put the simulator into a stored state.  With model_xml, the stored scene is loaded first
    (the benchmark's own way: each demonstration carries its scene, for example the size of its cube)."""
    if model_xml is not None:
        check_model_xml(model_xml)
        env.reset()
        xml = env.edit_model_xml(model_xml)
        env.reset_from_xml_string(xml)
        env.sim.reset()
    env.sim.set_state_from_flattened(state)
    env.sim.forward()
    env.update_state()


def read_obs(env):
    """The observation, computed anew from what the physics program holds.
    Right after `sim.forward()` (as in `reset_to`, `fine_step` and `rollout`) every number is of this instant.
    Right after the simulator's own `step` without that call, the places of hand and object are still those
    of 2 ms before the end of the step, and only the fingers are of its end (probe_tryobs.py shows it)."""
    d = env._get_observations(force_update=True)
    out = {k: np.array(d[k], dtype=np.float64) for k in ROBOT_KEYS}
    out[OBJECT_KEY] = np.array(d["object-state"], dtype=np.float64)
    return out


def substeps(env):
    return int(env.control_timestep / env.model_timestep)


class FilePace:
    """The gripper's command as the simulator that made the data file moved it.

    The gripper does not jump to "open" or "closed".  It follows a hidden command that creeps from -1 to 1.
    The installed simulator moves that command by 0.2 once per 50 ms step.  The stored states fit a command
    that moves by 0.01 in each 2 ms inner step (0.25 per step).  With it the fingers of a replayed step end
    within 0.02 mm of the file's next row in 99 of 100 rows.  With the installed pace they miss it by more
    than 1 mm in one row of 100 (`replay.py lift plain` prints that case; results/replay_lift_plain.txt).
    The hidden command is not part of a stored state.  It starts at 0 with each demonstration and is carried
    along here from row to row."""

    def __init__(self, env):
        rob = env.robots[0]
        key = [k for k in rob._ref_actuators_indexes_dict if "gripper" in k]
        assert len(key) == 1
        self.idx = rob._ref_actuators_indexes_dict[key[0]]
        r = env.sim.model.actuator_ctrlrange[self.idx]
        self.lo, self.hi = r[:, 0].copy(), r[:, 1].copy()
        self.cur = np.zeros(2)

    def reset(self):
        self.cur = np.zeros(2)

    def apply(self, env, grip):
        self.cur = np.clip(self.cur + np.array([-1.0, 1.0]) * 0.01 * np.sign(grip), -1.0, 1.0)
        bias, weight = 0.5 * (self.hi + self.lo), 0.5 * (self.hi - self.lo)
        env.sim.data.ctrl[self.idx] = np.clip(bias + weight * self.cur, self.lo, self.hi)


def fine_step(env, action, read=True, pace=None):
    """One step of 50 ms, done exactly as the simulator's own `step` does it.
    Returns the observation after each inner step (25 of them, 2 ms apart); the last one is the
    observation at the end of the step.  With `pace` (a FilePace) the gripper's command is moved as the
    data file's simulator moved it; nothing else differs."""
    env.timestep += 1
    policy_step = True
    out = []
    for _ in range(substeps(env)):
        env.sim.forward()
        env._pre_action(action, policy_step)
        if pace is not None:
            pace.apply(env, action[-1])
        env.sim.step()
        env._update_observables()
        policy_step = False
        if read:
            env.sim.forward()          # positions of the new state; the next inner step does the same call anyway
            out.append(read_obs(env))
    env.cur_time += env.control_timestep
    env._post_action(action)
    return out


def flat(obs, keys=OBS_KEYS):
    return np.concatenate([np.atleast_1d(obs[k]) for k in keys])


def set_start(env, number):
    """Fix the next fresh start by a number, so that every model is tried from the same starts.
    The simulator's own random source is set in place: parts of the simulator keep a handle on it,
    and a new source in its place would not reach them."""
    env.rng.bit_generator.state = np.random.default_rng(int(number)).bit_generator.state


def rollout(env, policy, horizon=HORIZON, obs_fn=None, one_instant=True):
    """One try from a freshly drawn start.  The benchmark's rule: success as soon as the task's own
    check says so, within 400 steps.  Returns (success, steps taken).

    one_instant=True, which every run of this test uses: after each step `sim.forward()` is called before
    the reading, so that every number the model gets is of the end of the step.  The call changes nothing
    in the simulator's state (probe_tryobs.py).  False: the reading as the simulator's own step leaves it,
    in which hand and object are 2 ms older than the fingers."""
    env.reset()
    if one_instant:
        env.sim.forward()
    obs = read_obs(env)
    for t in range(horizon):
        x = flat(obs) if obs_fn is None else obs_fn(obs, t)
        a = np.clip(policy(x[None, :])[0], -1.0, 1.0)
        env.step(a)
        if one_instant:
            env.sim.forward()
        obs = read_obs(env)
        if env._check_success():
            return True, t + 1
    return False, horizon
