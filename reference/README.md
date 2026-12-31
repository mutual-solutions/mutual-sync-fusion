# mutual Sync and mutual Fusion reference package

This package accompanies the standard "mutual Sync and mutual Fusion", version 0.1.
The documents of the standard that are named here, such as `details/time.md`,
are in the folder above this one.

Anyone may use, change and redistribute these files under the MIT licence. Its
text is in the file `LICENSE`.

## What this is

The arithmetic of the standard (`details/time.md`) turns the clock readings of
a few message exchanges into two numbers for every row of data: its time on
the leader's timeline (`leader_ns`), and a bound on the error of that time
(`gap_ns`).

Two short rules, S3 and S6, come before the arithmetic. They state which rows
receive no time on the leader's timeline at all. These two rules and the
arithmetic together are called *the whole rule* here.

This folder contains the whole rule in four forms, and the checks that tie the
four together:

1. as a **proof** (Lean 4): the rule is written as definitions, and the
   promises of the standard are proved about them. The same definitions can be
   run as a program;
2. as a **reference program** (Python), which is short and meant to be read;
3. as a **program for devices** (C99, 64-bit integers only);
4. as **test vectors**: inputs with the results that every program must give.

It also contains one **sample session**: the recordings of two synthetic
devices, the program that converts them into a session file, and a program
that checks such a file against the rules. With this package, anyone can run
the tests of the standard that need no device (T1, T7, T8, T9 and T12).

Nothing in this folder is a measurement, and nothing in it communicates with a
device. All numbers in the examples are synthetic. The folder contains no code
of any product, and no such code is checked here. The package checks the rule
of the standard and three programs that compute it.

## Run everything

    sh check.sh          about one minute
    sh check.sh full     about seven minutes

Both runs take longer on a slow computer.

The script needs `python3`, version 3.9 or later. It also uses `lean`, `cc`
and `cbmc` if it finds them, and prints SKIP for a tool that is missing. It
writes nothing into this folder, and nothing in this folder uses a network.

In the full run on 31 December 2026 (Python 3.9, Lean 4.37.1, Apple clang 17,
CBMC 6.11.0), every check passed, and so it did in the short run with Lean
4.15.0. The output of both is in `results/check.txt`.

## The files

| File | What it is |
|---|---|
| `MutualSyncBound.lean` | Proof, part 1: one exchange, and two taken together. Theorems 1 to 13: the offset lies between the two bounds, for any delays; a receive stamp that is read later only widens the bounds; the bounds of two exchanges may be combined; bounds that cross mean that a condition was violated |
| `MutualSyncRecord.lean` | Proof, part 2: the arithmetic exactly as the standard states it, with whole nanoseconds, rounding, the own figure and any number of exchanges. Theorems 14 to 25 |
| `MutualSyncVectors.lean` | Proof, part 3: all 56 test vectors. Lean computes each result with `anyRow` of part 6, which is the whole rule for a row: S3 and S6, the limits of S15, and the arithmetic of part 2. If one result differed from the list, the file would not compile. Written by `make_vectors.py` |
| `MutualSyncClocks.lean` | Proof, part 4: from clock figures to the drift rule. Two clocks that keep their stated figures, read in whole nanoseconds, satisfy condition A3 with the allowance of rule S13. Theorems 26 and 27. The file also contains the steps to Theorem 36, for clocks that keep their figures during a session only |
| `MutualSyncInterval.lean` | Proof, part 5: the interval of a row, stated without the loop that computes it, as the largest lower end and the smallest upper end. More exchanges never widen it, the order of the list does not matter, the written gap covers it, and no smaller gap would. Theorems 28 to 32 |
| `MutualSyncLimits.lean` | Proof, part 6: the limits of rule S15, and the row as a program writes it (`followerRow`, `leaderRow`, and `anyRow` for the whole rule). Inside the limits no number is large, for any number of exchanges. The file contains the promise from end to end in one statement, also for clocks that keep their figures during the session only, as well as promise P4 and the mark for the row of a program. Theorems 33 to 39 |
| `MutualSyncRun.lean` | Part 7, without a proof. It runs `anyRow` of part 6 as a program that reads one case per line and prints one result per line |
| `theorems.py` | Contains the list of theorems that is given further down in this file, with one sentence for each. `python3 theorems.py check` compares that list with the proof files |
| `mutual_sync.py` | The reference program. `row` is the whole rule for a row of any stream, and `follower_row` and `leader_row` are the arithmetic behind it. `exchanges_of_run` selects the exchanges that count for a row after a restart (rules S2 and S16). The class `Run`, which the converter uses, gives the same rows as `follower_row` and is much faster for many rows |
| `vectors.json` | The 56 test vectors of the standard, with inputs and expected results. Three of them contain runs of the clock: `clock_run` for the row and `exchange_clock_runs` for its exchanges. Two name the `instant` of the row's stream, and two have no own figure, so their `own_ns` is null. Written by `make_vectors.py` |
| `make_vectors.py` | The hand-written list of cases. The program computes the results with `mutual_sync.py` and writes `vectors.json` and `MutualSyncVectors.lean` |
| `mutual_sync.h`, `mutual_sync.c` | The same rule in C, as a device would run it: `mutual_sync_any_row`, which calls `mutual_sync_follower_row` and `mutual_sync_leader_row`. The code checks the limits of rule S15 itself and never overflows a 64-bit number |
| `mutual_sync_cli.c`, `diff_test.py` | Together they run the C version, the Python version and the Lean definitions on the same inputs and compare every result. They also count how many of the inputs lie exactly on a boundary of the rule |
| `mutation_test.py` | Examines whether these tests would detect a fault. It introduces 43 deliberate faults into copies of the C version, one at a time, and looks for a result that differs |
| `cbmc_harness.c` | The harness with which the model checker CBMC examines the C version for every possible input |
| `simulate.py` | Simulates clocks and message delays, with the truth known, and looks for a row that breaks the promise |
| `broken.py` | Violates one condition of the promise at a time in simulated sessions, and counts how often the converter would detect this (rule S21) and what passes undetected |
| `mcap_min.py` | A small writer and reader for MCAP, the open container that a session file uses. It needs only the standard library. The reader also verifies the checksums and the indexes of a file |
| `payload.py` | The messages of a `/data` channel (rule F8): images, video and sound in three public schemas of Foxglove, written as protobuf. It needs only the standard library |
| `make_sample.py` | Writes the device recordings of the synthetic sample session, and the truth about it |
| `calibration.py` | What a calibration must contain (rule F6). The checker and `tools/kit.py` use it. It finds values that are missing or that do not fit the recording |
| `fuse.py` | The converter (rule F11), which creates one session file from device recordings |
| `check_session.py` | Checks a session file against the standard: 23 checks, one more if the file has a `/data` channel, and 2 more if it is given the truth about the session. With the argument `timing` it prints a short report for test T12, from the session record and the logs alone: for each follower and each run the confirmed exchanges, and the smallest, the median and the largest gap that a row with an own figure of 0 would receive. It reads the record and the logs from a session file. It does not yet read the readable files that are stored beside an encrypted session file, and it does not make the comparison that the pass rule of T12 requires |
| `test_fusion.py` | Runs on the sample what tests T7, T8, T9, T11 and T12 can show without a device and without the lock. It tests rule S12, which determines which exchanges count, on fifteen small cases. It sets a clock back and tests whether the converter detects this (S21). It changes device recordings so that rules S3 and S6 apply, and examines what the converter writes. For rule S18 it writes rows with a finer estimate into the session file, and examines what the checker does. It gives the recordings synthetic contents (images, sound, and random bytes in place of video) and reads them back from the session file. It also introduces faults into files on purpose and tests whether the checker detects them |
| `sample/` | The sample itself: `device-recordings/`, `sample-session.mcap`, `truth.json` |
| `check.sh` | Runs all of the above |
| `results/` | Output of the runs of 31 December 2026 |
| `LICENSE` | The MIT licence, which applies to every file of this package |

