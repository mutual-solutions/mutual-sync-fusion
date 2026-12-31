#!/usr/bin/env python3
"""What is detected when a condition of the standard is violated.

    python3 broken.py            40 sessions for every line, about ten seconds
    python3 broken.py 400        the run behind the table in details/time.md

The promise of mutual Sync rests on five conditions (A1 to A5). This program
violates one of them at a time in simulated sessions, in which the true times are
known, unlike on a real device. It then does what rule S21 requires, and counts:

    noticed      sessions that show a sign of a fault. Their rows are marked
                 "unknown", so no reader is misled
    wrong rows   rows of the other sessions whose true time is not within the
                 gap that is given with them. These remain undetected
    off by       the largest amount by which the error of such a row exceeded
                 its gap

A simulated session lasts 60 seconds. Both clocks have a clock figure of 20. A
message is under way for 0.04 to 0.6 ms, one in ten for up to 5 ms. The follower
has 200 rows a second, with an own figure of 0.03 ms.

The counts apply to these numbers, and another radio gives others. They give no
information about any device. Standard library only."""

import os
import random
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mutual_sync import Exchange, Run, contradiction, fall_back  # noqa: E402
from simulate import MS, S, US, Clock  # noqa: E402

LENGTH, OWN, FIGURE = 60 * S, 30_000, 20
ALLOWANCE = 2 * FIGURE + 2
LINES = (
    [("no condition is violated", None, 0, e) for e in (2, 10)]
    + [("A1: the follower's clock is set back, between two exchanges", "back", v, e)
       for v in (0.2, 0.5, 1, 2, 3, 5, 100) for e in (2, 10)]
    + [("A1: the same, after the last exchange", "back_late", v, 2) for v in (1, 5, 6, 100)]
    + [("A2: every send stamp is read after the message has left, later by half of this up to all of it", "late_send", v, e)
       for v in (0.1, 0.3, 0.5, 1, 3) for e in (2, 10)]
    + [("A3: the clocks move apart this many times as fast as allowed", "rate", v, e)
       for v in (1.2, 1.5, 2, 3) for e in (2, 10)]
    + [("A4: the stamps of two exchanges are mixed", "swap", 0, e) for e in (2, 10)]
    + [("A5: every row is stamped late by this much", "late_all", v, 2) for v in (1, 10)]
    + [("A5: three rows in ten wait up to this long before they are stamped, in a queue that keeps their order", "late_queue", v, 2)
       for v in (1, 10)]
    + [("A5: three rows in ten are stamped late by up to this much, and they need not stay in order", "late_row", v, 2) for v in (1, 10)]
)


