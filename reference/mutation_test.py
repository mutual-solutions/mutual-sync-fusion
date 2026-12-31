#!/usr/bin/env python3
"""Examine whether the tests would detect a fault, by introducing deliberate faults.

The program takes mutual_sync.c, changes one small thing, builds the changed
program, and runs it on the cases of diff_test.py: the test vectors of the
standard and random cases. A changed program must give at least one result that
differs from the Python reference. If it does not, the cases do not cover that
fault, and this program fails.

Each change below is a mistake that is easy to make when the rule is written
in another language: `<` in place of `<=`, a limit that is off by one, the wrong
one of the four stamps, rounding in the other direction, a rule that is left
out.

For each change the program also reports whether the test vectors alone detect
it. This matters because a maker who reimplements the rule has the vectors and
nothing else. All changes below are detected by the vectors alone.

    python3 mutation_test.py            (the vectors and 20 000 random cases)
    python3 mutation_test.py 2000       (fewer random cases)

Needs a C compiler (cc, or the one that the environment variable CC names).
Nothing is written outside a temporary folder.
"""

import os
import random
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import diff_test  # noqa: E402

FOLLOWER_CHECKS = ("return unknown();\n    if (!time_ok(device_ns) || bar_ns < 0) return unknown();\n"
                   "    for")
LEADER_CHECKS = ("return unknown();\n    if (!time_ok(device_ns) || bar_ns < 0) return unknown();\n"
                 "    r.leader_ns")

