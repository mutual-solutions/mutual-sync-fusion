#!/usr/bin/env python3
"""Compare the C version (mutual_sync.c) with the Python reference (mutual_sync.py),
and both with the definitions that the proofs are about (MutualSyncRun.lean).

The cases are the test vectors of the standard, and then random cases of five
kinds:

    ordinary    plausible sessions
    edgy        values at and beyond the limits of rule S15, in every position
    corner      inside the limits at their far corners, with up to 60 exchanges
    boundary    the places where the rule decides: a finer estimate exactly at
                an end of the interval and 1 ns to either side, a bar exactly
                at the gap and 1 ns to either side, ends that meet in one
                point, lie 1 to 3 ns apart, or cross by 1 ns. Such a case is
                an ordinary or a corner case that was moved onto the boundary,
                sometimes with one more exchange (so the longest list has 61)
    limit edge  everything inside the limits except one value, which is the
                first value outside

In some of the ordinary, edgy and corner cases the instant of the row's stream
is "arrival", or the row has no own figure. The programs must print the same
result for every case. The test also reports how many cases lie exactly on each
boundary.

It also checks that the two ways of computing the drift give the same number.

    cc -std=c99 -O2 -Wall -Wextra -o mutual_sync_cli mutual_sync_cli.c mutual_sync.c
    python3 diff_test.py ./mutual_sync_cli            (about 200 000 cases)
    python3 diff_test.py ./mutual_sync_cli 20000      (fewer)

With Lean as the third program. LEAN is the lean program, and DIR is the folder
that contains the compiled files of parts 1, 2, 4, 5 and 6 (see check.sh):

    python3 diff_test.py ./mutual_sync_cli 20000 --lean LEAN DIR

mutation_test.py uses the same cases to show that this test detects faults.
"""

import json
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mutual_sync  # noqa: E402

SEED = 20261228
MARK = {"unknown": 0, "inside": 1, "outside": 2}
T = mutual_sync.MAX_TIME_NS
EDGE_TIMES = [0, 1, 2, 999_999, 1_000_000, T - 2, T - 1, T, T + 1, -1, 2**62, -2**62,
              2**63 - 1, -2**63]
EDGE_OWN = [0, 1, 2**32 - 1, 2**32, -1, 2**63 - 1, -2**63]
EDGE_ALLOWANCE = [0, 1, 42, 999, 1000, 1001, -1, 2**63 - 1, -2**63]
EDGE_BAR = [0, 1, 1_000_000, -1, 2**63 - 1, -2**63]

# A case is a tuple:
#   (role, measured, has_own, device_ns, own_ns, allowance_ppm, bar_ns, has_fine,
#    fine_offset_ns, exchanges)
# role is 0 for a follower and 1 for the leader. measured is 0 if the instant of
# the row's stream is "arrival" or "packet". has_own is 0 if the row has no own
# figure.


def reference_row(case):
    """What the Python reference writes for the case."""
    role, measured, has_own, device_ns, own_ns, allowance, bar_ns, has_fine, fine, ex = case
    return mutual_sync.row("leader" if role == 1 else "follower",
                           "sample" if measured else "arrival", device_ns,
                           own_ns if has_own else None, allowance, bar_ns,
                           [mutual_sync.Exchange(*e) for e in ex], fine if has_fine else None)


def reference(case):
    out = reference_row(case)
    if out["mark"] == "unknown":
        return "0 0 0 0"
    return "%d %d %d %d" % (MARK[out["mark"]], out["leader_ns"], out["gap_ns"],
                            1 if out.get("estimate") == "fine" else 0)


def line(case):
    return " ".join(str(v) for v in list(case[:9]) + [len(case[9])] + [v for e in case[9] for v in e])


def flags(rng):
    """Mostly a row to which the arithmetic applies."""
    return (0 if rng.random() < 1 / 16 else 1, 0 if rng.random() < 1 / 16 else 1)


