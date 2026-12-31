"""Trains some models of the result file once more and compares them with the stored lines.

    python -I -B spot_check3.py lift 37 [workers]

Takes every n-th line of results/runs_<task>.jsonl (n = the second argument), makes that model again with
`run_round3.job`, and compares every field of the stored line but the two times.  Numbers with a fraction count
as the same to nine decimal places; the last line also says how many models are equal to the last digit.
Writes results/spot_check_<task>.txt.
"""
import json, multiprocessing as mp, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_round3 as R
import sim_env as S

TIMES = ("train_s", "roll_s")                  # seconds on the machine that ran it: never the same twice


def near(x, y):
    if isinstance(x, float) and isinstance(y, float):
        return abs(x - y) < 1e-9
    return x == y


def main():
    task, every = sys.argv[1], int(sys.argv[2])
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    rows = [json.loads(l) for l in open(os.path.join(S.RESULTS, f"runs_{task}.jsonl")) if l.strip()]
    rows.sort(key=lambda r: (r["world"], r["seed"], r["way"], r["kind"], r["size"]))
    pick = rows[::every]
    L, bad, exact = [], 0, 0
    with mp.get_context("spawn").Pool(workers, initializer=R.init, initargs=(task,)) as pool:
        again = pool.map(R.job, [(r["way"], r["kind"], r["size"], r["seed"], r["world"]) for r in pick])
    for a, b in zip(pick, again):
        same = all(near(a[k], b.get(k)) for k in a if k not in TIMES)
        exact += all(a[k] == b.get(k) for k in a if k not in TIMES)
        bad += (not same)
        L.append(f"way {a['way']}, {a['kind']}, {a['size']} ms, seed {a['seed']}, run {a['world']}: stored {a['success']} of {a['tries']} solved, error {a['val_true']:.6f}; "
                 f"again {b['success']} of {b['tries']}, error {b['val_true']:.6f}: {'the same' if same else 'DIFFERENT'}")
    L.append(f"{len(pick)} of {len(rows)} models made again; {len(pick) - bad} give the same numbers, {bad} differ; {exact} are equal to the last digit")
    open(os.path.join(S.RESULTS, f"spot_check_{task}.txt"), "w").write("\n".join(L) + "\n")
    print("\n".join(L[-3:]))

if __name__ == "__main__":
    main()
