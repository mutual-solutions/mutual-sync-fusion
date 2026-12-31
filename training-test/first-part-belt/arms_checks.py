"""Checks of the machinery of the arms (arms.py).  They say nothing about the
results; they say that each training set is what the README says it is.

    python3 arms_checks.py

A. A robot whose pictures are late sees the block where it was that long ago.
B. Lost rows: what the reader who counts gets, and what the reader with a
   counter gets, worked out a second time from the simulator's truth.
C. Sessions that are not complete: where the holes are and what fills them.
D. The gap: how many sessions of each kind, and every error inside its gap.
E. The split: which sessions and rows are on which side.
F. The calibration: the block is moved by the stated amount, nothing else.
G. The look into the future: the hand readings among the inputs are from the
   stated later instant, the action is from the right one.
H. Blended pictures: in training and on the robot it is the same blend.
I. The robot's delay put into the training set: every step against the truth,
   and whether the set holds the start of every session.
J. A robot whose hand readings are late is shown the hand and the gripper as
   they were that long ago.
"""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np

import arms
import data
import run_experiment as R
import sim
from sim import DT, T_C, T_H, T_PRE

lines = []
ok_all = True
SCALE = np.array([1, 1, T_C, T_C, T_C, T_C, 0, 1, 1, 0, 0])     # speeds back to places; g and the close-ups are left out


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


def truth_step(rec, e, t_pic, t_hand, t_act, wiring):
    """Inputs and move of training steps, straight from the truth.
    t_pic: when the picture was taken.  t_hand: when the hand readings among the inputs were taken
    (way 1; in way 2 they come from the picture).  t_act: the instant at which the action begins."""
    th = t_pic if wiring == 2 else t_hand
    xo, zo = truth_at(rec[0][e], t_pic), truth_at(rec[1][e], t_pic)
    xo_p, zo_p = truth_at(rec[0][e], t_pic - T_C), truth_at(rec[1][e], t_pic - T_C)
    xh, zh = truth_at(rec[2][e], th), truth_at(rec[3][e], th)
    xh_p, zh_p = truth_at(rec[2][e], th - T_C), truth_at(rec[3][e], th - T_C)
    g = truth_at(rec[4][e], th)
    f = sim.features(xo, zo, xo_p, zo_p, xh, zh, xh_p, zh_p, g)
    y = np.stack([truth_at(rec[2][e], t_act + T_C) - truth_at(rec[2][e], t_act),
                  truth_at(rec[3][e], t_act + T_C) - truth_at(rec[3][e], t_act)], axis=-1)
    return f, y


def step_times(recd, e):
    t = recd["t_cam"][e][1:]
    return t[(t >= 0.0) & (t <= recd["t_end"][e])]


class Probe:
    """Stands in for a model: it writes down what it is shown and moves the hand by a fixed step."""

    def __init__(self, dx=0.0):
        self.seen, self.dx = [], dx

    def __call__(self, f):
        self.seen.append(np.array(f, dtype=float, copy=True))
        n = f.shape[0]
        return np.full(n, self.dx), np.zeros(n), np.zeros(n)


# ---- A: the robot with late pictures -----------------------------------------------------------
demo, recd, starts = R.world(1.0)
rec = demo["rec"].astype(np.float64)
v = starts["v"]
K = 24                                             # the first 24 decisions, 0.8 s
p0 = Probe()
sim.rollout(p0, starts)
f0 = np.array(p0.seen[:K])
worst = 0.0
for d in (0.020, 0.050, 0.100, 0.5 * T_C):
    p = Probe()
    sim.rollout(p, starts, cam_delay=d)
    f = np.array(p.seen[:K])
    worst = max(worst, np.abs(f[:, :, 0] - (f0[:, :, 0] - v * d)).max(), np.abs(f[:, :, 2] - f0[:, :, 2]).max() * T_C)
