"""The other parts of the standard: one test ("arm") per group of rules.

    python3 arms.py [workers] [arm ...]          # all arms if none is named

Every arm takes the same demonstrations, the same model and the same seeds as
the timing experiment (run_experiment.py) and changes one thing: the training
set is built once as the rule of the standard says, and once as a recorder or
a reader without that rule would have left it.

  base        perfect recordings.  Must give the numbers of results/runs.csv.
  split       U11 and D7: split by row, split by session, copies on both sides.
  holes       F5: rows are lost; the streams are paired by counting rows, or
              by counter and time.
  calib       F6: the camera's place is known wrongly (the calibration of
              another unit).
  incomplete  F5: in some sessions the hand device is silent for a stretch.
  gap         U5 and U7: sessions differ in how well their timing is known.
              The gap is ignored, used as a filter, or given to the model.
  delay       U8: the robot sees its pictures late.  The delay is added to the
              training data on purpose, or not.
  blend       F3 and F4, a stand-in: every picture is blended with the one
              before it, and nothing says so.
  future      U6: a hand reading from after the action is among the inputs.
  split_own   U11 and D7 once more, with sessions that each have something of
              their own (the camera sits a little differently in every one).

Output: results_arms/<arm>.csv, one line per trained model and robot.
With TIMING_WORLD=1 everything is drawn anew, as in the repeat of the timing
experiment, and the output goes to results_arms_world1/.
"""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import csv
import json
import platform
import sys
import time
from multiprocessing import Pool

import numpy as np

import data
import policy
import run_experiment as R
import sim

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("ARMS_OUT", os.path.join(HERE, "results_arms" if R.WORLD == 0 else f"results_arms_world{R.WORLD}"))

SPEEDS = R.SPEEDS
SEEDS = R.SEEDS
TR = np.arange(R.N_TRAIN)                          # the 200 sessions for training
HE = np.arange(R.N_TRAIN, R.N_TRAIN + R.N_HELD)    # the 50 sessions that no model ever sees in training
NOISE = 0.0003                                     # the second robot lands this far off at every step, m

STRETCH = 0.300        # arm "incomplete": the hand device is missing for this long, s
GAP_CLASSES = [(0.50, 1.0), (0.25, 20.0), (0.25, 50.0)]   # arm "gap": share of the sessions, and their gap in ms
GAP_ROBOT = 1.0        # the gap that the robot itself reports when it runs the model, ms
OWN_MM = 5.0           # arm "split_own": the camera of every session sits up to this far off, mm

COLUMNS = ["arm", "cond", "size", "speed", "wiring", "seed", "robot_delay_ms", "robot_hand_delay_ms", "train_steps", "train_sessions",
           "success_pct", "held_pct", "never_closed_pct", "stalled_pct", "grasp_x_mean_mm", "grasp_x_sd_mm",
           "success_n03_pct", "held_n03_pct", "never_closed_n03_pct", "stalled_n03_pct",
           "train_rmse_mm", "test_rmse_mm", "test_clean_rmse_mm", "unseen_rmse_mm",
           "train_cmd_err_pct", "test_cmd_err_pct", "test_clean_cmd_err_pct", "unseen_cmd_err_pct",
           "held_same_rmse_mm", "seconds"]


# ---- helpers -------------------------------------------------------------------------------

def copy_recd(recd):
    """A copy of the recordings in which single streams can be replaced."""
    c = dict(recd)
    c["cam"] = dict(recd["cam"])
    c["hand"] = dict(recd["hand"])
    return c


def finite(X, Y, C, ep):
    """Drop the steps that could not be built because a row they need is missing."""
    ok = np.isfinite(X).all(1) & np.isfinite(Y).all(1) & np.isfinite(C)
    return X[ok], Y[ok], C[ok], ep[ok]


