"""Run the whole experiment and write one line per trained model.

    python3 run_experiment.py [workers]

For each belt speed the demonstrations are made once.  From them the training
set is built in every variant, a model is trained with every seed, and each
trained model is scored:
  - by task success: it does the task 500 times in the simulator, on a robot
    whose hand lands exactly where the model asks;
  - by task success once more, on a robot whose hand lands 0.1 mm and 0.3 mm
    off at every step (3 times 500 tries each);
  - on the 50 episodes that were kept out of training: how far its predicted
    move is from the recorded one.

Output: results/runs.csv, results/demo_stats.json, results/meta.json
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
import sim

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("TIMING_OUT", os.path.join(HERE, "results"))   # a repeat run can write elsewhere

SPEEDS = [0.2, 0.5, 1.0]          # nominal belt speed, m/s
WIRINGS = [1, 2]                  # the two ways of feeding the model, see data.build
SHIFTS_MS = [5, 10, 20, 50, 100]
SEEDS = list(range(10))
N_TRAIN = 200                     # episodes used for training
N_HELD = 50                       # episodes kept out
N_TEST = 500                      # tries in the simulator per trained model
RESIDUAL_MS = 1.0                 # error left after correction: the bar of the standard
NOISE_MM = [0.1, 0.3]             # second score: a robot whose hand lands this far off at every step (one standard deviation)
NOISE_DRAWS = 3                   # the 500 tries are done this many times with such a robot, each time with other chance

# A repeat with everything drawn anew: other demonstrations, other recordings, other test
# starts, other random timing errors, other starting weights.  0 is the main run.
#     TIMING_WORLD=1 TIMING_OUT=/path/results_world1 python3 run_experiment.py 6
WORLD = int(os.environ.get("TIMING_WORLD", "0"))


def _key(*numbers):
    """The numbers that fix a random choice.  The main run uses them as they are."""
    return list(numbers) if WORLD == 0 else list(numbers) + [WORLD]

KINDS = ["aligned", "fixed", "fixed_neg", "random", "corrected"]


def conditions():
    yield ("aligned", 0)
    for kind in ["fixed", "fixed_neg", "random", "corrected"]:
        for d in SHIFTS_MS:
            yield (kind, d)


def deltas(kind, d_ms, seed, n, purpose):
    """Timing error of every episode, in seconds.

    A picture taken at t is paired with hand readings taken at t + delta.
    purpose 0: the training episodes.  purpose 1: the episodes kept out.
    """
    d = d_ms / 1000.0
    if kind == "aligned":
        return np.zeros(n)
    if kind == "fixed":
        return np.full(n, d)
    if kind == "fixed_neg":
        return np.full(n, -d)
    rng = np.random.default_rng(_key(seed, d_ms, purpose, 7))
    shift = rng.uniform(-d, d, n)            # differs from episode to episode
    if kind == "random":
        return shift                         # the trainer does not know it
    if kind == "corrected":
        # The trainer knows the shift of every episode, up to a small rest,
        # and takes it out.  What stays is the rest.
        rest = rng.uniform(-RESIDUAL_MS, RESIDUAL_MS, n) / 1000.0
        known = shift + rest
        return shift - known
    raise ValueError(kind)


_cache = {}


def world(v_nom):
    """Demonstrations, device recordings and test starts for one belt speed."""
    if v_nom not in _cache:
        key = int(round(v_nom * 1000))
        demo = sim.simulate_expert(N_TRAIN + N_HELD, v_nom, np.random.default_rng(_key(100, key)))
        recd = data.record(demo, np.random.default_rng(_key(101, key)))
        starts = sim.draw_starts(N_TEST, v_nom, np.random.default_rng(_key(999, key)))
        _cache[v_nom] = (demo, recd, starts)
    return _cache[v_nom]


def one_run(job):
    v_nom, wiring, kind, d_ms, seed = job
    t0 = time.time()
    demo, recd, starts = world(v_nom)
    tr = np.arange(N_TRAIN)
    he = np.arange(N_TRAIN, N_TRAIN + N_HELD)
    X, Y, C, _ = data.build(recd, tr, wiring, deltas(kind, d_ms, seed, N_TRAIN, 0))
    pol = policy.train(X, Y, C, seed + 1000 * WORLD)
    res = sim.rollout(pol, starts)
    held_true = pol.score(*data.build(recd, he, wiring, 0.0)[:3])
    held_same = pol.score(*data.build(recd, he, wiring, deltas(kind, d_ms, seed, N_HELD, 1))[:3])
    gx, gz = res["grasp_rx"], res["grasp_rz"]
    closed = ~np.isnan(gx)
    row = {
        "speed": v_nom, "wiring": wiring, "kind": kind, "shift_ms": d_ms, "seed": seed,
        "train_steps": len(X),
        "success_pct": 100.0 * res["success"].mean(),
        "held_pct": 100.0 * res["ever_held"].mean(),
        "never_closed_pct": 100.0 * (~closed).mean(),
        "grasp_x_mean_mm": 1000.0 * gx[closed].mean() if closed.any() else float("nan"),
        "grasp_x_sd_mm": 1000.0 * gx[closed].std() if closed.any() else float("nan"),
        "grasp_z_mean_mm": 1000.0 * gz[closed].mean() if closed.any() else float("nan"),
        "grasp_z_sd_mm": 1000.0 * gz[closed].std() if closed.any() else float("nan"),
        "held_true_rmse_mm": held_true["rmse_mm"],
        "held_true_cmd_err_pct": held_true["cmd_err_pct"],
        "held_same_rmse_mm": held_same["rmse_mm"],
        "held_same_cmd_err_pct": held_same["cmd_err_pct"],
        "stalled_pct": 100.0 * res["stalled"].mean(),
    }
    # The second score: the same model on a robot whose hand does not land exactly.
    # The chance in the robot is the same for every model, so that models can be compared.
    for mm in NOISE_MM:
        tag = f"n{int(round(mm * 10)):02d}"
        acc = {"success": [], "held": [], "never_closed": [], "stalled": []}
        for draw in range(NOISE_DRAWS):
            r = sim.rollout(pol, starts, rng=np.random.default_rng([555, int(round(mm * 1000)), draw]), noise=mm / 1000.0)
            acc["success"].append(r["success"].mean())
            acc["held"].append(r["ever_held"].mean())
            acc["never_closed"].append(np.isnan(r["grasp_rx"]).mean())
            acc["stalled"].append(r["stalled"].mean())
        for name, vals in acc.items():
            row[f"{name}_{tag}_pct"] = 100.0 * float(np.mean(vals))
    row["seconds"] = time.time() - t0
    return row


def demo_stats(v_nom):
    """How fast things move in the demonstrations."""
    demo, recd, _ = world(v_nom)
    rec = demo["rec"].astype(np.float64)
    n_pre = demo["n_pre"]
    vx = np.diff(rec[2], axis=1) / sim.DT
    vz = np.diff(rec[3], axis=1) / sim.DT
    sp = np.sqrt(vx * vx + vz * vz)
    peak, mean, at_cmd, down_before = [], [], [], []
    for e in range(rec.shape[1]):
        i1 = n_pre + int(round(demo["t_succ"][e] / sim.DT))
        ic = n_pre + int(round(demo["t_cmd"][e] / sim.DT))
        s = sp[e, n_pre:i1]
        peak.append(s.max())
        mean.append(s.mean())
        at_cmd.append(sp[e, ic])
        j0 = ic - int(round(0.05 / sim.DT))
        down_before.append(-vz[e, j0:ic].mean())
    X, _, _, ep = data.build(recd, np.arange(N_TRAIN), 1, 0.0)
    return {
        "speed_nominal": v_nom,
        "belt_speed_min": float(demo["v"].min()), "belt_speed_max": float(demo["v"].max()),
        "demonstrator_success_pct": float(100.0 * demo["success"].mean()),
        "hand_speed_mean": float(np.mean(mean)),
        "hand_speed_peak_median": float(np.median(peak)),
        "hand_speed_peak_max": float(np.max(peak)),
        "hand_speed_when_closing_mean": float(np.mean(at_cmd)),
        "descent_speed_last_50ms_mean": float(np.mean(down_before)),
        "seconds_to_lift_mean": float(np.nanmean(demo["t_succ"])),
        "seconds_to_lift_max": float(np.nanmax(demo["t_succ"])),
        "grasp_x_sd_mm": float(1000.0 * np.nanstd(demo["grasp_rx"])),
        "grasp_x_absmax_mm": float(1000.0 * np.nanmax(np.abs(demo["grasp_rx"]))),
        "grasp_z_mean_mm": float(1000.0 * np.nanmean(demo["grasp_rz"])),
        "train_steps_aligned": int(len(X)),
        "steps_per_episode_mean": float(len(X) / N_TRAIN),
    }


def main():
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    os.makedirs(OUT, exist_ok=True)
    jobs = [(v, w, kind, d, s) for v in SPEEDS for w in WIRINGS
            for (kind, d) in conditions() for s in SEEDS]
    t0 = time.time()
    rows = []
    with Pool(workers) as pool:
        stats = pool.map(demo_stats, SPEEDS)
        with open(os.path.join(OUT, "demo_stats.json"), "w") as f:
            json.dump(stats, f, indent=1)
        for i, r in enumerate(pool.imap_unordered(one_run, jobs, chunksize=2)):
            rows.append(r)
            if (i + 1) % 20 == 0 or i + 1 == len(jobs):
                print(f"{i + 1}/{len(jobs)} runs, {time.time() - t0:.0f} s", flush=True)
    order = {k: i for i, k in enumerate(KINDS)}
    rows.sort(key=lambda r: (r["speed"], r["wiring"], order[r["kind"]], r["shift_ms"], r["seed"]))
    with open(os.path.join(OUT, "runs.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in r.items()})
    meta = {
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "python": platform.python_version(), "numpy": np.__version__,
        "machine": platform.machine(), "workers": workers,
        "wall_seconds": time.time() - t0, "runs": len(rows),
        "speeds": SPEEDS, "wirings": WIRINGS, "shifts_ms": SHIFTS_MS, "seeds": SEEDS,
        "n_train": N_TRAIN, "n_held": N_HELD, "n_test": N_TEST, "residual_ms": RESIDUAL_MS,
        "noise_mm": NOISE_MM, "noise_draws": NOISE_DRAWS, "world": WORLD,
        "sim": {k: getattr(sim, k) for k in ["DT", "T_C", "T_H", "TOL_X", "TOL_Z", "T_CLOSE",
                                             "Z_SUCCESS", "T_MAX", "SPEED_SPREAD"]},
        "policy": {k: getattr(policy, k) for k in ["HIDDEN", "STEPS", "BATCH", "LR0", "LR1"]},
    }
    with open(os.path.join(OUT, "meta.json"), "w") as f:
        json.dump(meta, f, indent=1)
    print("done", meta["wall_seconds"])


if __name__ == "__main__":
    main()
