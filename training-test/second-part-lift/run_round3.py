"""Trains and scores the models of this round.

    python -I -B run_round3.py lift 0 6 [workers] [run] [sizes, e.g. 20,50,100]

For every training set of `sets.all_sets()` and every seed in [first, last) one model is trained.
[run] is 0 for the main run.  Any other number draws everything anew that can be drawn anew: which
demonstrations are kept out, the unknown errors, the starts of the tries, the models' starting weights.
The repeat used 1.  In a result line this number is the field "world".
Everything but the timing of the set is equal: the same demonstrations and rows, the same model,
the same seed (so the same starting weights and the same order of training rows), the same tries.

Scores of one model:
  success     tries in the simulator from freshly drawn starts, the same starts for every model.
              The benchmark's rule: a try counts when the task's own check says "done" within 400 steps.
              In a try the model gets every reading of one instant, the end of the step: the robot at use
              has no timing error (see sim_env.rollout).
  val_true    error of the predicted action on the kept-out demonstrations, rows with perfect timing
  val_own     the same on kept-out rows whose timing is like that of the training set
              (the score that a team sees that does not know about the error)

Results: one line per model in results/runs_<task>.jsonl.
A model that is already there is not made again.  "outcomes" has one character per try, 1 = solved.
"""
import json
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np

import policy_np as P
import sets as T
import sim_env as S

TRIES = 50
VARIANT = "clean"        # the label that every line of the result file carries; NOTES.md says what it stands for
CFG = json.load(open(os.path.join(S.HERE, "model_config.json")))      # chosen with training sets of perfect timing only

G = {}


def init(task):
    G["task"] = task
    G["env"] = S.make_env(task)
    G["fine"] = T.Fine(task)


def job(a):
    way, kind, size, seed, world = a
    task, env, fine = G["task"], G["env"], G["fine"]
    t0 = time.time()
    train, valid = T.split(task, world)
    delta = T.deltas(fine, kind, size, world)
    X, Y, _ = T.build(fine, train, way or 1, delta)
    c = CFG[task]
    pol = P.train_ensemble(X, Y, 1000 * world + seed, c["nets"], steps=c["steps"], hidden=c["hidden"], batch=c["batch"],
                           lr0=c["lr0"], lr1=c["lr1"], wd=c["wd"], groups=S.GROUPS[task] if c["scaling"] == "group" else None)
    t1 = time.time()
    Xa, Ya, _ = T.build(fine, valid, 1, T.deltas(fine, "aligned", 0))
    Xo, Yo, _ = T.build(fine, valid, way or 1, delta)
    ok, steps_ok, outcomes = 0, [], ""
    for i in range(TRIES):
        S.set_start(env, 1_000_000 * (world + 1) + i)
        s, n = S.rollout(env, pol)
        ok += int(s)
        outcomes += "1" if s else "0"
        if s:
            steps_ok.append(n)
    return {"task": task, "way": way, "kind": kind, "size": size, "seed": seed, "world": world, "success": ok, "tries": TRIES,
            "val_true": pol.rmse(Xa, Ya), "val_own": pol.rmse(Xo, Yo), "train_rmse": pol.rmse(X, Y),
            "grip_wrong_true": pol.gripper_wrong_pct(Xa, Ya), "steps_ok_mean": float(np.mean(steps_ok)) if steps_ok else None,
            "rows": int(len(X)), "train_s": round(t1 - t0, 1), "roll_s": round(time.time() - t1, 1),
            "outcomes": outcomes, "variant": VARIANT}


def key(r):
    return (r["way"], r["kind"], r["size"], r["seed"], r["world"])


def main():
    task, s0, s1 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 6
    world = int(sys.argv[5]) if len(sys.argv) > 5 else 0
    sizes = [int(x) for x in sys.argv[6].split(",")] if len(sys.argv) > 6 else list(T.SIZES)
    out = os.path.join(S.RESULTS, f"runs_{task}.jsonl")
    done = set()
    if os.path.exists(out):
        done = {key(json.loads(l)) for l in open(out) if l.strip()}
    todo = []
    for seed in range(s0, s1):                               # seed by seed, so a stopped run leaves whole seeds
        for way, kind, size in T.all_sets():
            if kind != "aligned" and size not in sizes:
                continue
            if (way, kind, size, seed, world) not in done:
                todo.append((way, kind, size, seed, world))
    print(f"{task}: {len(todo)} models to make, {len(done)} already there; {workers} at a time", flush=True)
    t0 = time.time()
    with mp.get_context("spawn").Pool(workers, initializer=init, initargs=(task,)) as pool, open(out, "a") as f:
        for n, r in enumerate(pool.imap_unordered(job, todo), 1):
            f.write(json.dumps(r) + "\n"); f.flush()
            if n % 10 == 0 or n == len(todo):
                print(f"{n} of {len(todo)} after {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