def ordinary(rng, with_flags=True):
    """A plausible session: clocks with an offset, a few exchanges, one row."""
    base_f = rng.randrange(0, T - 10**13)
    offset = rng.randrange(-base_f, T - 10**13 - base_f)
    ex = []
    t = base_f + rng.randrange(0, 10**9)
    for _ in range(rng.randrange(0, 6)):
        up = rng.randrange(0, 5_000_000)
        hold = rng.randrange(0, 1_000_000)
        down = rng.randrange(0, 5_000_000)
        wobble = rng.randrange(-200_000, 200_000)
        ex.append((t, t + offset + up + wobble, t + offset + up + hold + wobble,
                   t + up + hold + down))
        t += rng.randrange(1, 4 * 10**9)
    device_ns = base_f + rng.randrange(0, 10**10)
    own_ns = rng.choice([0, 0, 1_000, 80_000, 3_000_000, rng.randrange(0, 2**32)])
    allowance = rng.choice([0, 2, 42, 102, 1000, rng.randrange(0, 1001)])
    bar_ns = rng.choice([1_000_000, 1_000_000, 0, 100_000, rng.randrange(0, 10**8)])
    has_fine = rng.randrange(0, 2)
    fine = offset + rng.randrange(-3_000_000, 3_000_000)
    rng.shuffle(ex)
    measured, has_own = flags(rng) if with_flags else (1, 1)
    return (0, measured, has_own, device_ns, own_ns, allowance, bar_ns, has_fine, fine, ex)


def edgy(rng):
    """Values at and beyond the limits, in every position."""
    def time():
        return rng.choice(EDGE_TIMES) if rng.random() < 0.5 else rng.randrange(0, T)
    ex = [(time(), time(), time(), time()) for _ in range(rng.randrange(0, 4))]
    measured, has_own = flags(rng)
    return (rng.randrange(0, 2), measured, has_own, time(),
            rng.choice(EDGE_OWN + [rng.randrange(0, 2**32)]),
            rng.choice(EDGE_ALLOWANCE), rng.choice(EDGE_BAR), rng.randrange(0, 2),
            rng.choice(EDGE_TIMES + [rng.randrange(-T, T)]), ex)


def corner(rng, with_flags=True):
    """Inside the limits, at their far corners, with up to 60 exchanges: clocks
    that are far apart, messages that were under way for a long time, rows that
    lie weeks away from the exchanges. These are the largest numbers that can
    occur in the arithmetic (Theorem 33). The stamps of one case are consistent
    with each other, so the arithmetic never gives "unknown"."""
    off = rng.choice([0, T - 1, -(T - 1), rng.randrange(-T + 1, T)])
    low, high = max(0, -off), min(T, T - off)    # follower times whose leader time is in the limits

    def follower_time():
        return rng.choice([low, high - 1, rng.randrange(low, high)])

    ex = []
    for _ in range(rng.randrange(1, 61)):
        a, b = sorted((follower_time(), follower_time()))
        if rng.random() < 0.8:                   # most exchanges are short
            b = min(high - 1, a + rng.randrange(0, 10**7))
        first = rng.randrange(a, b + 1)
        second = rng.randrange(first, b + 1)
        ex.append((a, first + off, second + off, b))
    device_ns = rng.choice([0, T - 1, follower_time(), rng.randrange(0, T)])
    own_ns = rng.choice([0, 2**32 - 1, rng.randrange(0, 2**32)])
    allowance = rng.choice([0, 1000, rng.randrange(0, 1001)])
    bar_ns = rng.choice([0, 1_000_000, 2**62, rng.randrange(0, 2**54)])
    has_fine = rng.randrange(0, 2)
    fine = off + rng.choice([0, rng.randrange(-10**7, 10**7)])
    measured, has_own = flags(rng) if with_flags else (1, 1)
    return (0, measured, has_own, device_ns, own_ns, allowance, bar_ns, has_fine, fine, ex)


def ends(case):
    """(LO, HI) of a case of a follower that is inside the limits and has at
    least one exchange, or None."""
    _role, _m, _o, device_ns, own_ns, allowance, bar_ns, _hf, _fine, ex = case
    exchanges = [mutual_sync.Exchange(*e) for e in ex]
    if not exchanges or not mutual_sync.limits_ok(device_ns, own_ns, allowance, bar_ns, exchanges):
        return None
    return mutual_sync.interval(device_ns, own_ns, allowance, exchanges)


