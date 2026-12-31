"""Trains every n-th model of every arm once more and compares it with the files of the run.

    python3 arms_spot.py [every] [workers]        # default: every 20th model, 4 processes

A line of a file has 28 entries besides its run time (29 in the files written
after the column for late hand readings was added).  Each is compared as it is
written in the file (four decimals).  Output: results_arms/spot_check.txt
"""
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import csv
import sys
from multiprocessing import Pool

import arms


def written(v):
    return f"{v:.4f}" if isinstance(v, float) else str(v)


def main():
    every = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    lines = []
    total_models = total_entries = total_differ = 0
    with Pool(workers) as pool:
        for arm in arms.ARMS:
            path = os.path.join(arms.OUT, f"{arm}.csv")
            if not os.path.exists(path):
                lines.append(f"{arm}: no file, not checked")
                continue
            filed = {}
            with open(path) as f:
                for r in csv.DictReader(f):
                    key = (r["cond"], r["size"], r["speed"], r["wiring"], r["seed"], r["robot_delay_ms"], r.get("robot_hand_delay_ms", "0.0000"))
                    assert key not in filed, key
                    filed[key] = r
            jobs = arms.jobs_of(arm)[3::every]
            entries = differ = 0
            for rows in pool.imap_unordered(arms.one, jobs, chunksize=1):
                for r in rows:
                    key = tuple(written(r[k]) for k in ("cond", "size", "speed", "wiring", "seed", "robot_delay_ms", "robot_hand_delay_ms"))
                    old = filed[key]
                    for col in arms.COLUMNS:
                        if col == "seconds" or col not in old:
                            continue
                        new = written(r[col]) if col in r else ""
                        entries += 1
                        if new != old[col]:
                            differ += 1
                            lines.append(f"  DIFFERS {arm} {key} {col}: file {old[col]}, now {new}")
            lines.append(f"{arm}: {len(jobs)} models trained once more, {entries} entries compared, {differ} differ")
            print(lines[-1], flush=True)
            total_models += len(jobs)
            total_entries += entries
            total_differ += differ
    lines.append(f"all arms: {total_models} models, {total_entries} entries compared, {total_differ} differ")
    print(lines[-1])
    with open(os.path.join(arms.OUT, "spot_check.txt"), "w") as f:
        f.write(f"Every {every}th model of every arm, trained and scored once more.\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
