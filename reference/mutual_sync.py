#!/usr/bin/env python3
"""mutual Sync reference arithmetic.

This is the arithmetic of mutual Sync in the standard "mutual Sync and mutual Fusion",
version 0.1, written out as plainly as possible. It is the reference: a
conforming program gives the same numbers for the same inputs.

All values are whole nanoseconds. Python's `//` rounds down, also for negative
numbers. The standard means the same wherever it says "rounded down".

Standard library only. Run the test vectors with:

    python3 mutual_sync.py vectors.json
"""

import bisect
import json
import sys
from typing import Iterable, List, NamedTuple, Optional, Tuple

PPM = 1_000_000

#: Limits of version 0.1. A row whose inputs are outside them is marked
#: "unknown". Inside them no step of the arithmetic leaves the range of a signed
#: 64-bit integer: the largest product is below 1000 * (2**52 + 2**32), which is
#: below 2**63 (Theorem 24).
MAX_TIME_NS = 2**52            # about 52 days on a clock that counts from switch-on
MAX_OWN_NS = 2**32             # an own figure is below about 4.3 seconds
MAX_ALLOWANCE_PPM = 1000

#: Instants for which no bound on the error can be given (rule S3). A row of
#: such a stream is "unknown", regardless of the exchanges.
NO_LIMIT_INSTANTS = ("arrival", "packet")


class Exchange(NamedTuple):
    """One exchange: one message each way, in either order."""

    f_send: int  # follower's clock, read before its message leaves   (t1)
    l_recv: int  # leader's clock, read after that message arrived    (t2)
    l_send: int  # leader's clock, read before its message leaves     (t3)
    f_recv: int  # follower's clock, read after that message arrived  (t4)


def drift(allowance_ppm: int, stretch_ns: int) -> int:
    """D(w): the most by which the offset can have changed while `stretch_ns`
    passed on the follower's clock. Rounded down, plus 2 for the rounding of two
    clocks."""
    return (allowance_ppm * stretch_ns) // PPM + 2


