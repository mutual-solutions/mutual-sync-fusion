#!/usr/bin/env python3
"""Print the numbers of the first part of the test, as RESULTS.md gives them (one folder up).

    python3 belt_numbers.py            # what it prints is also in belt_numbers.txt

RESULTS.md has a table of the first part, below it a list "What the first part shows", and then three
tables with the number of recordings.  This program works out every number of these from the result
files of this folder, which hold at least one line for every trained model.  It prints more than RESULTS.md has: the smaller errors, both robots, and the
forms of a rule that the table leaves out.

Each line has three numbers for the slow, the middle and the fast belt, then the same for the second
run in brackets.  After "raw" the same numbers stand with two decimals.  A mean is rounded to a whole
number, and a half goes up.  The program needs Python 3 and nothing else, and it writes no file.
"""
import csv
import os
import statistics
from decimal import Decimal, ROUND_HALF_UP

HERE = os.path.dirname(os.path.abspath(__file__))
TIMING = {"run 1": os.path.join(HERE, "results", "runs.csv"), "run 2": os.path.join(HERE, "results_world1", "runs.csv")}
ARMS = {"run 1": os.path.join(HERE, "results_arms"), "run 2": os.path.join(HERE, "results_arms_world1")}
HOW_MANY = {"run 1": os.path.join(HERE, "results_how_many", "runs.csv"), "run 2": os.path.join(HERE, "results_how_many_world1", "runs.csv")}
BELTS = ("0.2", "0.5", "1.0")
_files = {}


def lines_of(path):
    if path not in _files:
        with open(path, newline="") as f:
            _files[path] = list(csv.DictReader(f))
    return _files[path]


