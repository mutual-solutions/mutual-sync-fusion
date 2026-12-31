"""How many recordings does a model need, with a timing error and without one?

    python3 how_many.py [workers]                  # the run; it writes results_how_many/runs.csv and meta.json
    python3 how_many.py longer [workers]           # 20 and 2000 recordings with four times as much training; it writes longer_training.csv
    python3 how_many.py check [every]              # trains every 21st model once more and compares it with runs.csv
    TIMING_WORLD=1 python3 how_many.py [workers]   # the second run; it writes to results_how_many_world1/

The task, the model and its training are those of run_experiment.py.  There every model is trained
on 200 recordings.  Here the number goes from 10 to 2000, and the timing error has one size, 20 ms.

For each belt speed 2000 demonstrations are made.  For each seed and each number of recordings, that
many of them are drawn by chance; a set of 2000 is all of them.  All five kinds of recordings use the
same ones, and their models start from the same weights.  So the timing error is the only thing in
which they differ.

Every model gets the same amount of training, whatever the number of its recordings is: 4000 steps of
128 rows each.  Another amount gives other numbers.  So `longer` trains the sets of 20 and of 2000
recordings with 16000 steps, to see whether the comparison between them stays the same.  It leaves
out the kind `aligned`.

The kinds are those of run_experiment.py:
  aligned     no timing error
  fixed       in every recording alike, the rows of the hand device are 20 ms newer than the image
  fixed_neg   the same, but 20 ms older
  random      another error in every recording, up to 20 ms either way
  corrected   the error is known and taken out; up to 1 ms is left, the bar of the standard

Each trained model does the task 500 times in the simulator, on a robot whose hand lands exactly
where the model asks.  One line of runs.csv is one trained model.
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
WORLD = int(os.environ.get("TIMING_WORLD", "0"))      # 0 is the first run; another number draws everything anew
OUT = os.path.join(HERE, "results_how_many" + (f"_world{WORLD}" if WORLD else ""))

SPEEDS = [0.2, 0.5, 1.0]                              # nominal belt speed, m/s
WIRINGS = [1, 2]                                      # the two ways of feeding the model, see data.build
KINDS = [("aligned", 0), ("corrected", 20), ("fixed", 20), ("fixed_neg", 20), ("random", 20)]    # and the size in ms
RECORDINGS = [10, 20, 50, 100, 200, 500, 1000, 2000]
SEEDS = list(range(5))
POOL, CHUNK = 2000, 250                               # demonstrations per belt speed, and how many are made at a time
LONGER_RECORDINGS, LONGER = [20, 2000], 4             # what `longer` trains, and how many times the usual training it gets
N_TEST = 500                                          # tries in the simulator per trained model
RESIDUAL_MS = 1.0                                     # error left after correction: the bar of the standard


def _key(*numbers):
    """The numbers that fix a random choice."""
    return list(numbers) if WORLD == 0 else list(numbers) + [WORLD]


_world = {}


def world(v_nom):
    """The recordings of the 2000 demonstrations of one belt speed, in chunks, and the test starts."""
    if v_nom not in _world:
        _world.clear()                                # one belt at a time, to save memory
        k = int(round(v_nom * 1000))
        recs = []
        for c in range(POOL // CHUNK):
            demo = sim.simulate_expert(CHUNK, v_nom, np.random.default_rng(_key(500, k, c)))
            recs.append(data.record(demo, np.random.default_rng(_key(501, k, c))))
        _world[v_nom] = recs, sim.draw_starts(N_TEST, v_nom, np.random.default_rng(_key(599, k)))
    return _world[v_nom]


def errors(kind, size_ms, seed, n):
    """The timing error of each of n recordings, in seconds.

    An image taken at t is paired with hand readings taken at t + error.
    """
    if kind == "aligned":
        return np.zeros(n)
    if kind == "fixed":
        return np.full(n, size_ms / 1000.0)
    if kind == "fixed_neg":
        return np.full(n, -size_ms / 1000.0)
    most = {"random": size_ms, "corrected": RESIDUAL_MS}[kind]
    return np.random.default_rng(_key(seed, n, 78)).uniform(-most, most, n) / 1000.0


def one_run(job):
    v_nom, wiring, kind, size_ms, n, seed, *longer = job
    recs, starts = world(v_nom)
    chosen = np.sort(np.random.default_rng(_key(seed, n, 77)).permutation(POOL)[:n])
    error = errors(kind, size_ms, seed, n)
    parts = []
    for c, recd in enumerate(recs):
        here = (chosen >= c * CHUNK) & (chosen < (c + 1) * CHUNK)
        if here.any():
            parts.append(data.build(recd, chosen[here] - c * CHUNK, wiring, error[here])[:3])
    X, Y, C = (np.concatenate([p[i] for p in parts]) for i in range(3))
    pol = policy.train(X, Y, C, 7000 + seed + 1000 * WORLD, steps=policy.STEPS * (longer[0] if longer else 1))
    return {"speed": v_nom, "wiring": wiring, "kind": kind, "shift_ms": size_ms, "recordings": n, "seed": seed,
            "train_steps": len(X), "success_pct": 100.0 * float(sim.rollout(pol, starts)["success"].mean())}


def jobs():
    return [(v, w, kind, size_ms, n, s) for v in SPEEDS for w in WIRINGS for kind, size_ms in KINDS
            for n in RECORDINGS for s in SEEDS]


def jobs_longer():
    return [(v, w, kind, size_ms, n, s, LONGER) for v in SPEEDS for w in WIRINGS for kind, size_ms in KINDS[1:]
            for n in LONGER_RECORDINGS for s in SEEDS]              # all kinds but `aligned`


def as_text(row):
    return {k: (f"{v:.4f}" if isinstance(v, float) else str(v)) for k, v in row.items()}


def run(workers, todo, name):
    os.makedirs(OUT, exist_ok=True)
    t0, rows = time.time(), []
    with Pool(workers) as pool:
        for i, r in enumerate(pool.imap_unordered(one_run, todo, chunksize=4)):
            rows.append(r)
            if (i + 1) % 100 == 0 or i + 1 == len(todo):
                print(f"{i + 1}/{len(todo)} models, {time.time() - t0:.0f} s", flush=True)
    place = {job[:6]: i for i, job in enumerate(todo)}
    rows.sort(key=lambda r: place[(r["speed"], r["wiring"], r["kind"], r["shift_ms"], r["recordings"], r["seed"])])
    with open(os.path.join(OUT, name + ".csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(as_text(r) for r in rows)
    meta = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "python": platform.python_version(), "numpy": np.__version__,
            "machine": platform.machine(), "workers": workers, "wall_seconds": time.time() - t0, "runs": len(rows),
            "speeds": SPEEDS, "wirings": WIRINGS, "kinds": KINDS, "recordings": sorted({job[4] for job in todo}), "seeds": SEEDS,
            "demonstrations_per_speed": POOL, "n_test": N_TEST, "residual_ms": RESIDUAL_MS, "world": WORLD,
            "policy": {k: getattr(policy, k) for k in ["HIDDEN", "STEPS", "BATCH", "LR0", "LR1"]},
            "times_the_steps": todo[0][6] if len(todo[0]) > 6 else 1}
    with open(os.path.join(OUT, "meta.json" if name == "runs" else name + ".meta.json"), "w") as f:
        json.dump(meta, f, indent=1)


def check(every):
    """Train and score a sample of the models again, and compare every entry with runs.csv."""
    with open(os.path.join(OUT, "runs.csv"), newline="") as f:
        old = list(csv.DictReader(f))
    todo = jobs()
    assert len(old) == len(todo)
    lines, differ = [], 0
    for i in range(7, len(todo), every):
        bad = [k for k, v in as_text(one_run(todo[i])).items() if old[i][k] != v]
        differ += len(bad)
        lines.append(f"{'DIFFERENT' if bad else 'same     '} {todo[i]} {bad}")
        print(lines[-1], flush=True)
    lines.append(f"{len(lines)} models trained and scored again, {differ} entries differ")
    print(lines[-1])
    with open(os.path.join(OUT, "spot_check.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")
    return 1 if differ else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["check"]:
        sys.exit(check(int(args[1]) if len(args) > 1 else 21))      # 21 and not 20: every number and every seed gets its turn
    if args[:1] == ["longer"]:
        run(int(args[1]) if len(args) > 1 else 4, jobs_longer(), "longer_training")
    else:
        run(int(args[0]) if args else 4, jobs(), "runs")