## What is modelled, and how the proof is tied to the programs

The proof is about definitions written in Lean, whereas a device runs C and
the converter of a session runs Python. Two questions therefore come before
any theorem: which Lean definition stands for which rule of the standard, and
what ties it to the two programs.

| Rule of the standard | In Lean | In Python, `mutual_sync.py` | In C, `mutual_sync.c` |
|---|---|---|---|
| The drift `D(w)`, rule S16 | `driftFor` | `drift` | `mutual_sync_drift`, computed as in Theorem 23 |
| The two ends that one exchange gives, S16 | `Stamps.upperAt`, `Stamps.lowerAt` | `upper_end`, `lower_end` | the loop in `mutual_sync_follower_row` |
| `LO` and `HI`, S16 | `rowInterval`, with its loop `tighten` | `interval` | the loop in `mutual_sync_follower_row` |
| Leader time, gap and mark, S16 and S19 | `writeRow` | `follower_row` | `mutual_sync_follower_row` |
| A finer estimate, S18 | `writeRowFine` | `follower_row` with `fine_offset_ns` | `mutual_sync_follower_row` with `has_fine` |
| The limits, S15 | `limitsOk` | `limits_ok` | the checks at the top of both functions |
| The complete row of a follower: S15, S16 and S18 | `followerRow` | `follower_row` | `mutual_sync_follower_row` |
| A row of the leader, S17 | `leaderRow` | `leader_row` | `mutual_sync_leader_row` |
| Rows that are `unknown` before any arithmetic: a row of a stream whose instant is `arrival` or `packet` (S3), and a row without an own figure (S6) | the first two cases of `anyRow` | `no_limit` | the first two lines of `mutual_sync_any_row` |
| The whole rule for a row of any stream | `anyRow` | `row` | `mutual_sync_any_row` |
| After a restart, only the exchanges of the row's own run count, S2 and S16 | not in Lean, which receives the list after this selection | `exchanges_of_run` | left to the caller |
| Which exchanges are confirmed, S12 | not in Lean | `confirm` in `fuse.py` | not in C |
| Signs of a fault, S21 | not in Lean | `contradiction` and `fall_back` in `mutual_sync.py`, used by `fuse.py` | not in C |

Four things tie the columns together.

1. **The test vectors.** In `MutualSyncVectors.lean`, Lean evaluates `anyRow` on
   all 56 vectors, including those with a value outside the limits. Lean must
   arrive at the listed result, or the file does not compile. Python and C
   must give the same 56 results. Some of the vectors lie exactly on a
   boundary of the rule: a gap equal to the bar and 1 ns above it, a finer
   estimate at each end of the interval and 1 ns outside each end, and two
   ends that meet in one point, lie 1 ns apart or cross by 1 ns. Four concern
   the two rules that come first: an instant of `arrival`, an instant of
   `packet`, and a row without an own figure, once for a follower and once for
   the leader. Sixteen have one value outside the limits, a different one each
   time, and are `unknown` for that reason. Two more show where a value
   outside the limits does not count: an allowance given with a row of the
   leader, which has none, and two stamps in an exchange of another run.
   Vectors 54 to 56 were added after a new implementation of the rule, written
   from the text of the standard alone, had revealed interpretations that no
   vector decided.
2. **Random cases, three ways.** `diff_test.py` generates 200 000 cases and
   passes each one to the Python version, to the C version, and to the Lean
   definitions run as a program (`MutualSyncRun.lean`). The three must print the
   same line for every case. The cases include values at and beyond every
   limit, and lists of up to 61 exchanges at the far corners of the limits.
   Three cases in ten are constructed to lie exactly on a boundary: an
   estimate at an end of the interval or 1 ns outside it, a gap equal to the
   bar or 1 ns above it, two ends that meet or cross by 1 ns. The program
   prints how many cases lie on each boundary, because a boundary that no case
   reaches is not tested, however many cases there are.
3. **Deliberate faults.** `mutation_test.py` examines whether the first two
   would detect a mistake. It changes one small thing in a copy of the C
   version: `<` for `<=`, a limit that is off by one, the wrong one of the
   four stamps, rounding in the other direction, a rule left out. There are 43
   such changes. Every one gives a result that differs from the reference, and
   every one is detected by the 56 vectors alone. This matters because a maker
   who writes a new implementation of the rule has the vectors and nothing
   else.
4. **The model checker.** CBMC examines the C version for every possible input
   with up to three exchanges, and finds no step that overflows. Theorem 33
   adds what CBMC cannot reach: with a longer list no number becomes larger,
   because each end of the interval is the end of one single exchange
   (Theorem 28).

The programs are thus tied to the definitions by tests, not by proof. Nothing
here proves that the C program computes what the Lean definitions compute, for
every input. The 43 faults are the ones that came to mind, and a fault of
another kind may still pass.

