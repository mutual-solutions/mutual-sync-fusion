# How to meet the standard

*For people who build a recording device, or the program that turns its recordings into files. This guide accompanies the standard [mutual Sync and mutual Fusion](sync-fusion-standard-v0.1.md), version 0.1. It gives the order of the work and shows how to tell that a step is done. It adds no rules.*

## What you build, and what is ready

![A device stamps its rows, trades messages with the leading device, writes a few files and a list of them. Two programs come with the standard: the kit checks the files, and the converter puts the rows of all devices into one file](figures/what-a-device-does.svg)

A device has four tasks:

1. **It stamps every row.** A row is one image, one motion reading or one block of sound. The stamp is the reading of the device's clock at the moment when the sensor measured.
2. **It exchanges short messages with the leader** if several devices record together. The *leader* is the one device whose clock is the timeline for all, for example the camera on the head. The others are its *followers*. From these messages a program later computes how far apart the clocks were.
3. **It writes its recording** and a list of its files.
4. **It encrypts what the sensors measured** if the owner of the recordings wants this.

Everything after that is done by programs, most of which come with the standard. The one that you will need most is the *kit*, [`tools/kit.py`](tools/kit.py). It reads a recording, names the rules of the standard that the recording breaks, as far as files can show this, and says what to do, so that you find a mistake before others do. The kit also acts as the second device while you build the first.

The table lists what has to be done and which parts are ready:

