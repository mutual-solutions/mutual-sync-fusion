"""Checks of the machinery.  They say nothing about the result; they say that
the programs do what the README says they do.

    python3 checks.py

1. The demonstrator always succeeds.
2. Replay: the demonstrator's own moves, given to the robot 30 times a second,
   lift the block as well.  So the two simulated worlds agree.
3. Pairing: with a timing error `delta`, the hand reading that the training
   set puts next to a picture taken at t is the true hand position at
   t + delta.  Worked out a second time here, straight from the truth,
   without using data.build.
4. The timing errors of every kind of training set are what they should be.
5. The same seed gives the same numbers twice.
"""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np

import data
import run_experiment as R
import sim
from sim import DT, T_C, T_PRE

lines = []
ok_all = True


def say(ok, text):
    global ok_all
    ok_all &= bool(ok)
    line = ("PASS  " if ok else "FAIL  ") + text
    lines.append(line)
    print(line, flush=True)


def truth_at(rec_row, t):
    """Value of one truth signal at time t, from the two simulator steps around it."""
    u = (t + T_PRE) / DT
    j = np.floor(u).astype(int)
    w = u - j
    return (1 - w) * rec_row[j] + w * rec_row[j + 1]


for v in R.SPEEDS:
    demo, recd, starts = R.world(v)
    n = demo["rec"].shape[1]

    # 1
    say(demo["success"].all(), f"speed {v}: the demonstrator lifts the block in {int(demo['success'].sum())} of {n} episodes")

    # 2
    rec = demo["rec"].astype(np.float64)
    n_ctrl = int(round(sim.T_MAX / T_C))
    idx = demo["n_pre"] + sim.CAM_STEPS * np.arange(n_ctrl + 1)
    mv_x = np.diff(rec[2][:, idx], axis=1)
    mv_z = np.diff(rec[3][:, idx], axis=1)
    cmd = rec[5][:, idx[1:]]

    class Replay:
        k = 0

        def __call__(self, f):
            k = self.k
            self.k += 1
            return mv_x[:, k], mv_z[:, k], cmd[:, k]

    res = sim.rollout(Replay(), {"v": demo["v"], "r0x": demo["r0x"], "r0z": demo["r0z"]})
    dgx = np.abs(res["grasp_rx"] - demo["grasp_rx"]).max() * 1000
    dgz = np.abs(res["grasp_rz"] - demo["grasp_rz"]).max() * 1000
    say(res["success"].mean() >= 0.99,
        f"speed {v}: replay of the demonstrator's moves by the robot succeeds in {int(res['success'].sum())} of {n}; "
        f"the grasp point differs from the demonstrator's by at most {dgx:.2f} mm along the belt and {dgz:.2f} mm in height")

    # 3
    worst = 0.0
    count = 0
    rng = np.random.default_rng(5)
    for wiring in (1, 2):
        for delta in (0.0, 0.005, 0.020, -0.050, 0.100, None):
            eps = np.arange(0, n, 7)
            dl = rng.uniform(-0.1, 0.1, len(eps)) if delta is None else np.full(len(eps), delta)
            X, Y, C, ep = data.build(recd, eps, wiring, dl)
            for e, d in zip(eps, dl):
                t = recd["t_cam"][e][1:]
                t = t[(t >= 0.0) & (t <= recd["t_end"][e])]
                q = t + d
                th = t if wiring == 2 else q            # where the hand in the input comes from
                xo, zo = truth_at(rec[0][e], t), truth_at(rec[1][e], t)
                xo_p, zo_p = truth_at(rec[0][e], t - T_C), truth_at(rec[1][e], t - T_C)
                xh, zh = truth_at(rec[2][e], th), truth_at(rec[3][e], th)
                xh_p, zh_p = truth_at(rec[2][e], th - T_C), truth_at(rec[3][e], th - T_C)
                g = truth_at(rec[4][e], th)
                f = sim.features(xo, zo, xo_p, zo_p, xh, zh, xh_p, zh_p, g)
                y = np.stack([truth_at(rec[2][e], q + T_C) - truth_at(rec[2][e], q),
                              truth_at(rec[3][e], q + T_C) - truth_at(rec[3][e], q)], axis=-1)
                m = ep == e
                assert m.sum() == len(t), (m.sum(), len(t))
                # positions and moves in metres; speeds are positions / T_C, so scale them back
                scale = np.array([1, 1, T_C, T_C, T_C, T_C, 0, 1, 1, 0, 0])
                worst = max(worst, np.abs((X[m] - f) * scale).max(), np.abs(Y[m] - y).max())
                # the gripper command is taken from the latest hand row, so it may lag by up to 5 ms
                c_now = truth_at(rec[5][e], q + T_C) >= 0.999
                c_5ms = truth_at(rec[5][e], q + T_C - sim.T_H) >= 0.999
                assert np.all((C[m] >= 0.5) <= c_now) and np.all((C[m] >= 0.5) >= c_5ms)
                count += len(t)
    say(worst < 5e-5, f"speed {v}: pairing checked on {count} training steps; the largest difference between "
        f"the training set and the truth at t + delta is {worst * 1e6:.1f} micrometres")

# 4
okd = True
for d in R.SHIFTS_MS:
    for seed in (0, 3):
        fx = R.deltas("fixed", d, seed, 200, 0)
        fn = R.deltas("fixed_neg", d, seed, 200, 0)
        rd = R.deltas("random", d, seed, 200, 0)
        co = R.deltas("corrected", d, seed, 200, 0)
        okd &= np.allclose(fx, d / 1000) and np.allclose(fn, -d / 1000)
        okd &= np.abs(rd).max() <= d / 1000 and np.abs(rd).max() > 0.9 * d / 1000 and abs(rd.mean()) < 0.2 * d / 1000
        okd &= np.abs(co).max() <= R.RESIDUAL_MS / 1000 + 1e-12 and co.std() > 0
        okd &= not np.allclose(rd, R.deltas("random", d, seed + 1, 200, 0))
okd &= np.allclose(R.deltas("aligned", 0, 0, 200, 0), 0.0)
say(okd, "timing errors: fixed sets carry exactly +D or -D; random sets stay within +-D and differ from seed to seed; "
    f"corrected sets keep at most {R.RESIDUAL_MS} ms")

# 5
a = R.one_run((0.5, 1, "random", 20, 3))
b = R.one_run((0.5, 1, "random", 20, 3))
same = all(a[k] == b[k] or (a[k] != a[k] and b[k] != b[k]) for k in a if k != "seconds")
say(same, "the same seed gives the same numbers twice (speed 0.5, first way of feeding, random 20 ms, seed 3: "
    f"success {a['success_pct']:.1f} % both times)")

with open(os.path.join(R.OUT, "checks.txt"), "w") as f:
    f.write("\n".join(lines) + "\n")
    f.write(("ALL PASS" if ok_all else "SOME FAILED") + "\n")
print("ALL PASS" if ok_all else "SOME FAILED")