say(worst < 1e-9, "robot with late pictures, hand at rest: with a delay d the block is shown v x d behind where it is, "
    f"for d = 20, 50, 100 and 16.7 ms, in the first {K} decisions of 500 tries; largest difference {worst * 1e6:.6f} micrometres")

DX = 0.004                                          # the hand moves 4 mm per decision
pm = Probe(DX)
sim.rollout(pm, starts)
fm = np.array(pm.seen[:K])
worst1 = worst2 = 0.0
for d in (0.020, 0.050, 0.100):
    k0 = int(np.ceil(d / T_C)) + 2
    p = Probe(DX)
    sim.rollout(p, starts, cam_delay=d)             # way 1: the hand is read without delay
    f = np.array(p.seen[:K])
    worst1 = max(worst1, np.abs(f[k0:, :, 0] - (fm[k0:, :, 0] - v * d)).max())
    p = Probe(DX)
    sim.rollout(p, starts, cam_delay=d, hand_from_picture=True)   # way 2: the hand comes from the late picture too
    f = np.array(p.seen[:K])
    worst2 = max(worst2, np.abs(f[k0:, :, 0] - (fm[k0:, :, 0] - (v - DX / T_C) * d)).max())
say(worst1 < 1e-9 and worst2 < 1e-9, "robot with late pictures, hand moving 4 mm per decision: in way 1 only the block is late, "
    f"in way 2 block and hand are both late; largest differences {worst1 * 1e6:.6f} and {worst2 * 1e6:.6f} micrometres")

# ---- H (robot side): a delay of half a picture is the blend of the last two pictures -------------
p = Probe()
sim.rollout(p, starts, cam_delay=0.5 * T_C)
f = np.array(p.seen[:K])
worst = np.abs(f[1:, :, 0] - 0.5 * (f0[1:, :, 0] + f0[:-1, :, 0])).max()
say(worst < 1e-9, "blended pictures on the robot: what the robot with a delay of half a picture period is shown is the mean of "
    f"the last two pictures; largest difference {worst * 1e6:.6f} micrometres")

# ---- H (training side) -----------------------------------------------------------------------
eps = np.arange(0, R.N_TRAIN, 7)
used = arms.copy_recd(recd)
for name, arr in recd["cam"].items():
    new = arr.copy()
    new[:, 1:] = 0.5 * (arr[:, 1:] + arr[:, :-1])
    used["cam"][name] = new
X, Y, C, ep = data.build(used, eps, 1, 0.0)
worst = 0.0
count = 0
for e in eps:
    t = step_times(recd, e)
    m = ep == e
    assert m.sum() == len(t)
    xo = 0.5 * (truth_at(rec[0][e], t) + truth_at(rec[0][e], t - T_C))
    xh = truth_at(rec[2][e], t)
    worst = max(worst, np.abs(X[m][:, 0] - (xo - xh)).max())
    count += len(t)
say(worst < 5e-5, f"blended pictures in training: the place of the block in {count} steps is the mean of two pictures taken one period apart; "
    f"largest difference from the truth {worst * 1e6:.1f} micrometres")

