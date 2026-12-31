"""Train and score a sample of the 1260 models again and compare every entry with results/runs.csv.

    python3 spot_check.py [every]      # every 30th model by default: 42 models, about 4 minutes

Output: results/spot_check.txt
"""
import csv
import os
import sys

import run_experiment as R

every = int(sys.argv[1]) if len(sys.argv) > 1 else 30
jobs = [(v, w, kind, d, s) for v in R.SPEEDS for w in R.WIRINGS for (kind, d) in R.conditions() for s in R.SEEDS]
old = {(r["speed"], r["wiring"], r["kind"], r["shift_ms"], r["seed"]): r
       for r in csv.DictReader(open(os.path.join(R.OUT, "runs.csv")))}
n_entries = n_diff = 0
lines = []
for job in jobs[7::every]:
    r = R.one_run(job)
    o = old[(f"{job[0]:.4f}", str(job[1]), job[2], str(job[3]), str(job[4]))]
    bad = [k for k in o if k != "seconds" and (f"{r[k]:.4f}" if isinstance(r[k], float) else str(r[k])) != o[k]]
    n_entries += len(o) - 1
    n_diff += len(bad)
    lines.append(f"{'same     ' if not bad else 'DIFFERENT'} {job} {bad}")
    print(lines[-1], flush=True)
lines.append(f"{len(jobs[7::every])} models trained and scored again, {n_entries} entries compared, {n_diff} differ")
print(lines[-1])
with open(os.path.join(R.OUT, "spot_check.txt"), "w") as f:
    f.write("\n".join(lines) + "\n")
