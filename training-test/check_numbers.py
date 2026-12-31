#!/usr/bin/env python3
"""Compare our own numbers in the texts with the result files of this folder.

    python3 check_numbers.py

Four texts are checked: the standard itself and the front page, one folder up; the two tables and the sentences of
../details/training.md, under "What following the rules is worth"; and the five tables of RESULTS.md
that have our own numbers, beside this program.  Every number is computed again here from the result
files, which contain at least one line for every trained model, and is compared with the number in the text.
A mean is rounded to a whole number, and a half is rounded up.

The program needs only Python 3, and it writes no file.  Its exit code is 1 if a number differs, or if
a row of a table is not found exactly once in the text.
"""
import csv
import json
import os
import statistics
import sys
from decimal import Decimal, ROUND_HALF_UP

HERE = os.path.dirname(os.path.abspath(__file__))
BELT = os.path.join(HERE, "first-part-belt")
LIFT = os.path.join(HERE, "second-part-lift")
STANDARD = os.path.join(HERE, "..", "sync-fusion-standard-v0.1.md")
README = os.path.join(HERE, "..", "README.md")
TRAINING = os.path.join(HERE, "..", "details", "training.md")
TIMING = {1: os.path.join(BELT, "results", "runs.csv"), 2: os.path.join(BELT, "results_world1", "runs.csv")}
ARMS = {1: os.path.join(BELT, "results_arms"), 2: os.path.join(BELT, "results_arms_world1")}
HOW_MANY = {1: os.path.join(BELT, "results_how_many", "runs.csv"), 2: os.path.join(BELT, "results_how_many_world1", "runs.csv"),
            "longer": os.path.join(BELT, "results_how_many", "longer_training.csv")}
BELTS = ("0.2", "0.5", "1.0")          # the slow, the middle and the fast belt, m/s
_files = {}


def lines_of(path):
    if path not in _files:
        with open(path, newline="") as f:
            _files[path] = list(csv.DictReader(f))
    return _files[path]