# ---- B: lost rows -------------------------------------------------------------------------------
for stream, period, key in (("hand", T_H, 0), ("cam", T_C, 1)):
    rng = np.random.default_rng([7, key])
    out, lost = arms.drop_rows(recd, stream, 0.01, rng, "count", return_lost=True)
    n, k = lost.shape
    share = lost[:, 1:].mean()
    say(0.008 < share < 0.012 and not lost[:, 0].any(), f"lost rows, {stream}: {100 * share:.2f} % of the rows are lost (asked: 1 %), the first row of a session never")
    # the reader who counts: row j of what is left is taken to be j periods after the first
    ok = True
    late_end = []
    for e in range(n):
        there = np.flatnonzero(~lost[e])
        for name, arr in recd[stream].items():
            ok &= np.array_equal(out[stream][name][e, :len(there)], arr[e, there]) and np.isnan(out[stream][name][e, len(there):]).all()
        first = recd["t_hand0"][e] if stream == "hand" else recd["t_cam"][e][0]
        j_end = int((recd["t_end"][e] - first) / period)
        late_end.append((there[j_end] - j_end) * period)
    late_end = np.array(late_end) * 1000
    say(ok, f"lost rows, {stream}, reader who counts: what is left moves up; at the end of a session a row is on average "
        f"{late_end.mean():.1f} ms newer than the reader takes it to be (largest {late_end.max():.0f} ms; no shift at all in {int((late_end == 0).sum())} of {n} sessions)")

    # the same, as training steps, against the truth
    for wiring in (1, 2):
        X, Y, C, ep = arms.finite(*data.build(out, eps, wiring, 0.0))
        worst = 0.0
        count = shifted = 0
        for e in eps:
            t = step_times(recd, e)
            m = ep == e
            assert m.sum() == len(t), (m.sum(), len(t))
            there = np.flatnonzero(~lost[e])
            first = recd["t_hand0"][e] if stream == "hand" else recd["t_cam"][e][0]
            j_lo = np.floor((t - T_C - first) / period).astype(int) - 1
            j_hi = np.floor((t + T_C - first) / period).astype(int) + 2
            j_lo = np.maximum(j_lo, 0)
            m_lo, m_hi = there[j_lo] - j_lo, there[j_hi] - j_hi
            same = m_lo == m_hi                      # all rows that the step uses lie after the same number of holes
            d = m_lo[same] * period
            ts = t[same]
            if stream == "hand":                     # hand rows are newer than the reader thinks
                f, y = truth_step(rec, e, ts, ts + d, ts + d, wiring)
            else:                                    # pictures are newer than the reader thinks
                f, y = truth_step(rec, e, ts + d, ts, ts, wiring)
            worst = max(worst, np.abs((X[m][same] - f) * SCALE).max(), np.abs(Y[m][same] - y).max())
            count += int(same.sum())
            shifted += int((d > 0).sum())
        what = "the hand as it was m x 5 ms later" if stream == "hand" else "a picture taken m x 33.3 ms later"
        say(worst < 5e-5, f"lost rows, {stream}, reader who counts, way {wiring}: after m lost rows a step shows {what}; "
            f"checked on {count} steps ({shifted} of them after a hole); largest difference from the truth {worst * 1e6:.1f} micrometres")

    # the reader with a counter
    rng = np.random.default_rng([7, key])
    seq, lost2 = arms.drop_rows(recd, stream, 0.01, rng, "seq", return_lost=True)
    assert np.array_equal(lost, lost2)
    if stream == "hand":
        gone = lost.copy()
        gone[:, -1] = False                        # a hole at the very end of the array has no row after it
        worst = max(np.abs(seq["hand"][name] - recd["hand"][name])[gone].max() for name in ("xh", "zh"))
        cmd_ok = np.isin(seq["hand"]["cmd"], (0.0, 1.0)).all() and np.array_equal(seq["hand"]["cmd"][~lost], recd["hand"]["cmd"][~lost])
        kept_ok = all(np.array_equal(seq["hand"][name][~lost], recd["hand"][name][~lost]) for name in recd["hand"])
        say(kept_ok and cmd_ok and worst < 5e-4, "lost rows, hand, reader with a counter: the rows that are there are untouched; a lost row is bridged "
            f"from the rows on either side and is at most {worst * 1e6:.0f} micrometres from the truth; the gripper command is never blended")
        for wiring in (1, 2):
            Xs, Ys, Cs, eps_s = arms.finite(*data.build(seq, eps, wiring, 0.0))
            X0, Y0, C0, eps_0 = data.build(recd, eps, wiring, 0.0)
            same_n = len(Xs) == len(X0)
            worst = max(np.abs((Xs - X0) * SCALE).max(), np.abs(Ys - Y0).max()) if same_n else float("nan")
            flips = int((Cs != C0).sum()) if same_n else -1
            say(same_n and worst < 5e-4, f"lost rows, hand, reader with a counter, way {wiring}: the same {len(X0)} steps as from perfect recordings; "
                f"largest difference {worst * 1e6:.0f} micrometres; the gripper command differs in {flips} steps")
    else:
        kept_ok = all(np.array_equal(seq["cam"][name][~lost], recd["cam"][name][~lost]) and np.isnan(seq["cam"][name][lost]).all() for name in recd["cam"])
        Xs, Ys, Cs, eps_s = arms.finite(*data.build(seq, eps, 1, 0.0))
        X0, Y0, C0, eps_0 = data.build(recd, eps, 1, 0.0)
        # a step of the perfect set survives if its picture and the one before it are there
        keep = []
        for e in eps:
            t_all = recd["t_cam"][e]
            idx = np.flatnonzero((t_all >= 0.0) & (t_all <= recd["t_end"][e]))
            idx = idx[idx >= 1]
            keep.append(~lost[e][idx] & ~lost[e][idx - 1])
        keep = np.concatenate(keep)
        same = len(Xs) == int(keep.sum()) and np.array_equal(Xs, X0[keep]) and np.array_equal(Ys, Y0[keep]) and np.array_equal(Cs, C0[keep])
        say(kept_ok and same, "lost rows, camera, reader with a counter: a lost picture is marked as missing; a step that needs it is not built "
            f"({len(X0) - len(Xs)} of {len(X0)} steps); all other steps are the steps of the perfect set, to the last digit")

