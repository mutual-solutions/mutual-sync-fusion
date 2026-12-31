# The tests: T1 to T13

*This document is part of the standard [mutual Sync and mutual Fusion](../sync-fusion-standard-v0.1.md), version 0.1. It specifies how each test is carried out and when it is passed.*

Some rules can be checked in the files of a recording, and the kit does this: `python3 tools/kit.py check YOUR-RECORDING` goes through them one by one. Files cannot show everything. Whether a time in a file is true can be determined only by comparison with the outside world, and what a device does when something goes wrong can be observed only when it does go wrong. The tests in this document serve to determine both. A maker runs the tests of its level before it claims that a product meets the standard, and publishes the reports ([C2](claims.md#c2-a-statement-comes-first), [C7](claims.md#c7-anyone-can-repeat-the-test)). Anyone who has the devices can repeat the tests.

| Test | Level | Needs a device? | What helps with it |
|---|---|---|---|
| [T1](#t1-test-vectors). Test vectors | 1 | no | [`reference/diff_test.py`](../reference/diff_test.py) runs the program under test on them |
| [T2](#t2-light-clock). Light clock | 1, for a device with a camera | yes, and a board of lamps | `kit.py light` computes the result from a table of readings |
| [T3](#t3-tap). Tap | 1 | yes, and a hammer with a contact | `kit.py tap` computes the result from a table of readings |
| [T4](#t4-long-run). Long run | 2 | yes | `kit.py check` prints the share of each mark, and the gaps |
| [T5](#t5-break-it-on-purpose). Break it on purpose | 2 | yes | `kit.py lead` acts as the leader for a device that follows |
| [T6](#t6-report). Report | all | | the list below |
| [T7](#t7-round-trip). Round trip | 3, and again for 4 | no | `kit.py check` creates the session file from a recording and checks it |
| [T8](#t8-missing-device). Missing device | 3, for a session of several devices | no | the same, with one folder removed |
| [T9](#t9-changed-byte). Changed byte | 3, and again for 4 | no | the same, with one byte changed. `kit.py receive` shows how a receiver responds to it |
| [T10](#t10-lock-that-cannot-encrypt). Lock that cannot encrypt | 4 | yes | |
| [T11](#t11-hole). Hole | 3 | yes | `kit.py check` counts the lost rows |
| [T12](#t12-timing-without-the-key). Timing without the key | 4, if the logs of exchanges stay readable | no | `kit.py check` on a recording that is still encrypted |
| [T13](#t13-calibration-target). Calibration target | 3, if a value of the calibration is marked `measured` | yes, and a board with a printed pattern | `kit.py check` determines only whether the values are present and fit the recording |

## Tests for mutual Sync

**What these tests are for.** A maker that claims that a product meets a level of mutual Sync makes one promise: every time in its files is correct to within the gap that is stored with it ([the promise](time.md#the-promise)). A wrong time looks like any other number. The file shows many large faults ([S21](time.md#s21-signs-of-a-fault)), but it never shows [a sensor whose rows are all stamped late by the same amount](time.md#what-the-file-shows-and-what-it-does-not). These six tests serve to determine the rest. [T1](#t1-test-vectors) tests a program, and anyone can run it. [T2](#t2-light-clock) to [T5](#t5-break-it-on-purpose) test devices, and no file can take the place of a device.

![T2: cameras look at a board of lamps that takes part in the session. T3: a tap closes a contact, and several sensors show it](../figures/two-tests.svg)

### T1. Test vectors

This is a test of a program, not of a device. It needs no hardware and takes seconds.

- *What is tested.* Every program of the maker that computes leader time, gap and mark: the program that creates the session file, and any program in a device that computes a preliminary result ([the arithmetic](time.md#the-arithmetic)).
- *What is needed.* The file of test vectors that belongs to this version of the standard: [`reference/vectors.json`](../reference/vectors.json). [The test vectors](proof.md#the-test-vectors) lists its contents. It holds 56 small cases. A case is one row with all the inputs of its arithmetic: whether it is a row of the leader or of a follower, the device time of the row, its own figure, the allowance, the bar, and the four stamps of each exchange. Some cases contain one further item: a finer estimate ([S18](time.md#s18-a-finer-estimate)), the label of the row's stream ([S3](time.md#s3-every-stream-names-its-instant)), or the run of the clock for the row and for each exchange ([S2](time.md#s2-the-clock-is-never-set)). Each case is given with its correct answer.
- *What is done.* The program receives the inputs of each case and computes the row. Its answer is compared with the listed one. Three cases, vectors 35, 36 and 55, include runs of the clock, and each contains an exchange of a different run from that of the row. In these cases the first step of [S16](time.md#s16-time-and-gap), the choice of the exchanges, is part of the test: only the exchanges of the row's own run count. A program that leaves this choice to its caller, as [`reference/mutual_sync.c`](../reference/mutual_sync.c) does, is tested together with its caller. [`reference/diff_test.py`](../reference/diff_test.py) makes the choice itself and therefore does not test how the program under test makes it. Give that program these three cases as they are in [`vectors.json`](../reference/vectors.json).
- *Pass.* All 56 answers are equal to the listed ones: the same leader time and the same gap, to the nanosecond, the same mark, and the same choice between the midpoint and a finer estimate. A result that is nearly equal is a fail.
- *An example.* The first vector is the [worked example](time.md#a-worked-example). Its listed answer is a leader time of 26 000 700 012 ns, a gap of 242 015 ns and the mark `inside`.
- *Why.* Two programs that round differently give gaps that differ by one nanosecond. At the bar, that nanosecond decides between `inside` and `outside`, and two readers of the same recordings would then hold two different files. The vectors cover such cases: a gap equal to the bar, a negative number that has to be rounded down, an estimate exactly at `LO` or `HI`, values at the limits of [S15](time.md#s15-whole-numbers) and one step beyond them, and exchanges that contradict each other. In the reference package, 43 small mistakes were deliberately put into a correct program, one at a time ([`reference/mutation_test.py`](../reference/mutation_test.py)), and the vectors detected every one ([what was checked about programs](proof.md#what-was-checked-about-programs)).
- *What it does not show.* The test leaves two questions open. The first is whether a converter chooses the right exchanges ([S12](time.md#s12-only-confirmed-exchanges-count)) and detects a clock that was set back ([S21](time.md#s21-signs-of-a-fault)). To examine this, run the converter on `reference/sample/device-recordings`, which contains a forged answer, and on a recording with such a clock, which `python3 tools/kit.py try --fault set-back --out FOLDER` creates. The second is whether the stamps that a device writes are true. Tests [T2](#t2-light-clock) to [T5](#t5-break-it-on-purpose) serve that purpose.

### What T2 and T3 compare with

[T2](#t2-light-clock) and [T3](#t3-tap) compare a device with a reference whose time is known: the lamps of a board, or the contact of a hammer. The stamps of this reference form a stream like any other, with an own figure ([S4](time.md#s4-every-stream-states-its-own-figure)). **This own figure has to be known before the test,** because the test takes it as true. If the images and the lamps are both stamped 0.1 ms late, they agree, and the delay does not show.

- *The best way* is an input that stores the reading of the clock by itself when a pulse arrives. Many processors have one (*input capture*). Its own figure is one step of the clock, plus the delay of the input from the data sheet.
- *If a program stamps the pulse,* measure how long it takes to do so. The program switches an output pin immediately after it has read the clock. An oscilloscope shows the pulse and that pin while the device is as busy as it can be. The longest time between the two belongs in the own figure.

### T2. Light clock

*What it shows:* whether the times, the gaps and the own figures of images are true. It is the main test of [the five conditions](time.md#the-five-conditions). A device without a camera does [T3](#t3-tap) instead, here and wherever these tests name T2.

**The board.** A board of lamps shows the time. The lamps of one row light up in sequence at a known pace, and further lamps count the rounds, so that every image of the board shows one exact time of the board's clock.

**The board takes part in the session as one more device.** The small computer that drives the lamps is a follower or the leader, like any other device ([follower.c](../tools/follower.c) is a starting point). It keeps a stream of its own, for example `board/health/lamps`, whose own figure states how exactly the lamps follow the clock. The session file therefore gives the position of the board's clock on the timeline, and an image can be compared with something outside the camera.

**Or the tested device stamps the lamps itself.** A wire carries a pulse from the board to a free input of the device each time the row of lamps starts again. The device stamps the pulse in a stream of its own, for example `hand_left/health/lamps`. One clock then stamps both the images and the lamps, and no messages are involved. A device that records alone does the test in this way, because it exchanges no messages with a board. This is also the most precise way to determine an own figure. The stream is listed in `recording.json` like any other and has one row for every pulse:

```json
{ "name": "hand_left/health/lamps", "file": "lamps.jsonl", "kind": "health",
  "instant": "sample", "own_ns": 2000, "rate_hz": null, "changes": [] }
```

**What is done.** All cameras of all devices see the board during a session. Take at least 100 images from every camera, spread over the whole session. If one image in a thousand is stamped late, it is hardly ever among them. For this reason, also take the image that deviates most from an even pace, if its deviation exceeds that of all the others taken by more than twice the own figure plus one lamp step. The kit names such images, at most two for each camera: one that is late and one that is early. An image shows every lamp that was lit during its exposure. The first of these lamps gives the board's time at the start of the exposure, and the last one gives it at the end. A lamp that was lit for only a small part of the exposure looks dim, and it counts too. From the image, read the board's time at the instant that the stream names: the start of the exposure, or its middle. For a stream with the instant `trigger`, take the start.

**Two comparisons, and both must hold** for every image that is not marked `unknown`.

1. *Every image against the board.* The file gives a leader time for the image, and one for the moment that the board showed. **They differ by no more than the gap of the image, plus the gap of the board, plus one lamp step.** If the device stamps the lamps itself, its two device times are compared, and the own figures take the place of the gaps.
2. *Every two images that were taken within one second of each other,* by the same camera or by two. The board and the file each state how far apart in time they were. **The two answers differ by no more than the two gaps, plus two lamp steps, plus twice the own figure of the lamps, plus the amount by which the clocks can have drifted between the two images.** This last part is the clock figure of the leader plus that of the board, multiplied by the time between the images. An example: gaps of 0.24 ms and 0.08 ms, a lamp step of 0.005 ms, lamps with an own figure of 0.002 ms, two images half a second apart, and clock figures of 20 for the leader and for the board. The allowed difference is 0.24 + 0.08 + 0.01 + 0.004 + 0.02 = 0.354 ms.

- *Why two.* If all images are stamped 20 ms late, they still agree with each other, and the second comparison passes. Only the first one detects such a delay. The second is the more sensitive one, because it does not include the gap of the board.
- *If an image fails.* Either one of the five conditions is violated, or a stated value is too small or wrong (an own figure, a delay from trigger to exposure, a line-to-line delay), or the board is at fault. The board is therefore checked first, with a camera whose timing is known.
- *When.* Carry out the test with the device at rest and again with the device as busy as it can be, each time both cold and warm, over the temperature range in its statement.

**What the board needs.**

- A lamp step of at most one tenth of the smallest gap that the test is meant to confirm. For gaps of about 0.1 ms, this is 0.01 ms or less.
- A row of lamps that lasts longer than the exposure. A hundred lamps of 0.005 ms last 0.5 ms, so set a shorter exposure than that and use bright lamps.
- Two exposure times, one after the other. If the difference between image and board changes with the exposure time, the stream names the wrong instant.
- Enough counting lamps that no pattern recurs within the session.

**Special cases.** For a stream with the instant `trigger`, the stated delay to the exposure is added to the time in the file. If the delay is not stated, the images of the stream are compared only with each other, and the report states this. A camera that reads line by line shows the board a little later in every line. Find the line in which the lamp appears, multiply its number by `line_ns`, and subtract the result from the board's time.

**With the kit.** Enter the readings from the board in a table, with one line for each image:

```
stream,seq,board_ns
head/image/left,120,4000100000
hand_left/image,118,4000180000
```

```
python3 tools/kit.py light session.mcap board.csv --board board/health/lamps --step-ns 5000
```

`board_ns` is the time that the board's clock showed. If the device stamps the lamps itself, it is the stamp of the last pulse, plus the lamp step for every lamp since then. `--board` names the stream of the lamps in the session, and `--step-ns` states how long one lamp is lit. The numbers in the table only illustrate the form. The kit reads a session file, a folder of recordings, or the folder of the one device that stamped the lamps itself. Three further columns are available where they are needed:

- `line`, for a camera that reads line by line: the line in which the lamp was found. The kit subtracts the delay. If `line_ns` is not known, only images with the lamp in line 0 count.
- `clock_run`, if the clock of a camera's device started anew in the session.
- `board_run`, if the clock of the board did. For the images of the device that stamps the lamps itself, `clock_run` is enough.

The kit prints `pass` only if there are at least 100 images from every camera in the table, each of them was compared with the lamps, and no other image deviates further. The last line names any camera of the session that is not in the table. For every camera it prints the median and the largest delay of the images, which helps to find a cause.

*The first own figure.* A maker that has none yet states one step of the clock for the cameras in this first test ([S2](time.md#s2-the-clock-is-never-set)), but the true own figure for the lamps ([how to find it](#what-t2-and-t3-compare-with)). The test may then fail. For every camera the kit prints how large the error of its times can be. This is the largest difference that it saw, plus everything that the comparison itself can hide: the own figure of the lamps, one lamp step and, if the board is a device of its own, the uncertainty that the messages leave. This figure, multiplied by a safety factor that the statement names, is the own figure ([S4](time.md#s4-every-stream-states-its-own-figure)). In an example from a synthetic session, the device stamps the lamps itself and the kit prints 0.09 ms. Multiplied by 1.5 and rounded up, this gives an own figure of 0.14 ms. With the lamps on the other device, the kit prints 1.19 ms for the same images, because the radio of that session was blocked for a while. That figure would be true too, but much larger than necessary.

### T3. Tap

*What it shows:* the same for sensors that are not cameras, and whether sensors of different kinds agree about one event.

**What is done.** A small hammer closes a contact when it hits the device. Two things happen at that instant: a lamp lights up and stays lit for longer than the time from one image to the next, and a wire carries the signal of the contact to a free input of the device, or of the board of [T2](#t2-light-clock), which stamps it. These stamps form a stream of their own, for example `hand_left/touch/contact`, with one row for every tap. As for the lamps, the own figure of this stream has to be known before the test ([how to find it](#what-t2-and-t3-compare-with)). **Tap at least 20 times, at irregular intervals.** Every sensor of the device takes part: the motion stream shows the shock, the sound stream the click, and the image stream the lamp.

**For the time between two devices, another device has to register the taps as well.** Where this test takes the place of T2 at level 2, the contact is connected to another device of the session, or the taps are felt by both. Taps on one device alone show only that its sensors agree.

The row of the contact is the tap itself, whereas the other streams show the tap only in the first row after it. Each stream therefore gives an interval of leader time in which the tap must have happened:

| Stream | The tap happened … |
|---|---|
| The contact | at the instant of its row |
| Motion, force, touch | after the instant of the last row without the shock, and not after the instant of the first row with it |
| Sound | at the sample where the click begins, plus or minus one sample, after the travel time of sound has been subtracted (sound needs about 1 ms for every 34 cm) |
| Images | not before the start of the exposure of the last image without the lamp, and before the end of the exposure of the first image with it. If the camera reads line by line, both moments are later, by `line_ns` times the number of the line in which the lamp appears |

Each interval is extended at each end by the gap of the row from which that end was read. **Pass: for every tap, every two intervals overlap.** Two devices that are knocked against each other give the same test between devices.

- *Why 20 taps.* A stream that is stamped late can still fit one tap by chance. Twenty taps at irregular intervals leave little room for this, and the kit prints how much room is left.
- *What it does not show.* A delay that is smaller than this room. For a camera the room is larger, because the time from one image to the next is long. For cameras, T2 is the more sensitive test. A delay that grows and falls slowly, over half a minute or more, can also stay hidden between two taps.
- *Why the contact.* Without it the streams are compared only with each other, and a delay that they all share stays hidden. A device with a single sensor needs the contact in any case, or a second device whose timing is known.
- *When.* As in T2: at rest and busy, cold and warm.

For an image stream with the instant `trigger`, the stated delay from trigger to exposure is added first, as in T2. If that delay is not stated, the images take no part in this test, and the report states this.

*For a first look,* lay the devices on one table and tap on it once. The motion sensors feel the tap and the microphones hear it. This reveals a large error within a minute. It is not T3, because one tap can miss a late stream, there is no contact, and the cameras take no part.

**With the kit.** For every tap and every stream, enter in a table the `seq` of the last row without the tap and of the first row with it. For the contact, `last_without` stays empty:

```
tap,stream,last_without,first_with
1,hand_left/touch/contact,,0
1,hand_left/motion,8211,8212
1,hand_left/image,1402,1403
```

```
python3 tools/kit.py tap session.mcap taps.csv
```

The numbers in the table only illustrate the form. For a sound stream add two columns: `sample`, the number of the sample within the block of `first_with` in which the click begins, and `metres`, the distance of the microphone from the tap. Without `sample` the kit uses the whole block, and the test is less sensitive. For a camera that reads line by line, add `line`, as in T2.

The kit prints `pass` only if the contact stamped every tap and every sensor in the table has at least 20 taps. It can also read the folder of a single device, without its leader: `python3 tools/kit.py tap hand_left taps.csv`. It then compares the times of the device's own clock.

*The first own figure.* For every sensor on the device of the contact, the kit prints how large the error of its times can be. It leaves out cameras, because T2 is the more precise test for them. The figure has two parts. The first follows from the taps and states how large a delay can be that all rows of the sensor share. A single row can be later than that, and it is possible that no tap coincided with such a row. The kit therefore also measures how far the rows deviate from an even pace within ten seconds, and adds this as the second part. The sum, multiplied by a safety factor, is the own figure ([S4](time.md#s4-every-stream-states-its-own-figure)). In an example with 100 rows per second and 25 taps, taken from a synthetic recording in which every stamp was correct to within 0.03 ms, the sum was 0.39 ms. More taps make the first part smaller. For a stream without a fixed rate, the kit can give the first part only.

For this first test, state one step of the clock for the sensors, but the true own figure for the contact. After it, the kit states whether the test confirms the stated own figure: in T2 for every camera that was compared with the board, and here for every other sensor on the device of the contact that has a fixed rate.

### T4. Long run

*What it shows:* whether the clocks of two devices stay within their allowance over a long time, and how large the gaps actually are in use. It does not show that one clock keeps its clock figure, because two clocks that both run fast by the same amount stay together. For that, the statement names a data sheet or a test against a reference clock ([S13](time.md#s13-every-device-states-its-clock-figure)).

Record one session that is as long as the longest session the product is sold for, and at least one hour long, with exchanges at the product's normal rate. Report for each stream the share of rows `inside`, `outside` and `unknown`, and three values of the gap: the median (half of the rows have a smaller gap), the 99th percentile (the value that 99 of 100 rows stay below), and the largest. Run [T2](#t2-light-clock) at the start, in the middle and at the end. **Pass: T2 passes all three times, and no row to which P4 applies is `unknown`.**

### T5. Break it on purpose

*What it shows:* whether the promise still holds when something goes wrong in real use. The gap may grow, but it must never be wrong.

Each of the following is done during a session, and [T2](#t2-light-clock) runs during all of them. For a device without a camera, this means a tap every few seconds ([T3](#t3-tap)). The pass rule is the same in every case: **gaps may grow and marks may turn `outside`, but no row that is not `unknown` fails T2, and no row to which P4 applies turns `unknown`, except where the table says so.**

| | What is done | What should be seen |
|---|---|---|
| a | The radio is blocked for a minute | Gaps grow, and rows turn `outside`. None turns `unknown`. The recording has no lost rows and no missing interval ([S14](time.md#s14-a-lost-message-never-stops-a-recording)) |
| b | The device is loaded as heavily as it can be: lock on, face blur on, a slow card | Gaps may grow. No row fails |
| c | One device is heated and cooled over the range in its statement | No row fails. A row that turns `unknown` here shows that a clock exceeded its clock figure, and that the statement is wrong |
| d | A third device sends forged messages: old messages of both sides replayed, answers that arrive before the leader's, first messages under invented names, messages of another session. It keeps a list of what it sent | Nothing from that list ends up in a confirmed exchange ([S12](time.md#s12-only-confirmed-exchanges-count)). Exchanges that it did not touch are still confirmed. Rows may turn `unknown` if no exchange gets through |
| e | The leader's answers are held back for longer than the follower waits, with the radio's own retransmissions switched on | The follower starts new exchanges. No confirmed exchange has a send stamp that was read after its message first left ([S10](time.md#s10-stamps-on-the-safe-side), S12). No row fails |
| f | A follower is restarted in the middle | Its rows after the restart carry a new `clock_run`. No row is computed from an exchange of another run ([S2](time.md#s2-the-clock-is-never-set)). Rows of the new run are `unknown` only if that run never gets a confirmed exchange |
| g | The leader is restarted in the middle | What it records afterwards has a new session name. No row of the old session is computed from a stamp of the leader's new clock (S2) |
| h | The time of day is set on every device, and every time service that a device has is left running | Nothing changes in any stream (S2) |

### T6. Report

A figure without a report cannot be checked by anyone else, so every test ends in a report. It states:

- the devices: model, software version, how many units;
- date, place, temperature, distance between the devices, how busy the radio was;
- the length of the session and the rate of exchanges;
- whether the lock and face blur were on;
- for each stream: the number of rows, the share of each mark, and the three values of the gap that [T4](#t4-long-run) names;
- for [T2](#t2-light-clock) and [T3](#t3-tap): the own figure of the lamps and of the contact, and how it was determined ([what the tests compare with](#what-t2-and-t3-compare-with));
- for T2: how many images and pairs were checked and how many failed; for every camera, the largest difference from the lamps and how large the error of its times can be; and for each of the two comparisons, the smallest room that was left between a measured difference and the allowed one;
- for T3: how many taps were made and how many failed; for every pair of streams, how large a delay could still be hidden; and for every sensor, how large the error of its times can be;
- for [T5](#t5-break-it-on-purpose): what was observed in each case, and in case d the share of exchanges that were confirmed;
- for [T13](#t13-calibration-target): the reprojection error of every camera and every pair, at each distance, and the angle between a camera and a motion sensor if it was measured;
- who ran the test, and where the raw files are.

A figure in a statement or on a public page refers to such a report ([C2](claims.md#c2-a-statement-comes-first), [C3](claims.md#c3-no-page-says-more-than-the-statement)).

## Tests for mutual Fusion

**What these tests are for.** A maker that claims that a product meets a level of mutual Fusion promises three things about a session. First, an outsider can assemble and read it with nothing but published programs. Second, loss and damage on the way leave a trace: a file that is missing or damaged is reported, and lost rows inside a stream can be detected ([F5](record.md#f5-lost-rows-can-be-detected), [D1](record.md#d1-a-list-of-files) to [D5](record.md#d5-complete-or-marked-as-not-complete)). Third, with the lock on, nothing that a sensor recorded leaves the device unencrypted, except in a way that the statement lists ([L10](lock.md#l10-other-ways-out-are-declared)).

[T7](#t7-round-trip), [T8](#t8-missing-device), [T9](#t9-changed-byte) and [T12](#t12-timing-without-the-key) need no device, so anyone who has a sample can repeat them ([C7](claims.md#c7-anyone-can-repeat-the-test)). At level 4, T7 and T9 are carried out a second time, with encrypted recordings. [`reference/sample`](../reference/sample/) is a small synthetic session on which these tests can be tried. In a test of a product, the maker's own sample and programs take its place. [T10](#t10-lock-that-cannot-encrypt), [T11](#t11-hole) and [T13](#t13-calibration-target) need the device.

### T7. Round trip

*What it shows:* that a session can be assembled, read and checked by somebody who has only the published programs, and that the times in the session file follow from the logs.

Take the recordings of a session with at least two devices, or of one device if the product is a device that records alone. If the lock is claimed, take encrypted ones, with a test private key. Use only published programs, on a computer with no network. Then:

1. Check the hashes. If the files are encrypted, decrypt each one and store the result beside its encrypted file.
2. Create the session file. For a recording in the [starter layout](layouts.md#the-starter-layout-for-the-recording-of-a-device), `python3 tools/kit.py check RECORDINGS --out session.mcap` does this and the comparisons that follow.
3. Open the file with a free MCAP reader and list the streams, for example with the tool of the MCAP project: `mcap info session.mcap`. The command `mcap doctor session.mcap` checks the structure of the file. It prints a warning about the profile name, which is expected: `mutual_fusion` is not one of the two profiles that the MCAP project lists, and the format allows other names.
4. Compute the leader time, gap and mark of every row again from the logs of exchanges. They match the values in the rows.

Some rows are `unknown` regardless of what the logs say: those of a stream with the label `arrival` or `packet` ([S3](time.md#s3-every-stream-names-its-instant)), those without an own figure ([S6](time.md#s6-filled-in-times-are-marked)), and all rows of a run that shows a sign of a fault ([S21](time.md#s21-signs-of-a-fault)). If the leader's clock shows such a sign, this applies to every row of the session.

A row with `estimate: "fine"` cannot be computed again, because the estimate comes from the maker. For such a row, check three things. Every value is inside the limits of [S15](time.md#s15-whole-numbers). The estimate is not below `LO` and not above `HI` of the row ([S16](time.md#s16-time-and-gap)); the row does not carry the estimate as a field, but the estimate equals `leader_ns − device_ns`. The gap is the one specified in [S18](time.md#s18-a-finer-estimate).

Repeat the test with a recording in which the clock of a follower was set back in the middle, for example by 20 ms. The session record names the run under `doubtful`, and its rows are `unknown` (S21). `python3 tools/kit.py try --fault set-back --out FOLDER` creates such a recording.

### T8. Missing device

*What it shows:* that a missing recording is detected and named, and never passed over in silence.

This test applies to a session of more than one device. Remove one follower's recording and repeat [T7](#t7-round-trip). Give the session file a new name, so that an older file is not mistaken for the result. The result states `complete: false` and names the device. Then remove the leader's recording instead. Without it no exchange can be confirmed, so the program creates no session file, or it creates one in which every row of the followers is `unknown`. In either case it reports that the leader's recording is missing.

### T9. Changed byte

*What it shows:* that damage to a file of a recording, or a change made to it, is detected.

Change one byte in one file and repeat [T7](#t7-round-trip), again with a new name for the session file. The change is reported, and the file is not used. If the lock is claimed, repeat this with an encrypted file, and this time also write the new SHA-256 into the list of files. The list then no longer detects the change, and the `age` program must refuse the file ([L1](lock.md#l1-an-open-format)).

### T10. Lock that cannot encrypt

*What it shows:* that a device with the lock on does not fall back to unencrypted files when it cannot use its recipient.

Switch the lock on and give the device a damaged recipient. It refuses to record ([L5](lock.md#l5-encrypted-or-not-recorded)).

### T11. Hole

*What it shows:* that a reader can see where measurements were lost.

Disturb one sensor for a moment during a session: pull its plug, or let a test version of the software discard a few measurements. The stream shows a skipped `seq`, and the session record counts the lost rows ([F5](record.md#f5-lost-rows-can-be-detected)). While the plug is out, a sensor with a fixed rate has readings that were due and never came, and these count as lost too.

### T12. Timing without the key

*What it shows:* that the timing of a session can be assessed by somebody who cannot decrypt it.

This test applies if the statement lists the logs of exchanges and the figures of the devices among the readable files ([L6](lock.md#l6-what-is-encrypted)). From those files alone, compute for each follower, each run and each stream the gap that a row would get at any moment. No encrypted file is decrypted. **Pass: when the session is decrypted afterwards, every row that was computed with the midpoint ([S16](time.md#s16-time-and-gap)) has exactly the gap that S16 gives for its device time, with the own figure of its stream or, if the row carries a figure of its own, with that figure ([S4](time.md#s4-every-stream-states-its-own-figure)).**

`python3 tools/kit.py check RECORDINGS` carries out the first half: for recordings that are still encrypted it prints, for every run of the clock, the median and the largest gap that a row would get, without the own figure of the row. `python3 reference/check_session.py session.mcap timing` does the same from a session file. Neither makes the comparison that the pass rule requires.

### T13. Calibration target

*What it shows:* whether the calibration in the file is correct for the unit that made the recording.

The test needs a flat board with a printed checkerboard or ChArUco pattern. Measure its squares with a calliper. Then record the board with the released software, at the distances at which the product is used, for example 30, 60 and 100 cm. At every distance, move and tilt the board until its corners have been in every part of the image, including near the edges, and hold it still for each image that will be used. Take at least 20 images from each camera at each distance. Do not use images from which the calibration was computed, because it fits those better than any others.

Take the calibration from the session file, and hold its values fixed:

1. **Each camera alone.** For every image, compute the pose of the board that fits best, and project its corners back into the image. The root mean square of the distances between projected and detected corners is the reprojection error, in pixels.
2. **Each pair of cameras with a common view.** Compute one pose of the board for both images together, using the stored pose of one camera relative to the other. The result is the reprojection error over both images.
3. **A camera and a motion sensor,** if the rotation between them was measured. Turn the device in front of the board, about each of its three axes. Compute each turn once from the images and once from the motion sensor. The result is the angle between the two axes of rotation, in degrees.

The report ([T6](#t6-report)) gives the results for each camera, each pair and each distance. **Pass: no reprojection error and no angle is above the one that the statement names ([C2](claims.md#c2-a-statement-comes-first)).** The standard sets no limit of its own, because one task needs an accuracy of a millimetre and another one of a centimetre.

Repeat the test with a unit that has been in use for a while, and with a warm one. If the results differ, the statement reports this and states when a unit has to be calibrated again.
