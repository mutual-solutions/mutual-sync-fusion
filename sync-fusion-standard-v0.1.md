# mutual Sync and mutual Fusion: a standard for time-aligned, calibrated multi-device recordings for robot learning

**Technical standard · version 0.1 · 31 December 2026 · [mutual](https://mutual.solutions)**

> This is a first version, and it will change. Please report corrections and comments as issues in the [public repository](https://github.com/mutual-solutions/mutual-sync-fusion). The standard is published by mutual, which itself makes recording devices.
> © 2026 [mutual.solutions](https://mutual.solutions). This text is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): it may be copied, translated and changed if mutual.solutions is named, the licence is linked, and changes are indicated. The accompanying programs are under the MIT licence.

## Abstract

Robots can learn from recordings of people at work, captured by several body-worn devices with independent clocks. When these clocks drift apart, the images and the hand motion no longer match. When the calibration of a camera is wrong, the depth and motion estimated from its images are wrong too. A model trained on such recordings can perform worse.

We specify two complementary standards for such recordings. mutual Sync assigns each image and sensor reading a time on a shared timeline with a guaranteed bound on its error, and marks a reading as `unknown` when no bound can be guaranteed. mutual Fusion stores all streams of a session in one open file, together with the calibration of every camera. The file shows which readings are missing and how the data were changed before they were stored, and its content can be encrypted for its owner.

We tested some of the rules in a simulation in which a robot hand learns to pick a block from a moving belt. The recordings come from a camera and a sensor on the hand. With perfect recordings, the mean success rate was 99%. When the two clocks were 20 ms apart, it was 47%, even with 2,000 recordings. With the timing corrected by the rule of the standard, 20 recordings gave 93%. Seven other faults, such as lost readings or a wrong calibration, also lowered the success rate. With the corresponding rule applied, it was again 99% or 100%. In a second setup, in which the camera also reported the hand position, most losses were smaller. The arithmetic behind the time bound is proved in [Lean 4](https://lean-lang.org). We will continue to improve the standard with tests on real devices and further simulations.

## 1. Introduction

A robot can learn a manipulation task from recordings of people performing it. Typically, a head-mounted camera films the scene while sensors on the hands measure motion. Before training, these recordings have to be combined so that each image is paired with the motion of the same instant. If images and motion do not match, the trained model can perform worse.

*Time.* Each device has its own clock. A clock may run 20 parts per million fast or slow, so two ordinary clocks set to the same time can differ by 20 ms after about eight minutes. An image that is timestamped only on arrival at the program is late in every recording. In 20 ms, a block on a belt moving at 1 m/s travels 2 cm, and in our simulated task the gripper misses the block if it closes more than 1 cm from its centre.

*Completeness.* A sensor can lose single readings or stop for a while. If the file does not record this, a program that pairs the streams by counting shifts every later pair.

*Geometry.* Metric depth from a stereo pair, and any geometric measurement reconstructed from several cameras, depends on the lens parameters and relative poses of that particular unit. If they are missing or wrong, the resulting error looks like a property of the scene. A camera turned by 1 degree against its calibration, for example, places an object 60 cm away about 1 cm to the side of its true position. If it is one of two stereo cameras that sit 6 cm apart, and it is turned towards the other one or away from it, the computed depth of that object is wrong by about 10 cm.

This standard specifies how to record so that these errors are reduced, and so that those which can be detected from the recording are visible. An image or sensor reading receives a time on one shared timeline and a guaranteed bound on its error, for example 0.24 ms. If no bound can be guaranteed, it receives no time and is marked. Readings are numbered, so that a missing one can be detected. For each calibration value, the file states whether it was measured, comes from the design, or is unknown.

**Results in simulation.** We simulated a robot hand that learns to pick a block from a moving belt ([Section 11](#11-evidence-the-cost-of-faulty-recordings)). With perfect recordings, it succeeded in 99% of the trials. Figure 1 shows the success rate with eight faults: six in the recordings, such as clocks that are 20 ms apart, and two in how the recordings were used. Each fault lowered the success rate. The standard has a rule for each of them, and applying it gave 99% or 100%.

![Eight faults, and how often the robot hand then lifts the block: 14 to 96 percent without the rule of the standard, 99 or 100 percent with it](figures/success-by-rule.svg)

*Figure 1. Success rate for eight faults, without and with the corresponding rule. Each value is the mean over three belt speeds (about 0.2, 0.5 and 1 m/s) in the first of two runs. In a second run with newly generated recordings and newly trained models, the values without the rule differed from these by less than 8 percentage points, and with the rule the success rate was again 99% or 100% ([results](training-test/RESULTS.md)).*

### 1.1 How this standard was prepared

mutual set the aim, read the drafts and made the decisions. An AI system, Claude, wrote most of the text, the programs and the figures to our instructions. Because both an AI system and its supervisors can be wrong, we checked the most important parts by means that do not depend on the author:

- *Proof.* The arithmetic behind the time bound is proved: while the devices satisfy five conditions, no time is more wrong than the file states. The proof checker Lean 4 verified every step ([what is proved](details/proof.md#what-is-proved), [Lean files](details/proof.md#the-files-and-how-to-run-them-again)).
- *Simulation of the arithmetic.* A program simulates two devices whose clocks drift and whose messages are delayed, deliberately and as far as the standard allows, by amounts that vary between recordings. Because the true time is known in simulation, the bound can be tested directly. In 3,000 simulated recordings it held for all 1.2 million times ([program](reference/simulate.py), [output](reference/results/simulate-3000.txt)).
- *Fault injection.* We introduced one fault into each of a further 17,600 simulated recordings, for example a clock set back during the recording, to determine which faults can be detected from the files and which cannot ([program](reference/broken.py), [output](reference/results/broken-400.txt), [results](details/time.md#what-the-file-shows-and-what-it-does-not)).
- *Training experiment.* The simulated picking task above shows how much each of eight faults lowers the success rate of a trained model, and whether the corresponding rule restores it ([results](training-test/RESULTS.md), [programs](training-test/README.md)).

All of this material accompanies the standard and can be rerun. We will continue with tests on real devices and further simulations.

## 2. Overview

![Three devices exchange messages, a program puts their recordings on one timeline in one file, and a model learns from it](figures/overview.svg)

*Figure 2. Devices exchange messages while recording; a converter places their streams on one timeline in one file.*

A person who demonstrates a task wears several devices, each with its own clock. The standard has two parts, mutual Sync and mutual Fusion, and "this standard" refers to both.

**mutual Sync specifies time.** The devices exchange short messages and record when each message left and arrived. From these logs a program computes, for every row (one image or one sensor reading), its time on the shared timeline and a bound on the error of that time, called the *gap*. An image may, for example, have been taken at 26 000.7 ms with a gap of 0.24 ms. The gap is computed for each row, and it holds as long as the devices follow the rules. The standard does not set it in advance as a tolerance. The rules of mutual Sync are in [Section 4](#4-mutual-sync-device-level-1-one-device-whose-times-are-right) for one device and in [Section 5](#5-mutual-sync-session-level-2-several-devices-on-one-timeline) for several devices.

**mutual Fusion specifies the file.** The recordings of all devices are stored in one open file. Fusion here means a common container: each sensor's data are kept as measured, and streams are not merged. The file shows which readings are missing, and it lists every change that was made to the data before they were stored, such as face blurring. It also contains the calibration of every device. A recording that is delivered twice is counted only once. The rules of mutual Fusion are in [Section 6](#6-mutual-fusion-record-level-3-one-open-file-for-the-session), and those for encryption are in [Section 7](#7-mutual-fusion-locked-level-4-encrypted-for-the-owner).

**Encryption.** Devices may record for weeks far from the organisation that ordered the recordings, and a memory card is quickly copied. When encryption (the *lock*) is on, only the owner of the recordings can decrypt them, so a copied or stolen card does not expose the people recorded. The owner decides whether the lock is on.

## 3. How to use this standard

### 3.1 The four levels

A product can meet the standard at one of four levels. A product may be a single device, such as a head camera, or a set, such as a camera, two gloves and the program that combines their recordings. Each level builds on the previous one, except that a device recording alone proceeds from level 1 to level 3. The letter of a rule indicates its subject: S (time) belongs to mutual Sync; F (file), D (delivery) and L (lock) belong to mutual Fusion; T denotes a test.

| Level | What it means | Rules | Tests to pass |
|---|---|---|---|
| **1. [mutual Sync Device](#4-mutual-sync-device-level-1-one-device-whose-times-are-right)** | One device that guarantees a bound on the error of its times | [S1](details/time.md#s1-one-clock) to [S8](details/time.md#s8-one-leader), [S13](details/time.md#s13-every-device-states-its-clock-figure), [S15](details/time.md#s15-whole-numbers), [S17](details/time.md#s17-rows-of-the-leader), [S19](details/time.md#s19-the-mark), [S21](details/time.md#s21-signs-of-a-fault) | [T1](details/tests.md#t1-test-vectors); [T2](details/tests.md#t2-light-clock) if it has a camera; [T3](details/tests.md#t3-tap); and the report [T6](details/tests.md#t6-report) |
| **2. [mutual Sync Session](#5-mutual-sync-session-level-2-several-devices-on-one-timeline)** | Several devices on one timeline | S1 to S21 | The same, and [T4](details/tests.md#t4-long-run), [T5](details/tests.md#t5-break-it-on-purpose) |
| **3. [mutual Fusion Record](#6-mutual-fusion-record-level-3-one-open-file-for-the-session)** | One open file for the whole session, with the calibration of its devices, in which missing data are named as far as a file can show them | Level 1 for a device that records alone, level 2 for several; and [F1](details/record.md#f1-one-session-name) to [F13](details/record.md#f13-what-a-person-adds-later-is-kept-apart), [D1](details/record.md#d1-a-list-of-files) to [D8](details/record.md#d8-a-refusal-names-its-reason) | Those of level 1 or 2, and [T7](details/tests.md#t7-round-trip), [T9](details/tests.md#t9-changed-byte), [T11](details/tests.md#t11-hole); [T8](details/tests.md#t8-missing-device) for several devices; [T13](details/tests.md#t13-calibration-target) if the calibration contains measured values |
| **4. [mutual Fusion Locked](#7-mutual-fusion-locked-level-4-encrypted-for-the-owner)** | The same, encrypted for its owner | Level 3, and [L1](details/lock.md#l1-an-open-format) to [L12](details/lock.md#l12-a-buyer-gets-a-copy-for-the-buyers-own-key) | The same, with encrypted recordings in T7 and T9, and [T10](details/tests.md#t10-lock-that-cannot-encrypt); [T12](details/tests.md#t12-timing-without-the-key) if the logs of exchanges stay readable |

A rule binds whoever performs the action it describes: a glove timestamps its rows, and a program creates the session file from them. Such a program accompanies the standard. [Which rules bind whom](details/claims.md#which-rules-bind-whom) gives the full assignment.

### 3.2 Device makers

[How to meet the standard](how-to-meet-the-standard.md) covers the levels step by step. The accompanying program reads a recording and reports, for every rule that files can show, whether it holds and what to do if it does not:

```
python3 tools/kit.py check YOUR-RECORDING
```

### 3.3 If you order recordings, or buy them

- Request level 3, or level 4 if the images show people and their homes.
- Request the maker's statement, which gives the levels the product meets and the tests that support them ([C2](details/claims.md#c2-a-statement-comes-first)).
- Ask what fraction of rows has a gap below 1 ms, or below the limit your task requires ([U2](details/training.md#u2-choose-the-bar-for-your-task)).
- Ask that every session begin and end with a clap. Every device records it, so the devices' times for it have to agree.
- Check a sample with the same program before ordering more. It should contain the calibration of every camera, with each value identified as measured, design or unknown, and the reprojection error of the measured ones ([F6](details/record.md#f6-the-calibration-is-included)).

These requests have to be made before recording, because a gap cannot be added afterwards to a recording made without these rules. If you order a level 4 recording as its owner, the session file is created on your side, because only you hold the private key ([D6](details/record.md#d6-decrypted-in-one-place)); the converter accompanies the standard. A recording bought from its owner is delivered as a copy encrypted for the buyer's own key ([L12](details/lock.md#l12-a-buyer-gets-a-copy-for-the-buyers-own-key)).

Readers who do not build devices can proceed to [Section 8](#8-training-with-session-files).

### 3.4 Conventions

Two further letters are used: U denotes recommendations for training, and C denotes rules about claims. A device, program or file that breaks a rule does not meet the standard. *Should* permits a departure for a good reason, which must then be stated. *May* means permitted but not required. Each rule is given here in short form, and its label links to the full text with special cases, field names and test procedures. The full texts are part of the standard and prevail where they differ from the short form.

### 3.5 Terminology

| Term | Meaning |
|---|---|
| **Row** | One image, one motion reading or one block of sound |
| **Stream** | All rows of one sensor, in order |
| **Session** | One stretch of recording by one device, or by several together |
| **Leader**, **follower** | The leader is the device whose clock is the timeline of the session. Every other device is a follower |
| **Stamp** | One reading of a device's clock; a timestamp |
| **Exchange** | Two short messages between a follower and the leader, one in each direction |
| **Own figure** | A bound on the error of a row's device time. It is one component of the gap |
| **Gap** | The guaranteed bound on the error of a row's time on the timeline |
| **Bar**, **mark** | The bar is the largest gap accepted: 1 ms, or the value named by the session. The mark of a row is `inside` or `outside` the bar, or `unknown` if nothing can be guaranteed |
| **Run** | The interval from one start of a device's clock to the next. A restart begins a new run |
| **Calibration** | The intrinsic parameters of every camera (focal length, principal point and lens distortion), and the poses of a device's sensors relative to one reference camera or, without a camera, to one reference sensor. A pose is a position and a rotation |
| **Converter** | The program that creates the session file from the recordings of all devices |
| **Owner** | Whoever the recording is made for, usually the organisation that ordered it. The owner decides who may decrypt it |

All times in files are integer nanoseconds. One millisecond (ms) is 1 000 000 ns.

## 4. mutual Sync Device (level 1): one device whose times are right

Level 1 is also useful for a device that records alone: its images, motion readings and sound then agree in time to within a guaranteed amount.

**[S1](details/time.md#s1-one-clock). One clock.** A device usually has several clocks, for example a time-of-day clock and a counter that starts with the device. All times in its recording must come from the same one. Every row carries `device_ns`, the reading of this clock at the instant that the stream names ([S3](details/time.md#s3-every-stream-names-its-instant)). Two clocks in one device drift apart, and a reader cannot tell by how much.

**[S2](details/time.md#s2-the-clock-is-never-set). The clock is never set.** Nothing sets this clock during a session, and it never runs backwards. A service that corrects the time of day, such as NTP, should use a different counter. If it changes the rate of this one, the clock figure ([S13](details/time.md#s13-every-device-states-its-clock-figure)) must account for the change. A clock set back by 20 ms shifts every later row by 20 ms relative to the other devices.

If the clock starts anew, for example after a restart, the rows carry a new number, `clock_run`, and times from two runs are never compared. A leader, or a device that records alone, then begins a new session. A follower continues in the same session if it has kept the session name and the last run number; otherwise it records alone under a new name. If the clock advances in steps, for example of one microsecond, the device states the step size and includes it in every own figure ([S4](details/time.md#s4-every-stream-states-its-own-figure)).

**[S3](details/time.md#s3-every-stream-names-its-instant). Every stream names its instant.** The stream states which moment its times refer to, for example the start of the exposure or the trigger signal. A stream that names the trigger also states the delay from trigger to exposure, or that this delay has not been measured. If only the arrival time of the data is known, the label is `arrival`, and no row of that stream is placed on the timeline. Without this information, "taken at 5.000 s" can refer to moments 10 ms apart.

**[S4](details/time.md#s4-every-stream-states-its-own-figure). Every stream states its own figure.** `own_ns` is also a guarantee: the largest error a time can have within the device. A maker whose figure rests on measurement alone takes the largest error that the test cannot rule out and multiplies it by a stated safety factor. An accurate timeline does not help if a device timestamps its rows 3 ms late and the file does not state this.

**[S5](details/time.md#s5-images-carry-their-exposure). Images carry their exposure.** Every image row includes its exposure time, and every image stream the line-to-line delay (rolling shutter). In dim light an exposure lasts many milliseconds.

**[S6](details/time.md#s6-filled-in-times-are-marked). Filled-in times are marked.** A row whose time was not measured carries `filled: true`. If the device cannot bound the error of such a time, the row has no own figure and its mark is `unknown`. An invented time is otherwise indistinguishable from a measured one.

**[S7](details/time.md#s7-the-time-of-day-is-kept-apart). The time of day is kept apart.** It may be recorded with its source and its error, but it is never used to order rows or to align streams or devices. It comes from a network or a phone and jumps when it is corrected.

**[S13](details/time.md#s13-every-device-states-its-clock-figure). Every device states its clock figure.** The clock figure bounds how fast or slow the clock can run over the whole temperature range. It is given in whole parts per million, rounded up, for example 20. The maker takes it from the data sheet of the crystal that drives the clock, or from a test against a reference clock. The figures of a follower and its leader, plus 2 for the small errors of the calculation, form the *allowance*, which bounds the rate at which their clocks can move apart. It is at most 1000. The gap has to include this drift because the clocks continue to diverge between exchanges.

A device that records alone is its own leader and names its own session ([S8](details/time.md#s8-one-leader)). The gap of its rows is their own figure ([S17](details/time.md#s17-rows-of-the-leader)). Level 1 includes four further rules, [S15](details/time.md#s15-whole-numbers), S17, [S19](details/time.md#s19-the-mark) and [S21](details/time.md#s21-signs-of-a-fault). They are the task of the converter and are described under level 2. The converter that accompanies the standard follows them.

## 5. mutual Sync Session (level 2): several devices on one timeline

### 5.1 Devices

**[S8](details/time.md#s8-one-leader). One leader.** One device leads, and it is determined before recording starts. Its clock is the timeline. It gives the session a name of 128 random bits, which every device writes into its recording.

**[S9](details/time.md#s9-the-exchange). The exchange.** A follower and the leader each send the other one message. Both read their clocks twice, once for the message they send and once for the message they receive, which gives four stamps.

![One exchange between a hand and a head camera, with its four stamps](figures/one-exchange.svg)

Because a message cannot arrive before it was sent, the four stamps bound the difference between the two clocks from both sides. The bounds are valid for any message delay; a slow message only widens them.

**[S10](details/time.md#s10-stamps-on-the-safe-side). Stamps on the safe side.** A device reads its clock *before* a message leaves and *after* a message has arrived. If the clock advances in steps, one step is added to every receive stamp. Each message should carry the stamps of its sender so that the other side can log them too. A stamp that errs on the safe side enlarges the gap, whereas one that errs on the other side makes it false.

**[S11](details/time.md#s11-both-sides-keep-a-log). Both sides keep a log.** Every exchange, including one that received no answer, is one row in the follower's log and, if the leader answered the question, one in the leader's. Nothing is averaged or discarded. The stamps are the evidence from which anyone can recompute the times.

**[S12](details/time.md#s12-only-confirmed-exchanges-count). Only confirmed exchanges count.** Every message carries a fresh, unpredictable random number of at least 64 bits, and the second message repeats the number of the first. An exchange counts only if both logs contain it exactly once, with the same numbers and, where both have them, the same stamps. A message that is sent again receives a new number. This excludes old, mismatched and forged messages.

**[S14](details/time.md#s14-a-lost-message-never-stops-a-recording). A lost message never stops a recording.** The devices continue. The gaps are larger in that interval, and each row is stored with its own.

**[S20](details/time.md#s20-an-exchange-every-2-seconds). An exchange every 2 seconds** is recommended, and the interval between two exchanges should not exceed 10 seconds. Exchanges should begin before the first row and continue until after the last. The gap grows between exchanges, and frequent exchanges reveal a clock fault sooner.

### 5.2 Converter

**[S15](details/time.md#s15-whole-numbers). Whole numbers.** The converter computes in integer nanoseconds within stated limits. Two converters given the same inputs therefore assign every row the same time and the same gap, to the nanosecond.

**[S16](details/time.md#s16-time-and-gap). Time and gap.** Every confirmed exchange gives an interval for the difference between the two clocks. The interval widens with the distance of the row from the exchange, because the clocks drift. The converter intersects all intervals and takes the midpoint. The device time plus this difference is the time on the timeline, `leader_ns`. Half the width of the intersection, plus the own figure of the row, is the gap, `gap_ns`.

**[S17](details/time.md#s17-rows-of-the-leader). Rows of the leader** keep their device time, since the leader's clock is the timeline. Their gap is the own figure ([S4](details/time.md#s4-every-stream-states-its-own-figure)).

**[S18](details/time.md#s18-a-finer-estimate). A finer estimate** than the midpoint may be supplied by the maker. If it lies inside the interval, it is used and the row carries `estimate: "fine"`; the gap then extends from the estimate to the farther end of the interval, plus the own figure. If it lies outside, the midpoint is used.

**[S19](details/time.md#s19-the-mark). The mark.** `inside` means that the gap is at most 1 ms, or another bar that the session names. `outside` means that the gap is larger; the time is still correct to within it. `unknown` means that nothing can be guaranteed, and the row receives no time. The standard does not prescribe how small the gaps of a product must be. The maker's statement reports them ([C2](details/claims.md#c2-a-statement-comes-first)).

![The gap grows between exchanges, and rows whose gap is above 1 ms are marked outside](figures/gap-between-exchanges.svg)

**[S21](details/time.md#s21-signs-of-a-fault). Signs of a fault.** The converter looks for evidence that a device broke a rule: its times fall back, two of its exchanges contradict each other, or the leader's clock began anew. If it finds any, every row of that run becomes `unknown`, and the file names the fault. If the leader is affected, this applies to every row of the session. A missing time is preferable to a wrong one.

### 5.3 Conditions for a valid gap

The gap is valid while five conditions hold. A device can be designed so that they are hard to violate. If one is violated nevertheless, the file often shows it and [S21](details/time.md#s21-signs-of-a-fault) excludes the rows; device tests detect much of the remainder. The values in the table are for an exchange every 2 seconds. With fewer exchanges, larger faults also remain hidden.

| Condition | How to build it in | What the file shows if it is violated | What only a test shows |
|---|---|---|---|
| The clock never runs backwards ([S2](details/time.md#s2-the-clock-is-never-set)) | Use a counter that no program can set. The function that reads it starts a new `clock_run` if a reading is smaller than the last | Times fall back, or exchanges contradict each other | Small jumps, below about 2 ms, and jumps after the last exchange ([T5](details/tests.md#t5-break-it-on-purpose)) |
| Stamps are on the safe side ([S10](details/time.md#s10-stamps-on-the-safe-side)) | Put the send stamp into the message, so that it is read before the message leaves | Exchanges contradict each other | Stamps that are late by less than about half a millisecond, or only occasionally (T5) |
| The clocks keep their figures ([S13](details/time.md#s13-every-device-states-its-clock-figure)) | Take the figure from the data sheet, for the whole temperature range | Exchanges contradict each other | A clock that is only slightly too fast or too slow ([T4](details/tests.md#t4-long-run), T5, or a test against a reference clock) |
| The four stamps belong together ([S12](details/time.md#s12-only-confirmed-exchanges-count)) | Random numbers in every message | The two logs disagree, and the exchange does not count | A forged exchange that both logs contain. The random numbers are there to exclude it (T5) |
| Device times are correct to within the own figure ([S3](details/time.md#s3-every-stream-names-its-instant), [S4](details/time.md#s4-every-stream-states-its-own-figure)) | Timestamp at the sensor, not when the data reach the program | Nothing, unless the row after a late one receives an earlier time | Rows that are late by a constant amount, or that waited in a queue ([T2](details/tests.md#t2-light-clock), [T3](details/tests.md#t3-tap)) |

Clocks are set back in practice, both by time services and by attackers ([two cases](details/time.md#s2-the-clock-is-never-set)). We introduced such faults into thousands of simulated sessions with an exchange every 2 seconds. The large faults were detected in every session: a clock set back by 2 ms or more between two exchanges, send stamps that were all 0.5 to 1 ms late, and clocks that drifted twice as fast as allowed. Smaller faults of these kinds could pass undetected, and times were then wrong by up to about 0.7 ms more than their gap states ([table](details/time.md#what-the-file-shows-and-what-it-does-not)). After the last exchange, much larger jumps go undetected because nothing can contradict the clock any longer. For this reason [S20](details/time.md#s20-an-exchange-every-2-seconds) asks for an exchange after the last row.

A device built to deceive cannot be detected from its own files. External evidence helps: the lamps of test T2, or a clap at the beginning and end of a session that every device records.

## 6. mutual Fusion Record (level 3): one open file for the session

### 6.1 Record

**[F1](details/record.md#f1-one-session-name). One session name** appears in every recording. Recordings with the same name belong together.

**[F2](details/record.md#f2-one-stream-for-every-sensor). One stream for every sensor**, with a readable name composed of place, kind and, if needed, a detail, such as `hand_left/motion` or `head/image/left`.

**[F3](details/record.md#f3-nothing-is-mixed). Nothing is mixed.** Rows are stored as measured, with their own times. Images are not joined, and rows are not moved, dropped or repeated to make streams fit. Measurements can always be processed later, but processing cannot be undone.

**[F4](details/record.md#f4-changes-are-declared). Changes are declared.** For every change made to a measurement before it is stored, such as compression, face blurring or filtering, the file states what was done, where, with which settings and from which row on.

**[F5](details/record.md#f5-lost-rows-can-be-detected). Lost rows can be detected.** Every row has a counter, `seq`. If a row is lost, or the sensor falls silent, the counter skips. A single undetected loss in the left camera shifts every later stereo pair by one.

**[F6](details/record.md#f6-the-calibration-is-included). The calibration is included** in every session. It covers every camera and, for a device with several cameras or sensors, their poses relative to one reference camera. Each value is marked as measured, taken from the design, or unknown. [Section 6.2](#62-calibration) describes what the calibration contains.

**[F7](details/record.md#f7-tags-are-data). Tags are data.** The task, the place and the operator are treated like sensor data, also by the lock.

**[F8](details/record.md#f8-one-open-file). One open file.** All streams of all devices are in one MCAP file. MCAP is an open format that free programs can read.

**[F9](details/record.md#f9-five-fields-on-every-row). Five fields on every row:** `seq`, `device_ns`, `leader_ns`, `gap_ns`, `mark`. They are followed by the sensor values and a few fields that some rules add. Only the rows of exchange logs have fields of their own instead.

**[F10](details/record.md#f10-the-session-record). The session record** is one short document in the file. It names the devices, the streams, their figures, the changes, the state of the lock, and what is missing.

**[F11](details/record.md#f11-a-device-may-write-a-layout-of-its-own). A device may write a layout of its own** if its maker publishes a description of it and a free converter that works without the maker's servers. Both already exist for the [starter layout](details/layouts.md#the-starter-layout-for-the-recording-of-a-device).

**[F12](details/record.md#f12-a-long-session-may-be-split). A long session may be split** into numbered parts, each of which carries the whole session record.

**[F13](details/record.md#f13-what-a-person-adds-later-is-kept-apart). What a person adds later is kept apart** from what the devices recorded, with who added it and when.

### 6.2 Calibration

A device needs a calibration if it has a camera, or several sensors of the kinds image, depth, motion and force. The device is calibrated as a unit. Its calibration contains:

1. *Intrinsic parameters of each camera:* the lens model with every value it needs, and the image size to which the values apply. They describe the images as stored: a change of resolution or crop requires values that match it.
2. *Extrinsic parameters:* the pose of every other camera, motion sensor and force sensor relative to one reference camera of the same device, given as the translation and rotation that map coordinates from that sensor into the frame of the reference camera. [The layout](details/layouts.md#a-calibration) fixes the axes and the units. A stereo pair has one such pose, and a six-camera rig has five. A device without a camera takes one of its sensors as the reference.
3. *Quality:* for each camera and each pair of cameras with measured values, the reprojection error in pixels: the root-mean-square distance between the places where the calibration predicts the corners of a printed pattern and the places where the image shows them. The images are ones that were not used to compute the calibration. For a pair, both images share one pose of the pattern, and the stored values are held fixed.
4. *Provenance:* the serial number of the unit, the date, the method, and for each value one of the words `measured`, `design` or `unknown`. A design value must not be presented as measured.

If a sensor is displaced, replaced, or repaired in a way that may affect its optics or mounting, the calibration must be checked and, where necessary, renewed. Settings that change the intrinsic parameters during a session, such as autofocus, zoom and image stabilisation, are switched off, or every row carries its own values. Cameras whose views do not overlap never see the same scene point at once. For these the maker states how their relative pose was obtained and checked, for example with a rigid target of known geometry.

The standard sets no limit for the reprojection error, as it sets none for the gap. The maker's statement reports the figure and the test behind it ([C2](details/claims.md#c2-a-statement-comes-first), [T13](details/tests.md#t13-calibration-target)). The poses of separate devices relative to one another are not part of the calibration, because they change with every movement.

### 6.3 Delivery

**[D1](details/record.md#d1-a-list-of-files). A list of files.** Every device lists its files with name, size and SHA-256, each as soon as it is closed.

**[D2](details/record.md#d2-delivered-means-confirmed). Delivered means confirmed.** A file is delivered when the receiver has read it back from its storage and its size and SHA-256 match.

**[D3](details/record.md#d3-deleted-only-after-the-confirmation). Deleted only after the confirmation.** Until then the device keeps the file.

**[D4](details/record.md#d4-nothing-is-overwritten). Nothing is overwritten.** A second file of the same name is kept beside the first. It may be refused only if the first was confirmed.

**[D5](details/record.md#d5-complete-or-marked-as-not-complete). Complete, or marked as not complete.** If a device or a file is missing, the session record states which.

**[D6](details/record.md#d6-decrypted-in-one-place). Decrypted in one place.** With the lock on, the session file is created where the private key is used, and nowhere else.

**[D7](details/record.md#d7-counted-once). Counted once.** The receiver keeps a register of all sessions and files it has accepted. An item that arrives a second time is reported and not counted again. Recording work is often paid by the hour, and a session that appears twice in a training set is weighted twice.

**[D8](details/record.md#d8-a-refusal-names-its-reason). A refusal names its reason.** Whoever refuses a session should state which check failed, and for which rows.

## 7. mutual Fusion Locked (level 4): encrypted for the owner

![The device, the card and the cloud cannot read a locked recording. The owner and the buyer can](figures/lock.svg)

The owner generates a pair of keys. The *public key* can only encrypt and is given to the devices. The *private key* decrypts and stays with the owner. The rules below apply whenever the lock is on.

**[L1](details/lock.md#l1-an-open-format). An open format.** Files are encrypted individually in the format [`age`](https://age-encryption.org), version 1. The format has been widely studied, and the owner can decrypt with a program that does not come from the maker.

**[L2](details/lock.md#l2-no-private-key-on-the-device). No private key on the device.** The device can encrypt, but it cannot decrypt a file that it has finished.

**[L3](details/lock.md#l3-post-quantum-keys-are-accepted). Post-quantum keys are accepted.** A device must accept public keys of the kind `mlkem768x25519`, and its maker states which other kinds it accepts. Passphrases are not allowed. A file encrypted for an older kind of key can be copied today and decrypted in some future year with a large quantum computer, and recordings of faces and rooms have to remain secret for a long time.

**[L4](details/lock.md#l4-no-mixing). No mixing.** If a session is called post-quantum, every key it was encrypted for is of a post-quantum kind.

**[L5](details/lock.md#l5-encrypted-or-not-recorded). Encrypted or not recorded.** If the device cannot encrypt, it does not record, and it reports this.

**[L6](details/lock.md#l6-what-is-encrypted). What is encrypted:** everything that a sensor recorded, all tags, and every log that states what was seen. The description of a recording stays readable because it names the public keys ([L7](details/lock.md#l7-who-can-switch-it)). A few other files, such as the calibration and the log of exchanges, may also stay readable. The maker lists them, and none of them may allow an image or a sound to be reconstructed.

**[L7](details/lock.md#l7-who-can-switch-it). Who can switch it.** The maker states who can switch the lock on and off and who can change the keys. The description of every recording names in full the public keys for which it was encrypted.

**[L8](details/lock.md#l8-the-limits-are-stated). The limits are stated.** The maker states what the lock does not do. It does not hide the size of a file or the length of a session, it does not prove who made a file, and it does not protect against somebody who modifies the device itself.

**[L9](details/lock.md#l9-the-owner-decides-where-the-private-key-lives). The owner decides where the private key lives.** The maker cannot decrypt unless the owner allows it. A device should accept two public keys so that the owner can keep a spare. If the only private key is lost, the recordings can never be read again.

**[L10](details/lock.md#l10-other-ways-out-are-declared). Other ways out are declared**, such as a live preview. Each is off until the owner switches it on.

**[L11](details/lock.md#l11-the-session-file-is-encrypted-again). The session file is encrypted again** before it is stored.

**[L12](details/lock.md#l12-a-buyer-gets-a-copy-for-the-buyers-own-key). A buyer gets a copy for the buyer's own key.** The copy is encrypted with the buyer's public key, unless the two parties have agreed on an unencrypted copy. The owner's private key is never handed over.

## 8. Training with session files

The following recommendations are for users of the data.

| Rule | Recommendation |
|---|---|
| **[U1](details/training.md#u1-read-the-session-record-first)** | Read the session record first, to see whether the session is complete and what was changed |
| **[U2](details/training.md#u2-choose-the-bar-for-your-task)** | Choose the bar for the task. At 1 metre per second, a gap of 1 ms corresponds to 1 mm |
| **[U3](details/training.md#u3-line-up-by-leader-time)** | Align devices by `leader_ns` only |
| **[U4](details/training.md#u4-build-each-step-around-one-image)** | Build every training step around one image. Take the nearest image from other cameras, and compute the value of fast sensors at that moment |
| **[U5](details/training.md#u5-use-the-gap)** | Use the gap to exclude steps whose gap is too large for the task. The gap can also be given to the model as an input, but in our test this performed slightly worse |
| **[U6](details/training.md#u6-nothing-from-the-future)** | Show the model only what preceded its action, both in training and on the robot |
| **[U7](details/training.md#u7-rows-without-a-place)** | Use rows marked `unknown` alone if needed, but not beside another device |
| **[U8](details/training.md#u8-add-the-delays-of-the-robot)** | Measure how late the robot receives its images, and add that delay in training |
| **[U9](details/training.md#u9-cut-episodes-on-leader-time)** | Cut episodes at the same time for all devices |
| **[U10](details/training.md#u10-keep-time-and-gap-in-another-layout)** | Keep time and gap when converting the file into another layout. Never blend two images |
| **[U11](details/training.md#u11-split-by-session)** | Assign each session entirely to training or to testing |
| **[U12](details/training.md#u12-keep-the-way-back)** | Record for every step which rows it came from |
| **[U13](details/training.md#u13-decrypt-in-one-place)** | Decrypt only inside the training job |
| **[U14](details/training.md#u14-use-the-calibration)** | Use the calibration: rectify all images to one camera model, or give the values to the model as an input. Check first whether they were measured |

## 9. Tests

| Test | Question | Equipment |
|---|---|---|
| **[T1](details/tests.md#t1-test-vectors). Test vectors** | Does every program that computes times do so correctly? | A computer. 56 cases with their correct answers accompany the standard |
| **[T2](details/tests.md#t2-light-clock). Light clock** | Are the times of the images correct? | A board of lamps that light up in sequence, with a place on the same timeline |
| **[T3](details/tests.md#t3-tap). Tap** | Are the times of the other sensors correct? | A hammer with a contact, and at least 20 taps |
| **[T4](details/tests.md#t4-long-run). Long run** | Do the clocks of two devices stay within their allowance for the duration of the longest recording? | The board of [T2](details/tests.md#t2-light-clock), and at least an hour |
| **[T5](details/tests.md#t5-break-it-on-purpose). Break it on purpose** | Are the gaps still valid when the radio is blocked, a device is heated, cooled or restarted, or messages are forged? | The board of T2, and a third device |
| **[T6](details/tests.md#t6-report). Report** | What has to be written down so that others can check the result? | The results of the other tests, at every level |
| **[T7](details/tests.md#t7-round-trip). Round trip** | Can an outsider create, read and check the session file with free programs? | A sample session |
| **[T8](details/tests.md#t8-missing-device). Missing device** | Is a missing recording detected and named? | The sample, with one folder removed |
| **[T9](details/tests.md#t9-changed-byte). Changed byte** | Is damage detected? | The sample |
| **[T10](details/tests.md#t10-lock-that-cannot-encrypt). Lock that cannot encrypt** | Does the device then refuse to record? | The device, and a damaged key |
| **[T11](details/tests.md#t11-hole). Hole** | Can lost rows be detected? | The device |
| **[T12](details/tests.md#t12-timing-without-the-key). Timing without the key** | Can the timing be assessed by somebody who cannot decrypt? | The readable files of an encrypted session |
| **[T13](details/tests.md#t13-calibration-target). Calibration target** | Is the calibration correct for this unit? | The device, and a flat board with a printed pattern |

## 10. Claims of conformance

Anyone may use the names mutual Sync and mutual Fusion, for example to say that a product works with them. The following rules apply to one claim only: that a product *meets* the standard.

**[C1](details/claims.md#c1-the-claim-names-levels-and-versions). The claim names levels and versions:** "[Product], software [version], meets [levels] of mutual Sync and mutual Fusion, version 0.1." The word "meets" is never used without a level and a version.

**[C2](details/claims.md#c2-a-statement-comes-first). A statement comes first.** Before making the claim, the maker publishes a short document for that product and version: the levels, every figure with the test behind it, and what is not claimed. The program [`kit.py`](tools/kit.py) writes a draft of it.

**[C3](details/claims.md#c3-no-page-says-more-than-the-statement). No page says more than the statement.** "At most 1 ms" requires a test of that limit. "Makes models better" requires a test with real recordings.

**[C4](details/claims.md#c4-the-statement-changes-first). The statement changes first.** If new software changes a figure, a default or a feature, the statement changes with that release and not later.

**[C5](details/claims.md#c5-mistakes-are-corrected-in-the-open). Mistakes are corrected in the open,** on the page where they appeared.

**[C6](details/claims.md#c6-what-is-not-claimed-is-said-too). What is not claimed is said too.** The maker lists what the product does not promise, for example: "Our cameras do not expose at the same instant."

**[C7](details/claims.md#c7-anyone-can-repeat-the-test). Anyone can repeat the test.** The maker publishes a sample recording and the programs for it, so that anyone can repeat those tests of the claimed level that need no device. For the other tests the maker publishes the reports.

## 11. Evidence: the cost of faulty recordings

### 11.1 Simulated picking task

We simulated a robot hand that learns to pick a block from a moving belt. The recordings come from a camera and a sensor on the hand. The belt runs at about 0.2, 0.5 or 1 m/s, and each success rate is the mean over these three speeds. The hand misses the block if it closes more than 1 cm from its centre.

With perfect recordings, the success rate was 99%. We repeated the experiment with eight different faults, one at a time. Each of them lowered the success rate, and with the corresponding rule applied it was again 99% or 100%. The success rates of the single faults below are those of Figure 1.

*Incorrect times.* When one clock was 20 ms ahead of or behind the other, the success rate was 43% or 48%. When the clocks differed by up to 20 ms, by a different amount in each recording, it was 90%. When half of the recordings were mistimed by up to 50 ms and could not be identified, it was 83%.

*Undetected missing readings.* When 1 reading in 100 was lost, the success rate was 81%, because the program paired streams by counting and every reading after a loss was matched to the wrong image. When a sensor was silent for 0.3 s in 1 of 5 recordings, it was 43% or 96%, depending on how the missing interval was filled.

*Incorrect calibration.* When the camera reported every position 1 cm beside the true one, the success rate was 50% or 75%, depending on the side.

*Incorrect use of the recordings.* In these two cases the recordings had no fault. A model trained on readings from after its action had begun reached 14%. When the robot received its images 50 ms late and training had not accounted for the delay, the success rate was 29%.

mutual Sync addresses the timing faults by placing all devices on one timeline, and the gap identifies mistimed recordings. With mutual Fusion, missing readings can be detected (rule [F5](details/record.md#f5-lost-rows-can-be-detected)), and the file contains the calibration of each unit ([F6](details/record.md#f6-the-calibration-is-included)). The training recommendations address incorrect use ([U6](details/training.md#u6-nothing-from-the-future), [U8](details/training.md#u8-add-the-delays-of-the-robot)).

**Duplicates bias evaluation.** We also tested recordings that occurred twice, with half of the test recordings also present in the training set. The model did not become worse, but its measured error was too optimistic: with 10 recordings, the test error was underestimated by 34% to 36%, and with 200 recordings by at most 5%. Without duplicates, 10 recordings gave an underestimate of 3% to 11%. mutual Fusion counts a recording that is delivered twice only once (rule [D7](details/record.md#d7-counted-once)), and we recommend removing all repeats before training ([U11](details/training.md#u11-split-by-session)).

### 11.2 Published measurements

Other groups have measured the cost of incorrect timing in their own setups, none of which used this standard:

- In a bimanual task in which two robot hands open a lid, pick up a weight and place it in a box, images arrived 0.14 s late. The three steps succeeded in 50%, 30% and 20% of trials, and in 90%, 80% and 70% after the timing was corrected ([ViTaMIn-B](https://arxiv.org/abs/2511.05858), 2025).
- In the lifting step of a simulated keyhole surgery task, one reading was about a third of a second late. Success was 19%, against 81% with corrected timing, in 16 trials each ([Yee and others](https://arxiv.org/abs/2609.25625), 2026).
- A robot tossing objects into bins succeeded with 69 of 120 objects, and with 105 of 120 when its own delays were matched during execution ([Universal Manipulation Interface](https://arxiv.org/abs/2402.10329), 2024).

Each team had to measure the latency of its own devices and compensate for it. Under this standard, the maker of a device measures its delays before any recording is made, and the file gives each image and reading a time with a bound on its error, or states that no bound is available. One delay remains the responsibility of whoever operates the robot: how late the robot receives its images ([U8](details/training.md#u8-add-the-delays-of-the-robot)).

### 11.3 More data does not remove a constant offset

Additional recordings help, but large gains take very many of them. In one study, ten times as many hours of human video reduced a model's error in predicting robot motion by only about 8% to 10% (*HumanScale*, 2026, [arXiv 2606.20521](https://arxiv.org/abs/2606.20521); [our calculation](details/training.md#what-following-the-rules-is-worth) from the paper's figures). Other studies report different amounts. A survey of robot learning found that halving the failure rate takes about 24 times as much data ([arXiv 2405.14005](https://arxiv.org/abs/2405.14005), median). *EgoScale* (NVIDIA, 2026) reports a stronger effect: twenty times as many hours raised the mean task-completion score from 0.30 to 0.71 ([arXiv 2602.16710](https://arxiv.org/abs/2602.16710)).

In our simulation, with clocks 20 ms apart, the mean success rate over the three speeds never exceeded 51%, even with 2,000 recordings. With the rule applied, 20 recordings were enough to exceed it. (A recording here is one trial of about one second.) The likely reason is that every such recording teaches the same incorrect timing. Without the rule, 2,000 recordings gave 62% to 99% on the slow belt and at most 9% on the fast one. When the offset varied between recordings, additional recordings did help.

![Success against the number of recordings: with the rule 99 percent, with clocks up to 20 ms apart 89 percent, with clocks 20 ms apart 47 percent, all after 2,000 recordings](figures/success-by-number-of-recordings.svg)

*Figure 3. Success rate against the number of training recordings.*

### 11.4 Limitations

The experiment is a simulation of a simple task, and we chose the faults and their sizes. Because the block moves, an error in time becomes an error in position; the same error did less harm when the object was stationary (*Lift*, below). With the rule applied, the clocks were correct to within 1 ms. We simulated such recordings directly and did not generate them with the programs of the standard. The model received object positions in place of images. The rules that concern images, such as [F4](details/record.md#f4-changes-are-declared), were therefore not tested. For calibration ([F6](details/record.md#f6-the-calibration-is-included)) we tested a stand-in, in which every position reported by the camera was shifted by the same 1 cm. We have not measured how large calibration errors are on real devices.

The gain also depends on the setup and the task:

- *Second setup.* In the experiment above, the hand device reported the position of the hand. In a second setup, the camera did. Six of the eight faults were tested there, and most losses were smaller: success rates were 43% to 98% without the rules, and 99% or 100% with them. With clocks 20 ms apart, the mean never exceeded 89%; with the rule applied, it was 99% or 100% with 2,000 recordings.
- *Second task.* In *Lift*, from the public benchmark robomimic, a robot arm lifts a cube that lies still on a table. Clocks 20 ms apart cost at most 4 percentage points, and clocks 100 ms apart up to 91.

The effect of the rules on real recordings has not been measured. The results are in [`training-test/RESULTS.md`](training-test/RESULTS.md), and [`training-test/HOW-TO-TEST.md`](training-test/HOW-TO-TEST.md) describes how to run such an experiment with real recordings.

## 12. Proof and testing

The arithmetic of time ([S15](details/time.md#s15-whole-numbers) to [S19](details/time.md#s19-the-mark)) is proved. While the [five conditions](#53-conditions-for-a-valid-gap) hold, the error of a time is never larger than its gap, for every message delay, for every drift within the allowance, and for any number of exchanges. [Lean 4](https://lean-lang.org), a program that checks proofs, verified each step, and the proof accompanies the standard.

Whether a device satisfies the five conditions is established by testing, so a device or product is never called "proved". Most of the record and the delivery is also covered by tests, and the lock relies on a published format designed by others.

## 13. Scope of version 0.1

Version 0.1 leaves out the following; [`details/open-points.md`](details/open-points.md) has the full list.

- *The form of the messages.* Any radio or cable is suitable if the rules hold. Devices of two makers can follow each other only if the makers agree on the messages. [`details/layouts.md`](details/layouts.md) gives an example.
- *Simultaneous exposure.* The standard states when each image was taken. It does not make two cameras expose at the same instant.
- *The poses of devices relative to one another.* They change with every movement and have to be computed from the recordings.
- *Protection of the device itself* against the person who holds it.

The full text of every rule is in [`details/`](details/time.md) and is reached through its label. The [README](README.md) lists the documents, the tools for makers, the reference programs with the proof, and the training test.