def session(job):
    line, number = job
    _, fault, size, every_s = LINES[line]
    rng = random.Random(f"{line}/{number}")
    figure = ALLOWANCE * size / 2 if fault == "rate" else FIGURE
    modes = rng.choice([("fast", "slow"), ("slow", "fast")]) if fault == "rate" else ("walk", "walk")
    leader, follower = (Clock(rng, FIGURE, LENGTH, rng.randrange(10**9, 10**13), m, int(figure)) for m in modes)
    end = LENGTH - (4 * S if fault == "back_late" else 100 * MS)         # when the exchanges stop
    jump = LENGTH - 2 * S if fault == "back_late" else rng.randrange(LENGTH // 5, 4 * LENGTH // 5)
    by = int(size * 1_000_000) if fault in ("back", "back_late") else 0

    def show(tau):
        return follower.shown(tau) - (by if tau >= jump else 0)

    exchanges, tau = [], rng.randrange(50 * MS, every_s * S)
    while tau < end:
        up, down = (rng.randrange(40 * US, 5 * MS if rng.random() < 0.1 else 600 * US) for _ in range(2))
        slack = [rng.randrange(0, 200 * US) for _ in range(4)]
        arrived = tau + up
        answer = arrived + slack[1] + rng.randrange(220 * US, 500 * US)
        read = tau - slack[0]
        if fault == "late_send":
            late = int(size * MS)
            read = tau + rng.randrange(late // 2, late + 1)
        exchanges.append(Exchange(show(read), leader.shown(arrived + slack[1]),
                                  leader.shown(answer - slack[2]), show(answer + down + slack[3])))
        tau += every_s * S + rng.randrange(-every_s * S // 20, every_s * S // 20)
    if fault == "swap":
        a, b = rng.sample(range(len(exchanges)), 2)
        exchanges[a] = Exchange(exchanges[a].f_send, exchanges[b].l_recv, exchanges[b].l_send, exchanges[a].f_recv)

    def stamp(tau, late=0):
        return show(tau + late) + rng.randint(-OWN, OWN)

    # If rows are stamped late, their device times can fall back anywhere. In this case all rows are generated, 200 a second,
    # each as (when it was measured, its device time).
    every, free = [], 0
    if fault in ("late_all", "late_queue", "late_row"):
        for tau in range(rng.randrange(5 * MS), LENGTH, 5 * MS):
            late = int(size * MS) if fault == "late_all" else rng.randrange(int(size * MS)) if rng.random() < 0.3 else 0
            if fault == "late_queue":                                     # no row is stamped before the one ahead of it
                late = max(late, free - tau)
                free = tau + late
            every.append((tau, stamp(tau, late)))

    # Signs of a fault (S21). A clock that is set back can make device times fall back at its jump only, so it is enough to look
    # there.
    sign = contradiction(ALLOWANCE, exchanges) is not None
    if by and not sign:
        near = range(jump - 100 * MS, jump + 100 * MS, 5 * MS)
        sign = fall_back([(n, stamp(tau), OWN) for n, tau in enumerate(near)]) is not None
    if every and not sign:
        sign = fall_back([(n, shown, OWN) for n, (_, shown) in enumerate(every)]) is not None
    if sign:
        return line, True, 0, 0, 0
    run, wrong, off, rows = Run(ALLOWANCE, 1_000_000, exchanges), 0, 0, 0
    # One row in twenty is enough to count.
    for tau, shown in every[::20] or [(tau, stamp(tau)) for tau in range(rng.randrange(100 * MS), LENGTH, 100 * MS)]:
        row = run.row(shown, OWN)
        rows += 1
        beyond = abs(leader.shown(tau) - row["leader_ns"]) - row["gap_ns"]
        if beyond > 0:
            wrong, off = wrong + 1, max(off, beyond)
    return line, False, rows, wrong, off


def main(argv) -> int:
    each = int(argv[1]) if len(argv) > 1 else 40
    jobs = [(line, n) for line in range(len(LINES)) for n in range(each)]
    got = {line: [] for line in range(len(LINES))}
    with Pool(max(1, min(6, (os.cpu_count() or 2) - 2))) as pool:
        for line, *rest in pool.imap_unordered(session, jobs, chunksize=16):
            got[line].append(rest)
    ok = True
    print(f"{each} sessions for every line")
    print("  size  exchange    noticed   wrong rows  off by at most")
    before = None
    for line, (what, fault, size, every_s) in enumerate(LINES):
        if what != before:
            print(what)
            before = what
        seen = sum(1 for r in got[line] if r[0])
        rows = sum(r[1] for r in got[line])
        wrong = sum(r[2] for r in got[line])
        off = max(r[3] for r in got[line])
        unit = "" if size == 0 else (" x" if fault == "rate" else " ms")
        share = f"{100 * wrong / rows:8.1f} %" if rows else "   no rows"
        print(f"{(str(size) + unit) if size else '':>7}  every {every_s:2d} s {100 * seen / each:7.1f} %  {share}"
              + (f"  {off / 1e6:8.3f} ms" if wrong else ""))
        if fault is None:
            ok &= seen == 0 and wrong == 0                          # no false alarm, and no wrong row
        if fault == "swap" or every_s == 2 and (fault == "back" and size >= 2 or fault == "late_send" and size >= 1
                                                or fault == "rate" and size >= 2 or fault == "late_row" and size >= 10):
            ok &= seen == each                                      # a large fault is always detected
        if fault in ("late_all", "late_queue"):
            ok &= seen == 0 and wrong > 0                           # rows that are late but in order are never detected
    print("RESULT:", "as expected" if ok else "NOT as expected")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