# (what the fault is, the text in mutual_sync.c, the text that replaces it)
FAULTS = [
    # the limits of rule S15
    ("a time of 2^52 ns is accepted",
     "t < MUTUAL_SYNC_MAX_TIME_NS;", "t <= MUTUAL_SYNC_MAX_TIME_NS;"),
    ("a time of -1 ns is accepted",
     "return t >= 0 &&", "return t >= -1 &&"),
    ("an allowance of 1001 is accepted",
     "allowance_ppm > MUTUAL_SYNC_MAX_ALLOWANCE_PPM)", "allowance_ppm > MUTUAL_SYNC_MAX_ALLOWANCE_PPM + 1)"),
    ("an allowance of -1 is accepted",
     "if (allowance_ppm < 0 ||", "if (allowance_ppm < -1 ||"),
    ("an own figure of 2^32 ns is accepted, for a follower",
     "own_ns >= MUTUAL_SYNC_MAX_OWN_NS) " + FOLLOWER_CHECKS, "own_ns > MUTUAL_SYNC_MAX_OWN_NS) " + FOLLOWER_CHECKS),
    ("an own figure of 2^32 ns is accepted, for the leader",
     "own_ns >= MUTUAL_SYNC_MAX_OWN_NS) " + LEADER_CHECKS, "own_ns > MUTUAL_SYNC_MAX_OWN_NS) " + LEADER_CHECKS),
    ("an own figure of -1 ns is accepted, for a follower",
     "if (own_ns < 0 || own_ns >= MUTUAL_SYNC_MAX_OWN_NS) " + FOLLOWER_CHECKS,
     "if (own_ns < -1 || own_ns >= MUTUAL_SYNC_MAX_OWN_NS) " + FOLLOWER_CHECKS),
    ("a bar of -1 ns is accepted, for a follower",
     "bar_ns < 0) return unknown();\n    for", "bar_ns < -1) return unknown();\n    for"),
    ("a bar of -1 ns is accepted, for the leader",
     "bar_ns < 0) return unknown();\n    r.leader_ns",
     "bar_ns < -1) return unknown();\n    r.leader_ns"),
    ("the device time of a follower's row is not checked",
     "if (!time_ok(device_ns) || bar_ns < 0) return unknown();\n    for",
     "if (bar_ns < 0) return unknown();\n    for"),
    ("an own figure of -1 ns is accepted, for the leader",
     "if (own_ns < 0 || own_ns >= MUTUAL_SYNC_MAX_OWN_NS) " + LEADER_CHECKS,
     "if (own_ns < -1 || own_ns >= MUTUAL_SYNC_MAX_OWN_NS) " + LEADER_CHECKS),
    ("the stamp f_send is not checked",
     "!time_ok(e->f_send) || ", ""),
    ("the stamp l_recv is not checked",
     "!time_ok(e->l_recv) || ", ""),
    ("the stamp l_send is not checked",
     "!time_ok(e->l_send) ||", ""),
    ("the stamp f_recv is not checked",
     " ||\n            !time_ok(e->f_recv))", ")"),
    ("a row without any exchange is worked out",
     "if (n == 0) return unknown();", ""),
    # the drift, rule S16 step 1
    ("the drift is the allowance times the stretch plus 1, not plus 2",
     "/ MUTUAL_SYNC_PPM + 2;", "/ MUTUAL_SYNC_PPM + 1;"),
    ("the last part of the stretch, below one millisecond, is not counted in the drift",
     "allowance_ppm * (stretch_ns % MUTUAL_SYNC_PPM) / MUTUAL_SYNC_PPM + 2;", "2;"),
    # the two ends, rule S16 steps 2 and 3
    ("the upper end is taken from the leader's send stamp",
     "int64_t upper = (e->l_recv - e->f_send) +", "int64_t upper = (e->l_send - e->f_send) +"),
    ("the lower end is taken from the leader's receive stamp",
     "int64_t lower = (e->l_send - e->f_recv) -", "int64_t lower = (e->l_recv - e->f_recv) -"),
    ("the own figure is left out of the stretch of the upper end",
     "dist(device_ns, e->f_send) + own_ns);", "dist(device_ns, e->f_send));"),
    ("the own figure is left out of the stretch of the lower end",
     "dist(device_ns, e->f_recv) + own_ns);", "dist(device_ns, e->f_recv));"),
    ("the stretch of the lower end is measured from f_send",
     "dist(device_ns, e->f_recv) + own_ns);", "dist(device_ns, e->f_send) + own_ns);"),
    ("the highest upper end is kept, not the lowest",
     "if (i == 0 || upper < hi) hi = upper;", "if (i == 0 || upper > hi) hi = upper;"),
    ("the lowest lower end is kept, not the highest",
     "if (i == 0 || lower > lo) lo = lower;", "if (i == 0 || lower < lo) lo = lower;"),
    ("only the first exchange is used",
     "if (i == 0 || upper < hi) hi = upper;", "if (i == 0) hi = upper;"),
    # a contradiction, rule S16 step 4
    ("ends that meet in one point count as a contradiction",
     "if (lo > hi) return unknown();", "if (lo >= hi) return unknown();"),
    ("ends that cross by 1 ns do not count as a contradiction",
     "if (lo > hi) return unknown();", "if (lo > hi + 1) return unknown();"),
    # the finer estimate, rule S18
    ("a finer estimate exactly at the lower end is thrown away",
     "has_fine && lo <= fine_offset_ns", "has_fine && lo < fine_offset_ns"),
    ("a finer estimate 1 ns below the lower end is used",
     "has_fine && lo <= fine_offset_ns", "has_fine && lo - 1 <= fine_offset_ns"),
    ("a finer estimate exactly at the upper end is thrown away",
     "fine_offset_ns <= hi) {", "fine_offset_ns < hi) {"),
    ("a finer estimate 1 ns above the upper end is used",
     "fine_offset_ns <= hi) {", "fine_offset_ns <= hi + 1) {"),
    ("the gap of a finer estimate reaches the nearer end only",
     "half = hi - fine_offset_ns > fine_offset_ns - lo ?",
     "half = hi - fine_offset_ns < fine_offset_ns - lo ?"),
    ("the row does not say that the finer estimate was used",
     "r.fine = 1;", "r.fine = 0;"),
    # the midpoint and the gap, rule S16 steps 5 and 6
    ("the middle is rounded toward zero, not down",
     "return s / 2 - (s % 2 < 0 ? 1 : 0);", "return s / 2;"),
    ("half the width is rounded down, not up",
     "half = (hi - lo + 1) / 2;", "half = (hi - lo) / 2;"),
    ("the own figure is left out of the gap",
     "r.gap_ns = half + own_ns;", "r.gap_ns = half;"),
    # the mark, rule S19
    ("a gap equal to the bar is marked outside, for a follower",
     "r.mark = r.gap_ns <= bar_ns ?", "r.mark = r.gap_ns < bar_ns ?"),
    ("a gap equal to the bar is marked outside, for the leader",
     "r.mark = own_ns <= bar_ns ?", "r.mark = own_ns < bar_ns ?"),
    # the leader's row, rule S17
    ("the gap of a row of the leader is 0, not the own figure",
     "r.gap_ns = own_ns;", "r.gap_ns = 0;"),
    ("a row of the leader is worked out like a row of a follower",
     "if (is_leader) return mutual_sync_leader_row(device_ns, own_ns, bar_ns);", ""),
    # the two rules that come first, rules S3 and S6
    ("the instant of the stream is not looked at",
     "if (!measured) return unknown();", ""),
    ("a row without an own figure is worked out",
     "if (!has_own) return unknown();", ""),
]