def robots(pol, starts, cam_delay=0.0, hand_from_picture=False, hand_delay=0.0):
    """Success of a trained model on the exact robot and on the robot that lands 0.3 mm off."""
    res = sim.rollout(pol, starts, cam_delay=cam_delay, hand_from_picture=hand_from_picture, hand_delay=hand_delay)
    gx = res["grasp_rx"]
    closed = ~np.isnan(gx)
    row = {
        "robot_delay_ms": round(cam_delay * 1000.0, 2),
        "robot_hand_delay_ms": round(hand_delay * 1000.0, 2),
        "success_pct": 100.0 * res["success"].mean(),
        "held_pct": 100.0 * res["ever_held"].mean(),
        "never_closed_pct": 100.0 * (~closed).mean(),
        "stalled_pct": 100.0 * res["stalled"].mean(),
        "grasp_x_mean_mm": 1000.0 * gx[closed].mean() if closed.any() else float("nan"),
        "grasp_x_sd_mm": 1000.0 * gx[closed].std() if closed.any() else float("nan"),
    }
    acc = {"success": [], "held": [], "never_closed": [], "stalled": []}
    for draw in range(R.NOISE_DRAWS):
        r = sim.rollout(pol, starts, rng=np.random.default_rng([555, int(round(NOISE * 1e6)), draw]), noise=NOISE,
                        cam_delay=cam_delay, hand_from_picture=hand_from_picture, hand_delay=hand_delay)
        acc["success"].append(r["success"].mean())
        acc["held"].append(r["ever_held"].mean())
        acc["never_closed"].append(np.isnan(r["grasp_rx"]).mean())
        acc["stalled"].append(r["stalled"].mean())
    for name, vals in acc.items():
        row[f"{name}_n03_pct"] = 100.0 * float(np.mean(vals))
    return row


def train(X, Y, C, seed):
    return policy.train(X, Y, C, seed + 1000 * R.WORLD)


def unseen_score(pol, recd, wiring, transform=None):
    """Error of the predicted move on the 50 sessions kept out, built from perfect recordings."""
    X, Y, C, _ = data.build(recd, HE, wiring, 0.0)
    if transform is not None:
        X = transform(X)
    return pol.score(X, Y, C)


# ---- base ----------------------------------------------------------------------------------

def arm_base(cond, size, v_nom, wiring, seed):
    demo, recd, starts = R.world(v_nom)
    X, Y, C, _ = data.build(recd, TR, wiring, 0.0)
    pol = train(X, Y, C, seed)
    row = robots(pol, starts)
    row.update(train_steps=len(X), train_sessions=len(TR), unseen_rmse_mm=unseen_score(pol, recd, wiring)["rmse_mm"])
    return [row]


# ---- U11 and D7: the split -----------------------------------------------------------------

