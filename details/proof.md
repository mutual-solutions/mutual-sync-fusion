# The proof, and what was tested

*This document belongs to the standard [mutual Sync and mutual Fusion](../sync-fusion-standard-v0.1.md), version 0.1. It is explanatory and contains no rules.*

## What is proved

**In one sentence.** The gap given with a time is a guarantee: at the instant of a row, the leader's clock showed a value that differs from the row's `leader_ns` by at most its `gap_ns`.

This is promise P1 of [the promise](time.md#the-promise). It is proved for every row of a follower that gets a time, for any number of exchanges and for any message delays, under [the five conditions](time.md#the-five-conditions). They are written out [below](#the-five-conditions-as-the-proof-has-them) as the proof has them. The proof covers the arithmetic exactly as rules [S15](time.md#s15-whole-numbers) to [S19](time.md#s19-the-mark) state it ([the arithmetic](time.md#the-arithmetic)), with whole nanoseconds and their rounding. [S21](time.md#s21-signs-of-a-fault) is not in the proof; it only takes rows out.

**In a picture.** The true offset between two clocks is unknown, and the arithmetic does not claim to know it. It computes two numbers, `LO` and `HI`. What is proved is that the true offset lies between them.

![The two limits of one exchange, the true offset between them, and a row with its HI, its midpoint and its LO](../figures/limits-of-the-offset.svg)

The upper line is the upper limit, which is lowest at the device time `f_send` and rises to both sides. The lower line is the lower limit, which is highest at the device time `f_recv` and falls to both sides. A row is a vertical cut at its device time. The written time uses the midpoint, `E`, and the gap reaches from the midpoint to both ends. Wherever the true offset lies between `LO` and `HI`, it is therefore within the gap of what was written. Near the exchange the two lines are close together and the gap is small, whereas far from it they are wide apart and the gap is large. A second exchange adds a second pair of lines. At every row, the lowest of the upper lines is `HI` and the highest of the lower lines is `LO`.

In the [worked example](time.md#a-worked-example), a hand device takes an image at the device time 11 000.600 ms. There, `LO` is 14 999.857 998 ms, `HI` is 15 000.342 027 ms, and the midpoint is 15 000.100 012 ms. The written leader time is therefore 11 000.600 + 15 000.100 012 = 26 000.700 012 ms, and the gap is 0.242 015 ms. The stream of the example has an own figure of 0. Where a stream has an own figure, it is added to the gap, because the device time itself can be wrong by that much.

### How the proof goes

The proof has four steps, each of which uses a little more of what the devices recorded.

| Step | What is proved | Theorems |
|---|---|---|
| 1. One exchange | A message cannot arrive before it was sent, and every stamp is read on the safe side ([S10](time.md#s10-stamps-on-the-safe-side)). At the instant when the follower read `f_send`, the leader's clock was therefore ahead by at most `l_recv − f_send`. At the instant when it read `f_recv`, the leader's clock was ahead by at least `l_send − f_recv`. How long the messages travelled does not matter | 1, 2, 9 |
| 2. From the exchange to the row | Between the exchange and the row, the two clocks move apart by no more than the drift `D` of [S16](time.md#s16-time-and-gap). The first number plus the drift is therefore an upper limit at the row's instant, and the second number minus the drift is a lower limit | 14, 15 |
| 3. All exchanges together | Every exchange gives a true upper limit and a true lower limit. The smallest of the upper limits, `HI`, is therefore true, and so is the largest of the lower limits, `LO` | 16 |
| 4. The written row | The midpoint is rounded down and half the distance between the limits is rounded up, so the gap still reaches both ends. The own figure is added for the error of the device time. The leader's clock at the row's instant is then within `gap_ns` of `leader_ns` | 17 |

### What else is proved

- A row marked `inside` is within the bar (promise P2, Theorem 18).
- Two rows can be compared: the time between their instants is the difference of their leader times, to within the sum of their gaps (P3, Theorems 20 and 21).
- While the conditions hold, a row of a follower is never `unknown` if its run has at least one confirmed exchange, its stream has a measured instant, the row has an own figure, and all values are within the limits of [S15](time.md#s15-whole-numbers). If the arithmetic gives `unknown` for such a row, a condition was therefore violated (P4, Theorems 19, 37 and 39).
- The rows of one stream keep their order, under the restrictions that P5 names: the same run, the same own figure, and the midpoint (P5, Theorem 25).
- The condition on drift need not be taken on trust. It follows from two figures that a maker states and can test, one for each clock (Theorem 26).
- The midpoint is the best choice: no other leader time would allow a smaller gap (Theorem 31).
- Within the limits of S15 the numbers stay small: the largest product fits into 64 bits, and no limit, no leader time and no gap reaches 2^54 (Theorems 24 and 33).

Theorem 35 gives promises P1 and P2 for a row of a follower in one statement. It starts from what a maker can state and test: the two clock figures, stamps that were read on the safe side and belong together, and the own figure. It ends at the row that a program writes. The [next section](#the-theorems-and-what-each-one-stands-behind) lists every numbered theorem with the promise or the rule that it supports.

### What the proof does not show

The proof is about arithmetic. It does not show that a real device satisfies the five conditions; that requires tests on the device ([the tests](tests.md)). Nor does it show that a program computes what the proof is about. [What was checked about programs](#what-was-checked-about-programs) states what was done about that, and [what is not proved by machine](#what-is-not-proved-by-machine) gives the whole list.

### How it was checked

The proof is written in [Lean 4](https://lean-lang.org). Lean is a proof assistant: a language in which proofs are written, and a program that checks them. If one step of a proof does not follow from the steps before it, Lean rejects the whole file. The files use only Lean's core library, and they are listed under [the files, and how to run them again](#the-files-and-how-to-run-them-again).

These few lines of arithmetic were checked by machine because proofs about clocks have been wrong before, including published ones ([related work](related-work.md#proofs-about-clocks)). The arithmetic is short, but it rounds in two directions, it has a special case at every limit, and it must hold for any number of exchanges. Those are the points at which proofs on paper tend to go wrong.

## The theorems, and what each one stands behind

The proof has 39 numbered theorems. The table lists every one of them with the promise or the rule that it supports. [The promise](time.md#the-promise) comes first, in bold. The reference package lists all 121 proved statements, each with a sentence in plain words.

| In this standard | Theorem | In words |
|---|---|---|
| **P1** | **17** | The leader's clock at the row's instant is within `gap_ns` of `leader_ns` |
| **P2** | **18** | A row marked `inside` is within the bar |
| **P3** | **20, 21** | Two rows of the same instant differ by at most the sum of their gaps. The time between two rows is known to within that sum |
| **P4** | **19, 37, 39** | With at least one exchange, and while the five conditions hold, the arithmetic gives a result (19). A program also checks the limits of [S15](time.md#s15-whole-numbers). With every value within them, the row that it computes is never `unknown` (37). A program computes every row that has an own figure, in a stream with a measured instant (39) |
| **P5** | **25** | A row with a later device time never gets an earlier leader time. This holds for rows of the same run with the same own figure that are computed with the midpoint. It needs none of the five conditions, because it is a fact about the arithmetic |
| **P1 and P2, from end to end** | **34, 35, 36, 39** | Whatever a program writes for a row of a follower, after the two rules of [S3](time.md#s3-every-stream-names-its-instant) and [S6](time.md#s6-filled-in-times-are-marked) and the limits of S15, keeps these two promises, with the midpoint or with a finer estimate. Theorem 35 gives this in one statement. It assumes the two clock figures, stamps that were read on the safe side and belong together, and the own figure, and nothing else. Theorem 36 states the same for clocks that keep their figures during the session only, which is all that [S13](time.md#s13-every-device-states-its-clock-figure) requires. For a row of the leader nothing is computed: its leader time is its device time and its gap is its own figure, so the promise is condition A5 itself |
| P1, from the clock figures | 27 | P1 again, with the two clock figures in place of condition A3 |
| S3 and S6: rows that get no time | 39 | A row of a stream with the label `arrival` or `packet` is `unknown`, and so is a row without an own figure. Every other row is what the arithmetic writes |
| [S9](time.md#s9-the-exchange): the delays do not matter | 9 | The offset is at most the first number at the instant of `f_send` and at least the second at the instant of `f_recv`, for any delays whatever |
| S9: one exchange alone | 1 to 8 | The first step of the proof, for a single exchange and a given drift: the upper end (1) and the lower end (2); both at any instant of a stretch of time, moved apart by the drift (3); what the leader's clock showed at an event (4); the midpoint with its gap (5), and the mark (6); the gap of any other estimate between the two ends (7). An estimate outside the two ends is not the true offset (8) |
| [S10](time.md#s10-stamps-on-the-safe-side): the safe side | `safe_side_stamps`, 10 | A stamp read on the safe side keeps the order that condition A2 requires, so the limits stay true. A receive stamp read later only moves the limits apart |
| S13: the allowance | 26 | Two clocks that keep their clock figures never move apart faster than the allowance states. Condition A3 therefore follows from two figures that a maker can state and test |
| S15: 64-bit numbers | 23, 24, 33 | The drift can be computed without a large product. Within the limits of S15 even the large product fits, and neither `LO` nor `HI`, no leader time and no gap reaches 2^54, however many exchanges there are |
| [S16](time.md#s16-time-and-gap), steps 1 and 2 | 13, 14, 15 | If the clocks move apart no faster than a fixed rate, the drift `D` is a true limit for any stretch of time (13). With it, the true offset at the row's instant is at most `upper` and at least `lower`, for every exchange (14, 15) |
| S16, step 3 | 11, 16, 28, 29 | Limits from several exchanges may be combined, and the tightest ones still hold. `LO` is the largest lower limit and `HI` the smallest upper limit, each from one exchange of the list. More exchanges never move the limits apart. The same exchanges in another order, or with one of them listed twice, give the same row |
| S16, step 4 | 12, 19 | While the conditions hold, the limits never cross. Crossed limits mean that a condition was violated |
| S16, steps 5 and 6 | 30, 31 | The leader time lies between `device_ns + LO` and `device_ns + HI`, and the gap, minus the own figure, reaches from it to both. No other leader time would allow a smaller gap |
| [S18](time.md#s18-a-finer-estimate): a finer estimate | 22, 31 | Any estimate from `LO` to `HI` keeps the promise, with the gap of S18. That gap is never smaller than the gap of the midpoint |
| [S19](time.md#s19-the-mark): the mark | 38 | A row that is written is marked `inside` exactly if its gap is at most the bar, for a follower and for the leader |
| [The arithmetic](time.md#the-arithmetic): a first look | 32 | A row is computed from some exchanges, and again from those exchanges and more, with the same stamps, device time, own figure and allowance. If a row is written both times, the later leader time lies within the gap of the first look |

## The five conditions, as the proof has them

- **A1.** For each clock: if instant `a` is not after instant `b`, the clock shows no larger value at `a` than at `b`.
- **A2.** Each stamp is the reading of its clock at some instant. The instant of `f_send` is not after the instant of `l_recv`. The instant of `l_send` is not after the instant of `f_recv`.
- **A3.** Between any two instants of the session, the offset changes by at most `D(w)`, where `w` is the time that passed on the follower's clock.
- **A4.** The four stamps of an exchange come from one exchange between these two clocks.
- **A5.** The row's device time is within the own figure of what the follower's clock showed at the row's instant.

A3 does not have to be taken on trust, because Theorem 26 derives it from the two clock figures of [S13](time.md#s13-every-device-states-its-clock-figure), for clocks as the section on [the allowance](#why-the-allowance-is-the-two-clock-figures-plus-2) describes them. The clocks have to keep their figures only from the first instant that counts for a row to the last. The instants that count are the instant of the row and the four instants of each of its exchanges (Theorem 36). Before the first of these instants, a clock may have been set to a new value.

A follower that restarts has a new clock afterwards ([S2](time.md#s2-the-clock-is-never-set)). The conditions and the promise therefore apply to each run separately.

The proof shows that all five conditions can hold at once, by giving examples in which they do. It also contains three small examples, one each for A2, A3 and A4, in which that condition is violated and the promise fails, so these three are needed. For A1 and A5 the files contain no such example. The standard states [what goes wrong without them](time.md#what-the-file-shows-and-what-it-does-not).

## What is not proved by machine

| Not proved | What there is instead |
|---|---|
| That a real clock is like the clock of the [next section](#why-the-allowance-is-the-two-clock-figures-plus-2): smooth, within its figure, read in whole nanoseconds | The clock figure is the maker's claim, supported by a data sheet or by a test against a reference clock. Test [T4](tests.md#t4-long-run) can show that two clocks move apart faster than their allowance. A clock that advances in larger steps is covered by [S2](time.md#s2-the-clock-is-never-set), [S4](time.md#s4-every-stream-states-its-own-figure) and [S10](time.md#s10-stamps-on-the-safe-side), by an argument in words |
| That the confirmation of [S12](time.md#s12-only-confirmed-exchanges-count) gives A4, and the order of stamps that A2 requires | The argument in the *Why* of S12. No machine proof |
| That only the exchanges of the row's own run are used (S2, and the choice of the exchanges in [S16](time.md#s16-time-and-gap)) | The proved definitions receive the list after that selection. The reference in Python makes the selection (`exchanges_of_run`), and vectors 35, 36 and 55 test it there. The version in C leaves it to its caller. The sample session has two restarts, and the second checker, written from the text alone, arrives at the same rows. No machine proof |
| Anything about a real device: its clock, its radio, its own figures, its program | [The tests](tests.md). A proof about arithmetic says nothing about hardware |
| That a program computes what the proof is about | The same cases were run through three programs, and 43 faults were introduced deliberately. This connects the programs to the proof by testing ([what was checked](#what-was-checked-about-programs)). An unanticipated kind of fault can still pass |

## Why the allowance is the two clock figures plus 2

Each clock is modelled as an ideal clock that runs slightly fast or slow, by at most its clock figure, and that shows only whole nanoseconds: it drops the fraction.

1. Two ideal clocks with figures `PL` and `PF` move apart by at most `(PL + PF)` parts per million of the true time that passes.
2. Dropping the fraction changes each reading by less than 1 ns. The change of the offset between two instants uses four readings, two of each clock. Their rounding errors can add up to almost 2 ns, and not more. This is the `+ 2` in `D`.
3. The stretch of time `w` is measured on the follower's clock, which itself runs at a slightly wrong rate and drops fractions. The true time that passed can therefore be a little more than `w`. Adding 2 to the sum of the clock figures compensates for this.
4. With these two additions the limit holds for every stretch of time, as long as the two clock figures together are at most 998. This is why the allowance may not exceed 1000. The proof was made for this round limit. It does not state that 998 is the exact threshold.

This argument is also checked by machine: it is Theorem 26. There, the ideal clock is read very finely, in millionths of a nanosecond. It never runs backwards, and it keeps its figure to within one of those fine units, for rounding. Theorem 27 then gives promise P1 for any two such clocks, with nothing assumed about drift. The same file shows that such clocks exist: one that gains 20 parts per million and one that loses 20 parts per million give the allowance 42 of the worked example, and after one second they are 40 000 ns apart.

[`MutualSyncLimits.lean`](../reference/MutualSyncLimits.lean) computes two rows for these two clocks, from one exchange between them. One second after the exchange, the written leader time is 60 027 ns from what the leader's clock really showed, and the written gap is 241 980 ns. Thirty seconds after the exchange, the two clocks have moved 1.2 ms apart. The leader time is then wrong by 1 099 974 ns, the gap is 1 459 956 ns, and the row is marked `outside`. In both rows the truth is within the gap, as it must be by Theorem 35. The file contains a third example, for Theorem 36: a follower that was switched on at the start of the session. In the example its clock runs backwards once, at that very instant, so Theorem 35 does not apply to it. From the start of the session on, the clock keeps its figure, and the row is the same.

The simulation in the next section uses clocks built in this way, with rates that wander, and with the fastest and slowest rates allowed. Their clock figures range from 0 to 400, so the two together reach 800. Above that, up to 998, there is the proof and no simulation. In 1.2 million pairs of instants the rule was never broken. A weaker rule, the two clock figures without the added 2 and with 1 ns in place of the 2 ns, was broken 69 189 times, so the additions are needed.

A clock that advances in steps larger than 1 ns is covered by [S2](time.md#s2-the-clock-is-never-set), [S4](time.md#s4-every-stream-states-its-own-figure) and [S10](time.md#s10-stamps-on-the-safe-side): one step is added to every receive stamp and to every own figure. That part is an argument in words.

## What was checked about programs

| Check | Result |
|---|---|
| The reference in Python ([`mutual_sync.py`](../reference/mutual_sync.py)) on the test vectors | 56 of 56. The program contains the arithmetic twice: written out rule by rule, and in the faster form that the converter uses. Both forms are run on the vectors |
| Lean on all 56 vectors. It computes every result with the proved definitions, which include the two rules of [S3](time.md#s3-every-stream-names-its-instant) and [S6](time.md#s6-filled-in-times-are-marked) and the limits of [S15](time.md#s15-whole-numbers). For the three vectors that come with runs of the clock, Lean receives the exchanges of the row's own run | all accepted |
| A version in C for devices ([`mutual_sync.c`](../reference/mutual_sync.c)) against the Python reference | the 56 vectors and 200 000 random cases: all results equal. The cases include values at and beyond every limit of S15, and lists of up to 61 exchanges at the far corners of those limits |
| The same 200 056 cases, counted by where they lie | Three random cases in ten are constructed to lie exactly on a boundary at which the rule decides. Each of the eight counts includes one vector. An estimate at `LO`: 8637 cases, and 1 ns below it: 6881. An estimate at `HI`: 8145, and 1 ns above it: 6927. A gap equal to the bar: 28 473, and 1 ns above it: 13 244. `LO` equal to `HI`: 8722, and `LO` 1 ns above `HI`: 4386. A boundary that no case reaches is not tested, however many cases there are |
| The proved definitions themselves, run as a program by Lean, on the same 200 056 cases | every result equal to that of Python and of C. The definitions that the theorems are about were therefore compared with the two programs directly, and not only through the 56 vectors |
| Faults introduced deliberately into the C version, one at a time: `<` in place of `<=`, a limit that is off by one, the wrong one of the four stamps, rounding in the other direction, a rule left out | 43 faults. Every one gave a result that differs from the reference, and every one was detected by the 56 vectors alone. This matters because the vectors, and nothing more, are what test [T1](tests.md#t1-test-vectors) asks of a maker who reimplements the rule |
| CBMC on `mutual_sync.c`. CBMC is a bounded model checker: it examines every possible input of a C program, and follows each loop for at most a set number of iterations | For any 64-bit inputs whatever, with up to 3 exchanges: no step gives a number too large for 64 bits, nothing divides by zero, and nothing is read outside the inputs. 89 checks, none failed. For longer lists there is Theorem 33: the numbers do not grow with the length of the list |
| Simulation with the conditions satisfied: 3000 sessions, 1.2 million rows | no row broke the promise, and none was `unknown` |
| The same simulation with one condition violated at a time, 400 000 rows each. The arithmetic alone, without [S21](time.md#s21-signs-of-a-fault) | A2 violated (send stamps read late): 129 637 rows broke the promise. A3 violated (clocks that drift faster than their figures allow): 16 261 broke it and 370 979 were `unknown`. A4 violated (stamps of different exchanges mixed): none broke it, and 398 800 were `unknown`. The simulation can therefore distinguish a kept promise from a broken one |
| Signs of a fault (S21): 400 sessions of 60 seconds for each of 44 cases, with one condition violated on purpose | [The table](time.md#what-the-file-shows-and-what-it-does-not) states how often it was detected, and what passed. In 800 sessions with no fault there was no sign, and no row was wrong |
| The rules [S1](time.md#s1-one-clock) to [S20](time.md#s20-an-exchange-every-2-seconds) of an earlier text of this version, implemented again as a program from that text alone, without sight of the reference programs and without the listed results | At its first run, that program gave the listed result for all 53 vectors that existed then. The exercise revealed six sentences in [S14](time.md#s14-a-lost-message-never-stops-a-recording) to [S19](time.md#s19-the-mark) that could be read in two ways, and three readings that no vector decided. The sentences were clarified. Vectors 54 to 56 were added, and the program, unchanged, gives their listed results too. S21, and the comparison of stamps that are in both logs ([S12](time.md#s12-only-confirmed-exchanges-count)), came later and were not part of this. The program came from the same project as the reference programs, so this shows less than a program by another maker would ([open points](open-points.md)) |
| A sample session in the reference package: two synthetic devices and 30 seconds, with lost answers, a blocked radio, a missing interval, a forged answer and two restarts | The converter [`fuse.py`](../reference/fuse.py) creates the session file from the device recordings. The checker [`check_session.py`](../reference/check_session.py) passes its 23 checks on it and recomputes every row from the logs, with the two rules of S3 and S6 and the limits of S15. This covers [T7](tests.md#t7-round-trip) and [T9](tests.md#t9-changed-byte) as far as they go without the lock, and [T8](tests.md#t8-missing-device). Of [T11](tests.md#t11-hole) it covers the part that a file can show: the missing interval in the recordings is visible in the session file and in its counts. Of [T12](tests.md#t12-timing-without-the-key) it covers the short report that the checker prints from the session record and the logs alone. The sample comes with the ground truth for its clocks. For all 8385 rows that have a place on the timeline, the truth lies within the gap. The package also tests, on fifteen small cases, the rule of S12 that decides which exchanges count |
| The checker, on session files with one fault introduced deliberately | it detected each one: a gap 1 ns too small, a `seq` that repeats, an exchange that is not in the leader's log, a wrong count of runs, a stream that names a partner which does not name it back, an image row without its exposure, one changed bit |
| Synthetic images and sound, and random bytes in place of video, inserted into copies of the sample ([F8](record.md#f8-one-open-file)) | All 2926 contents were recovered from the session file byte for byte, each with the number and the time of its row. Of 45 faults that were deliberately introduced into this part of the programs, the tests detected 44. The one that passed copies two names into a place where the standard requires nothing. The checker does not detect two images that changed places |
| Modified copies of the sample, for rules that the sample itself does not use | A stream with the label `arrival`, a stream of the leader with the label `packet`, and a filled-in row without an own figure: the converter marks these rows `unknown` and leaves all others as they were, and the checker rejects a file that gives such a row a leader time. Rows with a finer estimate at `LO`, between the two and at `HI` pass the checker. An estimate 1 ns outside is rejected, and so is such a row with an own figure outside the limits of S15 |
| A second checker for session files, written from the text alone in the same way | At its first run it found the same 22 confirmed exchanges in the sample session as the reference programs, and it computed all 8606 rows of the sensor streams exactly as they were in the file. It revealed nine more sentences that could be read in two ways (in S12, [S16](time.md#s16-time-and-gap), [F5](record.md#f5-lost-rows-can-be-detected), [F6](record.md#f6-the-calibration-is-included), F8, [F9](record.md#f9-five-fields-on-every-row), [F10](record.md#f10-the-session-record) and T7), and one thing that a reader of a file could not know: which streams share a trigger. The sentences were clarified, and the session record now names such streams (F5). The sample was changed in two places where it had been harder to read than necessary: its missing interval now lies where the exchanges work, and its calibration contains every value that its lens models need. The second checker, unchanged, agrees with the new sample in every row |

The simulation and the sample use synthetic clocks. They are not measurements of any device.

## What stands behind each part of the standard

Not every rule of the standard is supported in the same way. The table states what supports each part, for example a proof, a test or an argument in words. The rows are in order of importance. The first concerns the purpose of the whole standard: recordings on which a model can be trained.

| Part of the standard | What stands behind it | Where |
|---|---|---|
| What these rules are worth for training a model | **Measurements by others, and a first test of our own in a simulation.** They show what incorrect timing can cost. In one published test, a step of the task succeeded in 81% of the trials with the timing corrected, and in 19% without (16 trials each, in a simulator). In the first setup of our own test, where the object moved, clocks that were 20 ms apart reduced the success rate of a model from 99% to 43% or 48%. With the error removed it was 99% again. Where the object lay still, 20 ms cost little or nothing, and 100 ms cost between nothing and almost everything. Both depended on the direction of the error, and on which readings it shifted. A test with real recordings is still missing. [`training-test/HOW-TO-TEST.md`](../training-test/HOW-TO-TEST.md) describes how it is run | [Training](training.md#what-following-the-rules-is-worth) |
| [The arithmetic](time.md#the-arithmetic): the leader time, the gap and the mark of every row | **A proof, checked by machine.** It covers every input within the limits of [S15](time.md#s15-whole-numbers) and any number of exchanges. An input outside the limits gets the mark `unknown` by rule. One step comes before the proof and is tested, not proved: selecting only the exchanges of the row's own run ([S16](time.md#s16-time-and-gap)) | [What is proved](#what-is-proved) |
| That a real device satisfies [the five conditions](time.md#the-five-conditions) | **Tests on the device.** No proof can show this. [S21](time.md#s21-signs-of-a-fault) detects many large faults in the file | [T2](tests.md#t2-light-clock) to [T5](tests.md#t5-break-it-on-purpose) |
| Which exchanges count ([S12](time.md#s12-only-confirmed-exchanges-count)) | **An argument in words**, in the *Why* of the rule, and tests on small cases. No machine proof | [S12](time.md#s12-only-confirmed-exchanges-count) |
| The step from the clock figures of two devices to the allowance ([S13](time.md#s13-every-device-states-its-clock-figure)) | **A proof, checked by machine**, for clocks as that section describes them | [The allowance](#why-the-allowance-is-the-two-clock-figures-plus-2) |
| The record and its delivery ([F1](record.md#f1-one-session-name) to [F13](record.md#f13-what-a-person-adds-later-is-kept-apart), [D1](record.md#d1-a-list-of-files) to [D8](record.md#d8-a-refusal-names-its-reason)) | **Tests, for most of it.** For a file: a sample session, a program that checks it, and copies of the sample with faults introduced deliberately. For a device: tests [T7](tests.md#t7-round-trip) to [T9](tests.md#t9-changed-byte) and [T11](tests.md#t11-hole). Version 0.1 has no test for deleting ([D3](record.md#d3-deleted-only-after-the-confirmation)), for overwriting ([D4](record.md#d4-nothing-is-overwritten)) or for the place where files are decrypted ([D6](record.md#d6-decrypted-in-one-place)), and a part of [F3](record.md#f3-nothing-is-mixed) rests on the maker's assurance | [The tests](tests.md) |
| The lock ([L1](lock.md#l1-an-open-format) to [L12](lock.md#l12-a-buyer-gets-a-copy-for-the-buyers-own-key)) | **An open, published format that others designed** (`age`). This standard adds no cryptography of its own, and it proves nothing about the format. Whether a device uses the format as the rules require is shown by tests | T7, T9, [T10](tests.md#t10-lock-that-cannot-encrypt), [T12](tests.md#t12-timing-without-the-key) |
| The reference programs in Python and C | **Tests against the proof.** The same cases were run through both programs and through the proved rules, and faults were introduced deliberately. A model checker examined the C program for every possible input with up to three exchanges. It found no step that overflows, divides by zero or reads outside its inputs. The programs are not proved equal to the proved rules | [Programs](#what-was-checked-about-programs) |
| Clocks that advance in steps ([S2](time.md#s2-the-clock-is-never-set), [S4](time.md#s4-every-stream-states-its-own-figure), [S10](time.md#s10-stamps-on-the-safe-side)) | **An argument in words** | [S2](time.md#s2-the-clock-is-never-set) |

## The files, and how to run them again

The proof and the programs are in the reference package, the folder [`reference`](../reference/).

| File | What it holds |
|---|---|
| [`MutualSyncBound.lean`](../reference/MutualSyncBound.lean) | The rule for one exchange, and for two exchanges taken together. Theorems 1 to 13. 20 statements |
| [`MutualSyncRecord.lean`](../reference/MutualSyncRecord.lean) | [The arithmetic](time.md#the-arithmetic), with its rounding, for any number of exchanges. Theorems 14 to 25. 26 statements |
| [`MutualSyncClocks.lean`](../reference/MutualSyncClocks.lean) | From the clock figures of [S13](time.md#s13-every-device-states-its-clock-figure) to condition A3. Theorems 26 and 27. 19 statements |
| [`MutualSyncInterval.lean`](../reference/MutualSyncInterval.lean) | What the two numbers `LO` and `HI` are, stated without the loop that computes them. Theorems 28 to 32. 11 statements |
| [`MutualSyncLimits.lean`](../reference/MutualSyncLimits.lean) | The limits of [S15](time.md#s15-whole-numbers), and the row as a program writes it: first the two rules of [S3](time.md#s3-every-stream-names-its-instant) and [S6](time.md#s6-filled-in-times-are-marked), then the limits, then the midpoint or a finer estimate. Theorems 33 to 39. 45 statements |
| [`MutualSyncVectors.lean`](../reference/MutualSyncVectors.lean) | All 56 test vectors. Lean computes each result with the definitions of [`MutualSyncLimits.lean`](../reference/MutualSyncLimits.lean) and must arrive at the listed one. For a vector that comes with runs of the clock, it receives the exchanges of the row's own run |
| [`MutualSyncRun.lean`](../reference/MutualSyncRun.lean) | No proof. It runs the same definitions as a program, so that they can be compared with other programs case by case |
| [`simulate.py`](../reference/simulate.py) | The simulation with the conditions satisfied, and then with one of them violated at a time. Its output is in [`simulate-3000.txt`](../reference/results/simulate-3000.txt) |
| [`broken.py`](../reference/broken.py) | The simulation of faults: 44 cases, each with one condition violated on purpose. Its output is in [`broken-400.txt`](../reference/results/broken-400.txt) |

All seven Lean files are accepted by Lean 4.15.0 and by Lean 4.37.1, with no warning and no unproved step. The five files with proofs contain 121 statements. The 39 numbered theorems are among them, and some of these are stated in two or three parts. The other statements are intermediate steps, and examples which show that the conditions of a theorem can all hold at once. The file `README.md` of the package lists every one of the 121 with a sentence in plain words.

The package has a script that runs every check for which it finds the tools:

```
sh check.sh
```

The script needs Python 3.9 or later. It also uses Lean 4, a C compiler and CBMC where it finds them. For a tool that is missing it prints `SKIP`, and its last line then states that some checks were skipped. Without an argument, the script runs the short version: 20 000 random cases, 40 simulated sessions, and up to two exchanges in the model checker. `sh check.sh full` runs the long version: 200 000 random cases, 3000 simulated sessions, and up to three exchanges. The figures of this document come from the long version, except those on the broken conditions, which come from `python3 broken.py 400` below.

By hand, the commands are:

```
python3 mutual_sync.py vectors.json
lean -o MutualSyncBound.olean MutualSyncBound.lean
LEAN_PATH=. lean -o MutualSyncRecord.olean MutualSyncRecord.lean
LEAN_PATH=. lean -o MutualSyncInterval.olean MutualSyncInterval.lean
LEAN_PATH=. lean -o MutualSyncClocks.olean MutualSyncClocks.lean
LEAN_PATH=. lean -o MutualSyncLimits.olean MutualSyncLimits.lean
LEAN_PATH=. lean MutualSyncVectors.lean
cc -std=c99 -O2 -o mutual_sync_cli mutual_sync_cli.c mutual_sync.c
python3 diff_test.py ./mutual_sync_cli 200000 --lean lean .
python3 mutation_test.py
python3 simulate.py 3000
python3 broken.py 400
cbmc cbmc_harness.c mutual_sync.c -DMUTUAL_SYNC_HARNESS_N=2 --unwind 4 \
     --signed-overflow-check --div-by-zero-check --bounds-check \
     --pointer-check --unwinding-assertions
```

The last command examines every input with up to two exchanges. For three exchanges, write `-DMUTUAL_SYNC_HARNESS_N=3 --unwind 5` in place of `-DMUTUAL_SYNC_HARNESS_N=2 --unwind 4`.

Lean prints 121 lines and nothing else: one for each statement, naming the basic rules of logic on which it rests. An error or the word `sorry` would mean that the proof is incomplete. The line with [`diff_test.py`](../reference/diff_test.py) runs the C version, the Python version and the Lean definitions on the same cases and compares the three. The line with [`mutation_test.py`](../reference/mutation_test.py) introduces the 43 faults into copies of the C version and checks whether each one is detected.

The commands for the sample session are as follows. `OUT` is any empty folder:

```
python3 make_sample.py OUT
python3 fuse.py OUT/device-recordings OUT/session.mcap
python3 check_session.py OUT/session.mcap truth OUT/truth.json
python3 check_session.py OUT/session.mcap timing
python3 test_fusion.py
```

The third line prints `PASS` 25 times: for the 23 checks, and for two more that compare the file with the ground truth for its clocks. The last line runs the rest of what is listed above for the sample: the faults introduced deliberately, the modified copies, and the small cases for the rule of [S12](time.md#s12-only-confirmed-exchanges-count) that decides which exchanges count. It works in a temporary folder of its own.

The sample has no images and no lock. [`test_fusion.py`](../reference/test_fusion.py) makes copies with synthetic images and sound. The session file of the sample has been read by the programs of the package, by the second checker, which has an MCAP reader of its own, and by the command line tool of the MCAP project, `mcap` 0.4.0. That tool found no error in the file, and it read the same 8,691 messages and five attachments. The file has not yet been opened with a viewer.

## The test vectors

These are the 56 cases of test [T1](tests.md#t1-test-vectors). They serve to show that any two programs for [the arithmetic](time.md#the-arithmetic) give the same numbers: each case has its inputs and the one correct answer. The file [`reference/vectors.json`](../reference/vectors.json) contains them in full, in a form that a program can read. [`reference/make_vectors.py`](../reference/make_vectors.py) is the list from which they were made, written by hand. The table below lists what each vector tests and what the result must be. An exchange is written as `[f_send, l_recv, l_send, f_recv]`. Vector 1 has `device_ns` = 11 000 600 000, own figure 0, allowance 42, bar 1 000 000, and the one exchange `[10 000 000 000, 25 000 300 000, 25 000 500 000, 10 000 600 000]`.

There are 56 vectors. For most of them, the inputs are the word `leader` or `follower`, a device time, an own figure, an allowance, a bar and a list of exchanges. Some contain one further item.

- Six vectors come with a finer estimate ([S18](time.md#s18-a-finer-estimate)). For them the file also states which estimate must be used, `fine` or `middle`. That word is for the test only: a row carries `estimate` only when it is `fine`.
- Three vectors come with runs of the clock ([S2](time.md#s2-the-clock-is-never-set)). The row has a `clock_run`, each exchange has one, and only the exchanges of the row's run count.
- Two vectors name the label of the row's stream, `arrival` or `packet` ([S3](time.md#s3-every-stream-names-its-instant)). Two have no own figure: their `own_ns` is `null` ([S6](time.md#s6-filled-in-times-are-marked)), once for a follower and once for the leader. The result of all four must be `unknown`.

Sixteen vectors have one value outside the limits of [S15](time.md#s15-whole-numbers), a different one each time, and their result is `unknown` for that reason. Two more show where a value outside the limits does not count: an allowance given with a row of the leader, which has none, and stamps in an exchange of another run. Ten lie exactly on a boundary at which the rule decides: a gap equal to the bar, once for a follower and once for the leader, and a gap 1 ns above the bar; an estimate at `LO`, at `HI` and 1 ns outside each; and two numbers `LO` and `HI` that are equal, 1 ns apart, or crossed by 1 ns.

| # | Name | What it tests | `leader_ns` | `gap_ns` | Mark |
|---|---|---|---|---|---|
| 1 | `worked-example` | The worked example: one exchange, and an image one second later. | 26 000 700 012 | 242 015 | `inside` |
| 2 | `worked-example-own-figure` | The same row in a stream whose own figure is 0.08 ms. | 26 000 700 012 | 322 018 | `inside` |
| 3 | `between-two-exchanges` | A row between two exchanges: the lowest upper end and the highest lower end are kept. | 26 000 675 050 | 296 990 | `inside` |
| 4 | `order-of-list-does-not-matter` | The same two exchanges in the other order give the same row. | 26 000 675 050 | 296 990 | `inside` |
| 5 | `row-before-first-exchange` | A row stamped half a second before the first exchange. | 24 500 099 987 | 221 015 | `inside` |
| 6 | `row-inside-an-exchange` | A row stamped between f_send and f_recv of the exchange. | 25 000 400 000 | 200 014 | `inside` |
| 7 | `old-exchange-goes-outside` | Thirty seconds after the only exchange, the gap is larger than the bar. | 55 000 100 013 | 1 459 989 | `outside` |
| 8 | `gap-equal-to-bar-is-inside` | The mark is inside when the gap equals the bar exactly. | 26 000 700 013 | 1 000 000 | `inside` |
| 9 | `gap-one-over-bar-is-outside` | The gap is one nanosecond larger than the bar, and the mark is outside. | 26 000 700 013 | 1 000 001 | `outside` |
| 10 | `no-exchange-is-unknown` | Without an exchange there is no leader time. | — | — | `unknown` |
| 11 | `contradiction-is-unknown` | Two exchanges whose limits cannot both be true: a condition was violated. | — | — | `unknown` |
| 12 | `leader-behind-follower` | The leader was switched on later, so the offset is negative. | 5 000 000 012 | 221 992 | `inside` |
| 13 | `negative-middle-rounds-down` | The sum of the two ends is negative and odd: the midpoint is rounded down, not towards zero. | 39 999 | 4 | `inside` |
| 14 | `leader-speaks-first` | The leader's message comes first and the follower answers. The same arithmetic applies. | 35 499 995 008 | 75 997 | `inside` |
| 15 | `slow-answer-and-quick-one` | The answer of one exchange was delayed by 5 ms, so its lower end is a loose bound. The lower end comes from the quick exchange, the upper end from the slow one. | 26 000 679 037 | 221 040 | `inside` |
| 16 | `zero-allowance` | An allowance of zero still adds the two units for rounding. | 26 000 700 000 | 200 002 | `inside` |
| 17 | `largest-allowance-large-times` | The largest allowance and stamps near the upper limit of version 0.1. | 3 499 999 999 975 450 | 3 426 552 | `outside` |
| 18 | `fine-estimate-inside` | An estimate from a finer method that lies inside the interval is used. | 26 000 780 000 | 322 002 | `inside` |
| 19 | `fine-estimate-outside` | A finer estimate outside the interval is discarded, and the midpoint is used. | 26 000 700 012 | 242 015 | `inside` |
| 20 | `fine-estimate-at-the-end` | A finer estimate exactly at the upper end is still inside. | 26 000 942 027 | 484 029 | `inside` |
| 21 | `leader-row` | A row of the leader: the leader time is the device time, and the gap is the own figure. | 26 000 000 000 | 80 000 | `inside` |
| 22 | `leader-row-large-own-figure` | A stream of the leader whose own figure is larger than the bar is marked outside. | 26 000 000 000 | 3 000 000 | `outside` |
| 23 | `allowance-over-limit-is-unknown` | An allowance above 1000 parts per million is outside the limits of version 0.1: the mark is unknown. | — | — | `unknown` |
| 24 | `time-over-limit-is-unknown` | A time of 2^52 ns or more is outside the limits of version 0.1: the mark is unknown. | — | — | `unknown` |
| 25 | `negative-stamp-is-unknown` | A negative stamp is outside the limits of version 0.1: the mark is unknown. | — | — | `unknown` |
| 26 | `own-figure-over-limit-is-unknown` | An own figure of 2^32 ns or more is outside the limits of version 0.1: the mark is unknown. | — | — | `unknown` |
| 27 | `one-stamp-over-limit-spoils-the-run` | Two exchanges, and one stamp of the second is outside the limits: the row is unknown. The exchange is not left out. | — | — | `unknown` |
| 28 | `largest-values-inside-the-limits` | The largest device time, own figure and allowance that version 0.1 allows. The row is computed, not marked unknown. | 4 503 601 626 670 994 | 4 301 561 765 | `outside` |
| 29 | `bar-zero-leader-row` | A bar of 0 and a gap of 0: the mark is inside, because the gap is not larger than the bar. | 26 000 000 000 | 0 | `inside` |
| 30 | `bar-zero-follower-row` | A bar of 0 is allowed. The row is computed as usual and marked outside. | 26 000 700 012 | 242 015 | `outside` |
| 31 | `negative-device-time-is-unknown` | A device time below 0 is outside the limits of version 0.1: the mark is unknown. | — | — | `unknown` |
| 32 | `negative-bar-is-unknown` | A bar below 0 is outside the limits of version 0.1: the mark is unknown. | — | — | `unknown` |
| 33 | `leader-row-time-over-limit-is-unknown` | The limits hold for rows of the leader too: a row with a device time of 2^52 ns is unknown. | — | — | `unknown` |
| 34 | `leader-time-below-zero` | A row that lies within its gap of the start of the leader's clock: the leader time is below 0. This is not an error, and the row keeps its mark. | −200 013 | 200 027 | `inside` |
| 35 | `other-run-only-is-unknown` | The follower has restarted (run 1). The only confirmed exchange is of run 0, so it does not count: the row is unknown. | — | — | `unknown` |
| 36 | `own-run-only-is-used` | The same row with one exchange of run 0 and one of run 1: only the one of run 1 is used. A program that used both would find a contradiction. | 60 500 100 013 | 204 189 | `inside` |
| 37 | `fine-estimate-at-the-lower-end` | A finer estimate exactly at the lower end is still inside the interval, and is used. | 26 000 457 998 | 484 029 | `inside` |
| 38 | `fine-estimate-one-below-the-lower-end` | A finer estimate one nanosecond below the lower end is discarded, and the midpoint is used. | 26 000 700 012 | 242 015 | `inside` |
| 39 | `fine-estimate-one-above-the-upper-end` | A finer estimate one nanosecond above the upper end is discarded, and the midpoint is used. | 26 000 700 012 | 242 015 | `inside` |
| 40 | `ends-meet-in-one-point` | Two exchanges whose lower and upper end are the same number. This is no contradiction: a row is written, and its gap is the own figure alone. | 26 000 942 027 | 0 | `inside` |
| 41 | `ends-one-nanosecond-apart` | The two ends lie 1 ns apart. The midpoint is rounded down to the lower end, and half the width is rounded up to 1 ns. | 26 000 942 026 | 1 | `inside` |
| 42 | `ends-cross-by-one-nanosecond-is-unknown` | The lower end is 1 ns above the upper end: the exchanges contradict each other, and the row is unknown. | — | — | `unknown` |
| 43 | `arrival-instant-is-unknown` | The row of the worked example in a stream whose instant is "arrival": the mark is unknown, regardless of the exchanges (rule S3). | — | — | `unknown` |
| 44 | `packet-instant-leader-row-is-unknown` | The rule holds for the leader too: a row of a stream whose instant is "packet" is unknown (rule S3). | — | — | `unknown` |
| 45 | `no-own-figure-is-unknown` | The row of the worked example without an own figure (own_ns is null): a filled-in time for which the device does not guarantee a figure. The mark is unknown (rule S6). | — | — | `unknown` |
| 46 | `negative-allowance-is-unknown` | An allowance below 0 is outside the limits of version 0.1: the mark is unknown. | — | — | `unknown` |
| 47 | `negative-own-figure-is-unknown` | An own figure below 0 is outside the limits of version 0.1: the mark is unknown. | — | — | `unknown` |
| 48 | `l-send-over-limit-is-unknown` | The limits hold for each of the four stamps. Here the leader's clock reaches 2^52 ns between its two stamps. The stamps are consistent with each other. The row is nevertheless unknown, because the send stamp is outside the limits. | — | — | `unknown` |
| 49 | `f-recv-over-limit-is-unknown` | Here the follower's clock reaches 2^52 ns before the answer arrives: the receive stamp is outside the limits, and the row is unknown. | — | — | `unknown` |
| 50 | `leader-row-own-figure-over-limit-is-unknown` | A row of the leader with an own figure of 2^32 ns is unknown. | — | — | `unknown` |
| 51 | `leader-row-negative-own-figure-is-unknown` | A row of the leader with an own figure below 0 is unknown. | — | — | `unknown` |
| 52 | `leader-row-negative-time-is-unknown` | A row of the leader with a device time below 0 is unknown. | — | — | `unknown` |
| 53 | `leader-row-negative-bar-is-unknown` | A row of the leader in a session whose bar is below 0 is unknown. | — | — | `unknown` |
| 54 | `leader-row-does-not-use-the-allowance` | A row of the leader, given with an allowance of 1001, which is outside the limits. The leader has no allowance, so none is checked: the row is written as usual. | 26 000 000 000 | 80 000 | `inside` |
| 55 | `stamp-over-limit-in-another-run-does-not-count` | A row of run 1. The exchange of run 0 has two stamps outside the limits. Exchanges of another run are not considered, so the row is the same as in vector 36. | 60 500 100 013 | 204 189 | `inside` |
| 56 | `leader-row-without-own-figure-is-unknown` | Rule S6 holds for the leader too: a row of the leader without an own figure (own_ns is null) is unknown. | — | — | `unknown` |

A program passes [T1](tests.md#t1-test-vectors) if it returns exactly these values for all vectors. The vectors test [the arithmetic](time.md#the-arithmetic), and the two rules of S3 and S6 that come before it. They test nothing else.