def whole(x):
    return str(Decimal(repr(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def same_number(a, b):
    return f"{float(a):g}" == f"{float(b):g}"


def timing(run, way, kind, size_ms, column="success_pct"):
    """Mean of a column on the three belts, for one kind and size of timing error (runs.csv)."""
    out = []
    for belt in BELTS:
        sel = [r for r in lines_of(TIMING[run]) if r["wiring"] == way and r["kind"] == kind
               and int(r["shift_ms"]) == size_ms and f'{float(r["speed"]):.1f}' == belt]
        assert len(sel) == 10, (run, way, kind, size_ms, belt, len(sel))
        out.append(statistics.fmean(float(r[column]) for r in sel))
    return out


def arm(run, way, name, column="success_pct", **want):
    """The same for one training set of one of the other tests (results_arms/<name>.csv)."""
    out = []
    for belt in BELTS:
        sel = [r for r in lines_of(os.path.join(ARMS[run], name + ".csv"))
               if r["wiring"] == way and f'{float(r["speed"]):.1f}' == belt
               and all((r[k] == v) if k == "cond" else same_number(r[k], v) for k, v in want.items())]
        if not sel:
            return None                          # this set was not run in this way
        assert len(sel) == 10, (run, way, name, want, belt, len(sel))
        out.append(statistics.fmean(float(r[column]) for r in sel))
    return out


def show(label, numbers_of, column="success_pct"):
    for way in ("1", "2"):
        a, b = numbers_of("run 1", way, column), numbers_of("run 2", way, column)
        if a is None or b is None:
            print(f"  way {way}  {label:58s} not run in this way")
            continue
        print(f"  way {way}  {label:58s} {' / '.join(whole(x) for x in a)} ({' / '.join(whole(x) for x in b)})"
              f"     raw {' / '.join(f'{x:.2f}' for x in a)} ({' / '.join(f'{x:.2f}' for x in b)})")


# a label that begins with the name of a rule, such as F5, belongs to the rows of that rule in the table
ROWS = [
    ("perfect recordings",                                   lambda run, w, col: timing(run, w, "aligned", 0, col)),
    ("U3  fixed 20 ms, hand rows newer than the image",    lambda run, w, col: timing(run, w, "fixed", 20, col)),
    ("U3  fixed 20 ms, hand rows older than the image",    lambda run, w, col: timing(run, w, "fixed_neg", 20, col)),
    ("U3  unknown, up to 20 ms either way",                  lambda run, w, col: timing(run, w, "random", 20, col)),
    ("U3  with the rule: known to 1 ms and taken out",       lambda run, w, col: timing(run, w, "corrected", 20, col)),
    ("F5  1 row in 100 lost, paired by counting rows",       lambda run, w, col: arm(run, w, "holes", col, cond="hand_count", size=100)),
    ("F5  with the rule: paired by counter and time",        lambda run, w, col: arm(run, w, "holes", col, cond="hand_seq", size=100)),
    ("F5  silent for 0.3 s in 20 of 100, latest row taken",  lambda run, w, col: arm(run, w, "incomplete", col, cond="unmarked_hold", size=20)),
    ("F5  the same, straight line across the hole",          lambda run, w, col: arm(run, w, "incomplete", col, cond="unmarked_interp", size=20)),
    ("F5  with the rule: marked, the stretch left out",      lambda run, w, col: arm(run, w, "incomplete", col, cond="left_out_stretch", size=20)),
    ("F5  with the rule, other form: the sessions left out", lambda run, w, col: arm(run, w, "incomplete", col, cond="left_out_sessions", size=20)),
    ("U5  gaps of 1, 20 and 50 ms mixed, all used alike",    lambda run, w, col: arm(run, w, "gap", col, cond="all", size=200)),
    ("U5  with the rule, filter: only gaps of 1 ms",         lambda run, w, col: arm(run, w, "gap", col, cond="bar1", size=200)),
    ("U5  filter at 20 ms",                                  lambda run, w, col: arm(run, w, "gap", col, cond="bar20", size=200)),
    ("U5  with the rule, input: the gap given to the model", lambda run, w, col: arm(run, w, "gap", col, cond="feed", size=200)),
    ("U5  for comparison: as many sessions, all exact",      lambda run, w, col: arm(run, w, "gap", col, cond="clean", size=200)),
    ("U8  robot sees images 50 ms late, times as recorded", lambda run, w, col: arm(run, w, "delay", col, cond="as_recorded", size=0, robot_delay_ms=50)),
    ("U8  with the rule: the delay added",                   lambda run, w, col: arm(run, w, "delay", col, cond="delay_added_whole", size=50, robot_delay_ms=50)),
    ("F6  the camera 10 mm off along the belt, one side",    lambda run, w, col: arm(run, w, "calib", col, cond="x_plus", size=10)),
    ("F6  the same, the other side",                         lambda run, w, col: arm(run, w, "calib", col, cond="x_minus", size=10)),
    ("F6  another amount in every session, up to 10 mm",     lambda run, w, col: arm(run, w, "calib", col, cond="x_random", size=10)),
    ("F6  the camera 5 mm off along the belt, one side",     lambda run, w, col: arm(run, w, "calib", col, cond="x_plus", size=5)),
    ("F6  the same, the other side",                         lambda run, w, col: arm(run, w, "calib", col, cond="x_minus", size=5)),
    ("F6  the camera 5 mm off in height, one side",          lambda run, w, col: arm(run, w, "calib", col, cond="z_plus", size=5)),
    ("F6  the same, the other side",                         lambda run, w, col: arm(run, w, "calib", col, cond="z_minus", size=5)),
    ("U3  fixed 10 ms, hand rows newer",                     lambda run, w, col: timing(run, w, "fixed", 10, col)),
    ("U3  fixed 10 ms, hand rows older",                     lambda run, w, col: timing(run, w, "fixed_neg", 10, col)),
    ("U3  fixed 5 ms, hand rows newer",                      lambda run, w, col: timing(run, w, "fixed", 5, col)),
    ("U3  fixed 5 ms, hand rows older",                      lambda run, w, col: timing(run, w, "fixed_neg", 5, col)),
    ("U6  hand reading 10 ms newer among the inputs",        lambda run, w, col: arm(run, w, "future", col, cond="hand_ahead", size=10)),
    ("U6  hand reading 20 ms older, robot gives the present", lambda run, w, col: arm(run, w, "future", col, cond="hand_behind", size=20, robot_hand_delay_ms=0)),
    ("U6  hand reading 20 ms older, robot gives as old",     lambda run, w, col: arm(run, w, "future", col, cond="hand_behind", size=20, robot_hand_delay_ms=20)),
]


def main():
    print("TRIES SOLVED OF 100, exact robot: slow / middle / fast belt, run 1 (run 2)")
    for label, numbers_of in ROWS:
        show(label, numbers_of)

    print()
    print("THE SAME ON THE ROBOT THAT LANDS 0.3 mm OFF")
    for label, numbers_of in ROWS[:18]:
        show(label, numbers_of, "success_n03_pct")

    print()
    print("HOW FAR BESIDE THE BLOCK THE MODELS GRASPED, mm along the belt (column grasp_x_mean_mm)")
    for label, kind, size_ms in (("perfect recordings", "aligned", 0), ("fixed 20 ms, hand rows newer", "fixed", 20),
                                 ("fixed 20 ms, hand rows older", "fixed_neg", 20), ("unknown, up to 20 ms", "random", 20)):
        show(label, lambda run, w, col, kind=kind, size_ms=size_ms: timing(run, w, kind, size_ms, col), "grasp_x_mean_mm")

    print()
    print("THE USUAL SCORE: error on kept-out sessions with the same fault, mm for each step (column held_same_rmse_mm)")
    for label, numbers_of in (("perfect recordings",           lambda run, w, col: timing(run, w, "aligned", 0, col)),
                              ("fixed 20 ms, newer",           lambda run, w, col: timing(run, w, "fixed", 20, col)),
                              ("fixed 20 ms, older",           lambda run, w, col: timing(run, w, "fixed_neg", 20, col)),
                              ("unknown, up to 20 ms",         lambda run, w, col: timing(run, w, "random", 20, col)),
                              ("lost rows, by counting",       lambda run, w, col: arm(run, w, "holes", col, cond="hand_count", size=100)),
                              ("lost rows, counter and time",  lambda run, w, col: arm(run, w, "holes", col, cond="hand_seq", size=100)),
                              ("camera 10 mm off, one side",   lambda run, w, col: arm(run, w, "calib", col, cond="x_plus", size=10)),
                              ("camera 10 mm off, the other",  lambda run, w, col: arm(run, w, "calib", col, cond="x_minus", size=10))):
        for way in ("1", "2"):
            a, b = numbers_of("run 1", way, "held_same_rmse_mm"), numbers_of("run 2", way, "held_same_rmse_mm")
            if a is None or b is None:
                print(f"  way {way}  {label:28s} not run in this way")
                continue
            print(f"  way {way}  {label:28s} {' / '.join(f'{x:.2f}' for x in a)} ({' / '.join(f'{x:.2f}' for x in b)})")

    print()
    print("THE SPLIT (U11, D7), way 1 only: by how much a team's own test error is below the error on sessions never seen")
    print("  (the mean of the 30 models' own percentages: 3 belts x 10 seeds)")
    for run in ("run 1", "run 2"):
        split = lines_of(os.path.join(ARMS[run], "split.csv"))
        for size in ("10", "25", "50", "200"):
            parts = []
            for cond in ("by_session", "by_row", "by_session_copies"):
                sel = [r for r in split if r["cond"] == cond and same_number(r["size"], size)]
                assert len(sel) == 30
                per = [100.0 * (float(r["unseen_rmse_mm"]) - float(r["test_rmse_mm"])) / float(r["unseen_rmse_mm"]) for r in sel]
                parts.append(f"{cond} {statistics.fmean(per):5.1f} %")
            print(f"  {run}  {size:>3s} sessions: " + "   ".join(parts))

    print()
    print("THE TEST OF U6 (way 1 only): tries solved of 100, exact robot")
    for size in (5, 10, 20, 33):
        for label, want in (("hand reading NEWER than the image (from after the start of the command)", dict(cond="hand_ahead", size=size)),
                            ("hand reading OLDER, robot gives the present reading", dict(cond="hand_behind", size=size, robot_hand_delay_ms=0)),
                            ("hand reading OLDER, robot gives a reading of the same age", dict(cond="hand_behind", size=size, robot_hand_delay_ms=(33.33 if size == 33 else size)))):
            a, b = arm("run 1", "1", "future", **want), arm("run 2", "1", "future", **want)
            print(f"  {size:2d} ms  {label:74s} {' / '.join(whole(x) for x in a)} ({' / '.join(whole(x) for x in b)})")

    print()
    print("HOW FAR THE SECOND ROBOT (0.3 mm off) IS FROM THE EXACT ONE, over the cells of the table (both ways, both runs, three belts)")
    cells = [ROWS[i] for i in (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 14, 16, 17, 18, 19, 20)]
    worst = (0, None)
    for label, numbers_of in cells:
        for way in ("1", "2"):
            for run in ("run 1", "run 2"):
                a, b = numbers_of(run, way, "success_pct"), numbers_of(run, way, "success_n03_pct")
                for belt, x, y in zip(BELTS, a or (), b or ()):         # empty: not run in this way
                    if abs(x - y) > worst[0]:
                        worst = (abs(x - y), (label, way, run, belt, round(x, 2), round(y, 2)))
    print("  largest difference in one cell:", round(worst[0], 2), worst[1])
    print("  with the rule, second robot: how far below perfect recordings on that robot (the largest of a row):")
    for label, numbers_of in [ROWS[i] for i in (4, 6, 9, 12, 14, 17)]:
        for way in ("1", "2"):
            most = 0
            for run in ("run 1", "run 2"):
                a, p = numbers_of(run, way, "success_n03_pct"), timing(run, way, "aligned", 0, "success_n03_pct")
                most = max(most, max(pp - aa for pp, aa in zip(p, a)))
            print(f"    way {way}  {label:52s} {most:5.2f}")
    print("  small fixed error, way 2, second robot:")
    for label, kind, size_ms in (("5 ms, hand rows older than the image", "fixed_neg", 5), ("10 ms, hand rows older than the image", "fixed_neg", 10)):
        a, b = timing("run 1", "2", kind, size_ms, "success_n03_pct"), timing("run 2", "2", kind, size_ms, "success_n03_pct")
        print(f"    {label}: {' / '.join(whole(x) for x in a)} ({' / '.join(whole(x) for x in b)})")


    print()
    print("HOW MANY RECORDINGS (how_many.py): tries solved of 100, exact robot, run 1 (run 2)")
    numbers = sorted({int(r["recordings"]) for r in lines_of(HOW_MANY["run 1"])})
    for way in ("1", "2"):
        for belts, name in ((BELTS, "mean of the three belts"), (BELTS[:1], "slow belt"), (BELTS[1:2], "middle belt"), (BELTS[2:], "fast belt")):
            print(f"  way {way}, {name:24s} " + "".join(f"{n:>11d}" for n in numbers))
            for kind in ("aligned", "corrected", "fixed", "fixed_neg", "random"):
                cells = []
                for n in numbers:
                    both = []
                    for run in ("run 1", "run 2"):
                        sel = [float(r["success_pct"]) for r in lines_of(HOW_MANY[run]) if r["wiring"] == way and r["kind"] == kind
                               and int(r["recordings"]) == n and f'{float(r["speed"]):.1f}' in belts]
                        assert len(sel) == 5 * len(belts), (run, way, kind, n, len(sel))
                        both.append(statistics.fmean(sel))
                    cells.append(f"{both[0]:.1f} ({both[1]:.1f})")
                print(f"    {kind:31s} " + "".join(f"{c:>13s}" for c in cells))

    print()
    print("THE SAME WITH FOUR TIMES AS MUCH TRAINING, run 1 only: mean of the three belts (slow / middle / fast)")
    longer = lines_of(os.path.join(HERE, "results_how_many", "longer_training.csv"))
    for way in ("1", "2"):
        for kind in ("corrected", "fixed", "fixed_neg", "random"):
            parts = []
            for n in (20, 2000):
                per = [[float(r["success_pct"]) for r in longer if r["wiring"] == way and r["kind"] == kind and int(r["recordings"]) == n
                        and f'{float(r["speed"]):.1f}' == belt] for belt in BELTS]
                assert all(len(p) == 5 for p in per), (way, kind, n)
                per = [statistics.fmean(p) for p in per]
                parts.append(f"{n:4d} recordings: {statistics.fmean(per):5.1f} ({' / '.join(f'{x:.1f}' for x in per)})")
            print(f"  way {way}  {kind:10s} " + "   ".join(parts))


if __name__ == "__main__":
    main()