def build(cc: str, source: str, work: str, name: str):
    """Returns the path of the built program, or None."""
    path = os.path.join(work, name + ".c")
    with open(path, "w") as fh:
        fh.write(source)
    out = os.path.join(work, name)
    done = subprocess.run([cc, "-std=c99", "-O2", "-I", HERE, "-o", out,
                           os.path.join(HERE, "mutual_sync_cli.c"), path],
                          capture_output=True, text=True)
    return out if done.returncode == 0 else None


def run(program: str, feed: str):
    try:
        done = subprocess.run([program], input=feed, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return None
    return done.stdout.split("\n")[:-1]


def main(argv) -> int:
    count = int(argv[1]) if len(argv) > 1 else 20_000
    cc = os.environ.get("CC", "cc")
    with open(os.path.join(HERE, "mutual_sync.c")) as fh:
        source = fh.read()
    vectors = diff_test.vector_cases()
    cases = vectors + diff_test.random_cases(count, random.Random(diff_test.SEED))
    want = [diff_test.reference(c) for c in cases]
    feed = "\n".join(diff_test.line(c) for c in cases) + "\n"

    problems = []
    by_vectors = 0
    with tempfile.TemporaryDirectory() as work:
        plain = build(cc, source, work, "plain")
        if plain is None:
            print("mutual_sync.c does not build")
            return 1
        if run(plain, feed) != want:
            print("the unchanged program does not agree with the reference: run diff_test.py first")
            return 1
        print(f"{len(FAULTS)} faults, each tried on {len(vectors)} vectors and {count} random cases.")
        print("The unchanged program agrees with the reference on all of them.")
        print()
        print("  detected by  results that")
        print("  the vectors  differ        the fault")
        for number, (what, old, new) in enumerate(FAULTS, 1):
            if source.count(old) != 1:
                problems.append(f"{what}: the text to change stands {source.count(old)} times "
                                "in mutual_sync.c, not once")
                continue
            program = build(cc, source.replace(old, new), work, f"fault{number}")
            if program is None:
                problems.append(f"{what}: the changed program does not build")
                continue
            got = run(program, feed)
            if got is None or len(got) != len(want):
                differ = list(range(len(want)))       # it stopped or hung: detected
            else:
                differ = [i for i in range(len(want)) if got[i] != want[i]]
            in_vectors = sum(1 for i in differ if i < len(vectors))
            by_vectors += 1 if in_vectors else 0
            print(f"  {'yes' if in_vectors else 'NO ':11}  {len(differ):<12}  {what}")
            if not differ:
                problems.append(f"{what}: NOT DETECTED")
            elif not in_vectors:
                problems.append(f"{what}: not detected by the test vectors alone")
    print()
    for p in problems:
        print("PROBLEM:", p)
    if problems:
        print(f"RESULT: {len(problems)} problems")
        return 1
    print(f"RESULT: all {len(FAULTS)} faults are detected, each of them by the test vectors alone")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