## What is proved, in plain words

The proofs assume five conditions (A1 to A5, "The five conditions" in
`details/time.md`): clocks never run backwards; every stamp errs on the safe
side; the two clocks drift apart no faster than the allowance; the four stamps
of an exchange belong together; the device time of a row is correct to within
its own figure.

The third of these, A3, does not have to be taken on trust. Part 4 proves it
from what a maker actually states, one figure for each clock: the clock gains
or loses at most so many parts per million of the true time that passes. If
both clocks keep their figures, and the allowance is the sum of the two
figures plus 2, then A3 holds (Theorem 26), and so does the promise
(Theorem 27). The same file shows that such clocks exist and that they really
drift apart: a clock that gains 20 parts per million and one that loses
20 parts per million give the allowance of 42 that the worked example uses.

If the five conditions hold, then for every row that the arithmetic does not
mark `unknown`:

- the leader's clock, at the instant of the row, showed a value within
  `gap_ns` of `leader_ns` (Theorem 17);
- a row marked `inside` is within the bar (Theorem 18);
- two rows of the same instant differ by at most the sum of their gaps, and
  the time between any two rows is known to within that sum
  (Theorems 20 and 21).

Conversely, with at least one exchange, and with all five conditions
satisfied, the arithmetic writes a row (Theorem 19). A program also checks the
limits of rule S15, so for a program the statement has one further condition:
every value is inside the limits. The row is then never `unknown`, and
`unknown` on such a row means that one of the five conditions was violated
(Theorem 37).

Theorem 35 gives the first two of the three points above in one statement
about the row that a program writes for a follower: with the limits, with the
midpoint or a finer estimate, and with the two clock figures in place of A3.
Theorem 36 states the same for clocks that keep their figures during the
session only, which is all that rule S13 requires of a clock. Nothing is
assumed about the time before the session, when a clock may have been set to a
new value.

A row of the leader needs no arithmetic: the device time is written as the
leader time and the own figure as the gap. For such a row the promise is
therefore condition A5 itself (Theorem 34, second statement).

Theorem 39 is about the whole rule. A row is written if and only if the
instant of its stream is a measured one, the row has an own figure, and the
arithmetic writes a row for it. Whatever the whole rule writes is honest, for
a follower and for the leader.

Some facts need none of the five conditions, because they concern the
arithmetic alone:

- rows of one stream keep their order on the leader's timeline (Theorem 25);
- the interval of a row runs from the largest lower end to the smallest upper
  end, as rule S16 states, and more exchanges never widen it
  (Theorems 28 and 29). Two lists with the same exchanges give the same row,
  whatever their order, and an exchange that is listed twice changes nothing
  (Theorem 29 for the row of a program);
- the written leader time lies inside the interval, moved onto the leader's
  timeline: between the device time plus `LO` and the device time plus `HI`.
  The written gap, less the own figure, reaches both ends, and no smaller
  amount would do so. A finer estimate moves the leader time, and it never
  gives a smaller gap than the midpoint (Theorems 30 and 31);
- later exchanges do not overturn a first look. A device may compute a row
  from the exchanges it has seen so far. Later the row is computed again from
  a list that contains those exchanges, each with the same four stamps, and
  further ones. The device time, the own figure and the allowance are the same
  both times. If a row is written both times, the new leader time lies within
  the old gap, less the own figure. With the midpoint, the new gap is also not
  larger (Theorem 32). The theorem leaves three things open. The later row may
  be `unknown`, because more exchanges can reveal a contradiction. The theorem
  says nothing about an exchange of the first look that is left out later,
  for example because it was not confirmed (rule S12), and nothing if the
  allowance or the own figure has changed in between;
- the mark is exact: a row that is written, for a follower or for the leader,
  is marked `inside` if and only if its gap is not larger than the bar
  (Theorem 38);
- inside the limits of rule S15 the numbers stay small, for any number of
  exchanges. The large product of the drift fits into a 64-bit number
  (Theorem 24), and it need not be formed at all (Theorem 23). Neither end of
  the interval, no leader time and no gap reaches 2^54 (Theorem 33), whereas a
  signed 64-bit number holds values up to 2^63 - 1. That every single step of
  the C program fits is shown by CBMC, with up to three exchanges.

Lean accepts all seven files with no warning and no `sorry`; a `sorry` would
stand for a missing part of a proof. Lean prints 121 lines, one for each of
the 121 theorems. Each line names the axioms, the basic rules of logic that
the theorem rests on: the usual three of Lean's core library, or fewer. The
numbered theorems, 1 to 39, are among the 121, and some of them are stated in
two or three parts. The others are intermediate steps, and examples which show
that the conditions of a theorem can all hold at once.

## The theorems, one sentence each

The number in brackets is the line of the statement in its file. Read a
statement, not its proof: the statement says what is claimed and under which
conditions, and Lean has checked the rest. `python3 theorems.py check`
compares this list with the files, and `check.sh` runs it.

<!-- theorems: begin -->

### `MutualSyncBound.lean`: one exchange, and two taken together

- `safe_side_stamps` (126): A send stamp read no later than the message leaves, and a receive stamp read no earlier than it arrives, are in the correct order, whatever the software did in between. This is why condition A2 is called the safe side.
- `width_is_round_trip` (132): The width of the interval is the round trip measured on the follower's clock, less the time for which the leader held the question.
- **Theorem 1** `upper_end` (139): When the question was stamped as sent, the leader's clock was ahead by at most `hi`.
- **Theorem 2** `lower_end` (148): When the answer was stamped as received, the leader's clock was ahead by at least `lo`.
- **Theorem 3** `offset_in_interval` (157): At every instant of the window the true offset lies between `lo - D` and `hi + D`.
- **Theorem 4** `leader_time_in_interval` (172): If the follower stamps an event with `x`, the leader's clock showed a value between `x + lo - D` and `x + hi + D` at that instant.
- **Theorem 5** `gap_is_honest` (186): With the midpoint as the estimate, and half the width plus the drift as the gap, the true offset differs from the estimate by at most the gap.
- **Theorem 5, as written** `written_gap_is_honest` (200): The same for whole numbers, with the midpoint rounded down and half the width rounded up.
- **Theorem 6** `inside_mark_sound` (218): If a row is marked inside the bar, its estimate is within the bar of the true offset, however long the messages travelled.
- **Theorem 7** `gap_for_any_estimate` (235): For any other estimate inside the interval, the true offset differs from the estimate by at most the distance from the estimate to the farther end.
- **Theorem 8** `estimate_outside_is_wrong` (249): An estimate outside the interval is not the true offset.
- **Theorem 9** `any_delay` (263): For any two message delays that are not negative, the offset is at most `hi` when the question is sent and at least `lo` when the answer is received. The delays need not be equal.
- **Theorem 10** `late_answer_only_widens` (278), `late_question_only_widens` (287): With the other three stamps unchanged, an answer or a question that arrives later makes the interval wider and never narrower.
- **Theorem 11** `two_exchanges` (296): The intervals of two exchanges both contain the true offset, so the tighter of the two lower ends and the tighter of the two upper ends may be kept.
- **Theorem 12** `disjoint_intervals_impossible` (315): If two intervals do not overlap, one of the conditions A1 to A4 was violated.
- **Theorem 13** `drift_from_rate` (340): If the drift is bounded by a rate, this rate times the time that passes on the follower's clock during the window, plus a constant for the rounding, is a valid `D` for the window.
- `fastLeader_never_backwards` (424), `world2_drift` (429), `world2_honest` (438): An example in which the conditions hold: a leader whose clock gains one unit in every thousand. The examples next to it violate one condition each, and the promise fails.

