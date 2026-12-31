#!/usr/bin/env python3
"""Write vectors.json and MutualSyncVectors.lean.

The inputs of the test vectors are written by hand below. The expected outputs
are computed with the reference (mutual_sync.py). The same vectors are then written
as Lean statements, so that Lean evaluates the proved definitions on them and
must arrive at the same numbers.

A few vectors lie exactly on a boundary of the rule: an estimate at an end of
the interval, two ends that meet. Their inputs are computed from the two ends of
the worked example. The program checks that these two numbers are correct.

    python3 make_vectors.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mutual_sync  # noqa: E402

MS = 1_000_000
BAR = 1 * MS

# The worked example of the standard: stamps in nanoseconds.
WORKED = [10_000 * MS, 25_000 * MS + 300_000, 25_000 * MS + 500_000, 10_000 * MS + 600_000]
# A second exchange two seconds later. The follower's clock runs slightly slow.
SECOND = [12_000 * MS, 27_000 * MS + 250_060, 27_000 * MS + 350_060, 12_000 * MS + 450_000]

# The row of the worked example, and the two ends of its interval (allowance
# 42, own figure 0). check_ends() verifies that they are the ends.
X = 11_000 * MS + 600_000
LO_WORKED = 15_000 * MS - 142_002
HI_WORKED = 15_000 * MS + 342_027


def meeting(width: int) -> list:
    """An exchange that is sent and answered at the instant of the row X. Its
    lower end lies `width` below HI_WORKED, and its upper end 4 ns above its
    lower end. (The drift term of such an exchange is 2.) Together with the
    worked example it gives the interval from HI_WORKED - width to HI_WORKED."""
    stamp = HI_WORKED - width + 2 + X
    return [X, stamp, stamp, X]


def check_ends() -> None:
    one = [mutual_sync.Exchange(*WORKED)]
    if mutual_sync.interval(X, 0, 42, one) != (LO_WORKED, HI_WORKED):
        raise SystemExit("LO_WORKED and HI_WORKED are not the ends of the worked example")
    for width in (-1, 0, 1):
        two = one + [mutual_sync.Exchange(*meeting(width))]
        if mutual_sync.interval(X, 0, 42, two) != (HI_WORKED - width, HI_WORKED):
            raise SystemExit(f"meeting({width}) does not give the interval that its note says")


CASES = [
    dict(name="worked-example",
         note="The worked example: one exchange, and an image one second later.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=11_000 * MS + 600_000, exchanges=[WORKED]),
    dict(name="worked-example-own-figure",
         note="The same row in a stream whose own figure is 0.08 ms.",
         allowance_ppm=42, own_ns=80_000, bar_ns=BAR, device_ns=11_000 * MS + 600_000, exchanges=[WORKED]),
    dict(name="between-two-exchanges",
         note="A row between two exchanges: the lowest upper end and the highest lower end are kept.",
         allowance_ppm=42, own_ns=80_000, bar_ns=BAR, device_ns=11_000 * MS + 600_000,
         exchanges=[WORKED, SECOND]),
    dict(name="order-of-list-does-not-matter",
         note="The same two exchanges in the other order give the same row.",
         allowance_ppm=42, own_ns=80_000, bar_ns=BAR, device_ns=11_000 * MS + 600_000,
         exchanges=[SECOND, WORKED]),
    dict(name="row-before-first-exchange",
         note="A row stamped half a second before the first exchange.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=9_500 * MS, exchanges=[WORKED]),
    dict(name="row-inside-an-exchange",
         note="A row stamped between f_send and f_recv of the exchange.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=10_000 * MS + 300_000, exchanges=[WORKED]),
    dict(name="old-exchange-goes-outside",
         note="Thirty seconds after the only exchange, the gap is larger than the bar.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=40_000 * MS, exchanges=[WORKED]),
    dict(name="gap-equal-to-bar-is-inside",
         note="The mark is inside when the gap equals the bar exactly.",
         allowance_ppm=42, own_ns=757_954, bar_ns=BAR, device_ns=11_000 * MS + 600_000, exchanges=[WORKED]),
    dict(name="gap-one-over-bar-is-outside",
         note="The gap is one nanosecond larger than the bar, and the mark is outside.",
         allowance_ppm=42, own_ns=757_955, bar_ns=BAR, device_ns=11_000 * MS + 600_000, exchanges=[WORKED]),
    dict(name="no-exchange-is-unknown",
         note="Without an exchange there is no leader time.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=11_000 * MS, exchanges=[]),
    dict(name="contradiction-is-unknown",
         note="Two exchanges whose limits cannot both be true: a condition was violated.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=11_000 * MS,
         exchanges=[WORKED, [10_500 * MS, 25_500 * MS + 5_300_000, 25_500 * MS + 5_500_000,
                             10_500 * MS + 600_000]]),
    dict(name="leader-behind-follower",
         note="The leader was switched on later, so the offset is negative.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=90_000 * MS + 1,
         exchanges=[[89_000 * MS, 4_000 * MS + 180_001, 4_000 * MS + 230_001, 89_000 * MS + 409_998]]),
    dict(name="negative-middle-rounds-down",
         note="The sum of the two ends is negative and odd: the midpoint is rounded down, not towards zero.",
         allowance_ppm=0, own_ns=0, bar_ns=BAR, device_ns=50_000,
         exchanges=[[50_000, 40_001, 40_000, 50_002]]),
    dict(name="leader-speaks-first",
         note="The leader's message comes first and the follower answers. The same arithmetic applies.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=20_500 * MS,
         exchanges=[[20_000 * MS + 150_000, 35_000 * MS + 200_010, 35_000 * MS + 10,
                     20_000 * MS + 60_000]]),
    dict(name="slow-answer-and-quick-one",
         note="The answer of one exchange was delayed by 5 ms, so its lower end is a loose bound. "
              "The lower end comes from the quick exchange, the upper end from the slow one.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=11_000 * MS + 600_000,
         exchanges=[[11_000 * MS, 26_000 * MS + 300_050, 26_000 * MS + 500_050,
                     11_000 * MS + 5_600_000], WORKED]),
    dict(name="zero-allowance",
         note="An allowance of zero still adds the two units for rounding.",
         allowance_ppm=0, own_ns=0, bar_ns=BAR, device_ns=11_000 * MS + 600_000, exchanges=[WORKED]),
    dict(name="largest-allowance-large-times",
         note="The largest allowance and stamps near the upper limit of version 0.1.",
         allowance_ppm=1000, own_ns=2_000_000, bar_ns=BAR, device_ns=4_500_000_000_000_000,
         exchanges=[[4_499_999_000_000_000, 3_499_999_000_400_000,
                     3_499_999_000_450_000, 4_499_999_000_900_000]]),
    dict(name="fine-estimate-inside",
         note="An estimate from a finer method that lies inside the interval is used.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=11_000 * MS + 600_000, exchanges=[WORKED],
         fine_offset_ns=15_000 * MS + 180_000),
    dict(name="fine-estimate-outside",
         note="A finer estimate outside the interval is discarded, and the midpoint is used.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=11_000 * MS + 600_000, exchanges=[WORKED],
         fine_offset_ns=15_000 * MS + 900_000),
    dict(name="fine-estimate-at-the-end",
         note="A finer estimate exactly at the upper end is still inside.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=11_000 * MS + 600_000, exchanges=[WORKED],
         fine_offset_ns=15_000 * MS + 342_027),
    dict(name="leader-row",
         note="A row of the leader: the leader time is the device time, and the gap is the own figure.",
         role="leader", allowance_ppm=0, own_ns=80_000, bar_ns=BAR, device_ns=26_000 * MS, exchanges=[]),
    dict(name="leader-row-large-own-figure",
         note="A stream of the leader whose own figure is larger than the bar is marked outside.",
         role="leader", allowance_ppm=0, own_ns=3_000_000, bar_ns=BAR, device_ns=26_000 * MS, exchanges=[]),
    dict(name="allowance-over-limit-is-unknown", limits=False,
         note="An allowance above 1000 parts per million is outside the limits of version 0.1: the mark is unknown.",
         allowance_ppm=1001, own_ns=0, bar_ns=BAR, device_ns=11_000 * MS + 600_000, exchanges=[WORKED]),
    dict(name="time-over-limit-is-unknown", limits=False,
         note="A time of 2**52 ns or more is outside the limits of version 0.1: the mark is unknown.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=2**52, exchanges=[WORKED]),
    dict(name="negative-stamp-is-unknown", limits=False,
         note="A negative stamp is outside the limits of version 0.1: the mark is unknown.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=11_000 * MS + 600_000,
         exchanges=[[-1, 25_000 * MS + 300_000, 25_000 * MS + 500_000, 10_000 * MS + 600_000]]),
    dict(name="own-figure-over-limit-is-unknown", limits=False,
         note="An own figure of 2**32 ns or more is outside the limits of version 0.1: the mark is unknown.",
         allowance_ppm=42, own_ns=2**32, bar_ns=BAR, device_ns=11_000 * MS + 600_000, exchanges=[WORKED]),
    dict(name="one-stamp-over-limit-spoils-the-run", limits=False,
         note="Two exchanges, and one stamp of the second is outside the limits: the row is unknown. "
              "The exchange is not left out.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=11_000 * MS + 600_000,
         exchanges=[WORKED, [12_000 * MS, 2**52, 27_000 * MS + 350_060, 12_000 * MS + 450_000]]),
    dict(name="largest-values-inside-the-limits",
         note="The largest device time, own figure and allowance that version 0.1 allows. "
              "The row is computed, not marked unknown.",
         allowance_ppm=1000, own_ns=2**32 - 1, bar_ns=BAR, device_ns=2**52 - 1,
         exchanges=[[2**52 - 2_000_000_000, 2**52 - 400_000, 2**52 - 1, 2**52 - 1_999_000_000]]),
    dict(name="bar-zero-leader-row",
         note="A bar of 0 and a gap of 0: the mark is inside, because the gap is not larger than the bar.",
         role="leader", allowance_ppm=0, own_ns=0, bar_ns=0, device_ns=26_000 * MS, exchanges=[]),
    dict(name="bar-zero-follower-row",
         note="A bar of 0 is allowed. The row is computed as usual and marked outside.",
         allowance_ppm=42, own_ns=0, bar_ns=0, device_ns=11_000 * MS + 600_000, exchanges=[WORKED]),
    dict(name="negative-device-time-is-unknown", limits=False,
         note="A device time below 0 is outside the limits of version 0.1: the mark is unknown.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=-1, exchanges=[WORKED]),
    dict(name="negative-bar-is-unknown", limits=False,
         note="A bar below 0 is outside the limits of version 0.1: the mark is unknown.",
         allowance_ppm=42, own_ns=0, bar_ns=-1, device_ns=11_000 * MS + 600_000, exchanges=[WORKED]),
    dict(name="leader-row-time-over-limit-is-unknown", limits=False,
         note="The limits hold for rows of the leader too: a row with a device time of 2**52 ns is unknown.",
         role="leader", allowance_ppm=0, own_ns=80_000, bar_ns=BAR, device_ns=2**52, exchanges=[]),
    dict(name="leader-time-below-zero",
         note="A row that lies within its gap of the start of the leader's clock: the leader time is "
              "below 0. This is not an error, and the row keeps its mark.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=999_700_000,
         exchanges=[[1_000 * MS, 300_000, 500_000, 1_000 * MS + 600_000]]),
    dict(name="other-run-only-is-unknown",
         note="The follower has restarted (run 1). The only confirmed exchange is of run 0, "
              "so it does not count: the row is unknown.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=500 * MS, clock_run=1,
         exchanges=[WORKED], exchange_clock_runs=[0]),
    dict(name="own-run-only-is-used",
         note="The same row with one exchange of run 0 and one of run 1: only the one of run 1 is used. "
              "A program that used both would find a contradiction.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=500 * MS, clock_run=1,
         exchanges=[WORKED, [400 * MS, 60_400 * MS + 300_000, 60_400 * MS + 500_000, 400 * MS + 600_000]],
         exchange_clock_runs=[0, 1]),
    dict(name="fine-estimate-at-the-lower-end",
         note="A finer estimate exactly at the lower end is still inside the interval, and is used.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=X, exchanges=[WORKED],
         fine_offset_ns=LO_WORKED),
    dict(name="fine-estimate-one-below-the-lower-end",
         note="A finer estimate one nanosecond below the lower end is discarded, and the midpoint is used.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=X, exchanges=[WORKED],
         fine_offset_ns=LO_WORKED - 1),
    dict(name="fine-estimate-one-above-the-upper-end",
         note="A finer estimate one nanosecond above the upper end is discarded, and the midpoint is used.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=X, exchanges=[WORKED],
         fine_offset_ns=HI_WORKED + 1),
    dict(name="ends-meet-in-one-point",
         note="Two exchanges whose lower and upper end are the same number. This is no "
              "contradiction: a row is written, and its gap is the own figure alone.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=X, exchanges=[WORKED, meeting(0)]),
    dict(name="ends-one-nanosecond-apart",
         note="The two ends lie 1 ns apart. The midpoint is rounded down to the lower end, "
              "and half the width is rounded up to 1 ns.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=X, exchanges=[WORKED, meeting(1)]),
    dict(name="ends-cross-by-one-nanosecond-is-unknown",
         note="The lower end is 1 ns above the upper end: the exchanges contradict each other, "
              "and the row is unknown.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=X, exchanges=[WORKED, meeting(-1)]),
    dict(name="arrival-instant-is-unknown",
         note="The row of the worked example in a stream whose instant is \"arrival\": the mark "
              "is unknown, regardless of the exchanges (rule S3).",
         instant="arrival", allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=X, exchanges=[WORKED]),
    dict(name="packet-instant-leader-row-is-unknown",
         note="The rule holds for the leader too: a row of a stream whose instant is \"packet\" "
              "is unknown (rule S3).",
         role="leader", instant="packet", allowance_ppm=0, own_ns=80_000, bar_ns=BAR,
         device_ns=26_000 * MS, exchanges=[]),
    dict(name="no-own-figure-is-unknown",
         note="The row of the worked example without an own figure (own_ns is null): a "
              "filled-in time for which the device does not guarantee a figure. The mark is unknown "
              "(rule S6).",
         allowance_ppm=42, own_ns=None, bar_ns=BAR, device_ns=X, exchanges=[WORKED]),
    dict(name="negative-allowance-is-unknown", limits=False,
         note="An allowance below 0 is outside the limits of version 0.1: the mark is unknown.",
         allowance_ppm=-1, own_ns=0, bar_ns=BAR, device_ns=X, exchanges=[WORKED]),
    dict(name="negative-own-figure-is-unknown", limits=False,
         note="An own figure below 0 is outside the limits of version 0.1: the mark is unknown.",
         allowance_ppm=42, own_ns=-1, bar_ns=BAR, device_ns=X, exchanges=[WORKED]),
    dict(name="l-send-over-limit-is-unknown", limits=False,
         note="The limits hold for each of the four stamps. Here the leader's clock reaches "
              "2**52 ns between its two stamps. The stamps are consistent with each other. The row "
              "is nevertheless unknown, because the send stamp is outside the limits.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=X,
         exchanges=[[10_000 * MS, 2**52 - 200_000, 2**52, 10_000 * MS + 600_000]]),
    dict(name="f-recv-over-limit-is-unknown", limits=False,
         note="Here the follower's clock reaches 2**52 ns before the answer arrives: "
              "the receive stamp is outside the limits, and the row is unknown.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=2**52 - 1,
         exchanges=[[2**52 - 600_000, 25_000 * MS + 300_000, 25_000 * MS + 500_000, 2**52]]),
    dict(name="leader-row-own-figure-over-limit-is-unknown", limits=False,
         note="A row of the leader with an own figure of 2**32 ns is unknown.",
         role="leader", allowance_ppm=0, own_ns=2**32, bar_ns=BAR, device_ns=26_000 * MS, exchanges=[]),
    dict(name="leader-row-negative-own-figure-is-unknown", limits=False,
         note="A row of the leader with an own figure below 0 is unknown.",
         role="leader", allowance_ppm=0, own_ns=-1, bar_ns=BAR, device_ns=26_000 * MS, exchanges=[]),
    dict(name="leader-row-negative-time-is-unknown", limits=False,
         note="A row of the leader with a device time below 0 is unknown.",
         role="leader", allowance_ppm=0, own_ns=80_000, bar_ns=BAR, device_ns=-1, exchanges=[]),
    dict(name="leader-row-negative-bar-is-unknown", limits=False,
         note="A row of the leader in a session whose bar is below 0 is unknown.",
         role="leader", allowance_ppm=0, own_ns=80_000, bar_ns=-1, device_ns=26_000 * MS, exchanges=[]),
    dict(name="leader-row-does-not-use-the-allowance", limits=False,
         note="A row of the leader, given with an allowance of 1001, which is outside the limits. "
              "The leader has no allowance, so none is checked: the row is written as usual.",
         role="leader", allowance_ppm=1001, own_ns=80_000, bar_ns=BAR, device_ns=26_000 * MS, exchanges=[]),
    dict(name="stamp-over-limit-in-another-run-does-not-count",
         note="A row of run 1. The exchange of run 0 has two stamps outside the limits. Exchanges "
              "of another run are not considered, so the row is the same as in vector 36.",
         allowance_ppm=42, own_ns=0, bar_ns=BAR, device_ns=500 * MS, clock_run=1,
         exchanges=[[10_000 * MS, 2**52, 2**52 + 200_000, 10_000 * MS + 600_000],
                    [400 * MS, 60_400 * MS + 300_000, 60_400 * MS + 500_000, 400 * MS + 600_000]],
         exchange_clock_runs=[0, 1]),
    dict(name="leader-row-without-own-figure-is-unknown",
         note="Rule S6 holds for the leader too: a row of the leader without an "
              "own figure (own_ns is null) is unknown.",
         role="leader", allowance_ppm=0, own_ns=None, bar_ns=BAR, device_ns=26_000 * MS, exchanges=[]),
]


def lean_int(n: int) -> str:
    return str(n) if n >= 0 else f"({n})"


def lean_list(exchanges) -> str:
    return "[" + ", ".join("⟨" + ", ".join(lean_int(v) for v in e) + "⟩" for e in exchanges) + "]"


def lean_written(expect) -> str:
    if expect["mark"] == "unknown":
        return "none"
    inside = "true" if expect["mark"] == "inside" else "false"
    return f"some ⟨{lean_int(expect['leader_ns'])}, {lean_int(expect['gap_ns'])}, {inside}⟩"


def lean_program_row(expect, out) -> str:
    """The result of `anyRow`: the written row, and whether the finer
    estimate was used."""
    if expect["mark"] == "unknown":
        return "none"
    used = "true" if out.get("estimate") == "fine" else "false"
    return "some (" + lean_written(expect)[len("some "):] + ", " + used + ")"


def main() -> int:
    vectors = []
    lean = [
        "/-",
        "  mutual Sync, part 3: the test vectors of the standard, evaluated by Lean.",
        "",
        "  Generated by make_vectors.py. Do not edit by hand.",
        "  Each `example` asks Lean to evaluate `anyRow` of part 6 on the inputs of",
        "  one test vector. `anyRow` is the whole rule for a row: the two rules",
        "  S3 and S6, the limits of rule S15, and the proved arithmetic",
        "  of part 2. Its first argument is `true` for a row of the leader. Its",
        "  second is `false` for a stream whose instant is \"arrival\" or \"packet\".",
        "  The own figure is `none` for a row that has none. The right-hand side is",
        "  what the Python reference computed. If the two differ, this file does",
        "  not compile.",
        "",
        "  All vectors are here, also those with a value outside the limits. The",
        "  result `none` stands for the mark \"unknown\". Any other result ends with",
        "  `true` if the finer estimate was used. For a vector with runs, Lean",
        "  receives the exchanges of the row's own run only, as rule S16 requires.",
        "",
        "      LEAN_PATH=. lean MutualSyncVectors.lean      (prints nothing)",
        "-/",
        "import MutualSyncLimits",
        "",
        "namespace MutualSync",
        "",
    ]
    check_ends()
    for c in CASES:
        v = dict(c)
        v.setdefault("role", "follower")
        counted = [mutual_sync.Exchange(*e) for e in v["exchanges"]]
        if "exchange_clock_runs" in v:        # only the exchanges of the row's run count (S2, S16)
            counted = mutual_sync.exchanges_of_run(counted, v["exchange_clock_runs"], v["clock_run"])
        in_limits = v["own_ns"] is None or mutual_sync.limits_ok(
            v["device_ns"], v["own_ns"], v["allowance_ppm"], v["bar_ns"], counted)
        if in_limits != v.pop("limits", True):
            raise SystemExit(f"{v['name']}: limits are not as the case says")
        out = mutual_sync.run_vector(v)
        v["expect"] = {k: out[k] for k in ("leader_ns", "gap_ns", "mark")}
        if "estimate" in out and v["role"] == "follower" and "fine_offset_ns" in v:
            v["expect"]["estimate"] = out["estimate"]
        vectors.append(v)

        lean.append(f"/-- {v['name']}: {v['note']} -/")
        leader = "true" if v["role"] == "leader" else "false"
        measured = "false" if v.get("instant", "sample") in mutual_sync.NO_LIMIT_INSTANTS else "true"
        own = "none" if v["own_ns"] is None else f"(some {lean_int(v['own_ns'])})"
        fine = f"(some {lean_int(v['fine_offset_ns'])})" if "fine_offset_ns" in v else "none"
        lean.append(f"example : anyRow {leader} {measured} {lean_int(v['bar_ns'])} "
                    f"{lean_int(v['allowance_ppm'])} {own} {lean_int(v['device_ns'])} {fine} "
                    f"{lean_list(counted)} =\n    {lean_program_row(v['expect'], out)} := by decide")
        lean.append("")
    lean.append("end MutualSync")
    lean.append("")

    doc = {
        "standard": "mutual Sync and mutual Fusion",
        "version": "0.1",
        "about": "Test vectors for the arithmetic of mutual Sync. All times are whole nanoseconds, and "
                 "allowance_ppm is in parts per million. An exchange is [f_send, l_recv, l_send, f_recv]. For each vector a "
                 "conforming program returns exactly the expected leader_ns, gap_ns and mark. "
                 "Where a vector has clock_run and exchange_clock_runs, the row belongs to that "
                 "run of the clock, and only the exchanges of the same run count (rules S2 "
                 "and S16). Where a vector "
                 "has fine_offset_ns, the expected result also states which estimate must be used: "
                 "fine or middle (rule S18). Where a vector has instant, this is the instant "
                 "that the row's stream names; without it, the instant is a measured one "
                 "(rule S3). An own_ns of null means a row without an own figure (rule S6).",
        "vectors": vectors,
    }
    with open(os.path.join(HERE, "vectors.json"), "w") as fh:
        json.dump(doc, fh, indent=1)
        fh.write("\n")
    with open(os.path.join(HERE, "MutualSyncVectors.lean"), "w") as fh:
        fh.write("\n".join(lean))
    print(f"wrote {len(vectors)} vectors")
    for v in vectors:
        e = v["expect"]
        print(f"  {v['name']:34} leader={e['leader_ns']} gap={e['gap_ns']} mark={e['mark']}"
              + (f" ({e['estimate']})" if "estimate" in e else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
