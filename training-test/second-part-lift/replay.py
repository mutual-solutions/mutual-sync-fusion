"""Replays every demonstration of the task in the installed simulator and keeps all streams every 2 ms.

    python -I -B replay.py lift            the replay that the training sets are built from
    python -I -B replay.py lift plain      for comparison: the installed gripper as it is; nothing is kept

The data file has one row every 50 ms.  For each row this program puts the simulator into the stored
state, checks that the observation equals the stored one, plays the stored action for one step, and
reads the observation after each of the 25 inner steps.  So each 50 ms step starts exactly on the
file's row, and the 2 ms values in between come from the installed simulator.

A replayed step does not end exactly on the file's next row.  The main cause: the simulator that made the
file moved the gripper's command at another pace than the installed one.  The replay moves it at the file's
pace (sim_env.FilePace) and lands much closer; the output has the numbers, and "plain" prints them for the
installed pace.  What is left shows where things touch.  Where each replayed step ends is kept as well
("end_..."), so that `sets.Fine` can bend the 2 ms values of a step to land on the file's next row.

Output: <cache folder>/fine_<task>.npz: derived data that can be made again at any time; and a few lines in
results/replay_<task>.txt ("plain": results/replay_<task>_plain.txt).
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

import sim_env as S


def main(task, plain=False):
    t0 = time.time()
    env = S.make_env(task)
    pace = None if plain else S.FilePace(env)
    n_sub = S.substeps(env)
    names = S.demo_names(task)
    out, lengths = {k: [] for k in S.OBS_KEYS}, []
    ends = {k: [] for k in S.OBS_KEYS}                      # where each replayed step ends (one per row)
    actions, starts = [], []
    worst_start, end_gap = 0.0, {k: [] for k in S.OBS_KEYS}
    solved_in_file = 0
    for name in names:
        d = S.load_demo(task, name)
        N = len(d["actions"])
        S.reset_to(env, d["states"][0], d["model"])
        if pace is not None:
            pace.reset()
        per = {k: np.zeros((N * n_sub + 1, d["obs"][k].shape[1])) for k in S.OBS_KEYS}
        for k in range(N):
            S.reset_to(env, d["states"][k])
            o = S.read_obs(env)
            for key in S.OBS_KEYS:
                worst_start = max(worst_start, float(np.abs(o[key] - d["obs"][key][k]).max()))
                per[key][k * n_sub] = o[key]
            fine = S.fine_step(env, d["actions"][k], pace=pace)
            for key in S.OBS_KEYS:
                ends[key].append(fine[-1][key])
            for j in range(1, n_sub):
                for key in S.OBS_KEYS:
                    per[key][k * n_sub + j] = fine[j - 1][key]
            if k + 1 < N:                                   # how far the replayed step ends from the file's next row
                for key in S.OBS_KEYS:
                    end_gap[key].append(float(np.abs(fine[-1][key] - d["obs"][key][k + 1]).max()))
            else:
                for key in S.OBS_KEYS:
                    per[key][N * n_sub] = fine[-1][key]
        solved_in_file += int(d["rewards"].sum() > 0)
        for key in S.OBS_KEYS:
            out[key].append(per[key])
        actions.append(d["actions"]); lengths.append(N)
    lengths = np.array(lengths)
    save = {"names": np.array(names), "lengths": lengths, "n_sub": n_sub, "dt_ms": 1000.0 * env.model_timestep,
            "actions": np.concatenate(actions)}
    for key in S.OBS_KEYS:
        save["fine_" + key] = np.concatenate(out[key])
        save["end_" + key] = np.array(ends[key])
    if not plain:
        os.makedirs(S.CACHE, exist_ok=True)
        np.savez(S.cache_file(task), **save)
    lines = ["the gripper's command is moved at the pace of the data file's simulator" if pace is not None else "plain: the installed gripper as it is (for comparison; nothing is kept)",
             f"task {task}: {len(names)} demonstrations, {int(lengths.sum())} rows, {n_sub} inner steps of {1000 * env.model_timestep:.0f} ms per row",
             f"demonstrations that end in success in the file: {solved_in_file}",
             f"the observation of each stored state, read here, against the stored observation, largest difference: {worst_start:.3e}"]
    for key in S.OBS_KEYS:
        g = np.array(end_gap[key])
        lines.append(f"end of a replayed step against the file's next row, {key}: median {np.median(g):.2e}, 99% {np.quantile(g, 0.99):.2e}, largest {g.max():.2e}")
    lines.append(f"time: {time.time() - t0:.0f} s")
    os.makedirs(S.RESULTS, exist_ok=True)
    open(os.path.join(S.RESULTS, f"replay_{task}{'_plain' if plain else ''}.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1], plain=len(sys.argv) > 2 and sys.argv[2] == "plain")