### `MutualSyncRecord.lean`: the arithmetic of the standard, with its rounding

- `dist_of_le` (72), `dist_of_ge` (76): The distance between two readings of one clock, for each order of the two.
- `driftFor_mono` (86): A longer stretch never gives a smaller drift.
- `drift_step` (99): Between two instants of the window, the offset changes by at most `D(w)`, where `w` is the time that passed on the follower's clock.
- **Theorem 14** `upper_at_row` (122): At the instant of the event the true offset is at most the upper end that one exchange gives.
- **Theorem 15** `lower_at_row` (150): At the instant of the event the true offset is at least the lower end that one exchange gives.
- `tighten_sound` (202): Going through the list and keeping the tightest ends keeps the true offset between them.
- **Theorem 16** `row_interval_sound` (234): With any number of exchanges, before and after the row, the true offset at the event lies between `LO` and `HI`.
- **Theorem 17** `written_row_is_honest` (279): What the leader's clock showed at the instant of the event differs from the written leader time by at most the written gap, with the rounding and the own figure included. This is promise P1.
- **Theorem 18** `inside_row_is_within_bar` (307): A row marked `inside` is within the bar. This is promise P2.
- **Theorem 19** `never_unknown_while_honest` (335): With at least one exchange, and with conditions A1 to A5 satisfied, the arithmetic writes a row. The mark `unknown` for a list that is not empty therefore means that a condition was violated. This is promise P4 for the arithmetic. Theorem 37 states it for the row of a program, to which the limits of rule S15 also apply.
- **Theorem 20** `same_instant_rows_agree` (359): Two rows of the same instant differ by at most the sum of their gaps. This is the first half of promise P3.
- **Theorem 21** `difference_of_rows` (369): The time between two events on the leader's clock differs from the difference of the two written leader times by at most the sum of the two gaps. This is the second half of P3.
- **Theorem 22** `written_fine_row_is_honest` (393): A row with the estimate of a finer method satisfies the promise too (rule S18).
- **Theorem 23** `driftFor_split` (429): The drift can be computed without the large product, with the same result.
- **Theorem 24** `product_fits` (448): Inside the limits the product of the allowance and the stretch is below 2^63.
- `dist_shift` (468), `driftFor_shift` (475), `upperAt_shift` (485), `lowerAt_shift` (495), `tighten_shift` (504), `rowInterval_shift` (536): From one row to a later one, both ends of the interval fall by at most the time between the two rows. These are the steps to Theorem 25.
- **Theorem 25** `rows_keep_order` (555): Of two rows that are computed from the same exchanges, with the same own figure and with the midpoint, the one with the later device time never gets an earlier leader time. None of the five conditions is needed. This is promise P5.
- `world2_drift_ppm` (610), `follower_never_backwards` (615), `world2_all_honest` (620): The conditions of this part can all hold at once: the example of part 1 satisfies them.

### `MutualSyncClocks.lean`: from clock figures to the drift rule

- `shown_never_backwards` (99): If a clock never runs backwards, its readings in whole nanoseconds never run backwards either. This is condition A1.
- `scale_bound` (107), `floor_gap` (116), `whole_step` (124), `drift_core` (132): The steps to Theorem 26, for plain numbers. Dropping the fractions of four readings alters the change of the offset by less than 2 ns. The stretch of time is measured on the follower's own clock, which itself runs at a slightly wrong rate. Adding 2 parts per million compensates for this.
- **Theorem 26** `drift_from_clock_figures` (174): Two clocks that keep their clock figures `PL` and `PF`, read in whole nanoseconds, satisfy condition A3 with the allowance `PL + PF + 2`, as long as `PL + PF` is at most 998.
- **Theorem 27** `written_row_is_honest_for_stated_clocks` (191): Theorem 17 with the two clock figures in place of condition A3.
- `figure_nonneg` (94): A clock figure is never negative: no clock is better than exact.
- `ideal_clock_on_any_window` (272): A clock that keeps its figure at all times keeps it on every stretch of time.
- `held_before` (285), `held_after` (289), `held_inside` (296), `shown_held_inside` (304), `held_never_backwards` (311): An aid for the proofs: a clock that is known only from one instant to another is treated as standing still before and after. In between its readings are unchanged, and it never runs backwards.
- `drift_held` (337): Theorem 26 for two clocks that keep their figures on one stretch of time only: on that stretch they satisfy condition A3 with the allowance `PL + PF + 2`. This is the step to Theorem 36.
- `gaining_is_ideal` (216), `losing_is_ideal` (228), `example_allowance_42` (242), `example_clocks_move_apart` (250): Such clocks exist. One that gains 20 parts per million and one that loses 20 parts per million give the allowance 42 of the worked example, and after one second they are 40 000 ns apart.

### `MutualSyncInterval.lean`: what the interval of a row is, stated without the loop

