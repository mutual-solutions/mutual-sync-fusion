#!/usr/bin/env python3
"""Looks for rows that break the promise of mutual Sync, on simulated clocks.

The proof (MutualSyncRecord.lean) states: if conditions A1 to A5 hold, what the
leader's clock shows at the instant of an event differs from the written leader
time by at most the written gap. This script generates random sessions in which
the conditions hold, runs the reference arithmetic (mutual_sync.py), and compares
the result with the truth, which a simulation knows and a real device does not.

It also checks, on the same sessions, the drift rule, which Theorem 26
(MutualSyncClocks.lean) derives from the clock figures: two clocks which show whole
nanoseconds, and whose rates stay within their stated figures, drift apart by at
most `R * w / 1 000 000 + 2` (rounded down) while `w` passes on the follower's
clock, with R = the sum of the two figures, plus 2.

It then violates one condition at a time and counts the rows that break the
promise and the rows marked "unknown". The two counts together must not be zero.
With A2 or A3 violated some rows do break the promise, which shows that the test
can fail.

All calculations use exact integer arithmetic. No measurement is involved, so the
result gives no information about any radio or any device.

    python3 simulate.py            (300 sessions, a few seconds)
    python3 simulate.py 3000       (the run in results/, about a minute)
"""

import random
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mutual_sync  # noqa: E402

PS = 1                     # real time is counted in picoseconds
NS = 1000 * PS
US = 1000 * NS
MS = 1000 * US
S = 1000 * MS
FINE = 10**6               # a clock value is kept in units of 1e-6 ps: exact rates in ppm
PER_NS = FINE * NS         # that many fine units make one shown nanosecond


class Clock:
    """A clock whose rate differs from true time by at most `figure` parts per
    million, and which shows whole nanoseconds (rounded down)."""

    def __init__(self, rng, figure_ppm, duration, start_ns, mode, true_limit=None):
        self.figure = figure_ppm
        limit = figure_ppm if true_limit is None else true_limit
        self.t = [0]
        self.v = [start_ns * PER_NS + rng.randrange(PER_NS)]
        self.p = []
        t = 0
        p = rng.randint(-limit, limit)
        while t < duration:
            if mode == "fast":
                p = limit
            elif mode == "slow":
                p = -limit
            else:
                p = max(-limit, min(limit, p + rng.randint(-3, 3)))
            seg = rng.randrange(10 * MS, 500 * MS)
            self.p.append(p)
            self.v.append(self.v[-1] + seg * (FINE + p))
            t += seg
            self.t.append(t)
        self.p.append(p)

    def shown(self, tau):
        """What the clock shows at real time `tau` (ps): whole nanoseconds."""
        lo, hi = 0, len(self.t) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.t[mid] <= tau:
                lo = mid
            else:
                hi = mid - 1
        return (self.v[lo] + (tau - self.t[lo]) * (FINE + self.p[lo])) // PER_NS


def make_exchanges(rng, leader, follower, duration, break_stamp=False, swap=False):
    out = []
    tau = rng.randrange(50 * MS, 400 * MS)
    while tau < duration - 50 * MS:
        flight_up = rng.randrange(40 * US, 5 * MS if rng.random() < 0.1 else 600 * US)
        flight_down = rng.randrange(40 * US, 5 * MS if rng.random() < 0.1 else 600 * US)
        slack = [rng.randrange(0, 200 * US) for _ in range(4)]
        leader_first = rng.random() < 0.3
        if leader_first:
            leave_down = tau
            arrive_down = leave_down + flight_down
            leave_up = arrive_down + rng.randrange(20 * US, 300 * US)
            arrive_up = leave_up + flight_up
        else:
            leave_up = tau
            arrive_up = leave_up + flight_up
            leave_down = arrive_up + rng.randrange(20 * US, 300 * US)
            arrive_down = leave_down + flight_down
        read1 = leave_up - slack[0]          # before the message leaves
        if break_stamp:
            read1 = leave_up + rng.randrange(100 * US, 300 * US)   # too late: A2 violated
        read2 = arrive_up + slack[1]         # after it arrived
        read3 = leave_down - slack[2]
        read4 = arrive_down + slack[3]
        if max(read2, read4) < duration and min(read1, read3) >= 0:
            out.append(mutual_sync.Exchange(follower.shown(read1), leader.shown(read2),
                                            leader.shown(read3), follower.shown(read4)))
        tau = max(arrive_up, arrive_down) + rng.randrange(300 * MS, 1500 * MS)
    if swap and len(out) >= 8:               # A4 violated: stamps that do not belong together
        a, b = out[1], out[-2]
        out[1] = mutual_sync.Exchange(a.f_send, b.l_recv, b.l_send, a.f_recv)
    return out


