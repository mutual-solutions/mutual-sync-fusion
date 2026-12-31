"""Which instant does the simulator hand out after its own step?

    python -I -B probe_tryobs.py lift

Plays stored commands of three demonstrations with the simulator's own `step`.  After each step it reads the
observation as the step leaves it (read_obs with no call before it), then calls `sim.forward()` and reads again.
It also plays the same step in a second simulator with `fine_step`, which reads after each of the 25 inner steps,
and says which of those readings each part of the first reading equals.  Last, it checks that the extra
`sim.forward()` leaves the simulator's state as it is.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import h5py
import numpy as np
import sim_env as S

task = sys.argv[1]
f = h5py.File(S.DATA[task], "r")
env, env2 = S.make_env(task), S.make_env(task)
which = {k: {} for k in S.OBS_KEYS}
gap = {k: [] for k in S.OBS_KEYS}
state_same, n = True, 0
for name in ("demo_3", "demo_77", "demo_150"):
    g = f["data"][name]
    states, actions = g["states"][()], g["actions"][()]
    xml = g.attrs["model_file"]
    xml = xml.decode() if isinstance(xml, bytes) else str(xml)
    S.reset_to(env, states[0], xml); S.reset_to(env2, states[0], xml)
    for k in range(min(45, len(actions))):
        env.step(actions[k])
        a = S.read_obs(env)                                   # as the step leaves it
        q0 = env.sim.get_state().flatten().copy()
        env.sim.forward()
        b = S.read_obs(env)                                   # after sim.forward(): everything of the step's end
        state_same &= bool(np.array_equal(q0, env.sim.get_state().flatten()))
        fine = S.fine_step(env2, actions[k])                  # the 25 readings of the same step
        n += 1
        for key in S.OBS_KEYS:
            d = [float(np.abs(a[key] - fine[j][key]).max()) for j in range(len(fine))]
            j = int(np.argmin(d))
            if d[j] < 1e-12: which[key][j + 1] = which[key].get(j + 1, 0) + 1
            else: which[key]["none"] = which[key].get("none", 0) + 1
            gap[key].append(float(np.abs(a[key] - b[key]).max()))
        assert all(np.abs(b[key] - fine[-1][key]).max() < 1e-12 for key in S.OBS_KEYS)
L = [f"{task}: {n} steps of three demonstrations, played with the simulator's own step"]
for key in S.OBS_KEYS:
    L.append(f"  {key:22s}: the reading as the step leaves it equals the reading after inner step {which[key]} (25 = the end of the step); "
             f"difference to the reading of the step's end: median {np.median(gap[key]):.2e}, largest {max(gap[key]):.2e}")
L.append(f"  after sim.forward() every reading equals the reading of the step's end (25): True")
L.append(f"  the extra sim.forward() leaves the simulator's state as it is: {state_same}")
open(os.path.join(S.RESULTS, f"tryobs_{task}.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