- `tighten_cons` (49), `tighten_lower` (57), `tighten_upper` (95): What the loop returns: each end is the tightest of the ends that the loop has seen, and is itself one of them.
- **Theorem 28** `interval_is_max_and_min` (136): `LO` is the largest lower end of the list and `HI` the smallest upper end, and each is the end of one exchange of the list. This is how rule S16 states it.
- **Theorem 29** `more_exchanges_never_widen` (173): If every exchange of one list is also in a second list, the interval of the second list lies inside the interval of the first.
- **Theorem 29, both ways** `same_exchanges_same_interval` (190): Two lists with the same exchanges give the same interval. The order of the list does not matter, and an exchange that is listed twice changes nothing.
- **Theorem 30** `written_row_covers_interval` (229), `written_fine_row_covers_interval` (254): On the leader's timeline, the interval of a row runs from the device time plus `LO` to the device time plus `HI`. The written leader time lies between these two ends, and the written gap, less the own figure, reaches both. With the midpoint, the gap is no larger than this requires, apart from rounding up.
- **Theorem 31** `no_smaller_gap_covers` (278), `fine_gap_is_not_smaller` (296): For any leader time, an amount that reaches from it to both ends is at least the gap written with the midpoint, less the own figure. A finer estimate therefore never gives a smaller gap than the midpoint.
- **Theorem 32** `first_look_is_not_contradicted` (318): A row is computed from some exchanges, and again from those exchanges and more, both times with the midpoint and with the same device time, own figure and allowance. If both rows are written, the later leader time lies within the earlier gap, less the own figure, and the later gap is not larger. The later row may also be `unknown`, because more exchanges can reveal a contradiction.

### `MutualSyncLimits.lean`: the limits of rule S15, and the row as a program writes it

- `allOk_mem` (155), `allOk_of_mem` (178), `limitsOk_spec` (169), `limitsOk_iff` (191): The limits of rule S15, as plain statements. The check of a program passes exactly if every value is inside them.
- `allOk_same` (205): Two lists with the same exchanges pass the check of the limits together or not at all.
- `ends_stay_small` (222): Inside the limits, both ends of one exchange are smaller than 2^53 in absolute value.
- **Theorem 33** `interval_stays_small` (245), `numbers_stay_small` (261): Inside the limits, and for a list of exchanges of any length, both ends of the interval, the leader time and the gap are smaller than 2^54 in absolute value. A signed 64-bit number holds values up to 2^63 - 1.
- **Theorem 34** `program_row_is_honest` (326), `leader_row_is_honest` (407): Under conditions A1 to A5, whatever a program writes for a row of a follower satisfies the promise, with the midpoint or with a finer estimate, and a row marked `inside` has a gap within the bar. For a row of the leader, the same follows from condition A5 alone: the device time is written as the leader time and the own figure as the gap.
- `followerRow_is_writeRow` (431), `followerRow_none_eq` (447), `middle_row_is_writeRow` (459), `fine_row_is_writeRowFine` (488): How the row of a program relates to the rows of part 2. Inside the limits and without a finer estimate, a program writes the row of part 2, and it never states that a finer estimate was used. A row that a program wrote with the midpoint is the row of part 2, even if a finer estimate was supplied and discarded. A row that it wrote with a finer estimate is the row of rule S18 for that estimate. The theorems of the other parts therefore apply to what a program writes.
- `program_row_covers_interval` (543): What a program writes covers the interval of the row, both with the midpoint and with a finer estimate: the leader time lies between the device time plus `LO` and the device time plus `HI`, and the gap, less the own figure, reaches both.
- **Theorem 29, for the row of a program** `same_exchanges_same_program_row` (524): Two lists with the same exchanges give the same row: the same leader time, gap and mark, the same choice between the midpoint and the finer estimate, or `unknown` both times. The order of the list does not matter, and an exchange that is listed twice changes nothing.
- **Theorem 32, for a program** `program_first_look_is_not_contradicted` (619): A program computes a row from some exchanges, and later from a list that contains those exchanges, each with the same four stamps, and more. The device time, the own figure and the allowance are the same both times. Each time the midpoint or a finer estimate may be used. If both rows are written, the later leader time lies within the gap of the first look, less the own figure. The later row may also be `unknown`.
- `written_row_has_allowance_in_limits` (633): A row that is written has an allowance from 0 to 1000.
- `honestIn_widen` (647), `allHonest_widen` (652), `below_three` (665), `above_three` (678), `window_exists` (694): The theorems of part 2 name a window of time that contains the row and its exchanges. A list of exchanges is finite, so such a window always exists. These are the steps that prove it.
- `promise_in_a_window` (715): A step to Theorem 35: the promise with a window of time named, and with the conditions on the two clock figures written out.
- **Theorem 35** `promise_end_to_end` (751): The promise from end to end, for a row of a follower. The theorem assumes two clocks that keep their clock figures at all times and are read in whole nanoseconds, an allowance that is the sum of the two figures plus 2, stamps that were read on the safe side and belong together, and a device time that is correct to within its own figure. Whatever a program then writes for the row satisfies the promise, and is within the bar if it is marked `inside`. Nothing else is assumed: no drift rule, no limits, no window of time.
- `allHonest_held` (773): Stamps that satisfy conditions A2 and A4 still satisfy them when each clock is treated as standing still outside a stretch of time that contains all their instants.
- **Theorem 36** `promise_during_a_session` (807): Theorem 35 for clocks that keep their figures during the session only, which is what rule S13 requires. The instant of the row and all four instants of every exchange lie in the session. Nothing is assumed about either clock before the session or after it.
- **Theorem 37** `program_row_never_unknown_while_honest` (842), `never_unknown_end_to_end` (870): Promise P4 for the row of a program. With at least one exchange, every value inside the limits of rule S15, and conditions A1 to A5 satisfied, a program writes a row. The mark `unknown` for such a row therefore means that a condition was violated. The second statement says the same under the conditions of Theorem 35.
- `writeRow_mark` (888), `writeRowFine_mark` (906): A row of part 2 is marked `inside` exactly if its gap is not larger than the bar.
- **Theorem 38** `mark_is_gap_against_bar` (929), `leader_mark_is_gap_against_bar` (951), `any_row_mark` (1034): The mark is exact. A row that a program writes, for a follower or for the leader, is marked `inside` exactly if its gap is not larger than the bar (rule S19). The third statement says it for the whole rule.
- `large_bar_marks_inside` (943): With a bar of 2^54 or more, every row that is written is marked `inside`. A program whose numbers hold 64 bits can therefore treat a larger bar as 2^54.
- `unmeasured_instant_is_unknown` (968), `no_own_figure_is_unknown` (973), `any_follower_row` (978), `any_leader_row` (982): The four cases of the whole rule. A row of a stream whose instant is `arrival` or `packet` is `unknown` (rule S3). A row without an own figure is `unknown` (rule S6). Any other row of a follower is what the arithmetic writes, and any other row of the leader is the leader's row of rule S17.
- **Theorem 39** `any_row_spec` (1007), `any_follower_row_is_honest` (1046), `any_leader_row_is_honest` (1065): The whole rule. A program writes a row exactly if the instant of the row's stream is a measured one, the row has an own figure, and the arithmetic writes a row for it. Under the conditions of Theorem 35, whatever the whole rule writes for a row of a follower satisfies the promise. Whatever it writes for a row of the leader satisfies the promise under condition A5 alone.
- `example_exchange_is_honest` (1097): The conditions of Theorem 35 can all hold at once: the stamps of an exchange between the two example clocks of part 4 satisfy conditions A2 and A4. The examples next to it compute two rows and compare them with what the leader's clock really showed.
- `switched_on_keeps_its_figure` (1147), `switched_on_is_not_ideal` (1163): An example for Theorem 36: a clock that was set to a new value at the start of the session. It ran backwards at that instant, so Theorem 35 does not apply to it. From then on it keeps its figure, which is all that Theorem 36 requires.

