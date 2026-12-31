#!/usr/bin/env python3
"""The list of theorems in README.md: every theorem of the proof files, the
line of its statement, and one sentence that says what it means.

    python3 theorems.py            print the list
    python3 theorems.py check      compare the list in README.md with the files
    python3 theorems.py write      write the list into README.md

The sentences are written by hand, below. The line numbers are looked up in
the files. "check" fails if a theorem of the files is missing from the list, if
the list names a theorem that is not in the files, or if the list in README.md
differs from what this program prints.
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BEGIN = "<!-- theorems: begin -->"
END = "<!-- theorems: end -->"

# (file, what the file is about, [(label, [names], sentence), ...])
LIST = [
    ("MutualSyncBound.lean", "one exchange, and two taken together", [
        ("", ["safe_side_stamps"],
         "A send stamp read no later than the message leaves, and a receive stamp read "
         "no earlier than it arrives, are in the correct order, whatever the software "
         "did in between. This is why condition A2 is called the safe side."),
        ("", ["width_is_round_trip"],
         "The width of the interval is the round trip measured on the follower's "
         "clock, less the time for which the leader held the question."),
        ("Theorem 1", ["upper_end"],
         "When the question was stamped as sent, the leader's clock was ahead by at "
         "most `hi`."),
        ("Theorem 2", ["lower_end"],
         "When the answer was stamped as received, the leader's clock was ahead by at "
         "least `lo`."),
        ("Theorem 3", ["offset_in_interval"],
         "At every instant of the window the true offset lies between `lo - D` and `hi + D`."),
        ("Theorem 4", ["leader_time_in_interval"],
         "If the follower stamps an event with `x`, the leader's clock showed a value "
         "between `x + lo - D` and `x + hi + D` at that instant."),
        ("Theorem 5", ["gap_is_honest"],
         "With the midpoint as the estimate, and half the width plus the drift as the "
         "gap, the true offset differs from the estimate by at most the gap."),
        ("Theorem 5, as written", ["written_gap_is_honest"],
         "The same for whole numbers, with the midpoint rounded down and half the "
         "width rounded up."),
        ("Theorem 6", ["inside_mark_sound"],
         "If a row is marked inside the bar, its estimate is within the bar of the "
         "true offset, however long the messages travelled."),
        ("Theorem 7", ["gap_for_any_estimate"],
         "For any other estimate inside the interval, the true offset differs from the "
         "estimate by at most the distance from the estimate to the farther end."),
        ("Theorem 8", ["estimate_outside_is_wrong"],
         "An estimate outside the interval is not the true offset."),
        ("Theorem 9", ["any_delay"],
         "For any two message delays that are not negative, the offset is at most `hi` "
         "when the question is sent and at least `lo` when the answer is received. The "
         "delays need not be equal."),
        ("Theorem 10", ["late_answer_only_widens", "late_question_only_widens"],
         "With the other three stamps unchanged, an answer or a question that arrives "
         "later makes the interval wider and never narrower."),
        ("Theorem 11", ["two_exchanges"],
         "The intervals of two exchanges both contain the true offset, so the tighter "
         "of the two lower ends and the tighter of the two upper ends may be kept."),
        ("Theorem 12", ["disjoint_intervals_impossible"],
         "If two intervals do not overlap, one of the conditions A1 to A4 was "
         "violated."),
        ("Theorem 13", ["drift_from_rate"],
         "If the drift is bounded by a rate, this rate times the time that passes on "
         "the follower's clock during the window, plus a constant for the rounding, is "
         "a valid `D` for the window."),
        ("", ["fastLeader_never_backwards", "world2_drift", "world2_honest"],
         "An example in which the conditions hold: a leader whose clock gains one unit "
         "in every thousand. The examples next to it violate one condition each, and "
         "the promise fails."),
    ]),
    ("MutualSyncRecord.lean", "the arithmetic of the standard, with its rounding", [
        ("", ["dist_of_le", "dist_of_ge"],
         "The distance between two readings of one clock, for each order of the two."),
        ("", ["driftFor_mono"],
         "A longer stretch never gives a smaller drift."),
        ("", ["drift_step"],
         "Between two instants of the window, the offset changes by at most `D(w)`, "
         "where `w` is the time that passed on the follower's clock."),
        ("Theorem 14", ["upper_at_row"],
         "At the instant of the event the true offset is at most the upper end that one "
         "exchange gives."),
        ("Theorem 15", ["lower_at_row"],
         "At the instant of the event the true offset is at least the lower end that one "
         "exchange gives."),
        ("", ["tighten_sound"],
         "Going through the list and keeping the tightest ends keeps the true offset "
         "between them."),
        ("Theorem 16", ["row_interval_sound"],
         "With any number of exchanges, before and after the row, the true offset at the "
         "event lies between `LO` and `HI`."),
        ("Theorem 17", ["written_row_is_honest"],
         "What the leader's clock showed at the instant of the event differs from the "
         "written leader time by at most the written gap, with the rounding and the "
         "own figure included. This is promise P1."),
        ("Theorem 18", ["inside_row_is_within_bar"],
         "A row marked `inside` is within the bar. This is promise P2."),
        ("Theorem 19", ["never_unknown_while_honest"],
         "With at least one exchange, and with conditions A1 to A5 satisfied, the "
         "arithmetic writes a row. The mark `unknown` for a list that is not empty "
         "therefore means that a condition was violated. This is promise P4 for the "
         "arithmetic. Theorem 37 states it for the row of a program, to which the "
         "limits of rule S15 also apply."),
        ("Theorem 20", ["same_instant_rows_agree"],
         "Two rows of the same instant differ by at most the sum of their gaps. This is the "
         "first half of promise P3."),
        ("Theorem 21", ["difference_of_rows"],
         "The time between two events on the leader's clock differs from the difference of "
         "the two written leader times by at most the sum of the two gaps. This is the second "
         "half of P3."),
        ("Theorem 22", ["written_fine_row_is_honest"],
         "A row with the estimate of a finer method satisfies the promise too (rule "
         "S18)."),
        ("Theorem 23", ["driftFor_split"],
         "The drift can be computed without the large product, with the same result."),
        ("Theorem 24", ["product_fits"],
         "Inside the limits the product of the allowance and the stretch is below 2^63."),
        ("", ["dist_shift", "driftFor_shift", "upperAt_shift", "lowerAt_shift", "tighten_shift",
              "rowInterval_shift"],
         "From one row to a later one, both ends of the interval fall by at most the time "
         "between the two rows. These are the steps to Theorem 25."),
        ("Theorem 25", ["rows_keep_order"],
         "Of two rows that are computed from the same exchanges, with the same own figure and "
         "with the midpoint, the one with the later device time never gets an earlier leader "
         "time. None of the five conditions is needed. This is promise P5."),
        ("", ["world2_drift_ppm", "follower_never_backwards", "world2_all_honest"],
         "The conditions of this part can all hold at once: the example of part 1 "
         "satisfies them."),
    ]),
    ("MutualSyncClocks.lean", "from clock figures to the drift rule", [
        ("", ["shown_never_backwards"],
         "If a clock never runs backwards, its readings in whole nanoseconds never run "
         "backwards either. This is condition A1."),
        ("", ["scale_bound", "floor_gap", "whole_step", "drift_core"],
         "The steps to Theorem 26, for plain numbers. Dropping the fractions of four "
         "readings alters the change of the offset by less than 2 ns. The stretch of "
         "time is measured on the follower's own clock, which itself runs at a "
         "slightly wrong rate. Adding 2 parts per million compensates for this."),
        ("Theorem 26", ["drift_from_clock_figures"],
         "Two clocks that keep their clock figures `PL` and `PF`, read in whole nanoseconds, "
         "satisfy condition A3 with the allowance `PL + PF + 2`, as long as `PL + PF` is at "
         "most 998."),
        ("Theorem 27", ["written_row_is_honest_for_stated_clocks"],
         "Theorem 17 with the two clock figures in place of condition A3."),
        ("", ["figure_nonneg"],
         "A clock figure is never negative: no clock is better than exact."),
        ("", ["ideal_clock_on_any_window"],
         "A clock that keeps its figure at all times keeps it on every stretch of time."),
        ("", ["held_before", "held_after", "held_inside", "shown_held_inside",
              "held_never_backwards"],
         "An aid for the proofs: a clock that is known only from one instant to "
         "another is treated as standing still before and after. In between its "
         "readings are unchanged, and it never runs backwards."),
        ("", ["drift_held"],
         "Theorem 26 for two clocks that keep their figures on one stretch of time only: on "
         "that stretch they satisfy condition A3 with the allowance `PL + PF + 2`. This is "
         "the step to Theorem 36."),
        ("", ["gaining_is_ideal", "losing_is_ideal", "example_allowance_42",
              "example_clocks_move_apart"],
         "Such clocks exist. One that gains 20 parts per million and one that loses 20 "
         "parts per million give the allowance 42 of the worked example, and after one "
         "second they are 40 000 ns apart."),
    ]),
    ("MutualSyncInterval.lean", "what the interval of a row is, stated without the loop", [
        ("", ["tighten_cons", "tighten_lower", "tighten_upper"],
         "What the loop returns: each end is the tightest of the ends that the loop "
         "has seen, and is itself one of them."),
        ("Theorem 28", ["interval_is_max_and_min"],
         "`LO` is the largest lower end of the list and `HI` the smallest upper end, "
         "and each is the end of one exchange of the list. This is how rule S16 states "
         "it."),
        ("Theorem 29", ["more_exchanges_never_widen"],
         "If every exchange of one list is also in a second list, the interval of the second "
         "list lies inside the interval of the first."),
        ("Theorem 29, both ways", ["same_exchanges_same_interval"],
         "Two lists with the same exchanges give the same interval. The order of the list "
         "does not matter, and an exchange that is listed twice changes nothing."),
        ("Theorem 30", ["written_row_covers_interval", "written_fine_row_covers_interval"],
         "On the leader's timeline, the interval of a row runs from the device time "
         "plus `LO` to the device time plus `HI`. The written leader time lies between "
         "these two ends, and the written gap, less the own figure, reaches both. With "
         "the midpoint, the gap is no larger than this requires, apart from rounding "
         "up."),
        ("Theorem 31", ["no_smaller_gap_covers", "fine_gap_is_not_smaller"],
         "For any leader time, an amount that reaches from it to both ends is at least "
         "the gap written with the midpoint, less the own figure. A finer estimate "
         "therefore never gives a smaller gap than the midpoint."),
        ("Theorem 32", ["first_look_is_not_contradicted"],
         "A row is computed from some exchanges, and again from those exchanges and "
         "more, both times with the midpoint and with the same device time, own figure "
         "and allowance. If both rows are written, the later leader time lies within the "
         "earlier gap, less the own figure, and the later gap is not larger. The later "
         "row may also be "
         "`unknown`, because more exchanges can reveal a contradiction."),
    ]),
    ("MutualSyncLimits.lean", "the limits of rule S15, and the row as a program writes it", [
        ("", ["allOk_mem", "allOk_of_mem", "limitsOk_spec", "limitsOk_iff"],
         "The limits of rule S15, as plain statements. The check of a program passes "
         "exactly if every value is inside them."),
        ("", ["allOk_same"],
         "Two lists with the same exchanges pass the check of the limits together or not at "
         "all."),
        ("", ["ends_stay_small"],
         "Inside the limits, both ends of one exchange are smaller than 2^53 in "
         "absolute value."),
        ("Theorem 33", ["interval_stays_small", "numbers_stay_small"],
         "Inside the limits, and for a list of exchanges of any length, both ends of "
         "the interval, the leader time and the gap are smaller than 2^54 in absolute "
         "value. A signed 64-bit number holds values up to 2^63 - 1."),
        ("Theorem 34", ["program_row_is_honest", "leader_row_is_honest"],
         "Under conditions A1 to A5, whatever a program writes for a row of a follower "
         "satisfies the promise, with the midpoint or with a finer estimate, and a row "
         "marked `inside` has a gap within the bar. For a row of the leader, the same "
         "follows from condition A5 alone: the device time is written as the leader "
         "time and the own figure as the gap."),
        ("", ["followerRow_is_writeRow", "followerRow_none_eq", "middle_row_is_writeRow",
              "fine_row_is_writeRowFine"],
         "How the row of a program relates to the rows of part 2. Inside the limits "
         "and without a finer estimate, a program writes the row of part 2, and it "
         "never states that a finer estimate was used. A row that a program wrote with "
         "the midpoint is the row of part 2, even if a finer estimate was supplied and "
         "discarded. A row that it wrote with a finer estimate is the row of rule S18 "
         "for that estimate. The theorems of the other parts therefore apply to what a "
         "program writes."),
        ("", ["program_row_covers_interval"],
         "What a program writes covers the interval of the row, both with the midpoint "
         "and with a finer estimate: the leader time lies between the device time plus "
         "`LO` and the device time plus `HI`, and the gap, less the own figure, "
         "reaches both."),
        ("Theorem 29, for the row of a program", ["same_exchanges_same_program_row"],
         "Two lists with the same exchanges give the same row: the same leader time, "
         "gap and mark, the same choice between the midpoint and the finer estimate, "
         "or `unknown` both times. The order of the list does not matter, and an "
         "exchange that is listed twice changes nothing."),
        ("Theorem 32, for a program", ["program_first_look_is_not_contradicted"],
         "A program computes a row from some exchanges, and later from a list that "
         "contains those exchanges, each with the same four stamps, and more. The "
         "device time, the own figure and the allowance are the same both times. Each "
         "time the midpoint or a finer estimate may be used. If both rows are written, "
         "the later leader time lies within the gap of the first look, less the own "
         "figure. The later row may also be `unknown`."),
        ("", ["written_row_has_allowance_in_limits"],
         "A row that is written has an allowance from 0 to 1000."),
        ("", ["honestIn_widen", "allHonest_widen", "below_three", "above_three",
              "window_exists"],
         "The theorems of part 2 name a window of time that contains the row and its "
         "exchanges. A list of exchanges is finite, so such a window always exists. "
         "These are the steps that prove it."),
        ("", ["promise_in_a_window"],
         "A step to Theorem 35: the promise with a window of time named, and with the "
         "conditions on the two clock figures written out."),
        ("Theorem 35", ["promise_end_to_end"],
         "The promise from end to end, for a row of a follower. The theorem assumes "
         "two clocks that keep their clock figures at all times and are read in whole "
         "nanoseconds, an allowance that is the sum of the two figures plus 2, stamps "
         "that were read on the safe side and belong together, and a device time that "
         "is correct to within its own figure. Whatever a program then writes for the "
         "row satisfies the promise, and is within the bar if it is marked `inside`. "
         "Nothing else is assumed: no drift rule, no limits, no window of time."),
        ("", ["allHonest_held"],
         "Stamps that satisfy conditions A2 and A4 still satisfy them when each clock "
         "is treated as standing still outside a stretch of time that contains all "
         "their instants."),
        ("Theorem 36", ["promise_during_a_session"],
         "Theorem 35 for clocks that keep their figures during the session only, which "
         "is what rule S13 requires. The instant of the row and all four instants of "
         "every exchange lie in the session. Nothing is assumed about either clock "
         "before the session or after it."),
        ("Theorem 37", ["program_row_never_unknown_while_honest", "never_unknown_end_to_end"],
         "Promise P4 for the row of a program. With at least one exchange, every value "
         "inside the limits of rule S15, and conditions A1 to A5 satisfied, a program "
         "writes a row. The mark `unknown` for such a row therefore means that a "
         "condition was violated. The second statement says the same under the "
         "conditions of Theorem 35."),
        ("", ["writeRow_mark", "writeRowFine_mark"],
         "A row of part 2 is marked `inside` exactly if its gap is not larger than the bar."),
        ("Theorem 38", ["mark_is_gap_against_bar", "leader_mark_is_gap_against_bar",
                        "any_row_mark"],
         "The mark is exact. A row that a program writes, for a follower or for the leader, "
         "is marked `inside` exactly if its gap is not larger than the bar (rule S19). The "
         "third statement says it for the whole rule."),
        ("", ["large_bar_marks_inside"],
         "With a bar of 2^54 or more, every row that is written is marked `inside`. A "
         "program whose numbers hold 64 bits can therefore treat a larger bar as 2^54."),
        ("", ["unmeasured_instant_is_unknown", "no_own_figure_is_unknown", "any_follower_row",
              "any_leader_row"],
         "The four cases of the whole rule. A row of a stream whose instant is `arrival` or "
         "`packet` is `unknown` (rule S3). A row without an own figure is `unknown` "
         "(rule S6). Any other row of a follower is what the arithmetic writes, and any "
         "other row of the leader is the leader's row of rule S17."),
        ("Theorem 39", ["any_row_spec", "any_follower_row_is_honest",
                        "any_leader_row_is_honest"],
         "The whole rule. A program writes a row exactly if the instant of the row's "
         "stream is a measured one, the row has an own figure, and the arithmetic "
         "writes a row for it. Under the conditions of Theorem 35, whatever the whole "
         "rule writes for a row of a follower satisfies the promise. Whatever it "
         "writes for a row of the leader satisfies the promise under condition A5 "
         "alone."),
        ("", ["example_exchange_is_honest"],
         "The conditions of Theorem 35 can all hold at once: the stamps of an exchange "
         "between the two example clocks of part 4 satisfy conditions A2 and A4. The "
         "examples next to it compute two rows and compare them with what the leader's "
         "clock really showed."),
        ("", ["switched_on_keeps_its_figure", "switched_on_is_not_ideal"],
         "An example for Theorem 36: a clock that was set to a new value at the start "
         "of the session. It ran backwards at that instant, so Theorem 35 does not "
         "apply to it. From then on it keeps its figure, which is all that Theorem 36 "
         "requires."),
    ]),
]


def statements(path):
    """Every theorem of a file, with the line of its statement."""
    found = {}
    with open(path, encoding="utf-8") as fh:
        for number, text in enumerate(fh, 1):
            m = re.match(r"theorem\s+([A-Za-z0-9_.']+)", text)
            if m:
                if m.group(1) in found:
                    raise SystemExit(f"{path}: {m.group(1)} is stated twice")
                found[m.group(1)] = number
    return found


def render():
    out, count, problems = [BEGIN, ""], 0, []
    for file_name, about, entries in LIST:
        lines = statements(os.path.join(HERE, file_name))
        listed = [n for _, names, _ in entries for n in names]
        for n in listed:
            if n not in lines:
                problems.append(f"{file_name}: the list names {n}, which is not in the file")
        for n in lines:
            if listed.count(n) != 1:
                problems.append(f"{file_name}: {n} occurs {listed.count(n)} times in the list")
        out.append(f"### `{file_name}`: {about}")
        out.append("")
        for label, names, sentence in entries:
            where = ", ".join(f"`{n}` ({lines.get(n, '?')})" for n in names)
            head = f"**{label}** " if label else ""
            out.append(f"- {head}{where}: {sentence}")
            count += len(names)
        out.append("")
    out.append(END)
    return "\n".join(out), count, problems


def main(argv):
    text, count, problems = render()
    if len(argv) == 1:
        print(text)
        return 1 if problems else 0
    if argv[1:] not in (["check"], ["write"]):
        print(__doc__)
        return 2
    with open(os.path.join(HERE, "README.md"), encoding="utf-8") as fh:
        readme = fh.read()
    if readme.count(BEGIN) != 1 or readme.count(END) != 1:
        problems.append("README.md: the two marks around the list do not each occur exactly once")
    elif argv[1] == "write" and not problems:
        with open(os.path.join(HERE, "README.md"), "w", encoding="utf-8") as fh:
            fh.write(readme[:readme.index(BEGIN)] + text + readme[readme.index(END) + len(END):])
    else:
        held = readme[readme.index(BEGIN):readme.index(END) + len(END)]
        if held != text:
            problems.append("README.md: the list differs from what this program prints "
                            "(a line number or a sentence has changed)")
    for p in problems:
        print("PROBLEM:", p)
    if not problems:
        print(f"README.md lists all {count} theorems of the {len(LIST)} proof files, "
              f"each with the line of its statement")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