| Task | Do you have to build it? |
|---|---|
| Stamp every row with one clock | Yes. [Step 1.1](#11-choose-a-clock-that-cannot-be-set) describes how |
| Exchange messages with the leader | Yes. Start from [`follower.c`](tools/follower.c), about 300 lines of C that you adapt to your device |
| Write the recording into files | Yes. The [starter layout](details/layouts.md#the-starter-layout-for-the-recording-of-a-device) states what goes into which file. You may also use a layout of your own |
| Determine whether a recording breaks a rule of the standard | No. `kit.py check` does this as far as files can show it, names the rule and says what to do |
| Provide a leader to try your device with | No. `kit.py lead` turns your computer into one. If you build a leader yourself, start from the class `Leader` in that program, about 70 lines of Python |
| Put the rows of all devices on one timeline, in one file | No. The converter, [`reference/fuse.py`](reference/fuse.py), does this. It also computes a bound on the error of every time |
| Receive the recordings, and count each of them only once | Yes, unless somebody else receives them. `kit.py receive` is an example to start from |
| Encrypt the recordings | Only for level 4, with a published program or library for the `age` format |

## Which level do you need?

The standard has four levels, each of which builds on the one before:

| You make | Aim for |
|---|---|
| One camera or one glove that records alone | [Level 1](#level-1-one-device-whose-times-are-right), mutual Sync Device |
| Devices that record together | [Level 2](#level-2-several-devices-on-one-timeline), mutual Sync Session |
| Recordings that somebody else will read, buy or train on | [Level 3](#level-3-one-open-file-for-the-session), mutual Fusion Record |
| Recordings of people, homes or workplaces | [Level 4](#level-4-the-lock), mutual Fusion Locked: the recordings are encrypted. Their owner decides whether this lock is on |

Work through them in this order. A device that records alone can go from level 1 to level 3.

Every step below begins with its goal and with what you do in it. In most steps you **build**: you choose a part or write a piece of the program that runs on your device. In some you **test**: you measure whether what you built is correct. In the others you **run** a program that is ready.

Every rule of the standard has a letter and a number, such as [S13](details/time.md#s13-every-device-states-its-clock-figure). Not all of them apply to your device. [S15](details/time.md#s15-whole-numbers), [S16](details/time.md#s16-time-and-gap), [S19](details/time.md#s19-the-mark) and [S21](details/time.md#s21-signs-of-a-fault), for example, are for the converter, which already follows them ([which rules bind whom](details/claims.md#which-rules-bind-whom)).

## Try it first, without a device

- **Goal:** you see what the kit reports for a good recording and for a faulty one before you build anything.
- **What you do:** you run a program that is ready. You build nothing here, and nothing of yours is tested.

You need Python 3.9 or later and nothing else. The program takes ten seconds:

```
python3 tools/kit.py try
```

It acts as two devices on your computer, a leader and a left hand. They exchange real messages and write the files that real devices would write. The sensors and the clock of the hand are simulated: this clock started about 5 seconds earlier than that of the leader and runs slightly fast, and each device writes rows at a steady rate, with a number and a time but without a reading. The kit then prints a report card with a line for every rule that files can show. These are some of its lines (the numbers differ slightly each time). The *gap* in them is the bound on the error of a time, and `inside` means that this bound is at most 1 ms:

```
    ok    S12  Confirmed exchanges  21 of 21
    ok    S20  Pace                 the longest time without a confirmed exchange was 0.5 s
    ok    S19  Result               health/tick: 100.0 % inside, 0.0 % outside, 0.0 % unknown.
                                    Gap: median 0.262 ms, 99 of 100 below 0.343 ms, largest
                                    0.348 ms
    ok    P1   The promise          this was a trial on one computer, so the correct answer is
                                    known. For 934 of 934 rows it lies within the gap. The
                                    smallest margin is 0.036 ms
```

The faulty recording is made in the same way, except that the hand sets its clock back by 20 ms halfway through, as a program or a time service can do on a real device:

```
python3 tools/kit.py try --fault set-back
```

```
    FAIL  S21  Signs of a fault     run 0: exchanges contradict each other, by 19.433 ms
                                    -> Every row of this run is `unknown` now. Between 9.5 s and
                                       10.0 s of its own time its clock fell back against the
                                       leader's, by about 19.982 ms. Something set or steered
                                       one of the two clocks, or a stamp of one exchange is
                                       wrong. The table "When something is wrong" in
                                       how-to-meet-the-standard.md says what to look for.
```

From the logs of the two devices alone, the kit found the fault, when it happened and how large it was. Every line of the card has one of three results:

- `ok`: the kit found nothing that breaks the rule.
- `FAIL`: it found something that does, and the text after the arrow says what to do.
- `look`: something is unusual or could not be checked. Read the line.

From step 1.4 onwards you run the same check on the recordings of your own device.

## Level 1: one device whose times are right

In steps 1.1 to 1.3 you build the part of your device that records: its clock, its stamps and its files. In step 1.4 you test it.

### 1.1 Choose a clock that cannot be set

- **Goal:** one clock stamps every row of your recordings, and nothing changes this clock while the device records.
- **What you do:** you build. A device has several clocks: you choose one of them and write the one function that reads it. This step is not a test, and there is nothing to measure yet.

A program on your device can read several clocks. One shows the time of day, for example 14:05, and can be set by a person, by a program, or by a service that corrects it over the network. Others are counters, which begin at 0 when the device starts and then only count up, like a stopwatch.

Use a counter, not the time of day ([S2](details/time.md#s2-the-clock-is-never-set)). The time of day can be set back by 20 ms in the middle of a recording, which makes every later time 20 ms too early. The clocks of the other devices continue as before, so from then on images and movements no longer match.

| Your device runs | Use this clock | Do not use these |
|---|---|---|
| Linux or macOS | `CLOCK_MONOTONIC_RAW`, a counter that nothing sets and whose rate nothing changes | `CLOCK_REALTIME`, the time of day: it can be set, and it jumps. `CLOCK_MONOTONIC`: nothing sets this counter, but time services change its rate |
| No Linux, only a microcontroller | A hardware timer that your program never sets, extended to 64 bits | The clock for the time of day (RTC): it can be set. A 32-bit counter of microseconds: it starts again from 0 after 71 minutes |

Read this clock in one place only. The function has a guard that notices if the clock falls back:

```c
int64_t device_time(void)        /* nothing else in the program reads the clock */
{
    static int64_t last;
    int64_t now = counter();     /* for example CLOCK_MONOTONIC_RAW, in nanoseconds */
    if (now < last) run++;       /* it fell back: a new run of the clock (S2) */
    last = now;
    return now;
}
```

`run` goes into every row as `clock_run`. After the clock has fallen back, the rows carry the next number, so that a program can tell them from the earlier rows and never compares the times of the two. The guard does not notice every case: a clock that is set back by less than the time since the last reading still shows a larger number. The converter finds many of these cases later, in the messages between the devices ([S21](details/time.md#s21-signs-of-a-fault)).

Six more points need care:

- **A restart.** The counter then begins at 0 again. A follower can continue in the same *session*, which is one stretch of recording by one device or by several together. For this it keeps the session name and its last `run` in storage that survives a restart, and continues with the next number. The leader, and a device that records alone, have one run only. If their clock starts anew, they end the session and begin a new one with a new name.
- **Sleep.** On Linux this counter stops while the system sleeps. The device therefore does not sleep during a session. A follower may instead raise `run` when it wakes; the leader, and a device that records alone, end the session.
- **Interrupts and threads.** Nothing may come in between while `device_time()` runs: use a mutex or another lock, or disable interrupts for these few instructions. Count the rows in the same place (`seq`, step 1.3), and put both numbers into a queue. The program writes the rows in the order of that queue. Do not store a bare counter value and convert it into a time later. If a newer time was read in the meantime, the guard mistakes the older one for a clock that fell back.
- **A counter that moves in steps.** Many counters advance in steps, for example of one microsecond. Write the step size into `recording.json` as `clock_step_ns`. Include it in the own figure of every sensor (step 1.4), and add it to the stamp of every message that arrives (step 2.2). S2 gives the reason.
- **The clock figure ([S13](details/time.md#s13-every-device-states-its-clock-figure)).** It bounds how fast or slow your clock can run. You find it in the data sheet of the crystal that drives the clock: it is the sum of the tolerance when the crystal is new, the change over the whole temperature range, and the change with age. Your device writes it into `recording.json` as `clock_ppm`. A figure of 20, for example, means at most 20 parts per million, which is 72 ms in an hour. The figures of a follower and its leader may add up to at most 998. Many microcontrollers have a built-in oscillator without a crystal. It is often off by a whole percent, which is 10 000 parts per million, and is therefore unsuitable.
- **Fifty-two days.** Device times stay below 2^52 ns ([S15](details/time.md#s15-whole-numbers)). A device that stays on for longer lets its clock begin at 0 again between two sessions.

### 1.2 Stamp every row where it is measured

- **Goal:** the time of a row is the moment at which the sensor measured, not the moment at which the data reached your program.
- **What you do:** you build. Your device reads its clock at the moment when the sensor measures, and you subtract the delays that you know.

Read the clock at the moment when the sensor measures, for example in the interrupt of its data-ready line or of the camera trigger. Do not stamp a row when it reaches your program: by then it may have waited in a queue for milliseconds, and the file does not show this.

![An image on its way into the file: trigger, exposure, read-out, interrupt, queue, program. The clock is read at the trigger or at the exposure, not in the program](figures/where-to-read-the-clock.svg)

Many motion sensors contain a filter that delays their readings by a time given in the data sheet. Subtract this delay from the stamp. On Linux, images often come with a stamp from another clock, `CLOCK_MONOTONIC`. Read both clocks one right after the other, and use the difference to convert that stamp into a time of your own clock. Repeat this for every image, because the two clocks run at different rates and the difference changes.

Many motion sensors also buffer readings and deliver several at once. If the sensor gives each of them a time of its own, convert these times to your clock in the same way ([S1](details/time.md#s1-one-clock)). If it does not, you have to compute the times of the older readings from the sampling rate of the sensor. These rows then carry `filled: true`, and their own figure has to hold as well ([S6](details/time.md#s6-filled-in-times-are-marked)).

Then state in `recording.json` which moment your time refers to ([S3](details/time.md#s3-every-stream-names-its-instant)): `sample` for a reading, `exposure_start`, `exposure_mid` or `trigger` for an image, `block_start` for sound. If you only know when the data arrived, the label is `arrival`, and its rows are not placed on the timeline.

Finally, state a bound on the error of the stamp. This is the *own figure* ([S4](details/time.md#s4-every-stream-states-its-own-figure)), which you will measure in step 1.4. Until then, enter one step of the clock as the own figure, and use such recordings for tests only.

### 1.3 Write the recording

- **Goal:** the recording is in files that the accompanying tools can read, and a lost row can be detected.
- **What you do:** you build. You write the part of your program that stores the rows.

Each device writes one folder. A glove with one motion sensor that records alone writes three files:

```
hand_left/
    recording.json      who recorded, which sensors, and their figures
    motion.jsonl        one line for every row
    files.json          the list of the other files. Each is added when it is closed
```

A device that records alone is its own leader. In `recording.json` it therefore has the role `leader` and no entry for a log of exchanges.

One line of `motion.jsonl`:

```json
{"seq":11000,"device_ns":11000601000,"accel_mps2":[0.12,-9.79,0.31],"gyro_radps":[0.001,-0.020,0.004]}
```

`seq` is the number of the row. It counts the readings that were due, not only those that came. If a row is lost, or if the sensor falls silent for a while, the number skips, and the loss can be detected ([F5](details/record.md#f5-lost-rows-can-be-detected)). `seq` can begin at any number. [The starter layout](details/layouts.md#the-starter-layout-for-the-recording-of-a-device) has an example of every file. The kit and the converter read this layout.

### 1.4 Check the files, then test the device

- **Goal:** for every sensor, tests have given you a bound on the error of its times. This bound is called its own figure, and your device writes it into every recording.
- **What you do:** you test. First the kit reads your files. Then a tap on the device and, for a camera, a board of lamps show how large the errors of the times are. From the largest error that these tests cannot rule out you calculate the own figure, and then you test again.

```
python3 tools/kit.py check hand_left
```

Fix every line marked `FAIL`. The files are then in order, but files cannot show whether a time is *true*. Two tests with the device do:

![T2: cameras look at a board of lamps that takes part in the session. T3: a tap closes a contact, and several sensors show it](figures/two-tests.svg)

- **[T2](details/tests.md#t2-light-clock), the light clock, for cameras.** Lamps on a board light up one after another. The board takes part in the recording as one more device, so the file contains the time that the board shows. Every image of the board therefore shows at what time it was really taken. Write down what you read from the images, and `kit.py light` compares it with the times in the file. Alternatively, your device stamps the lamps itself: a wire carries a pulse from the board to a free input each time the row of lamps starts again. A device that records alone uses this method.
- **[T3](details/tests.md#t3-tap), the tap, for the other sensors.** A small hammer closes a contact when it hits the device, and your device stamps the contact too. The motion sensor registers the tap, the microphone picks it up, and the camera sees a lamp. Tap at least 20 times, at irregular intervals, and `kit.py tap` determines whether all these times agree.

If your device stamps the lamps and the contact itself, its folder alone is enough for both tests, even if it is a follower and its leader is not there. The tests compare everything with this stamp, so the own figure of the stamp has to be known before you begin: [how to find it](details/tests.md#what-t2-and-t3-compare-with).

Do the tests with the device at rest and under full load, cold and warm. The first time, the own figures of the sensors are still one step of the clock, so a test may fail. For every sensor the kit prints how far its times can be off. Take the largest figure of a sensor from all your tests and multiply it by a safety factor, for example 1.5. The result is its own figure. Let the device write it into its recordings, record again and repeat the tests: the kit now says whether they confirm it. [The tests](details/tests.md) are described step by step, with the tables that the kit reads.

[T1](details/tests.md#t1-test-vectors) is the third test of this level. It concerns the program that computes the times, and consists of 56 cases with their correct answers. If you use the converter that comes with the standard, one command shows that it passes: `python3 reference/mutual_sync.py reference/vectors.json`.

**Level 1 is done when:**

- [ ] the card shows no `FAIL` at level 1, and you know the reason for every `look`
- [ ] every own figure comes from a test
- [ ] T1 and T3 are passed, and also T2 if the device has a camera
- [ ] [the report](details/tests.md#t6-report) is written ([T6](details/tests.md#t6-report))

## Level 2: several devices on one timeline

In steps 2.1 and 2.2 you build the messages between the devices. In step 2.3 you improve the result, and in step 2.4 you test it.

### 2.1 Choose the leader

- **Goal:** every session has one device whose clock is the timeline for all.
- **What you do:** you build. You decide which device leads, and it answers the messages of the others. If your device only follows, you build nothing in this step, because your computer can lead with a program that is ready.

Choose the device that is always present, for example the camera on the head. As the leader, it gives the session a name of 128 random bits ([S8](details/time.md#s8-one-leader)) and answers the messages of the others.

While you build a device that follows, your computer can lead. Stop the program with Ctrl-C:

```
python3 tools/kit.py lead session-1
```

### 2.2 Exchange messages

- **Goal:** for every moment of the recording, a program can later compute how far the clock of your device was from the leader's, with a bound on the error of the result.
- **What you do:** you build. Your device exchanges short messages with the leader and records when each one left and when it arrived.

![The follower sends a question and the leader answers. Each side reads its clock for the message it sends and for the one it gets](figures/one-exchange.svg)

First the follower asks the leader for the session name. This name goes into its recording and into every message, and messages with another name are ignored. The follower then does the following every 2 seconds, from before its first row until after its last ([S20](details/time.md#s20-an-exchange-every-2-seconds)):

1. It generates a fresh random number of at least 64 bits.
2. It reads its clock, puts this stamp (`f_send`) and the number into a message, and sends it.
3. The leader reads its clock when the message has arrived (`l_recv`) and again before it answers (`l_send`). Its answer repeats the number and carries both stamps and a fresh number of its own.
4. When the answer has arrived, the follower reads its clock again (`f_recv`). If the answer repeats its number, it writes one row into its log. If not, it ignores the message.
5. If no answer came, it logs the question with `null`. The next question gets a new number.

If a clock advances in steps (step 1.1), its device adds one step to the stamp of every message that arrives: the follower to `f_recv`, the leader to `l_recv`. The stamps of messages that leave stay as they were read ([S10](details/time.md#s10-stamps-on-the-safe-side)). Without this, the error of a time can exceed its gap.

The leader keeps a log of its own, with one row for every question that it answers. The recording continues throughout and never waits for an answer ([S14](details/time.md#s14-a-lost-message-never-stops-a-recording)).

[`follower.c`](tools/follower.c) does all of this on Linux and macOS. What you have to change for your device is marked `CHANGE`: the counter, the source of random numbers, the sensors, their files, and the description of the device. It leaves two things to you. It does not continue after a restart (step 1.1). It also stops if no leader answers, whereas a device should then record alone, as its own leader and under a name of its own ([S8](details/time.md#s8-one-leader)).

Try it on the computer that leads. With `--simulate` it simulates a device with a clock of its own, which started earlier and runs slightly fast. It exchanges messages every half second, because the trial is short. It also records the computer's own counter, so that the card can state whether every time is correct to within its gap (line `P1`):

```
cc -std=c99 -O2 -o follower tools/follower.c
./follower 127.0.0.1 47123 hand_left session-1/hand_left 20 --simulate
```

After 20 seconds, stop the leader with Ctrl-C and check both recordings together:

```
python3 tools/kit.py check session-1
```

On your device, give the program the address of the computer that leads, and leave out `--simulate`. Then copy the folder of your device next to the folder of the leader, `session-1/kit`. The messages are lines of JSON in UDP packets ([an example of each](details/layouts.md#the-messages-of-an-exchange)). The standard does not prescribe this form, and any radio or cable is suitable. For a link without UDP you need a leader that communicates over it.

### 2.3 Make the gap small

- **Goal:** the times on the shared timeline are as accurate as your task requires.
- **What you do:** you build. The report card shows what the gap consists of, and you improve your device where the largest part arises.

The card lists the parts of your gap:

```
    ok    S16  Parts of the gap     half a round trip 0.261 ms, drift halfway between two
                                    exchanges 0.056 ms, own figure 0.001 ms
```

| Part | How to make it smaller |
|---|---|
| **Half a round trip.** How long the two messages were in transit | Read the clock closer to the radio. For a message that arrives, this is in the interrupt of the radio, not in the program above it. For a message that leaves, it is right before you hand the message over, and never in the interrupt that reports that it was sent ([S10](details/time.md#s10-stamps-on-the-safe-side)). Keep the radio awake, because power saving delays messages. How long the leader takes to answer does not matter |
| **Drift.** How far the clocks can move apart until the next exchange | Exchange messages more often, or use a better crystal, with a smaller clock figure on both sides |
| **Own figure.** The bound on the error of the sensor's stamps | Stamp closer to the sensor (step 1.2) |

The numbers above come from two programs on one computer. Over a radio, half a round trip is longer. By how much depends on the radio and on where you read the clock, and the card shows it.

**Not every row has to be `inside`.** A gap has to be true, but it does not have to be small. `inside` means that the three parts together are at most 1 ms. This limit is called the bar, and the owner of a session can choose another. A row that is `outside` keeps its time and its gap, which may be good enough for a slow task.

### 2.4 Test it for an hour, then break it

- **Goal:** the errors of the times are no larger than their gaps state, and you have tested this in a long recording, with the radio blocked, and with the device hot and cold. The tests examine many of the times, but not every one.
- **What you do:** you test, with several devices in one session.

**[T4](details/tests.md#t4-long-run)** is one recording that lasts as long as the longest for which you sell the device, and at least an hour. It shows whether two clocks stay within their allowance: the clock figure of the follower, plus the clock figure of the leader, plus 2. **[T5](details/tests.md#t5-break-it-on-purpose)** is the harder test. Block the radio, heat the device and cool it, restart it, load the processor, and send forged messages. The gaps may grow, but the error of a time must never be larger than its gap.

Both tests use the light clock while they run. A device without a camera uses the tap instead. In that case another device of the session has to register the taps too, because taps on one device alone say nothing about the time between two devices.

**Level 2 is done when:**

- [ ] the card shows no `FAIL` at level 2, and you know the reason for every `look`
- [ ] the gaps are small enough for your use
- [ ] T4 and T5 are passed, and the report is written

## Level 3: one open file for the session

In step 3.1 you run a program that is ready. In steps 3.2 and 3.3 you build what is still missing: the description that your device gives of itself, and the delivery of its recordings to the owner.

### 3.1 Make the session file

- **Goal:** one file contains the rows of all devices on one timeline.
- **What you do:** you run a program that is ready.

```
python3 reference/fuse.py session-1 session.mcap
```

The converter computes for every row its time on the timeline, its gap and its mark: `inside`, `outside` or `unknown`. It then writes one open file, which free programs that support the MCAP format can read. We tested this with the command line tool of the MCAP project, `mcap` 0.4.0: `mcap info session.mcap` lists the streams of a file. You may write a converter of your own in any language: [`reference/mutual_sync.py`](reference/mutual_sync.py) and [`reference/mutual_sync.c`](reference/mutual_sync.c) contain the arithmetic, and [T1](details/tests.md#t1-test-vectors) shows whether yours is correct to the nanosecond.

The converter and the kit read a whole session into memory. For a million rows the converter needs about 2 GB, and the kit about 3 GB. For very long recordings, write a converter that processes the session piece by piece.

### 3.2 Say what a reader has to know

- **Goal:** whoever receives the file can use it without asking you.
- **What you do:** you build. Your device writes down what a reader has to know: the streams and every change in `recording.json`, and the calibration in `calibration.json`.

Three points need care:

- **Changes ([F4](details/record.md#f4-changes-are-declared)).** For every stream, `recording.json` lists the changes: whether images were compressed, whether faces were blurred, whether a filter was used.
- **Calibration ([F6](details/record.md#f6-the-calibration-is-included)).** `calibration.json` contains the intrinsic parameters of every camera, the position and rotation of every other camera, motion sensor and force sensor relative to one reference camera, and the serial number of the unit. [The layout](details/layouts.md#a-calibration) has the names and the axes. A calibration program, for example OpenCV's, computes these values from images of a printed pattern. Set some of the images aside, and compute the reprojection error from those. Mark the values that you took from the design and those that are unknown. Switch off autofocus and image stabilisation, because they change the intrinsic parameters while you record. Check the calibration of a unit after a repair or a hard fall, and renew it where necessary.
- **Images, video and sound ([F8](details/record.md#f8-one-open-file)).** Put them into one data file for each stream, and store in every row where its content begins. Video has no B-frames, and the content of every row with a key frame begins with the parameter sets. [The layout](details/layouts.md#images-video-and-sound) has an example. The converter does the rest.

Five rules of this level are not on the card, because the kit cannot see whether you follow them. Nothing is mixed ([F3](details/record.md#f3-nothing-is-mixed)). Tags are treated like measurements ([F7](details/record.md#f7-tags-are-data)). What a person adds later is kept apart ([F13](details/record.md#f13-what-a-person-adds-later-is-kept-apart)). A device deletes only what was confirmed ([D3](details/record.md#d3-deleted-only-after-the-confirmation)). A session with the lock on is decrypted in one place only ([D6](details/record.md#d6-decrypted-in-one-place)). The rules for the receiver ([D2](details/record.md#d2-delivered-means-confirmed), [D4](details/record.md#d4-nothing-is-overwritten), [D7](details/record.md#d7-counted-once) and [D8](details/record.md#d8-a-refusal-names-its-reason)) are not on the card either; step 3.3 covers them.

### 3.3 Deliver, and count once

- **Goal:** no recording is lost in transit, and one that is delivered twice is counted once.
- **What you do:** you build the side that delivers. For the side that receives there is an example to start from. Then you do the tests of level 3.

The device lists every file when it closes it, with its size and its SHA-256. On the receiving side, the following example works with a folder:

```
python3 tools/kit.py receive store session-1
```

For every new file the receiver does four things, in this order: it stores the file without replacing one that is already there, reads it back and compares it with the list, enters it in its register, and confirms it. Only then may the device delete its copy ([D1](details/record.md#d1-a-list-of-files) to [D4](details/record.md#d4-nothing-is-overwritten)).

If you deliver the same recording again, the receiver reports `repeat` and counts nothing. It also reports a recording that returns under a new name, as long as the motion values are the same, and it names a device that took part and never delivered ([D5](details/record.md#d5-complete-or-marked-as-not-complete), [D7](details/record.md#d7-counted-once)). A receiver that refuses a recording, or a part of it, should state which check failed and for which rows ([D8](details/record.md#d8-a-refusal-names-its-reason)). A receiver in the cloud follows the same order, with the cloud's storage in place of the folder.

[T7](details/tests.md#t7-round-trip) to [T9](details/tests.md#t9-changed-byte) need no device: remove a folder or change a byte, and check whether this is noticed. Give the session file a new name each time. For [T11](details/tests.md#t11-hole), unplug a sensor for a moment. For [T13](details/tests.md#t13-calibration-target), hold a printed pattern in front of the cameras and compare what the calibration predicts with what the images show.

**Level 3 is done when:**

- [ ] the card shows no `FAIL` at level 3, and you know the reason for every `look`
- [ ] the five rules of step 3.2 that the kit cannot see are followed
- [ ] T7, T9 and T11 are passed, also [T8](details/tests.md#t8-missing-device) if several devices record together, and T13 if your calibration has measured values
- [ ] the report is written

## Level 4: the lock

- **Goal:** only the owner can read what the sensors recorded. Whoever finds or copies a card cannot.
- **What you do:** you build encryption into your device, with a published program or library. Then you test it.

1. **Use a published implementation of `age`.** Do not write the encryption yourself. [`age`](https://github.com/FiloSottile/age) from version 1.3.0 on and [`rage`](https://github.com/str4d/rage) from version 0.13.0 on support the post-quantum kind of key that the standard asks for ([L3](details/lock.md#l3-post-quantum-keys-are-accepted)). Both are programs and libraries. The kit does not encrypt, and we have not tried any library for a microcontroller without Linux.
2. **Let the owner generate the keys** on a computer of the owner. `age-keygen -o owner.key` of version 1.4.0 generates a post-quantum pair by default, and version 1.3 does so with the option `-pq`. The program prints the public key, which begins with `age1pq1`. This key goes to the device. The private key stays with the owner and never touches a device ([L2](details/lock.md#l2-no-private-key-on-the-device)).
3. **Accept at least two public keys.** The standard recommends this ([L9](details/lock.md#l9-the-owner-decides-where-the-private-key-lives)): the second one belongs to a spare private key. If the only private key is lost, the recordings stay encrypted permanently. Both are post-quantum, or neither is, because whoever breaks one of them can decrypt the file ([L4](details/lock.md#l4-no-mixing)). The documentation of `age` calls a public key a *recipient*.
4. **Encrypt while you record.** What the sensors measure is encrypted before it reaches the card. No unencrypted copy is written, not even one that is deleted later ([L6](details/lock.md#l6-what-is-encrypted)).
5. **Do not record if you cannot encrypt**, and report this ([L5](details/lock.md#l5-encrypted-or-not-recorded)).
6. **Leave the description of the recording readable**, and let it name every public key in full ([L7](details/lock.md#l7-who-can-switch-it)). Other files may stay readable too, for example the log of exchanges, so that the timing can be checked without a key. List them in your statement, with the reason (L6).
7. **Close the other ways out**, such as a live preview or snapshots for a dashboard. List each in your statement, and leave it off until the owner switches it on ([L10](details/lock.md#l10-other-ways-out-are-declared)).

The kit reads the readable header of an encrypted file. It reports whether the header has the correct form, and for which kinds of keys the file was encrypted:

```
python3 tools/kit.py check motion.jsonl.age
```

When the recordings have arrived, the owner decrypts them, makes the session file, encrypts that file again, and deletes what was decrypted ([L11](details/lock.md#l11-the-session-file-is-encrypted-again)). [The layout](details/layouts.md#with-the-lock-on) has the commands.

[The lock](details/lock.md) describes how the encryption works and where the private key can be kept.

**Level 4 is done when:**

- [ ] the card shows no `FAIL` at level 4, and you know the reason for every `look`
- [ ] [T7](details/tests.md#t7-round-trip) and [T9](details/tests.md#t9-changed-byte) are passed a second time, with encrypted files
- [ ] [T10](details/tests.md#t10-lock-that-cannot-encrypt) is passed, and also [T12](details/tests.md#t12-timing-without-the-key) if your log of exchanges stays readable
- [ ] your statement says what the lock does not do ([L8](details/lock.md#l8-the-limits-are-stated)), and the report is written

## If you want to say that your product meets the standard

You may use the standard and its names without telling anyone. Only if you say that a product *meets* it do you have to publish something first: a statement, the reports of your tests, and a sample recording with the programs that check it ([C1](details/claims.md#c1-the-claim-names-levels-and-versions) to [C7](details/claims.md#c7-anyone-can-repeat-the-test)). Put them where a customer of that product finds them, for example next to its product page.

```
python3 tools/kit.py statement session-1 --device hand_left
```

This command writes a draft of the statement. The figures from the recording are filled in, and what only you can know is left blank. Every blank needs an answer, and every figure needs a test. Check the finished sentences too, because they are your words and not the kit's.

## When something is wrong

| The card says | The cause is often | What to do |
|---|---|---|
| **[S2](details/time.md#s2-the-clock-is-never-set)**: device times fall back | A program or a time service has set the clock, a 32-bit counter started again from 0, or a counter value was stored and converted into a time only later | Use another counter, and put the guard into the one function that reads it. Convert every reading into a time at once (step 1.1) |
| **[S21](details/time.md#s21-signs-of-a-fault)**: exchanges contradict each other. A clock fell back, or jumped ahead | One of the two clocks was set or steered, or the device slept, between the two times that the card names; or a stamp is wrong, because the clock was read after the message had left or because the stamp belongs to another message | Determine what was running at that time. Read the clock before you send, and put that stamp into the message ([S10](details/time.md#s10-stamps-on-the-safe-side)) |
| **[S13](details/time.md#s13-every-device-states-its-clock-figure)**: the clock runs faster, or slower, than the leader's all the time | The crystal is worse than the figure states, or a time service steers the rate of the clock | State the figure of the data sheet for the whole temperature range. Use the raw counter |
| **[S12](details/time.md#s12-only-confirmed-exchanges-count)**: few or no exchanges are confirmed | The follower stops waiting before the answer arrives, a message was sent again with the same number, or the leader's log belongs to another session | Wait longer. Generate a new number for every message. Check both folders |
| **S12**: the two logs hold different stamps for one exchange | The stamp in the message is not the one in your log, because the clock was read twice | Read the clock once, and use that value for both |
| **[S20](details/time.md#s20-an-exchange-every-2-seconds)**: a long time without an exchange | The radio was blocked or asleep, or the exchanges began after the first row or ended before the last | Exchange messages from before the first row until after the last |
| **[S19](details/time.md#s19-the-mark)**: many rows are `outside` | The gap is larger than the bar | Examine the line `Parts of the gap` (step 2.3) |
| **S19**: many rows are `unknown` | That run of the clock has no confirmed exchange, the stream has the instant `arrival` or `packet`, or S21 found a fault | Exchange messages soon after every start. Stamp at the sensor (step 1.2) |
| **[F5](details/record.md#f5-lost-rows-can-be-detected)**: `seq` repeats or goes back | The counter is too short and started again from 0, the device restarted and its rows do not carry a new `clock_run`, or two threads wrote their rows in the wrong order | Count with 64 bits. See step 1.1 for restarts and threads |
| **F5**: rows are lost | The sensor or the card was too slow, or a queue was full | The loss was detected, as it should be. Look for the cause if there are many losses |
| **F5**: readings are missing, and nothing counts them | The sensor fell silent, and `seq` counts only what came | Count what was due (step 1.3) |
| **[F6](details/record.md#f6-the-calibration-is-included)**: the values are for images of another size | The device scales its images down, or crops them, after the calibration was made | Scaled by a factor s: multiply the focal length by s, and replace each coordinate c of the principal point by s (c + 0.5) − 0.5. Cropped: the focal length stays the same, and the principal point moves by the number of pixels that were cut off at the left and at the top (step 3.2) |
| **[D1](details/record.md#d1-a-list-of-files)**: a file has another SHA-256 than its list says | The file was listed before it was closed, or it was damaged in transit | List a file when you close it. Deliver it again |

If a test on the device fails although the card shows no fault, look first for a stamp that is taken too late. `kit.py light` prints by how much one camera is stamped later than another. Look for a queue between the sensor and the place where you read the clock.

## The kit in one table

| Command | What it does | What it reads |
|---|---|---|
| `try` | Acts as two devices on this computer and prints their report card. `--fault set-back` and `--fault too-fast` break a clock on purpose | nothing |
| `check` | Prints the report card. With `--out FILE` it also writes the session file | The folder of one device, a folder with all devices of a session, a session file, or one encrypted file |
| `lead` | Acts as the leader for your device. `--seconds`, `--port` and `--bind` set how long, and where | nothing |
| `light` | Test [T2](details/tests.md#t2-light-clock) | A recording or a session file, and your table |
| `tap` | Test [T3](details/tests.md#t3-tap) | the same |
| `receive` | Takes delivery: stores, confirms, and counts once | Folders with recordings |
| `statement` | Writes a draft of the statement | A recording or a session file |

`python3 tools/kit.py COMMAND -h` lists the options. The checker of the reference package, [`reference/check_session.py`](reference/check_session.py), reads session files only.

## What the kit cannot do

The kit reads files. To determine whether a time is true, whether a crystal keeps its figure in the heat, and whether a device refuses to record when it cannot encrypt, you need the device and tests [T2](details/tests.md#t2-light-clock) to [T5](details/tests.md#t5-break-it-on-purpose), [T10](details/tests.md#t10-lock-that-cannot-encrypt), [T11](details/tests.md#t11-hole) and [T13](details/tests.md#t13-calibration-target). A device that is built to deceive can write files that pass every check. The kit is also not a certificate, and there is none for version 0.1. A claim rests on the statement that you publish, and on tests that others can repeat ([C2](details/claims.md#c2-a-statement-comes-first), [C7](details/claims.md#c7-anyone-can-repeat-the-test)).