<!-- theorems: end -->

## The conditions, by name

- **A1.** Neither clock runs backwards. In Lean: `NeverBackwards`.
- **A2.** Every stamp errs on the safe side: a send stamp is read no later
  than the message leaves, and a receive stamp no earlier than it arrives. In
  Lean: the two conditions about order in `Honest`.
- **A3.** The offset between the two clocks changes by at most `D(w)` while
  `w` passes on the follower's clock. In Lean: `DriftPpm`. Theorem 26 derives
  it from the two clock figures, so Theorems 27, 35, 36 and 39 do not assume
  it.
- **A4.** The four stamps of an exchange belong to one exchange between these
  two clocks. In Lean: the four conditions in `Honest` that state from which
  clock each stamp was read, and at which instant.
- **A5.** The device time of a row is within its own figure of what the
  follower's clock showed at the instant of the event. In Lean: the two
  conditions `hx1` and `hx2` of Theorem 17.
- **The clock of part 4.** An ideal clock never runs backwards, and between
  any two instants it advances by the true time that passed, to within its
  clock figure in parts per million. A device reads it in whole nanoseconds
  and drops the fraction. In Lean: `IdealClock` and `shown`. `IdealClockOn`,
  which Theorem 36 uses, requires the same from one instant to another only.
  The two clock figures together are at most 998. Theorems 35 and 36 do not
  have to require this, because a row with an allowance larger than 1000 is
  never written.
- **The limits of rule S15.** A program checks them and writes `unknown`
  outside them, and `followerRow` does the same. The promise (Theorems 34, 35,
  36 and 39) is about rows that are written. Such a row has passed the check,
  so the promise needs no condition on the limits. Other theorems do have the
  limits as an explicit condition: that the product fits (Theorem 24),
  that the two ends stay small (Theorem 33, first part), that a row is written
  at all (Theorem 37), and that the row of a program is the row of part 2
  (`followerRow_is_writeRow`).

Nothing is assumed about the delays of the messages, which need not be equal
and need not be short (Theorem 9). Nothing is assumed about the time of day
either.

## What the checks found along the way

- **A statement that looked true and is not:** "The gap of a row of a follower
  is at least 2 ns." CBMC found stamps that give an interval of width zero. No
  real exchange produces them, but the arithmetic allows them. The standard
  does not rely on this statement. `cbmc_harness.c` contains a note on it.
- **The two additions are needed.** A drift rule without the added 2 parts per
  million, and with 1 ns in place of 2 ns, looks just as reasonable. In
  `simulate.py` it was violated 69 189 times in 1.2 million pairs of instants.
  The rule of the standard was never violated, and Theorem 26 proves that it
  cannot be.
- **Two rules were in the text but in no program.** Rule S3 states that a row
  of a stream whose instant is `arrival` or `packet` is always `unknown`, and
  rule S6 states the same for a row without an own figure. A second reading of
  this package found that no definition and no program applied either rule:
  the converter gave such rows a leader time, and the checker of session files
  accepted them. Now `row` in Python, `mutual_sync_any_row` in C and `anyRow` in Lean
  are the whole rule. The vectors contain a case of each rule, and Theorem 39
  states what the whole rule writes.
- **The checker skipped the limits for one kind of row.** For a row that names
  a finer estimate, the checker of session files compared the row with its
  interval but did not check the limits of rule S15. It now computes every row
  again with the whole rule.
- **Tests that could not detect a fault.** The random cases of the three-way
  test never lay exactly on a boundary: a finer estimate at an end of
  the interval or two ends that meet in one point. A second reader introduced
  five small faults into the C version, one at a time, and ran the 36 vectors
  and the 200 000 random cases of that day. Four of the faults passed
  everything, and the fifth was detected by one single vector. There are now
  vectors on every boundary, three random cases in ten are constructed to lie
  on one, and `mutation_test.py` tries 43 faults. Each is detected, and each
  by the vectors alone.

## What is not proved

- That a real clock keeps its stated figure, and that it behaves like the
  clock of part 4, a smooth clock read in whole nanoseconds. A clock that
  moves in larger steps is handled by rules S2, S4 and S10 of the standard, by
  an argument in words. `simulate.py` tests the drift rule on simulated
  clocks: in 1.2 million pairs of instants it was never violated. The
  simulated clocks have figures from 0 to 400, so two together reach 800.
  Between 800 and the limit of 998 there is the proof alone.
- Anything about a clock that does not keep its figure for a part of the
  session. Theorem 36 requires both clocks to keep their figures from the
  first instant that counts to the last: the instant of the row and all four
  instants of each of its exchanges. A clock that starts anew in the
  middle begins a new run (rule S2), and the theorem then applies to one run
  at a time.
- The simulation never offers a finer estimate, so it says nothing about
  rule S18. The proofs (Theorems 22, 30, 31 and 34), the vectors and the
  three-way test do.
- That confirming an exchange by two random numbers (rule S12) gives A4, and
  the order of stamps that A2 requires. The standard argues this in words.
- Anything about a real device: its clock, its radio, where its program reads
  the stamps, how good its own figures are. Only the tests T2 to T5 of the
  standard can show this.