def world(rng, n_rows, breakage=None):
    duration = rng.randrange(8, 20) * S
    fig_l = rng.choice([0, 1, 5, 20, 50, 100, 400])
    fig_f = rng.choice([0, 1, 5, 20, 50, 100, 400])
    allowance = fig_l + fig_f + 2
    modes = rng.choice([("walk", "walk"), ("fast", "slow"), ("slow", "fast"), ("walk", "fast")])
    true_l = fig_l * 6 + 30 if breakage == "drift" else None
    true_f = fig_f * 6 + 30 if breakage == "drift" else None
    if breakage == "drift":
        modes = rng.choice([("fast", "slow"), ("slow", "fast")])
    leader = Clock(rng, fig_l, duration, rng.randrange(10**3, 10**15), modes[0], true_l)
    follower = Clock(rng, fig_f, duration, rng.randrange(10**3, 10**15), modes[1], true_f)
    exchanges = make_exchanges(rng, leader, follower, duration,
                               break_stamp=(breakage == "stamp"),
                               swap=(breakage == "swap"))
    bar = 1_000_000
    stats = dict(rows=0, unknown=0, broken=0, inside=0, worst_slack=None, pairs=0, pair_bad=0,
                 weak_bad=0)
    if not exchanges:
        return stats
    for _ in range(n_rows):
        own = rng.choice([0, 0, 1_000, 80_000, 3_000_000])
        tau = rng.randrange(0, duration)
        x = follower.shown(tau) + (rng.randint(-own, own) if own else 0)
        fine = None
        row = mutual_sync.follower_row(x, own, allowance, bar, exchanges, fine)
        stats["rows"] += 1
        if row["mark"] == "unknown":
            stats["unknown"] += 1
            continue
        truth = leader.shown(tau)
        err = abs(truth - row["leader_ns"])
        if err > row["gap_ns"]:
            stats["broken"] += 1
        else:
            slack = row["gap_ns"] - err
            if stats["worst_slack"] is None or slack < stats["worst_slack"]:
                stats["worst_slack"] = slack
        if row["mark"] == "inside":
            stats["inside"] += 1
    if breakage is None:
        # the drift rule (condition A3, Theorem 26), checked on pairs of instants
        for _ in range(n_rows):
            a = rng.randrange(0, duration)
            b = a + rng.choice([rng.randrange(0, 2000), rng.randrange(0, 50 * US),
                                rng.randrange(0, duration - a + 1)])
            b = min(b, duration)
            d_off = (leader.shown(b) - follower.shown(b)) - (leader.shown(a) - follower.shown(a))
            w = follower.shown(b) - follower.shown(a)
            stats["pairs"] += 1
            if abs(d_off) > mutual_sync.drift(allowance, w):
                stats["pair_bad"] += 1
            if abs(d_off) > ((fig_l + fig_f) * w) // mutual_sync.PPM + 1:
                stats["weak_bad"] += 1      # a weaker rule that looks plausible but is incorrect
    return stats


def run(label, n_worlds, n_rows, seed, breakage=None):
    rng = random.Random(seed)
    total = dict(rows=0, unknown=0, broken=0, inside=0, pairs=0, pair_bad=0, weak_bad=0)
    worst = None
    for _ in range(n_worlds):
        s = world(rng, n_rows, breakage)
        for k in total:
            total[k] += s[k]
        if s["worst_slack"] is not None and (worst is None or s["worst_slack"] < worst):
            worst = s["worst_slack"]
    print(f"{label}")
    print(f"  sessions {n_worlds}, rows {total['rows']}, marked inside {total['inside']}")
    print(f"  promise broken in {total['broken']} rows, unknown in {total['unknown']} rows")
    if breakage is None:
        print(f"  smallest margin between error and gap: {worst} ns")
        print(f"  drift rule (the two figures + 2, then + 2 units): violated in "
              f"{total['pair_bad']} of {total['pairs']} pairs")
        print(f"  a weaker rule (the two figures, then + 1 unit): violated in "
              f"{total['weak_bad']} of {total['pairs']} pairs")
    return total


def main(argv):
    n = int(argv[1]) if len(argv) > 1 else 300
    ok = True
    good = run("All conditions hold", n, 400, seed=20261228)
    ok &= good["broken"] == 0 and good["unknown"] == 0 and good["pair_bad"] == 0
    for label, breakage, seed in [
            ("A2 violated: send stamps read after the message has left", "stamp", 1),
            ("A3 violated: clocks drift faster than their stated figures", "drift", 2),
            ("A4 violated: stamps of two different exchanges mixed", "swap", 3)]:
        bad = run(label, max(n // 3, 10), 400, seed=seed, breakage=breakage)
        ok &= (bad["broken"] + bad["unknown"]) > 0
    print("RESULT:", "as expected" if ok else "NOT as expected")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