def boundary(rng):
    """The places where the rule decides. The reference is used to find them,
    because it computes the two ends of the interval. The results are still
    compared between the programs, as for every other case."""
    while True:
        case = ordinary(rng, with_flags=False) if rng.random() < 0.8 else corner(rng, with_flags=False)
        iv = ends(case)
        if iv is not None and iv[0] <= iv[1]:
            break
    role, measured, has_own, device_ns, own_ns, allowance, bar_ns, _hf, _fine, ex = case
    ex = list(ex)
    lo, hi = iv
    if rng.random() < 0.5:
        # One more exchange, sent and answered in the same instant, whose lower
        # end lies `width` below the upper end so far. Its own upper end is at
        # least 4 ns above its lower end, so the interval becomes
        # [hi - width, hi]: one point, 1 to 3 ns wide, or crossed by 1 ns.
        width = rng.choice([-1, 0, 0, 1, 2, 3])
        t = min(max(device_ns + rng.randrange(-10**9, 10**9), 0), T - 1)
        stamp = hi - width + mutual_sync.drift(allowance, abs(device_ns - t) + own_ns) + t
        if 0 <= stamp < T and width <= hi - lo:
            ex.insert(rng.randrange(0, len(ex) + 1), (t, stamp, stamp, t))
            lo, hi = ends((role, 1, 1, device_ns, own_ns, allowance, bar_ns, 0, 0, ex))
    has_fine = 0 if rng.random() < 0.25 else 1
    fine = rng.choice([lo - 1, lo, lo + 1, (lo + hi) // 2, hi - 1, hi, hi + 1])
    case = (role, measured, has_own, device_ns, own_ns, allowance, bar_ns, has_fine, fine, ex)
    gap = reference_row(case)["gap_ns"]
    if gap is not None:
        bar_ns = max(0, gap + rng.choice([-1, 0, 0, 1]))
    return case[:6] + (bar_ns,) + case[7:]


def limit_edge(rng):
    """Everything inside the limits, and then one value moved to the first
    value outside them, on the low or on the high side. The result must then be
    "unknown". Sometimes no value is moved, and a row is written."""
    role, measured, has_own, device_ns, own_ns, allowance, bar_ns, has_fine, fine, ex = \
        corner(rng, with_flags=False)
    ex = [list(e) for e in ex]
    which = rng.randrange(0, 10)
    if which == 0:
        device_ns = rng.choice([T, -1])
    elif which == 1:
        own_ns = rng.choice([2**32, -1])
    elif which == 2:
        allowance = rng.choice([1001, -1])
    elif which == 3:
        bar_ns = -1
    elif which in (4, 5, 6, 7):
        ex[rng.randrange(0, len(ex))][which - 4] = rng.choice([T, -1])
    elif which == 8:                 # the largest values inside the limits
        own_ns, allowance = 2**32 - 1, 1000
    return (role, measured, has_own, device_ns, own_ns, allowance, bar_ns, has_fine, fine,
            [tuple(e) for e in ex])


def from_vector(v):
    role = 1 if v.get("role") == "leader" else 0
    measured = 0 if v.get("instant", "sample") in mutual_sync.NO_LIMIT_INSTANTS else 1
    has_own = 0 if v["own_ns"] is None else 1
    has_fine = 1 if "fine_offset_ns" in v else 0
    ex = [tuple(e) for e in v["exchanges"]]
    if "exchange_clock_runs" in v:        # only the exchanges of the row's run count (S2, S16)
        ex = mutual_sync.exchanges_of_run(ex, v["exchange_clock_runs"], v.get("clock_run", 0))
    return (role, measured, has_own, v["device_ns"], v["own_ns"] if has_own else 0,
            v["allowance_ppm"], v["bar_ns"], has_fine, v.get("fine_offset_ns", 0), ex)


def vector_cases():
    with open(os.path.join(HERE, "vectors.json")) as fh:
        return [from_vector(v) for v in json.load(fh)["vectors"]]


def random_cases(count, rng):
    """`count` cases: 2 in 10 are edgy, 2 ordinary, 2 corner, 3 boundary and 1
    limit edge."""
    kinds = [edgy, ordinary, edgy, ordinary, corner, boundary, boundary, boundary, limit_edge,
             corner]
    return [kinds[i % 10](rng) for i in range(count)]


def on_the_boundaries(cases):
    """How many cases lie exactly on each boundary of the rule, counted for the
    rows to which the arithmetic applies."""
    names = ["estimate at LO", "1 ns below LO", "estimate at HI", "1 ns above HI",
             "gap = bar", "gap = bar + 1", "LO = HI", "LO = HI + 1"]
    count = dict.fromkeys(names, 0)
    for case in cases:
        role, measured, has_own, _x, _f, _r, bar_ns, has_fine, fine, _ex = case
        if role == 1 or not measured or not has_own:
            continue
        iv = ends(case)
        if iv is None:
            continue
        lo, hi = iv
        count["LO = HI"] += lo == hi
        count["LO = HI + 1"] += lo == hi + 1
        if lo > hi:
            continue
        if has_fine:
            count["estimate at LO"] += fine == lo
            count["1 ns below LO"] += fine == lo - 1
            count["estimate at HI"] += fine == hi
            count["1 ns above HI"] += fine == hi + 1
        gap = reference_row(case)["gap_ns"]
        count["gap = bar"] += gap == bar_ns
        count["gap = bar + 1"] += gap == bar_ns + 1
    return ", ".join(f"{n}: {count[n]}" for n in names)


def run_c(program, feed):
    """The C program on the cases. Returns the printed lines, or a string that
    states what went wrong."""
    done = subprocess.run([program], input=feed, capture_output=True, text=True)
    if done.returncode != 0:
        return "the C program failed: " + done.stderr.strip()[:400]
    return done.stdout.split("\n")[:-1]


def run_lean(lean, olean_dir, feed):
    """The Lean definitions, run as a program on the same cases. Returns the
    printed lines, or a string that states what went wrong."""
    env = dict(os.environ)
    env["LEAN_PATH"] = olean_dir
    done = subprocess.run([lean, "--run", os.path.join(HERE, "MutualSyncRun.lean")],
                          input=feed, capture_output=True, text=True, env=env)
    if done.returncode != 0:
        return "the Lean program failed: " + (done.stderr.strip() or done.stdout.strip())[:400]
    return done.stdout.split("\n")[:-1]


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    lean = None
    if "--lean" in argv:
        at = argv.index("--lean")
        if len(argv) < at + 3:
            print(__doc__)
            return 2
        lean = (argv[at + 1], argv[at + 2])
        argv = argv[:at] + argv[at + 3:]
    count = int(argv[2]) if len(argv) > 2 else 200_000
    rng = random.Random(SEED)
    cases = vector_cases()
    n_vectors = len(cases)
    cases += random_cases(count, rng)

    want = [reference(c) for c in cases]
    feed = "\n".join(line(c) for c in cases) + "\n"
    got = run_c(argv[1], feed)
    if isinstance(got, str):
        print(got)
        return 1
    if len(got) != len(want):
        print(f"the C program printed {len(got)} lines for {len(want)} cases")
        return 1
    differ = [i for i in range(len(want)) if want[i] != got[i]]
    marks = [w.split()[0] for w in want]
    print(f"{n_vectors} vectors and {count} random cases: "
          f"{len(want) - len(differ)} agree, {len(differ)} differ")
    print(f"  results: {marks.count('1')} inside, {marks.count('2')} outside, "
          f"{marks.count('0')} unknown; finer estimate used in "
          f"{sum(1 for w in want if w.endswith(' 1') and w[0] != '0')}")
    sizes = [abs(int(w.split()[1])) for w in want if w[0] != '0']
    print(f"  longest list: {max(len(c[9]) for c in cases)} exchanges; "
          f"largest leader time in size: {max(sizes)} ns, "
          f"{'below' if max(sizes) < 2**54 else 'NOT below'} 2^54")
    print(f"  cases exactly on a boundary: {on_the_boundaries(cases)}")
    for i in differ[:5]:
        print("  DIFFER:", line(cases[i]), "| python:", want[i], "| C:", got[i])

    lean_differ = []
    if lean:
        out = run_lean(lean[0], lean[1], feed)
        if isinstance(out, str):
            print(out)
            return 1
        if len(out) != len(want):
            print(f"the Lean program printed {len(out)} lines for {len(want)} cases")
            for text in out[:5]:
                print("  ", text[:300])
            return 1
        lean_differ = [i for i in range(len(want)) if want[i] != out[i]]
        print(f"Lean, run as a program, on the same {len(want)} cases: "
              f"{len(want) - len(lean_differ)} agree with Python, {len(lean_differ)} differ")
        for i in lean_differ[:5]:
            print("  DIFFER:", line(cases[i]), "| python:", want[i], "| Lean:", out[i])

    bad = 0
    for _ in range(count):
        r = rng.randrange(0, 1001)
        w = rng.choice([rng.randrange(0, 2**52 + 2**32), rng.randrange(0, 3_000_000)])
        if mutual_sync.drift(r, w) != mutual_sync.drift_split(r, w):
            bad += 1
    print(f"  the two ways of computing the drift: {count - bad} agree, {bad} differ")
    return 1 if differ or lean_differ or bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