- That the C program computes what the proof is about. The tie is by test, as
  the section on what is modelled states: all 56 vectors by Lean, Python and
  C, 200 000 random cases through all three, and 43 deliberate faults that the
  tests detect. CBMC proves that the C program is free of overflow, division
  by zero and reads outside its inputs, for up to three exchanges. It does not
  prove that the results of the program are right.
- That the Python converter and the checker of session files are right. For
  the rows of a follower they use the class `Run` of `mutual_sync.py`, a faster
  form of `follower_row`, and for the rows of the leader `leader_row`. The
  vectors run through both forms, and `test_fusion.py` compares them on a
  large number of synthetic cases. The tests of the sample session run the two
  programs on one synthetic session and on changed copies of it. No proof is
  about them.
- The reading of a line and the printing of a result in `MutualSyncRun.lean`. An
  error there would appear as a difference in the test.

## The sample session

The session lasts 30 seconds. A head camera leads, and a device on the left
hand follows. Both are synthetic, and so is every value: the clocks follow a
formula, the sensor readings follow a pattern, and there is no image at all.
Several things go wrong on purpose, so that every mark and every counter of
the standard appears once.

| When | What happens | What the session file shows |
|---|---|---|
| all the time | an exchange every half second | 58 exchanges in the follower's log |
| 3.0 s | the hand camera loses three images, at a moment when the exchanges work | `seq` skips three values, and the session record counts 3 lost rows |
| 6 to 8 s | the leader receives the messages of the follower, but its own answers are lost | 4 exchanges that only one side completed: not confirmed |
| 8 to 22 s | the radio is blocked | no exchanges. The gaps grow, and in the middle of this interval rows are marked `outside`. No row is lost, because a synchronisation fault never stops a recording (rule S14) |
| 24.25 s | a third device forges an answer | the two logs disagree: not confirmed |
| 25.0 s | the hand device restarts | its clock starts anew: `clock_run` is 1 from here on, and rows are computed from exchanges of run 1 only |
| 28.0 s | it restarts again, and its radio stays silent | `clock_run` is 2. This run has no confirmed exchange, so its rows are marked `unknown` |

Of the 58 exchanges, 22 are confirmed. Of the 3806 rows of the follower, 3302
are `inside`, 283 are `outside` and 221 are `unknown`. All 4800 rows of the
leader are `inside`.

`sample/truth.json` contains what no real device knows: what the leader's
clock showed at the true instant of every row. With it the promise of the
standard can be tested on the sample. For all 8385 rows that have a place on
the timeline, the truth lies within the gap, and the smallest margin is
8033 ns.

Four things in the sample may surprise a careful reader. None of them is a
fault.

- The two image files of the head camera, `image_left.jsonl` and
  `image_right.jsonl`, have the same size and the same SHA-256, because they
  contain the same rows: one trigger starts both cameras, so every pair has
  the same `seq`, the same device time and the same exposure. The entry of
  each stream names the other under `same_trigger` (rule F5). With images in
  them, the files would differ.
- `encoding` is `null` for the three image streams. The sample contains the
  rows of its images and no images, so there is nothing to name. A file with
  images names their encoding (rule F10).
- Rule S20 says that a follower should begin its exchanges before the first
  row and continue until after the last. The sample does not do this. In the
  first two runs of the hand device the first rows come 0.24 and 0.34 seconds
  before the first confirmed exchange, and the last rows a quarter of a second
  after the last one. A device that has just started behaves in this way.
  These rows still receive their bounds from the neighbouring exchanges, with
  a slightly larger gap. The third run lasts less than two seconds and has no
  confirmed exchange at all, so its rows are `unknown`.
- The longest interval without a confirmed exchange is 16.5 seconds, more than
  the 10 seconds of rule S20. It covers the two seconds in which the answers
  are lost and the 14 seconds in which the radio is blocked, both on purpose.

Two further numbers show the purpose of rules S12 and S21. A converter that
paired the two logs by the follower's random number alone would accept the
forged answer, and it would give 247 rows a time that is wrong by more than
their gap. If that converter follows S21, it detects that the forged answer
contradicts the true ones. No row then receives such a time, and 3468 rows are
marked `unknown` instead.

To run the steps by hand:

    python3 make_sample.py OUT
    python3 fuse.py OUT/device-recordings OUT/session.mcap
    python3 check_session.py OUT/session.mcap
    python3 check_session.py OUT/session.mcap truth OUT/truth.json
    python3 check_session.py OUT/session.mcap timing

The same programs always write the same bytes. `test_fusion.py` checks that
the files in `sample/` are what the programs write.

**The layout of a device recording.** Rule F11 allows a device to write a
simpler layout of its own if the maker describes it and publishes a converter.
This sample uses such a layout, named `example-device-recording/1`, with one
folder per device:

| File | What it holds |
|---|---|
| `recording.json` | the session name, the device (role, maker, model, serial number, software, clock figure), and one entry for each stream: name, file, kind, instant, own figure, rate, and `same_trigger` for streams that are started by one trigger |
| one `.jsonl` file per stream | one row per line, as JSON: `seq`, `clock_run` if the device can restart, `device_ns`, then the values of the sensor. There is no leader time, because a device does not know it. A row whose time was filled in has `filled: true`, and `own_ns: null` if the device cannot bound the error of that time (rule S6). The sample has no such row, but the tests create one |
| one data file for each stream with images, video or sound | the contents of its rows, one after another. The entry of the stream names the file as `data`, and its `encoding` states what the bytes are: `jpeg` or `png` for still images, `h264` or `h265` for video, `pcm-s16` for sound. An entry for sound also has `sample_rate_hz` and `channels`. Each row states in `data_at` and `data_bytes` where its content begins and how long it is. The session file has neither, because it contains the contents themselves. The sample has no such file, but the tests create some |
| `sync.jsonl` | the log of exchanges, one row per line (`details/layouts.md`) |
| `calibration.json` | the calibration (rule F6): the intrinsic parameters of every camera, the position and rotation of the other sensors, and the reprojection errors |
| `files.json` | the list of all other files with size and SHA-256 (rule D1) |

**What the sample does not cover.**

- The lock. The sample recordings are unencrypted files. T7 and T9 therefore
  run here without their first step, decrypting the files, T9 runs without its
  second half, the change to an encrypted file, and T10 does not run at all.