def drift_split(allowance_ppm: int, stretch_ns: int) -> int:
    """The same number as drift(), computed so that a program with 64-bit
    numbers never forms the large product. (Proved equal: Theorem 23.)"""
    return (allowance_ppm * (stretch_ns // PPM)
            + (allowance_ppm * (stretch_ns % PPM)) // PPM + 2)


def upper_end(e: Exchange, device_ns: int, own_ns: int, allowance_ppm: int) -> int:
    """The leader's clock is ahead of the follower's by at most this, at a row
    stamped device_ns."""
    return (e.l_recv - e.f_send) + drift(allowance_ppm, abs(device_ns - e.f_send) + own_ns)


def lower_end(e: Exchange, device_ns: int, own_ns: int, allowance_ppm: int) -> int:
    """The leader's clock is ahead of the follower's by at least this, at a row
    stamped device_ns."""
    return (e.l_send - e.f_recv) - drift(allowance_ppm, abs(device_ns - e.f_recv) + own_ns)


def exchanges_of_run(exchanges: Iterable[Exchange], runs: Iterable[int], run: int) -> List[Exchange]:
    """The exchanges that count for a row of the run `run`: those of the same
    run of the clock, and no others (rules S2 and S16). After a restart a
    device's clock starts anew, so a stamp of another run gives no information
    about this one. `runs` gives the run of each exchange, in the same order. In
    the files the number of a run is the field `clock_run`."""
    return [e for e, r in zip(exchanges, runs) if r == run]


def interval(device_ns: int, own_ns: int, allowance_ppm: int,
             exchanges: Iterable[Exchange]) -> Optional[Tuple[int, int]]:
    """(LO, HI): the largest lower end and the smallest upper end over all
    exchanges. None if there is no exchange."""
    lo = hi = None
    for e in exchanges:
        u = upper_end(e, device_ns, own_ns, allowance_ppm)
        v = lower_end(e, device_ns, own_ns, allowance_ppm)
        hi = u if hi is None or u < hi else hi
        lo = v if lo is None or v > lo else lo
    if lo is None:
        return None
    return lo, hi


UNKNOWN = {"leader_ns": None, "gap_ns": None, "mark": "unknown"}


def limits_ok(device_ns: int, own_ns: int, allowance_ppm: int, bar_ns: int,
              exchanges: Iterable[Exchange]) -> bool:
    """True if every input is inside the limits of version 0.1. All inputs
    must be whole numbers: a fraction would make Python compute with rounding
    of its own, and the result would no longer be the one of the standard."""
    values = [device_ns, own_ns, allowance_ppm, bar_ns]
    exchanges = list(exchanges)
    values += [v for e in exchanges for v in e]
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in values):
        raise TypeError("all inputs must be whole numbers (int)")
    if not 0 <= allowance_ppm <= MAX_ALLOWANCE_PPM:
        return False
    if not 0 <= own_ns < MAX_OWN_NS:
        return False
    if not 0 <= device_ns < MAX_TIME_NS:
        return False
    if bar_ns < 0:
        return False
    return all(0 <= v < MAX_TIME_NS for e in exchanges for v in e)


def follower_row(device_ns: int, own_ns: int, allowance_ppm: int, bar_ns: int,
                 exchanges: Iterable[Exchange],
                 fine_offset_ns: Optional[int] = None) -> dict:
    """Leader time, gap and mark for a row of a follower.

    device_ns       the time the follower wrote for the row, on its own clock
    own_ns          the own figure of the row's stream
    allowance_ppm   the drift allowance of this follower and its leader
    bar_ns          the bar of the session
    exchanges       the confirmed exchanges of the row's run (S2, S16), in any
                    order. The caller leaves out the exchanges of other runs:
                    see exchanges_of_run()
    fine_offset_ns  optional: an estimate of the offset from a finer method.
                    It is used only if it lies inside the interval; otherwise
                    the midpoint is used.
    """
    exchanges = list(exchanges)
    if fine_offset_ns is not None and (not isinstance(fine_offset_ns, int)
                                       or isinstance(fine_offset_ns, bool)):
        raise TypeError("a finer estimate must be a whole number (int)")
    if not limits_ok(device_ns, own_ns, allowance_ppm, bar_ns, exchanges):
        return dict(UNKNOWN)
    iv = interval(device_ns, own_ns, allowance_ppm, exchanges)
    if iv is None or iv[0] > iv[1]:
        return dict(UNKNOWN)
    lo, hi = iv
    if fine_offset_ns is not None and lo <= fine_offset_ns <= hi:
        estimate = fine_offset_ns
        half = max(hi - fine_offset_ns, fine_offset_ns - lo)
        used = "fine"
    else:
        estimate = (lo + hi) // 2            # the midpoint, rounded down
        half = (hi - lo + 1) // 2            # half the width, rounded up
        used = "middle"
    gap = half + own_ns
    return {
        "leader_ns": device_ns + estimate,
        "gap_ns": gap,
        "mark": "inside" if gap <= bar_ns else "outside",
        "estimate": used,
    }


def leader_row(device_ns: int, own_ns: int, bar_ns: int) -> dict:
    """A row of the leader: its own clock is the timeline."""
    if not limits_ok(device_ns, own_ns, 0, bar_ns, []):
        return dict(UNKNOWN)
    return {"leader_ns": device_ns, "gap_ns": own_ns,
            "mark": "inside" if own_ns <= bar_ns else "outside", "estimate": "leader"}


def no_limit(instant: Optional[str], own_ns: Optional[int]) -> bool:
    """True for a row that receives no bound at all. Two rules come before the
    arithmetic (rule S19 lists them among the causes of "unknown").

    Either the instant of the row's stream is of the kind "arrival" or "packet",
    and it is not known how long before that the measurement happened (rule S3).
    Or the row has no own figure, because its time was filled in and the device
    does not guarantee a figure for it (rule S6)."""
    return instant in NO_LIMIT_INSTANTS or own_ns is None


def row(role: str, instant: Optional[str], device_ns: int, own_ns: Optional[int],
        allowance_ppm: int, bar_ns: int, exchanges: Iterable[Exchange],
        fine_offset_ns: Optional[int] = None) -> dict:
    """Leader time, gap and mark for any row: first the two rules that come
    before the arithmetic, then the arithmetic. A program that computes rows
    calls this once for every row.

    role      "leader" or "follower"
    instant   the instant that the row's stream names (rule S3)
    own_ns    the own figure of the row, or None if it has none (rule S6)

    The other inputs are those of follower_row(). A row of the leader uses
    neither the allowance nor the exchanges."""
    if no_limit(instant, own_ns):
        return dict(UNKNOWN)
    if role == "leader":
        return leader_row(device_ns, own_ns, bar_ns)
    return follower_row(device_ns, own_ns, allowance_ppm, bar_ns, exchanges, fine_offset_ns)


# --- many rows of one run -------------------------------------------------------

class Run:
    """The arithmetic of rule S16 for many rows of one run of a follower.

    follower_row() examines every exchange for every row, which is easy to read
    but slow for a long recording. Here the exchanges are sorted once, and each row
    then takes a few steps. The results are the same, to the nanosecond:
    test_fusion.py compares the two on the test vectors and on random cases.

    Why this is correct. Inside `upper_end` the drift is rounded down. The smallest
    of several numbers, rounded down, is the same as the smallest of them after
    rounding. The smallest upper end can therefore be found first, in millionths of
    a nanosecond, and rounded once at the end. Among the exchanges before a row, the
    smallest is the same one for every row, apart from a part that all of them
    share. It is therefore enough to store the best exchange up to each point, from
    both sides."""

    def __init__(self, allowance_ppm: int, bar_ns: int, exchanges: Iterable[Exchange]):
        self.allowance_ppm, self.bar_ns, self.exchanges = allowance_ppm, bar_ns, list(exchanges)
        self.usable = limits_ok(0, 0, allowance_ppm, bar_ns, self.exchanges)
        self._upper = self._sorted([(e.f_send, PPM * (e.l_recv - e.f_send)) for e in self.exchanges])
        self._lower = self._sorted([(e.f_recv, PPM * (e.f_recv - e.l_send)) for e in self.exchanges])

    def _sorted(self, points):
        rate = self.allowance_ppm
        points = sorted(points)
        before, after = [None], [None] * (len(points) + 1)
        for at, value in points:
            v = value - rate * at
            before.append(v if before[-1] is None else min(before[-1], v))
        for k in range(len(points) - 1, -1, -1):
            v = points[k][1] + rate * points[k][0]
            after[k] = v if after[k + 1] is None else min(after[k + 1], v)
        return [at for at, _ in points], before, after

    def _best(self, table, device_ns, own_ns):
        at, before, after = table
        k = bisect.bisect_right(at, device_ns)
        rate = self.allowance_ppm
        both = [v for v in (None if before[k] is None else before[k] + rate * device_ns,
                            None if after[k] is None else after[k] - rate * device_ns) if v is not None]
        return (min(both) + rate * own_ns) // PPM + 2

    def interval(self, device_ns: int, own_ns: int) -> Optional[Tuple[int, int]]:
        """(LO, HI) as interval() gives them."""
        if not self.exchanges:
            return None
        return -self._best(self._lower, device_ns, own_ns), self._best(self._upper, device_ns, own_ns)

    def row(self, device_ns: int, own_ns: int) -> dict:
        """The row as follower_row() gives it, with the midpoint as the estimate."""
        if not self.usable or not limits_ok(device_ns, own_ns, self.allowance_ppm, self.bar_ns, []):
            return dict(UNKNOWN)
        iv = self.interval(device_ns, own_ns)
        if iv is None or iv[0] > iv[1]:
            return dict(UNKNOWN)
        gap = (iv[1] - iv[0] + 1) // 2 + own_ns
        return {"leader_ns": device_ns + (iv[0] + iv[1]) // 2, "gap_ns": gap,
                "mark": "inside" if gap <= self.bar_ns else "outside", "estimate": "middle"}


# --- signs of a fault (rule S21) ------------------------------------------------

def contradiction(allowance_ppm: int, exchanges: Iterable[Exchange]) -> Optional[Tuple[int, int]]:
    """Whether two exchanges of one run contradict each other.

    While the conditions of the standard hold, this cannot happen (Theorems 12
    and 19). If it does, a condition was violated somewhere in the run. LO and HI
    are computed at every send stamp of the follower, for an own figure of 0.
    Returns None, or the pair (device time, by how many nanoseconds LO is above
    HI) where the two are furthest apart."""
    run = Run(allowance_ppm, 0, exchanges)
    if not run.usable:
        return None                              # the limits of S15 take precedence
    worst = None
    for e in run.exchanges:
        lo, hi = run.interval(e.f_send, 0)
        if lo > hi and (worst is None or lo - hi > worst[1]):
            worst = (e.f_send, lo - hi)
    return worst


def fall_back(rows: Iterable[Tuple[int, int, int]]) -> Optional[Tuple[int, int]]:
    """Whether the device times of one stream fall back inside one run.

    `rows` gives (seq, device_ns, own_ns) of every row that has an own figure. A
    row with a higher seq was measured later. Its device time therefore cannot be
    earlier by more than the two own figures together, unless the clock was set
    back or an own figure is incorrect. Returns None, or the pair (seq, by how
    many nanoseconds more than the two own figures allow) of the worst row."""
    worst = latest = None
    for seq, device_ns, own_ns in sorted(rows):
        if latest is not None and latest - (device_ns + own_ns) > 0:
            if worst is None or latest - (device_ns + own_ns) > worst[1]:
                worst = (seq, latest - (device_ns + own_ns))
        latest = device_ns - own_ns if latest is None else max(latest, device_ns - own_ns)
    return worst


# --- running the test vectors -------------------------------------------------

def run_vector(v: dict) -> dict:
    """One test vector. A vector without "instant" is a row of a stream with a
    measured instant."""
    ex = [Exchange(*e) for e in v["exchanges"]]
    if "exchange_clock_runs" in v:
        ex = exchanges_of_run(ex, v["exchange_clock_runs"], v.get("clock_run", 0))
    return row(v.get("role", "follower"), v.get("instant", "sample"), v["device_ns"],
               v["own_ns"], v["allowance_ppm"], v["bar_ns"], ex, v.get("fine_offset_ns"))


def quick_form_agrees(v: dict, got: dict) -> bool:
    """The converter computes the rows of a follower with the class Run. Every
    vector of such a row is therefore run through that form as well."""
    if (v.get("role", "follower") != "follower" or v.get("instant", "sample") in NO_LIMIT_INSTANTS
            or v["own_ns"] is None or v.get("fine_offset_ns") is not None):
        return True
    ex = [Exchange(*e) for e in v["exchanges"]]
    if "exchange_clock_runs" in v:
        ex = exchanges_of_run(ex, v["exchange_clock_runs"], v.get("clock_run", 0))
    quick = Run(v["allowance_ppm"], v["bar_ns"], ex).row(v["device_ns"], v["own_ns"])
    return all(quick[k] == got[k] for k in ("leader_ns", "gap_ns", "mark"))


def main(argv: List[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    with open(argv[1]) as fh:
        doc = json.load(fh)
    failed = 0
    for v in doc["vectors"]:
        got = run_vector(v)
        want = v["expect"]
        ok = all(got.get(k) == want[k] for k in want)
        if not ok:
            print(f"FAIL {v['name']}: got {got}, expected {want}")
        elif not quick_form_agrees(v, got):
            ok = False
            print(f"FAIL {v['name']}: the class Run gives a different row")
        failed += not ok
    total = len(doc["vectors"])
    print(f"{total - failed} of {total} vectors pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