def make_split(recd, cond, size, wiring, seed):
    """The steps of the `size` sessions a team has, and which of them train and which test."""
    rng = np.random.default_rng(R._key(seed, 21, size))
    pool = np.sort(rng.permutation(R.N_TRAIN)[:size])
    order = rng.permutation(size)
    n_test = int(round(0.2 * size))
    test_s, train_s = pool[order[:n_test]], pool[order[n_test:]]
    copied = test_s[:max(1, n_test // 2)]            # for D7: these test sessions also sit in the training set
    X, Y, C, ep = data.build(recd, pool, wiring, 0.0)
    if cond == "by_session":
        tr = np.isin(ep, train_s)
        te = ~tr
        te_clean = te
    elif cond == "by_row":
        perm = np.random.default_rng(R._key(seed, 22, size)).permutation(len(X))
        te = np.zeros(len(X), dtype=bool)
        te[perm[:int(round(0.2 * len(X)))]] = True
        tr = ~te
        te_clean = te
    elif cond == "by_session_copies":
        tr = np.isin(ep, train_s) | np.isin(ep, copied)
        te = np.isin(ep, test_s)
        te_clean = te & ~np.isin(ep, copied)
    else:
        raise ValueError(cond)
    return X, Y, C, ep, tr, te, te_clean, {"pool": pool, "train_s": train_s, "test_s": test_s, "copied": copied}


def arm_split(cond, size, v_nom, wiring, seed, own_mm=0.0):
    """size: how many sessions the team has.  One fifth of them, or of their rows, is the test set.

    own_mm: every session has something of its own that the reader does not know: its camera sat
    a little differently, so the block appears up to own_mm to one side, by its own amount in
    every session.  The sessions kept out have theirs too.  The robot's camera sits right."""
    demo, recd, starts = R.world(v_nom)
    if own_mm:
        off = np.random.default_rng(R._key(71, int(round(v_nom * 1000)))).uniform(-own_mm, own_mm, len(recd["v"])) / 1000.0
        recd = copy_recd(recd)
        recd["cam"]["xo"] = recd["cam"]["xo"] + off[:, None]
    X, Y, C, ep, tr, te, te_clean, _ = make_split(recd, cond, size, wiring, seed)
    pol = train(X[tr], Y[tr], C[tr], seed)
    row = robots(pol, starts)
    s_tr, s_te, s_cl = pol.score(X[tr], Y[tr], C[tr]), pol.score(X[te], Y[te], C[te]), pol.score(X[te_clean], Y[te_clean], C[te_clean])
    s_un = unseen_score(pol, recd, wiring)
    row.update(train_steps=int(tr.sum()), train_sessions=len(np.unique(ep[tr])),
               train_rmse_mm=s_tr["rmse_mm"], test_rmse_mm=s_te["rmse_mm"], test_clean_rmse_mm=s_cl["rmse_mm"],
               unseen_rmse_mm=s_un["rmse_mm"], train_cmd_err_pct=s_tr["cmd_err_pct"], test_cmd_err_pct=s_te["cmd_err_pct"],
               test_clean_cmd_err_pct=s_cl["cmd_err_pct"], unseen_cmd_err_pct=s_un["cmd_err_pct"])
    return [row]


def arm_split_own(cond, size, v_nom, wiring, seed):
    return arm_split(cond, size, v_nom, wiring, seed, own_mm=OWN_MM)


# ---- F5: holes ------------------------------------------------------------------------------

def drop_rows(recd, stream, rate, rng, reader, return_lost=False):
    """Lose rows of one stream at random.  The first row of a stream is never lost.

    reader "count": the reader has no counter.  It takes the rows that are there as an
                    unbroken series: row k was taken k periods after the first.
    reader "seq":   every row has its counter and its time.  The reader knows which rows
                    are missing.  For the hand stream it works out a value from the rows on
                    either side of the hole.  A step that needs a missing picture is not built.
    """
    out = copy_recd(recd)
    n, k = recd[stream]["xh"].shape
    lost = rng.random((n, k)) < rate
    lost[:, 0] = False
    idx = np.arange(k)
    for name, arr in recd[stream].items():
        new = np.full_like(arr, np.nan)
        for e in range(n):
            there = idx[~lost[e]]
            if reader == "count":
                new[e, :len(there)] = arr[e, there]
            elif stream == "cam":
                new[e, there] = arr[e, there]
            elif name == "cmd":                       # the latest row that exists, never a blend
                last = np.maximum.accumulate(np.where(lost[e], 0, idx))
                new[e] = arr[e, last]
            else:
                new[e] = np.interp(idx, there, arr[e, there])
        out[stream][name] = new
    return (out, lost) if return_lost else out


def arm_holes(cond, size, v_nom, wiring, seed):
    """size: lost rows in 10 000.  cond: <stream>_<reader>."""
    demo, recd, starts = R.world(v_nom)
    stream, reader = cond.split("_")
    rng = np.random.default_rng(R._key(seed, 31, size, 0 if stream == "hand" else 1))
    faulty = drop_rows(recd, stream, size / 10000.0, rng, reader)
    X, Y, C, _ = finite(*data.build(faulty, TR, wiring, 0.0))
    pol = train(X, Y, C, seed)
    row = robots(pol, starts)
    Xs, Ys, Cs, _ = finite(*data.build(faulty, HE, wiring, 0.0))
    row.update(train_steps=len(X), train_sessions=len(TR), unseen_rmse_mm=unseen_score(pol, recd, wiring)["rmse_mm"],
               held_same_rmse_mm=pol.score(Xs, Ys, Cs)["rmse_mm"])
    return [row]


# ---- F6: the calibration --------------------------------------------------------------------

def make_calib(recd, cond, size, seed):
    """Recordings in which the camera puts the block `size` mm off, and the offset of every session in m."""
    axis, kind = cond.split("_")
    n = len(recd["v"])
    s = size / 1000.0
    if kind == "plus":
        off = np.full(n, s)
    elif kind == "minus":
        off = np.full(n, -s)
    elif kind == "random":                            # every session was recorded with another unit
        off = np.random.default_rng(R._key(seed, 41, size, 0 if axis == "x" else 1)).uniform(-s, s, n)
    else:
        raise ValueError(cond)
    faulty = copy_recd(recd)
    name = "xo" if axis == "x" else "zo"
    faulty["cam"][name] = recd["cam"][name] + off[:, None]
    return faulty, off


def arm_calib(cond, size, v_nom, wiring, seed):
    """size: how far the camera's idea of the block's place is off, in mm.  cond: <axis>_<kind>."""
    demo, recd, starts = R.world(v_nom)
    faulty, _ = make_calib(recd, cond, size, seed)
    X, Y, C, _ = data.build(faulty, TR, wiring, 0.0)
    pol = train(X, Y, C, seed)
    row = robots(pol, starts)
    row.update(train_steps=len(X), train_sessions=len(TR), unseen_rmse_mm=unseen_score(pol, recd, wiring)["rmse_mm"],
               held_same_rmse_mm=pol.score(*data.build(faulty, HE, wiring, 0.0)[:3])["rmse_mm"])
    return [row]


# ---- F5: a longer hole ---------------------------------------------------------------------

def arm_incomplete(cond, size, v_nom, wiring, seed):
    """size: share of the training sessions in which the hand device is missing for a stretch, in percent."""
    demo, recd, starts = R.world(v_nom)
    faulty, sessions, _, _ = make_incomplete(recd, cond, size, seed)
    X, Y, C, ep = finite(*data.build(faulty, sessions, wiring, 0.0))
    pol = train(X, Y, C, seed)
    row = robots(pol, starts)
    row.update(train_steps=len(X), train_sessions=len(np.unique(ep)), unseen_rmse_mm=unseen_score(pol, recd, wiring)["rmse_mm"])
    return [row]


def make_incomplete(recd, cond, size, seed):
    """The recordings with holes, the sessions that are used, the sessions with a hole, and where each hole is."""
    rng = np.random.default_rng(R._key(seed, 51, size))
    spans = {}
    n_aff = int(round(size / 100.0 * R.N_TRAIN))
    affected = np.sort(rng.permutation(R.N_TRAIN)[:n_aff])
    start = rng.uniform(0.0, 1.0, R.N_TRAIN)          # where in the session the stretch begins
    if cond == "left_out_sessions":
        sessions = np.setdiff1d(TR, affected)
        faulty = recd
    else:
        sessions = TR
        faulty = copy_recd(recd)
        for name in recd["hand"]:
            faulty["hand"][name] = recd["hand"][name].copy()
        k = recd["hand"]["xh"].shape[1]
        for e in affected:
            t0 = start[e] * max(recd["t_end"][e] - STRETCH, 0.0)
            j0 = int(np.ceil((t0 - recd["t_hand0"][e]) / sim.T_H))
            j1 = min(int(np.ceil((t0 + STRETCH - recd["t_hand0"][e]) / sim.T_H)), k - 1)   # first row after the stretch
            j0 = max(j0, 1)
            spans[int(e)] = (j0, j1)
            for name in recd["hand"]:
                arr = faulty["hand"][name]
                if cond == "left_out_stretch":
                    arr[e, j0:j1] = np.nan
                elif cond == "unmarked_hold" or name == "cmd":
                    arr[e, j0:j1] = arr[e, j0 - 1]
                elif cond == "unmarked_interp":
                    w = (np.arange(j0, j1) - (j0 - 1)) / float(j1 - (j0 - 1))
                    arr[e, j0:j1] = (1 - w) * arr[e, j0 - 1] + w * arr[e, j1]
                else:
                    raise ValueError(cond)
    return faulty, sessions, affected, spans


# ---- U5 and U7: the gap -----------------------------------------------------------------------

def make_gap(size, seed):
    """Which sessions a team has, the gap of each in ms, and the timing error of each in s (inside its gap)."""
    rng = np.random.default_rng(R._key(seed, 61, size))
    pool = np.sort(rng.permutation(R.N_TRAIN)[:size])
    order = rng.permutation(size)
    gap = np.zeros(size)
    a = 0
    for share, g_ms in GAP_CLASSES:
        b = a + int(round(share * size))
        gap[order[a:b]] = g_ms
        a = b
    err = rng.uniform(-1.0, 1.0, size) * gap / 1000.0
    return pool, gap, err


def arm_gap(cond, size, v_nom, wiring, seed):
    """size: how many sessions the team has.  Half of them are tight (gap 1 ms), a quarter has a gap
    of 20 ms and a quarter a gap of 50 ms.  The timing error of a session lies anywhere inside its gap."""
    demo, recd, starts = R.world(v_nom)
    pool, gap, err = make_gap(size, seed)
    if cond == "clean":
        use, err_use = np.ones(size, dtype=bool), np.zeros(size)
    elif cond in ("all", "feed"):
        use, err_use = np.ones(size, dtype=bool), err
    elif cond == "bar20":
        use, err_use = gap <= 20.0, err
    elif cond == "bar1":
        use, err_use = gap <= 1.0, err
    else:
        raise ValueError(cond)
    X, Y, C, ep = data.build(recd, pool[use], wiring, err_use[use])
    run_pol = None
    if cond == "feed":                                 # the gap is one more input, in units of 10 ms
        g_of = dict(zip(pool, gap))
        X = np.concatenate([X, np.array([g_of[e] for e in ep])[:, None] / 10.0], axis=1)
        pol = train(X, Y, C, seed)
        add = lambda F: np.concatenate([F, np.full((F.shape[0], 1), GAP_ROBOT / 10.0)], axis=1)
        run_pol = lambda F: pol(add(F))
        unseen = unseen_score(pol, recd, wiring, transform=add)
    else:
        pol = train(X, Y, C, seed)
        run_pol = pol
        unseen = unseen_score(pol, recd, wiring)
    row = robots(run_pol, starts)
    row.update(train_steps=len(X), train_sessions=int(use.sum()), unseen_rmse_mm=unseen["rmse_mm"])
    return [row]


# ---- U8: the robot's own delay ------------------------------------------------------------------

def arm_delay(cond, size, v_nom, wiring, seed):
    """cond "as_recorded": the training set is built on the times as recorded.
    cond "delay_added_whole": the robot's picture delay (size, in ms) is put into the training set on purpose:
    a picture is paired with what the hand did that much later.  The set holds every action of the session,
    from its start to its end, so its first pictures were taken `size` ms before the start.
    cond "delay_added": the same, but a step belongs to the set if its picture was taken inside the session.
    The first `size` ms of what the demonstrator did are then missing: the model is never shown a hand that
    leaves its place of rest.  This was the first version of the set.  It is kept because it is the set
    "fixed, hand reading newer" of the timing experiment, and to show what the missing start costs.
    Each model runs on a robot without delay and on robots whose pictures are late."""
    demo, recd, starts = R.world(v_nom)
    if cond == "as_recorded":
        delta, robot_delays, window = 0.0, [0.0, 0.020, 0.050, 0.100], "picture"
    elif cond == "delay_added":
        delta, robot_delays, window = size / 1000.0, [0.0, size / 1000.0], "picture"
    elif cond == "delay_added_whole":
        delta, robot_delays, window = size / 1000.0, [0.0, size / 1000.0], "action"
    else:
        raise ValueError(cond)
    X, Y, C, _ = data.build(recd, TR, wiring, delta, window=window)
    pol = train(X, Y, C, seed)
    rows = []
    for d in robot_delays:
        row = robots(pol, starts, cam_delay=d, hand_from_picture=(wiring == 2))
        row.update(train_steps=len(X), train_sessions=len(TR))
        rows.append(row)
    return rows


# ---- F3 and F4, a stand-in: pictures that were blended ---------------------------------------------

def arm_blend(cond, size, v_nom, wiring, seed):
    """Every picture is the blend of two: itself and the one before it.
    cond "trained_blended": the training pictures were blended on the device, and nothing says so.
    cond "trained_plain":   the training pictures are as taken.
    Each model runs on a robot that sees plain pictures and on one that sees blended pictures.
    For things that move in straight lines a blend of two pictures shows the scene as it was
    half a picture period ago, so the second robot is a robot with a picture delay of that size."""
    demo, recd, starts = R.world(v_nom)
    if cond == "trained_blended":
        used = copy_recd(recd)
        for name, arr in recd["cam"].items():
            new = arr.copy()
            new[:, 1:] = 0.5 * (arr[:, 1:] + arr[:, :-1])
            used["cam"][name] = new
    else:
        used = recd
    X, Y, C, _ = data.build(used, TR, wiring, 0.0)
    pol = train(X, Y, C, seed)
    rows = []
    for d in [0.0, 0.5 * sim.T_C]:
        row = robots(pol, starts, cam_delay=d, hand_from_picture=(wiring == 2))
        row.update(train_steps=len(X), train_sessions=len(TR))
        rows.append(row)
    return rows


# ---- U6: a look into the future -------------------------------------------------------------------

def future_shift(cond, size):
    ahead = sim.T_C if size == 33 else size / 1000.0
    return -ahead if cond == "hand_behind" else ahead


def future_steps(recd, sessions, wiring, ahead):
    """Inputs whose hand readings are `ahead` seconds newer than the picture; exact inputs; the right actions."""
    Xl, _, _, ep_l = data.build(recd, sessions, wiring, ahead)
    X0, Y0, C0, ep_0 = data.build(recd, sessions, wiring, 0.0)
    assert np.array_equal(ep_l, ep_0)
    return Xl, X0, Y0, C0, ep_0


def arm_future(cond, size, v_nom, wiring, seed):
    """cond "hand_ahead": the hand readings among the inputs were taken `size` ms after the picture,
    and so after the action began.  The action itself is paired correctly.
    cond "hand_behind": the reader keeps rule U6 and takes readings that are surely older: `size` ms older.
    Every model runs on a robot that gives the present reading of its hand.  A reading from the future no
    robot can give.  A model trained on older readings also runs on a robot that gives readings of the
    same age (`hand_delay`): that is the reader's rule kept on both sides."""
    demo, recd, starts = R.world(v_nom)
    ahead = future_shift(cond, size)
    Xl, X0, Y0, C0, _ = future_steps(recd, TR, wiring, ahead)
    pol = train(Xl, Y0, C0, seed)
    Hl, H0, HY, HC, _ = future_steps(recd, HE, wiring, ahead)
    scores = dict(train_steps=len(Xl), train_sessions=len(TR), unseen_rmse_mm=pol.score(H0, HY, HC)["rmse_mm"],
                  held_same_rmse_mm=pol.score(Hl, HY, HC)["rmse_mm"])
    rows = []
    for hd in ([0.0, -ahead] if cond == "hand_behind" else [0.0]):
        row = robots(pol, starts, hand_delay=hd)
        row.update(scores)
        rows.append(row)
    return rows


# ---- which models are trained -----------------------------------------------------------------------

ARMS = {
    "base": (arm_base, [("aligned", 0)], [1, 2]),
    "split": (arm_split, [(c, p) for p in (10, 25, 50, 200) for c in ("by_session", "by_row", "by_session_copies")], [1]),
    "holes": (arm_holes, [(f"{s}_{r}", n) for s in ("hand", "cam") for n in (10, 100, 500) for r in ("count", "seq")], [1, 2]),
    "calib": (arm_calib, [(f"x_{k}", mm) for k in ("plus", "minus", "random") for mm in (1, 2, 5, 10)]
              + [(f"z_{k}", 5) for k in ("plus", "minus", "random")], [1]),
    "incomplete": (arm_incomplete, [(c, share) for c in ("unmarked_hold", "unmarked_interp", "left_out_sessions", "left_out_stretch")
                                    for share in (5, 20, 50)], [1, 2]),
    "gap": (arm_gap, [(c, p) for p in (200, 40) for c in ("clean", "all", "bar20", "bar1", "feed")], [1, 2]),
    "delay": (arm_delay, [("as_recorded", 0)] + [(c, ms) for c in ("delay_added_whole", "delay_added") for ms in (20, 50, 100)], [1, 2]),
    "blend": (arm_blend, [("trained_plain", 0), ("trained_blended", 0)], [1, 2]),
    "future": (arm_future, [(c, ms) for c in ("hand_ahead", "hand_behind") for ms in (5, 10, 20, 33)], [1]),
    "split_own": (arm_split_own, [(c, p) for p in (10, 25, 50, 200) for c in ("by_session", "by_row", "by_session_copies")], [1]),
}


def one(job):
    arm, cond, size, v_nom, wiring, seed = job
    t0 = time.time()
    rows = ARMS[arm][0](cond, size, v_nom, wiring, seed)
    for r in rows:
        r.update(arm=arm, cond=cond, size=size, speed=v_nom, wiring=wiring, seed=seed, seconds=time.time() - t0)
    return rows


def jobs_of(arm):
    _, conds, wirings = ARMS[arm]
    return [(arm, c, n, v, w, s) for v in SPEEDS for w in wirings for (c, n) in conds for s in SEEDS]


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    arms = sys.argv[2:] or list(ARMS)
    os.makedirs(OUT, exist_ok=True)
    t_all = time.time()
    with Pool(workers) as pool:
        for arm in arms:
            jobs = jobs_of(arm)
            t0 = time.time()
            rows = []
            for i, rr in enumerate(pool.imap_unordered(one, jobs, chunksize=2)):
                rows.extend(rr)
                if (i + 1) % 20 == 0 or i + 1 == len(jobs):
                    print(f"{arm}: {i + 1}/{len(jobs)} models, {time.time() - t0:.0f} s", flush=True)
            order = {c: i for i, c in enumerate(ARMS[arm][1])}
            rows.sort(key=lambda r: (r["speed"], r["wiring"], order[(r["cond"], r["size"])], r["robot_delay_ms"],
                                     r.get("robot_hand_delay_ms", 0.0), r["seed"]))
            with open(os.path.join(OUT, f"{arm}.csv"), "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=COLUMNS, restval="")
                w.writeheader()
                for r in rows:
                    w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})
            meta = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "python": platform.python_version(), "numpy": np.__version__,
                    "workers": workers, "world": R.WORLD, "models": len(jobs), "lines": len(rows), "wall_seconds": time.time() - t0,
                    "stretch_s": STRETCH, "gap_classes": GAP_CLASSES, "gap_robot_ms": GAP_ROBOT, "noise_m": NOISE}
            with open(os.path.join(OUT, f"{arm}.meta.json"), "w") as f:
                json.dump(meta, f, indent=1)
    print("done", round(time.time() - t_all))


if __name__ == "__main__":
    main()