- Images and sound. The image rows are there, but the images are not.
  `test_fusion.py` generates synthetic contents and examines the `/data`
  channels of rule F8 that the converter writes for them. In place of video it
  uses random bytes. No program here opens an image or a video, so none can
  determine whether a video follows the rules of its schema. The checker does
  not detect two contents that have been swapped. No file with a `/data`
  channel has been opened with a viewer yet.
- Streams whose instant is `arrival` or `packet`, rows without an own figure,
  and rows with a finer estimate. The sample has none of them.
  `test_fusion.py` creates each of them from the sample and examines what the
  converter and the checker do. For a finer estimate this is the checker
  alone, because the converter here never writes one.
- Long sessions in several parts (rule F12).
- What a person adds afterwards (rule F13), and a copy that is encrypted again
  for a buyer (rule L12). The package has no program for these two. For the
  delivery (rules D1 to D5, D7 and D8) `tools/kit.py receive` is an example.
- A viewer. `sample-session.mcap` was read by the small program in this folder,
  by one more MCAP reader that was written separately, and by the command line
  tool of the MCAP project. It has not yet been opened with a program that
  displays the streams.

## Results of 31 December 2026

| Check | Result |
|---|---|
| Python reference on the vectors | 56 of 56 pass |
| Lean 4.15.0 and Lean 4.37.1 | all seven files accepted, 121 reports for 121 theorems, no warning, no `sorry`. All 56 vectors evaluated |
| The list of theorems in this file | it names all 121, each with the correct line |
| C against Python | 56 vectors and 200 000 random cases: all equal |
| Lean, run as a program, against Python and C | the same 200 056 cases: all equal. The longest list has 61 exchanges. The largest leader time is slightly above 2^53, and below 2^54 as Theorem 33 states |
| How many of the 200 056 cases lie exactly on a boundary | a finer estimate at the lower end of the interval: 8637, and 1 ns below it: 6881. At the upper end: 8145, and 1 ns above it: 6927. A gap equal to the bar: 28 473, and 1 ns above it: 13 244. Two ends that meet in one point: 8722, and two that cross by 1 ns: 4386 |
| Deliberate faults in the C version, 43 of them, each tried on the 56 vectors and 20 000 random cases | all 43 detected, each of them by the 56 vectors alone |
| CBMC, any 64-bit inputs, up to 2 and up to 3 exchanges | 89 checks each, none failed |
| Simulation with the conditions satisfied: 3000 sessions, 1 200 000 rows | 0 rows broke the promise, 0 were `unknown`. The smallest margin was 51 726 ns |
| Simulation with send stamps read late (A2 violated), 400 000 rows | 129 637 rows broke the promise |
| Simulation with clocks faster than stated (A3 violated), 400 000 rows | 16 261 broke it, 370 979 were `unknown` |
| Simulation with stamps of different exchanges mixed (A4 violated), 400 000 rows | 0 broke it, 398 800 were `unknown` |
| Sample session: what T7, T8, T9, T11 and T12 can show without a device and without the lock | all pass. 25 checks on the session file, two of them against the truth: the promise held for 8385 of 8385 placed rows |
| Conditions violated on purpose, 400 sessions for every line (`python3 broken.py 400`) | the complete output is in `results/broken-400.txt`. With no condition violated there was no false alarm in 800 sessions |
| Synthetic images and sound generated by the test, and random bytes in place of video | all 2926 contents come back from the session file byte for byte, each with the number and the time of its row. Two images that have been swapped are not detected |
| `mcap` 0.4.0, the command line tool of the MCAP project, on the sample session and on the one with synthetic images and sound | `mcap doctor` found no error in either file. The tool read the same 8691 and 11 867 messages, with the same times and contents, and the same attachments. It rejected eight copies of the sample, each with one changed bit. It prints one warning, because `mutual_fusion` is not one of the profile names that the MCAP project lists. The format allows other names |
| Sample session with faults introduced on purpose | the checker detected each: a gap 1 ns too small, a repeated `seq`, an exchange missing from the leader's log, a wrong count of runs, a stream that names a partner which does not name it back, an image row without its exposure, one changed bit. It also detected every fault that was introduced into a calibration (F6) |
| Sample session, changed so that rules apply which the sample itself does not use | a stream with the instant `arrival`, a stream of the leader with the instant `packet`, a filled-in row without an own figure: the converter marks those rows `unknown` and leaves all others as they were. The checker rejects a file that gives such a row a leader time. Rows with a finer estimate at the lower end of the interval, in between and at the upper end pass the checker. Rows with an estimate 1 ns outside are rejected, and so is a row with a finer estimate whose own figure is outside the limits of rule S15 |

The two lines in which A2 or A3 is violated matter as much as the first lines,
because they show that the simulation is able to find a broken promise. With A4
violated, almost all rows were `unknown`, and none of the others broke it.
The line about deliberate faults shows the same for the vectors and the
three-way test, and the last two lines show it for the checker of session
files.

## Where to start reading

- For the idea: the worked example in `details/time.md`, then `follower_row`
  in `mutual_sync.py`, which is about 40 lines long. `row`, a little further
  down, applies rules S3 and S6 before it.
- For the proof: the statement of `promise_end_to_end` in
  `MutualSyncLimits.lean` (Theorem 35). Read the statement, not the proof. It
  names everything that is assumed: two clocks with clock figures, honest
  stamps, a device time within its own figure. It also states what follows for
  the row that a program writes. `promise_during_a_session`, a little further
  down, states the same for clocks that keep their figures during the session
  only (Theorem 36). Then read `written_row_is_honest` in
  `MutualSyncRecord.lean` (Theorem 17), which is the core of the proof.
- For a device: `mutual_sync.c`. It needs no library and no floating point.
- For a program of your own, in any language: test T1 of the standard requires
  the listed result for each of the 56 vectors in `vectors.json`. For a harder
  test, make the program read one case per line and print one result per line,
  as `mutual_sync_cli.c` does. The first lines of that file describe the format.
  For a row that is `unknown` it prints `0 0 0 0`. Then
  `python3 diff_test.py ./your_program` compares it with the reference on the
  vectors and on about 200 000 random cases.
- For the session file: `fuse.py`, from top to bottom. Then open
  `sample/device-recordings/hand_left/sync.jsonl` and find the forged answer:
  it is the row whose `l_rand` occurs nowhere in `head/sync.jsonl`.