def whole(x):
    """A mean as a whole number; a half is rounded up."""
    return str(Decimal(repr(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def same_number(a, b):
    return f"{float(a):g}" == f"{float(b):g}"


# ---- the first part: the belt ---------------------------------------------------------------------

def timing(kind, size_ms):
    """Mean success on the three belts for one kind and size of timing error (runs.csv)."""
    def f(run, way, column):
        out = []
        for belt in BELTS:
            sel = [r for r in lines_of(TIMING[run]) if r["wiring"] == way and r["kind"] == kind
                   and int(r["shift_ms"]) == size_ms and f'{float(r["speed"]):.1f}' == belt]
            assert len(sel) == 10, (kind, size_ms, way, belt, len(sel))
            out.append(statistics.fmean(float(r[column]) for r in sel))
        return out
    return f


def arm(name, **want):
    """The same for one training set of one of the other tests (results_arms/<name>.csv)."""
    def f(run, way, column):
        out = []
        for belt in BELTS:
            sel = [r for r in lines_of(os.path.join(ARMS[run], name + ".csv"))
                   if r["wiring"] == way and f'{float(r["speed"]):.1f}' == belt
                   and all((r[k] == v) if k == "cond" else same_number(r[k], v) for k, v in want.items())]
            if not sel:
                return None                      # this set was not run in this setup
            assert len(sel) == 10, (name, want, way, belt, len(sel))
            out.append(statistics.fmean(float(r[column]) for r in sel))
        return out
    return f


# how a row of the first table begins in the text, and where its numbers come from
BELT_ROWS = [
    ("Without the rule: by 20 ms, the same in every session. Every image is paired with rows of the hand device that are 20 ms newer", timing("fixed", 20)),
    ("Without the rule: the same in the other direction. The rows are 20 ms older", timing("fixed_neg", 20)),
    ("Without the rule: by a different, unknown amount in each session, up to 20 ms in either direction", timing("random", 20)),
    ("With the rule applied: the error is known to within 1 ms and removed", timing("corrected", 20)),
    ("Without the rule: the reader pairs the two streams by counting rows", arm("holes", cond="hand_count", size=100)),
    ("With the rule applied: the reader pairs them by counter and time", arm("holes", cond="hand_seq", size=100)),
    ("Without the rule: nothing states this, and the reader takes the latest row", arm("incomplete", cond="unmarked_hold", size=20)),
    ("Without the rule: nothing states this, and the reader interpolates linearly", arm("incomplete", cond="unmarked_interp", size=20)),
    ("With the rule applied: the missing interval is marked and left out", arm("incomplete", cond="left_out_stretch", size=20)),
    ("Without the rule: all sessions are used alike", arm("gap", cond="all", size=200)),
    ("With the rule applied, as a filter:", arm("gap", cond="bar1", size=200)),
    ("With the rule applied, as an input:", arm("gap", cond="feed", size=200)),
    ("Without the rule: 10 mm along the belt, to one side", arm("calib", cond="x_plus", size=10)),
    ("Without the rule: 10 mm along the belt, to the other side", arm("calib", cond="x_minus", size=10)),
    ("Without the rule: a different amount in each session, up to 10 mm in either direction", arm("calib", cond="x_random", size=10)),
    ("With the rule applied: the calibration is correct. These are the perfect recordings",
     lambda run, way, column: timing("aligned", 0)(run, way, column) if way == "1" else None),
    ("Without the rule |", arm("future", cond="hand_ahead", size=20)),
    ("With the rule applied: the reader takes a reading of the hand that is 20 ms older", arm("future", cond="hand_behind", size=20, robot_hand_delay_ms=20)),
    ("With the rule applied in training only:", arm("future", cond="hand_behind", size=20, robot_hand_delay_ms=0)),
    ("Without the rule: trained on the times as recorded", arm("delay", cond="as_recorded", size=0, robot_delay_ms=50)),
    ("With the rule applied: trained with the delay added", arm("delay", cond="delay_added_whole", size=50, robot_delay_ms=50)),
]


def belt_cell(numbers_of, way):
    a, b = numbers_of(1, way, "success_pct"), numbers_of(2, way, "success_pct")
    if a is None or b is None:
        return "not run"
    return f"{' / '.join(whole(x) for x in a)} ({' / '.join(whole(x) for x in b)})"


# ---- the second part: the benchmark's task Lift -----------------------------------------------------

LIFT_ROWS = [
    ("The same in every demonstration. The shifted readings are older than the command", "fixed"),
    ("The same in every demonstration. The shifted readings are from after the command", "fixed_neg"),
    ("A different, unknown amount in each demonstration, up to this size in either direction", "random"),
    ("The same, but known to within 1 ms and removed", "corrected"),
]
LIFT_SIZES = (20, 50, 100)


def lift_solved(models, way, kind, size_ms):
    """Successful trials of 100 in the main run, as the mean over its ten models."""
    sel = [m for m in models if m["world"] == 0 and m["way"] == way and m["kind"] == kind and m["size"] == size_ms]
    assert len(sel) == 10 and len({m["seed"] for m in sel}) == 10, (way, kind, size_ms, len(sel))
    return statistics.fmean(100.0 * m["success"] / m["tries"] for m in sel)


# ---- the table of the eight faults, in details/training.md ---------------------------------------------

# how a row begins, the training sets behind its second cell, and the one behind its fourth cell.  A number is
# the mean over the three belts, in the first setup and the first run
SHORT_ROWS = [
    ("The clocks of the two devices were 20 ms apart", [timing("fixed_neg", 20), timing("fixed", 20)], timing("corrected", 20)),
    ("The clocks were up to 20 ms apart, by a different amount in each recording", [timing("random", 20)], timing("corrected", 20)),
    ("1 row in 100 was lost", [arm("holes", cond="hand_count", size=100)], arm("holes", cond="hand_seq", size=100)),
    ("One device was silent for 0.3 s in 1 of 5 recordings", [arm("incomplete", cond="unmarked_hold", size=20), arm("incomplete", cond="unmarked_interp", size=20)],
     arm("incomplete", cond="left_out_stretch", size=20)),
    ("Half of the recordings were mistimed", [arm("gap", cond="all", size=200)], arm("gap", cond="bar1", size=200)),
    ("The camera reported every position 1 cm beside the true one", [arm("calib", cond="x_minus", size=10), arm("calib", cond="x_plus", size=10)], timing("aligned", 0)),
    ("The model was trained on readings from after its action had begun", [arm("future", cond="hand_ahead", size=20)],
     arm("future", cond="hand_behind", size=20, robot_hand_delay_ms=20)),
    ("The robot received its images 50 ms late", [arm("delay", cond="as_recorded", size=0, robot_delay_ms=50)],
     arm("delay", cond="delay_added_whole", size=50, robot_delay_ms=50)),
]


def average(numbers_of, run=1, way="1"):
    return statistics.fmean(numbers_of(run, way, "success_pct"))


def second_setup():
    """The second setup, first run: the lowest and the highest success rate without a rule, and the success rate with it.  F6 and U6 were not run there."""
    rows = [r for r in SHORT_ROWS if all(f(1, "2", "success_pct") is not None for f in r[1] + [r[2]])]
    assert len(rows) == 6
    without = [average(f, way="2") for _, sets, _ in rows for f in sets]
    kept = sorted({whole(average(f, way="2")) for _, _, f in rows}, key=int)
    return whole(min(without)), whole(max(without)), " or ".join(kept)


def check_short(text, models):
    """The short table and the sentences around it.  Returns how many numbers were compared, and how many differ."""
    rows = [l for l in text.split("\n") if l.startswith("| ")]
    seen = bad = 0
    after = []
    for start, without, kept in SHORT_ROWS:
        cells = table_row(rows, start)
        if cells is None or len(cells) != 4:
            print(f"ROW NOT FOUND ONCE: {start}")
            bad += 1
            continue
        for got, sets in ((cells[1], without), (cells[3], [kept])):
            want = " or ".join(whole(average(f)) + "%" for f in sets)
            seen += len(sets)
            if got.split(",")[0] != want:
                bad += 1
                print(f"DIFFERENT  training.md, {start[:60]}: the text has {got!r}, the files give {want!r}")
        after.append(average(kept))
    no_fault = average(timing("aligned", 0))
    own_side, one_side = (arm("future", cond="hand_behind", size=20, robot_hand_delay_ms=late) for late in (20, 0))
    still = lift_solved(models, 0, "aligned", 0) - min(lift_solved(models, way, kind, 20) for way in (1, 2) for kind in ("fixed", "fixed_neg", "random"))
    for sentence, true in (
            (f"With the rule applied, it was {' or '.join(v + '%' for v in sorted({whole(x) for x in after}, key=int))}, as high as with recordings that have no fault.", bool(after) and min(after) > no_fault - 0.5),
            (f"There, clocks 20 ms apart cost at most {whole(still)} percentage points.", True),
            ("In that second setup, success rates were {}% to {}% with the faults, and again {}% with the rule applied".format(*second_setup()).replace(" or ", "% or "), True),
            (f"lifted the block in {whole(average(own_side))}% of trials when its robot followed the rule too, "
             f"and in {whole(average(one_side))}% when the robot gave it the newest reading of the hand.", True),
            (copies_say(), True),
            (f"With rows of the same recordings on both sides, they gave {both_runs(10, 'by_row').replace(' to ', '% to ')}%.", True)):
        seen += 1
        if not true or sentence not in text:
            bad += 1
            print(f"NOT SO IN training.md: {sentence}")
    return seen, bad


# ---- the number of recordings ---------------------------------------------------------------------------

NUMBERS = (10, 20, 50, 100, 200, 500, 1000, 2000)
KINDS = ("aligned", "fixed", "fixed_neg", "random", "corrected")        # the rows of a table in RESULTS.md, in this order
# a row of the table in details/training.md, and the kinds behind it: first setup, mean over the three belts, both runs
MANY_ROWS = [("Without the rule: the clocks were 20 ms apart", ("fixed_neg", "fixed")),
             ("Without the rule: the clocks were up to 20 ms apart, by a different amount in each recording", ("random",)),
             ("With the rule applied: the error is known and removed (U3)", ("corrected",))]


def how_many(run, way, kind, n):
    """Mean success over the three belts of the models trained on n recordings with one kind of timing error."""
    sel = [float(r["success_pct"]) for r in lines_of(HOW_MANY[run]) if r["wiring"] == way and r["kind"] == kind and int(r["recordings"]) == n]
    assert len(sel) == 15, (run, way, kind, n, len(sel))
    return statistics.fmean(sel)


def on_belt(run, way, kind, n, belt):
    """The same on one belt."""
    sel = [float(r["success_pct"]) for r in lines_of(HOW_MANY[run]) if r["wiring"] == way and r["kind"] == kind and int(r["recordings"]) == n
           and f'{float(r["speed"]):.1f}' == belt]
    assert len(sel) == 5, (run, way, kind, n, belt, len(sel))
    return statistics.fmean(sel)


def lowest_to_highest(kinds, n):
    """The results of the two runs, as a range of whole numbers.  Two kinds are counted together."""
    values = sorted(int(whole(how_many(run, "1", kind, n))) for run in (1, 2) for kind in kinds)
    return (f"{values[0]}%" if values[0] == values[-1] else f"{values[0]}% to {values[-1]}%"), len(values)


def middle(kinds, n):
    """The mean over both runs, and over the kinds."""
    return whole(statistics.fmean(how_many(run, "1", kind, n) for run in (1, 2) for kind in kinds))


def check_readme(text):
    """The numbers of the front page."""
    apart, few = ("fixed", "fixed_neg"), statistics.fmean(how_many(run, "1", "corrected", 20) for run in (1, 2))
    sentences = (
        f"| 2,000 | 20 ms apart | {middle(apart, 2000)} of 100 |",
        f"| 20 | lined up by the standard's rule | {whole(few)} of 100 |",
        f"With four times as much training, the 20 recordings gave {whole(how_many('longer', '1', 'corrected', 20))}, probably because the model learned them by heart.",
        f"{' or '.join(whole(average(s)) for s in SHORT_ROWS[5][1])} of 100, depending on the side. Correct recordings gave {whole(average(timing('aligned', 0)))}.")
    wrong = [s for s in sentences if s not in text]
    for sentence in wrong:
        print(f"NOT SO IN README.md: {sentence}")
    print(f"README.md:   {len(sentences)} sentences with numbers compared with the result files")
    return len(wrong)


def check_many(training, results):
    """The tables with the number of recordings, in details/training.md and in RESULTS.md."""
    seen = bad = 0
    rows = [l for l in training.split("\n") if l.startswith("| ")]
    head = table_row(rows, "Recordings used for training")
    for start, kinds in MANY_ROWS:
        cells = table_row(rows, start + " |")
        if head is None or cells is None or len(cells) != len(head):
            print(f"ROW NOT FOUND ONCE: {start}")
            bad += 1
            continue
        for n, got in zip(head[1:], cells[1:]):
            want, behind = lowest_to_highest(kinds, int(n.replace(",", "")))
            seen += behind
            if got != want:
                bad += 1
                print(f"DIFFERENT  training.md, {n} recordings, {start[:60]}: the text has {got!r}, the files give {want!r}")
    print(f"training.md: the table with the number of recordings compared with {seen} results")
    more = {kind: {n: whole(how_many("longer", "1", kind, n)) for n in (20, 2000)} for kind in KINDS[1:]}
    apart = sorted((more["fixed"][2000], more["fixed_neg"][2000]), key=int)
    for sentence in (f"the success rate with the rule applied fell to {more['corrected'][20]}%",
                     f"With 2,000 recordings and the rule applied, it reached {more['corrected'][2000]}%.",
                     f"2,000 recordings still gave no more than {apart[0]}% and {apart[1]}%."):
        if sentence not in training:
            bad += 1
            print(f"NOT SO IN training.md: {sentence}")
    part = results[results.index("### How many recordings are needed"):results.index("\n## 2. ")]
    rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in part.split("\n") if l.startswith("| ")]
    size = 1 + len(KINDS)
    rows, longer = rows[:2 * size], rows[2 * size:]        # the two long tables, then the one with more training
    if len(rows) != 2 * size or any(len(r) != 1 + len(NUMBERS) for r in rows) or len(longer) != size - 1 or any(len(r) != 5 for r in longer):
        print("TABLES NOT AS EXPECTED: the number of recordings, RESULTS.md")
        return bad + 1
    seen = 0
    for t, way in enumerate(("1", "2")):
        assert tuple(int(c.replace(",", "")) for c in rows[t * size][1:]) == NUMBERS
        for kind, cells in zip(KINDS, rows[t * size + 1:(t + 1) * size]):
            for n, got in zip(NUMBERS, cells[1:]):
                want = f"{whole(how_many(1, way, kind, n))} ({whole(how_many(2, way, kind, n))})"
                seen += 1
                if got != want:
                    bad += 1
                    print(f"DIFFERENT  recordings, way {way}, {n}, {cells[0][:50]}: the text has {got!r}, the files give {want!r}")
    print(f"recordings:  {seen} cells of the two tables compared with the result files")
    seen = 0
    for kind, cells in zip(KINDS[1:], longer[1:]):
        for (way, n), got in zip((("1", 20), ("1", 2000), ("2", 20), ("2", 2000)), cells[1:]):
            want = whole(how_many("longer", way, kind, n))
            seen += 1
            if got != want:
                bad += 1
                print(f"DIFFERENT  more training, way {way}, {n}, {cells[0][:50]}: the text has {got!r}, the files give {want!r}")
    print(f"recordings:  {seen} cells of the table with more training compared with the result files")
    return bad


def table_row(rows, start):
    """The cells of the one table row of the text that begins with `start`."""
    hit = [r for r in rows if r.startswith("| " + start)]
    if len(hit) != 1:
        return None
    return [c.strip() for c in hit[0].strip().strip("|").split("|")]


def copies(run, sessions, split="by_session_copies"):
    """By how many percent the error that a team measures lies below the error on sessions that the model has
    never seen: the mean over the 30 models of one set (split.csv).  With copies of the test sessions in the training set,
    without copies ("by_session"), or with rows of the same sessions on both sides ("by_row")."""
    sel = [r for r in lines_of(os.path.join(ARMS[run], "split.csv")) if r["cond"] == split and same_number(r["size"], sessions)]
    assert len(sel) == 30, (run, sessions, len(sel))
    return statistics.fmean(100 * (1 - float(r["test_rmse_mm"]) / float(r["unseen_rmse_mm"])) for r in sel)


def both_runs(sessions, split):
    """The two runs, the smaller number first."""
    return " to ".join(str(n) for n in sorted(int(whole(copies(run, sessions, split))) for run in (1, 2)))


def copies_say():
    """The numbers on copies, as details/training.md gives them."""
    return (f"underestimated the error of the predicted movements by {both_runs(10, 'by_session_copies').replace(' to ', '% to ')}%. "
            f"With 200 recordings, the underestimate was at most {whole(max(copies(run, 200) for run in (1, 2)))}%. "
            f"Without copies, 10 recordings gave an underestimate of {both_runs(10, 'by_session').replace(' to ', '% to ')}%.")


def check_standard(text, models):
    """The numbers in the standard itself: in its sentences, and in the descriptions of its two charts."""
    without = [average(f) for _, sets, _ in SHORT_ROWS for f in sets]
    kept = sorted({whole(average(f)) for _, _, f in SHORT_ROWS}, key=int)
    low, high = whole(min(without)), whole(max(without))
    again = [average(f, run=2) for _, sets, _ in SHORT_ROWS for f in sets]
    kept_again = sorted({whole(average(f, run=2)) for _, _, f in SHORT_ROWS}, key=int)
    # "Each of the eight faults lowered the success rate": in both runs, every fault gives less than perfect recordings.
    perfect = [average(timing("aligned", 0), run=run) for run in (1, 2)]
    lowered = max(without) < perfect[0] and max(again) < perfect[1] and len(SHORT_ROWS) == 8
    if not lowered:
        print("NOT SO: a fault did not lower the success rate, or there are not eight of them")
    apart = ("fixed", "fixed_neg")
    # The highest success rate with clocks 20 ms apart: both runs, all numbers of recordings, and the longer training. The
    # sentence that compares 20 recordings with it has to hold for the lowest of the three results with the rule.
    best = max([how_many(run, "1", kind, n) for run in (1, 2) for kind in apart for n in NUMBERS]
               + [how_many("longer", "1", kind, 2000) for kind in apart])
    few = min(how_many(run, "1", "corrected", 20) for run in (1, 2, "longer"))
    if few <= best:
        print(f"NOT SO: with the rule and 20 recordings it was {few:.1f} %, and without it up to {best:.1f} %")
    still, much = (lift_solved(models, 0, "aligned", 0) - min(lift_solved(models, way, kind, ms) for way in (1, 2) for kind in ("fixed", "fixed_neg", "random"))
                   for ms in (20, 100))
    second = [how_many(run, "2", kind, n) for run in (1, 2) for kind in apart for n in NUMBERS] + [how_many("longer", "2", kind, 2000) for kind in apart]
    second_kept = sorted({whole(how_many(run, "2", "corrected", 2000)) for run in (1, 2, "longer")}, key=int)
    slow, fast = ([on_belt(run, "1", kind, 2000, belt) for run in (1, 2, "longer") for kind in apart] for belt in (BELTS[0], BELTS[-1]))
    bad = int(few <= best) + int(not lowered)
    kept_words, again_words, second_words = (" or ".join(f"{v}%" for v in vs) for vs in (kept, kept_again, second_kept))
    both_words = " or ".join(f"{v}%" for v in sorted(set(kept + kept_again), key=int))                  # in the two runs together
    second_low, second_high, second_with = second_setup()
    second_with = " or ".join(f"{v}%" for v in second_with.split(" or "))
    sentences = (
        f"With perfect recordings, it succeeded in {whole(average(timing('aligned', 0)))}% of the trials.",
        f"applying it gave {kept_words}.",
        f"With perfect recordings, the mean success rate was {whole(statistics.fmean(perfect))}%. "
        f"When the two clocks were 20 ms apart, it was {middle(apart, 2000)}%, even with 2,000 recordings. "
        f"With the timing corrected by the rule of the standard, 20 recordings gave {middle(('corrected',), 20)}%.",
        f"also lowered the success rate. With the corresponding rule applied, it was again {both_words}.",
        f"Each of them lowered the success rate, and with the corresponding rule applied it was again {both_words}.",
        f"{low} to {high} percent without the rule of the standard, {' or '.join(kept)} percent with it",
        f"With perfect recordings, the success rate was {whole(average(timing('aligned', 0)))}%.",
        f"When one clock was 20 ms ahead of or behind the other, the success rate was {' or '.join(whole(average(s)) + '%' for s in SHORT_ROWS[0][1])}.",
        f"When the clocks differed by up to 20 ms, by a different amount in each recording, it was {whole(average(SHORT_ROWS[1][1][0]))}%.",
        f"mistimed by up to 50 ms and could not be identified, it was {whole(average(SHORT_ROWS[4][1][0]))}%.",
        f"When 1 reading in 100 was lost, the success rate was {whole(average(SHORT_ROWS[2][1][0]))}%",
        f"in 1 of 5 recordings, it was {' or '.join(whole(average(s)) + '%' for s in SHORT_ROWS[3][1])}, depending on how the missing interval was filled.",
        f"When the camera reported every position 1 cm beside the true one, the success rate was {' or '.join(whole(average(s)) + '%' for s in SHORT_ROWS[5][1])}, depending on the side.",
        f"readings from after its action had begun reached {whole(average(SHORT_ROWS[6][1][0]))}%.",
        f"received its images 50 ms late and training had not accounted for the delay, the success rate was {whole(average(SHORT_ROWS[7][1][0]))}%.",
        f"the test error was underestimated by {both_runs(10, 'by_session_copies').replace(' to ', '% to ')}%, "
        f"and with 200 recordings by at most {whole(max(copies(run, 200) for run in (1, 2)))}%. "
        f"Without duplicates, 10 recordings gave an underestimate of {both_runs(10, 'by_session').replace(' to ', '% to ')}%.",
        f"the values without the rule differed from these by less than {int(max(abs(a - b) for a, b in zip(without, again))) + 1} percentage points, "
        f"and with the rule the success rate was again {again_words} (",
        f"the mean success rate over the three speeds never exceeded {whole(best)}%, even with 2,000 recordings. With the rule applied, 20 recordings were enough to exceed it.",
        f"Without the rule, 2,000 recordings gave {whole(min(slow))}% to {whole(max(slow))}% on the slow belt and at most {whole(max(fast))}% on the fast one.",
        f"with the rule {middle(('corrected',), 2000)} percent, with clocks up to 20 ms apart {middle(('random',), 2000)} percent, "
        f"with clocks 20 ms apart {middle(apart, 2000)} percent, all after 2,000 recordings",
        f"most losses were smaller: success rates were {second_low}% to {second_high}% without the rules, and {second_with} with them.",
        f"the mean never exceeded {whole(max(second))}%; with the rule applied, it was {second_words} with 2,000 recordings.",
        f"Clocks 20 ms apart cost at most {whole(still)} percentage points, and clocks 100 ms apart up to {whole(much)}.")
    for sentence in sentences:
        if sentence not in text:
            bad += 1
            print(f"NOT SO IN THE STANDARD: {sentence}")
    print(f"standard:    {len(sentences)} sentences with numbers compared with the result files")
    return bad


def main():
    if len(sys.argv) != 1:
        print(__doc__)
        return 2
    with open(STANDARD, encoding="utf-8") as f:
        standard = f.read()
    with open(TRAINING, encoding="utf-8") as f:
        training = f.read()
    with open(os.path.join(HERE, "RESULTS.md"), encoding="utf-8") as f:
        text = f.read()
    with open(os.path.join(LIFT, "results", "runs_lift.jsonl"), encoding="utf-8") as f:
        models = [json.loads(l) for l in f if l.strip()]
    rows = [l for l in text.split("\n") if l.startswith("| ")]
    seen, bad = check_short(training, models)
    print(f"training.md: {seen} numbers and sentences about the eight faults compared with the result files")
    bad += check_standard(standard, models)
    with open(README, encoding="utf-8") as f:
        bad += check_readme(f.read())
    bad += check_many(training, text)

    seen = 0
    for start, numbers_of in BELT_ROWS:
        cells = table_row(rows, start)
        if cells is None or len(cells) != 3:
            print(f"ROW NOT FOUND ONCE: {start}")
            bad += 1
            continue
        for way, got in (("1", cells[1]), ("2", cells[2])):
            want = belt_cell(numbers_of, way)
            seen += 1
            if got != want:
                bad += 1
                print(f"DIFFERENT  first part, way {way}, {start[:60]}: the text has {got!r}, the files give {want!r}")
    print(f"first part:  {seen} cells of the table compared with the result files")
    perfect = {way: belt_cell(timing("aligned", 0), way) for way in ("1", "2")}
    sentence = f"Perfect recordings give {perfect['1']} in both setups"
    if perfect["1"] != perfect["2"] or sentence not in text:
        bad += 1
        print(f"DIFFERENT  first part, perfect recordings: the files give {perfect}")
    else:
        print(f"first part:  perfect recordings give {perfect['1']} in both setups, as in the text")

    seen = 0
    for start, kind in LIFT_ROWS:
        cells = table_row(rows, start)
        if cells is None or len(cells) != 1 + len(LIFT_SIZES):
            print(f"ROW NOT FOUND ONCE: {start}")
            bad += 1
            continue
        for size_ms, got in zip(LIFT_SIZES, cells[1:]):
            want = f"{whole(lift_solved(models, 1, kind, size_ms))} / {whole(lift_solved(models, 2, kind, size_ms))}"
            seen += 2
            if got != want:
                bad += 1
                print(f"DIFFERENT  second part, {size_ms} ms, {start[:60]}: the text has {got!r}, the files give {want!r}")
    print(f"second part: {seen} numbers of the table compared with the result lines")
    perfect = whole(lift_solved(models, 0, "aligned", 0))
    if f"With perfect timing, the success rate is {perfect}%" not in text:
        bad += 1
        print(f"DIFFERENT  second part, perfect timing: the files give {perfect} of 100")
    else:
        print(f"second part: with perfect timing, the success rate is {perfect}%, as in the text")

    print("ALL THE SAME" if not bad else f"{bad} DIFFERENT")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