# ---- C: sessions that are not complete -------------------------------------------------------------
for cond in ("unmarked_interp", "unmarked_hold", "left_out_stretch", "left_out_sessions"):
    faulty, sessions, affected, spans = arms.make_incomplete(recd, cond, 20, 3)
    ok = len(affected) == 40 and len(np.unique(affected)) == 40 and affected.max() < R.N_TRAIN
    if cond == "left_out_sessions":
        ok &= len(sessions) == 160 and not np.isin(sessions, affected).any() and faulty is recd
        say(ok, "not complete, marked, sessions left out: 40 of 200 sessions have a hole; the other 160 are used, untouched")
        continue
    length = np.array([(j1 - j0) * T_H for (j0, j1) in spans.values()]) * 1000
    inside = all(recd["t_hand0"][e] + j0 * T_H >= -1e-9 and recd["t_hand0"][e] + j1 * T_H <= recd["t_end"][e] + T_H + 1e-9 for e, (j0, j1) in spans.items())
    ok &= sorted(spans) == sorted(int(e) for e in affected) and length.min() >= 295 and length.max() <= 300 and inside
    untouched = np.setdiff1d(np.arange(len(recd["v"])), affected)
    for name, arr in recd["hand"].items():
        ok &= np.array_equal(faulty["hand"][name][untouched], arr[untouched])
        for e, (j0, j1) in spans.items():
            new = faulty["hand"][name][e]
            ok &= np.array_equal(new[:j0], arr[e, :j0]) and np.array_equal(new[j1:], arr[e, j1:])
            if cond == "left_out_stretch":
                ok &= np.isnan(new[j0:j1]).all()
            elif cond == "unmarked_hold" or name == "cmd":
                ok &= np.all(new[j0:j1] == arr[e, j0 - 1])
            else:
                w = (np.arange(j0, j1) - (j0 - 1)) / float(j1 - (j0 - 1))
                ok &= np.allclose(new[j0:j1], (1 - w) * arr[e, j0 - 1] + w * arr[e, j1], atol=1e-12)
    X, Y, C, ep = arms.finite(*data.build(faulty, sessions, 1, 0.0))
    X0, Y0, C0, ep0 = data.build(recd, sessions, 1, 0.0)
    if cond == "left_out_stretch":
        changed = len(X0) - len(X)
        text = f"{changed} of {len(X0)} steps are not built"
    else:
        changed = int((np.abs((X - X0) * SCALE).max(1) > 1e-9).sum() + 0)
        far = np.abs((X - X0) * SCALE).max() * 1000
        text = f"{changed} of {len(X0)} steps get other inputs than from complete recordings (the hand is shown up to {far:.0f} mm from where it was)"
    what = {"unmarked_interp": "the hole is bridged with a straight line", "unmarked_hold": "the hole is filled with the last row before it",
            "left_out_stretch": "the rows of the hole are marked as missing"}[cond]
    say(ok, f"not complete, {cond}: 40 of 200 sessions have a hole of {length.min():.0f} to {length.max():.0f} ms inside the session; {what}; "
        f"all other rows are untouched; {text}")

# ---- D: the gap ---------------------------------------------------------------------------------------
ok = True
for size in (200, 40):
    for seed in (0, 5):
        pool, gap, err = arms.make_gap(size, seed)
        ok &= len(np.unique(pool)) == size and pool.max() < R.N_TRAIN
        ok &= (gap == 1.0).sum() == size // 2 and (gap == 20.0).sum() == size // 4 and (gap == 50.0).sum() == size // 4
        ok &= np.all(np.abs(err) * 1000 <= gap + 1e-12)
        for g in (20.0, 50.0):
            ok &= np.abs(err[gap == g]).max() * 1000 > 0.8 * g
    p2, g2, e2 = arms.make_gap(size, 6)
    ok &= not np.array_equal(e2, err)
say(ok, "the gap: half of the sessions have a gap of 1 ms, a quarter 20 ms, a quarter 50 ms (200 and 40 sessions); "
    "the timing error of every session lies inside its gap and uses most of it; another seed gives other errors")

# ---- E: the split ---------------------------------------------------------------------------------------
ok = True
notes = []
for size in (10, 50, 200):
    X, Y, C, ep, tr, te, te_clean, info = arms.make_split(recd, "by_session", size, 1, 4)
    s_tr, s_te = np.unique(ep[tr]), np.unique(ep[te])
    ok &= len(np.intersect1d(s_tr, s_te)) == 0 and len(s_te) == round(0.2 * size) and len(s_tr) + len(s_te) == size and not (tr & te).any()
    Xr, Yr, Cr, epr, trr, ter, _, _ = arms.make_split(recd, "by_row", size, 1, 4)
    both_sides = len(np.intersect1d(np.unique(epr[trr]), np.unique(epr[ter])))
    ok &= np.array_equal(X, Xr) and not (trr & ter).any() and (trr | ter).all() and abs(ter.mean() - 0.2) < 0.01 and both_sides >= 0.9 * size
    Xc, Yc, Cc, epc, trc, tec, tec_clean, info_c = arms.make_split(recd, "by_session_copies", size, 1, 4)
    copied = info_c["copied"]
    ok &= np.array_equal(info_c["test_s"], info["test_s"]) and np.isin(copied, info_c["test_s"]).all() and len(copied) == max(1, round(0.2 * size) // 2)
    ok &= np.isin(epc[trc & tec], copied).all() and np.array_equal(np.unique(epc[trc & tec]), np.sort(copied))
    ok &= not np.isin(epc[tec_clean], copied).any() and not (trc & tec_clean).any()
    notes.append(f"{size} sessions: by session {len(s_tr)} train and {len(s_te)} test, none on both sides; by row {both_sides} sessions have rows on both sides; "
                 f"with copies {len(copied)} test sessions are also in training")
say(ok, "the split: " + ". ".join(notes))

# ---- F: the calibration -----------------------------------------------------------------------------------
ok = True
for cond, size in (("x_plus", 5), ("x_minus", 10), ("x_random", 5), ("z_random", 5)):
    faulty, off = arms.make_calib(recd, cond, size, 2)
    name = "xo" if cond.startswith("x") else "zo"
    ok &= np.allclose(faulty["cam"][name] - recd["cam"][name], off[:, None], atol=1e-12) and np.abs(off).max() <= size / 1000 + 1e-12
    ok &= all(np.array_equal(faulty["cam"][k], recd["cam"][k]) for k in recd["cam"] if k != name)
    ok &= all(np.array_equal(faulty["hand"][k], recd["hand"][k]) for k in recd["hand"])
    if cond.endswith("random"):
        ok &= len(np.unique(off)) == len(off) and abs(off.mean()) < 0.2 * size / 1000
    else:
        ok &= np.all(off == (size if cond.endswith("plus") else -size) / 1000)
    X, Y, C, ep = data.build(faulty, eps, 1, 0.0)
    X0, Y0, C0, _ = data.build(recd, eps, 1, 0.0)
    col = 0 if name == "xo" else 1
    ok &= np.allclose(X[:, col] - X0[:, col], off[ep], atol=1e-12) and np.array_equal(Y, Y0) and np.array_equal(C, C0)
    ok &= np.allclose(X[:, 2:8], X0[:, 2:8], atol=1e-9)
say(ok, "the calibration: the place of the block in the picture is moved by the stated amount (the same in every session, or a session's own); "
    "the actions, the hand readings and the speeds are untouched")

# ---- G: the look into the future -----------------------------------------------------------------------------
worst = 0.0
count = 0
for cond, size in (("hand_ahead", 5), ("hand_ahead", 33), ("hand_behind", 20)):
    ahead = arms.future_shift(cond, size)
    Xl, X0, Y0, C0, ep = arms.future_steps(recd, eps, 1, ahead)
    for e in eps:
        t = step_times(recd, e)
        m = ep == e
        assert m.sum() == len(t)
        f, y = truth_step(rec, e, t, t + ahead, t, 1)
        worst = max(worst, np.abs((Xl[m] - f) * SCALE).max(), np.abs(Y0[m] - y).max())
        f0_, _ = truth_step(rec, e, t, t, t, 1)
        worst = max(worst, np.abs((X0[m] - f0_) * SCALE).max())
        count += len(t)
say(worst < 5e-5, f"the look into the future: the hand readings among the inputs are from 5 or 33.3 ms after the picture (or 20 ms before), "
    f"the picture and the action are from the right instant; checked on {count} steps; largest difference from the truth {worst * 1e6:.1f} micrometres")

# ---- I: the robot's delay put into the training set ------------------------------------------------------------
worst = 0.0
count = n_before = 0
first_whole, first_cut = [], []
for d in (0.020, 0.050, 0.100):
    for w in (1, 2):
        Xa, Ya, Ca, epa = data.build(recd, eps, w, d, window="action")
        Xp, Yp, Cp, epp = data.build(recd, eps, w, d)
        for e in eps:
            tc = recd["t_cam"][e][1:]
            ta = tc[(tc + d >= 0.0) & (tc + d <= recd["t_end"][e])]
            tp = step_times(recd, e)
            m = epa == e
            assert m.sum() == len(ta) and (epp == e).sum() == len(tp)
            f, y = truth_step(rec, e, ta, ta + d, ta + d, w)
            worst = max(worst, np.abs((Xa[m] - f) * SCALE).max(), np.abs(Ya[m] - y).max())
            count += len(ta)
            n_before += int((ta < 0.0).sum())
            first_whole.append(ta[0] + d)
            first_cut.append(tp[0] + d)                    # first action of the first version: its first picture plus d
first_whole, first_cut = np.array(first_whole), np.array(first_cut)
say(worst < 5e-5 and first_whole.max() < T_C and first_whole.min() >= 0.0,
    f"delay put into the training set, whole session: a picture taken at t is paired with the hand and the action at t + d, for d = 20, 50, 100 ms and both ways; "
    f"{count} steps worked out again from the truth, largest difference {worst * 1e6:.1f} micrometres; {n_before} of the steps use a picture from before the start; "
    f"the first action of a session begins {first_whole.min() * 1000:.1f} to {first_whole.max() * 1000:.1f} ms after its start")
say(first_cut.min() >= 0.020, f"the first version of that set (a step belongs to it if its picture lies inside the session): "
    f"the first action of a session begins {first_cut.min() * 1000:.1f} to {first_cut.max() * 1000:.1f} ms after its start, so the start is missing")
rest, slowest = {}, {}
for name, window in (("whole", "action"), ("cut", "picture")):
    X, _, _, _ = data.build(recd, arms.TR, 1, 0.100, window=window)
    speed = np.hypot(X[:, 4], X[:, 5])                         # speed of the hand, from two readings
    far = np.abs(X[:, 0]) > 0.10                               # the block is more than 10 cm away
    rest[name] = int(((speed < 0.05) & far).sum())
    slowest[name] = float(speed[far].min())
say(rest["whole"] > 0 and slowest["whole"] < 0.01 and rest["cut"] == 0 and slowest["cut"] > 0.2,
    f"a hand that is still nearly at rest while the block is more than 10 cm away (way 1, d = 100 ms, the 200 training sessions): the whole-session set has "
    f"{rest['whole']} steps with a hand slower than 5 cm/s, the slowest at {slowest['whole'] * 100:.1f} cm/s; the first version has {rest['cut']}, "
    f"its slowest hand moves at {slowest['cut'] * 100:.0f} cm/s. So the first version never shows the model a hand that leaves its place of rest")

# ---- J: a robot whose hand readings are late ---------------------------------------------------------------------
class ProbeG(Probe):
    """Moves the hand by a fixed step, and tells the gripper to shut during decisions 3, 4 and 5."""

    def __init__(self, dx):
        super().__init__(dx)
        self.k = 0

    def __call__(self, f):
        dx, dz, _ = super().__call__(f)
        p = np.full(f.shape[0], 1.0 if 3 <= self.k < 6 else 0.0)
        self.k += 1
        return dx, dz, p


def g_true(t):
    """The gripper of ProbeG at time t: shutting from decision 3, opening from decision 6."""
    up = np.clip((t - 3 * T_C) / sim.T_CLOSE, 0.0, 1.0)
    return np.where(t <= 6 * T_C, up, np.clip(1.0 - (t - 6 * T_C) / sim.T_CLOSE, 0.0, 1.0))


pg = ProbeG(DX)
sim.rollout(pg, starts)
fg = np.array(pg.seen[:K])
kk = np.arange(K)[:, None]
worst_x = worst_v = worst_g = 0.0
for x in (0.005, 0.010, 0.020, T_C, 0.050):
    p = ProbeG(DX)
    sim.rollout(p, starts, hand_delay=x)
    f = np.array(p.seen[:K])
    lag = DX * np.minimum(kk, x / T_C)                           # how far the hand has moved in the last x seconds
    worst_x = max(worst_x, np.abs(f[:, :, 0] - (fg[:, :, 0] + lag)).max())
    place = lambda t: DX * np.maximum(t, 0.0) / T_C              # the hand's way since the start
    speed = (place(kk * T_C - x) - place(kk * T_C - x - T_C)) / T_C
    worst_v = max(worst_v, np.abs(f[:, :, 4] - speed).max() * T_C)
    worst_g = max(worst_g, np.abs(f[:, :, 6] - g_true(kk * T_C - x)).max())
    assert np.abs(f[:, :, 2] - fg[:, :, 2]).max() == 0.0         # the picture is not late
say(worst_x < 1e-9 and worst_v < 1e-9 and worst_g < 1e-9,
    f"robot with late hand readings (5, 10, 20, 33.3 and 50 ms), hand moving 4 mm per decision, gripper shutting and opening: the hand is shown where it was "
    f"that long ago, from the first decision (largest difference {worst_x * 1e6:.6f} micrometres in place, {worst_v * 1e6:.6f} in the place one picture earlier), "
    f"and the gripper as it was that long ago (largest difference {worst_g:.2e} of its way), also in the steps in which it reaches its stop; the picture is not late")

with open(os.path.join(arms.OUT, "checks.txt"), "w") as f:
    f.write("\n".join(lines) + "\n")
    f.write(("ALL PASS" if ok_all else "SOME FAILED") + "\n")
print("ALL PASS" if ok_all else "SOME FAILED")
