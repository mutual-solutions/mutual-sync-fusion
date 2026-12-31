# mutual Sync, time: rules S1 to S21

*This document is a part of the standard [mutual Sync and mutual Fusion](../sync-fusion-standard-v0.1.md), version 0.1. It contains the S rules in full.*

Each device records the readings of its own clock. The devices of a session exchange messages and record when each message left and arrived. From these logs a program computes, for every row, its time on one timeline and a bound on the error of that time, the gap. The first two sections specify what the devices do, and the third specifies the arithmetic. The last states what a reader may rely on, and what this depends on.

## Time inside one device

Every device follows [S1](#s1-one-clock) to [S7](#s7-the-time-of-day-is-kept-apart), whether it records alone or with others.

### S1. One clock

A device usually has several clocks: one shows the time of day, and others are counters that begin when the device starts. This standard uses one of them and calls it the *device clock*.

Every row of every sensor stream of a device carries a device time, `device_ns`. All device times of one device come from the device clock, and so do the stamps in its log of exchanges ([S11](#s11-both-sides-keep-a-log)). Some sensors timestamp their samples with a clock of their own. The device then computes what its device clock showed at each sample, and any error that this conversion can have belongs to the own figure of the stream ([S4](#s4-every-stream-states-its-own-figure)). A device time is a whole number of nanoseconds, counted from an origin that the device chooses, for example the moment it was switched on.

- *Why.* Two clocks in one device drift apart, and a reader cannot tell by how much.
- *Check.* The statement names the clock. Test [T3](tests.md#t3-tap) shows whether the image, motion and sound rows of one event agree.

### S2. The clock is never set

From the first row of a session to the last, nothing sets the device clock to a new value, and it never runs backwards: a later reading never shows an earlier time. Nothing should adjust its rate either. In the usual terms, the clock is monotonic and never stepped, and it should be free-running and not slewed. Its rate may wander by itself, as far as the clock figure allows ([S13](#s13-every-device-states-its-clock-figure)). A device that learns the time of day stores it separately and does not touch the device clock ([S7](#s7-the-time-of-day-is-kept-apart)).

Many devices run a time service, which keeps one of their clocks close to the time of day by setting it or by making it run slightly faster or slower. The device clock is then a different counter, one that the service does not touch. Where this is not possible, the statement reports it ([C2](claims.md#c2-a-statement-comes-first)), and the clock figure includes the largest change of rate that the service can make. The reason is the same as for the whole rule: every correction that such a service makes shifts all later rows relative to the other devices, and a small correction leaves no sign in the file.

*How to build it in.* Four habits make this rule hard to break. They are advice, and not rules.

1. *Use a counter that no program can set, 64 bits wide.* On a small processor this is a hardware timer that counts from the start and is never written to. A 32-bit counter of microseconds starts again from 0 after 71 minutes, so it has to be extended.
2. *On Linux, use `CLOCK_MONOTONIC_RAW`.* No time service adjusts it. It stands still while the system sleeps, so a device does not sleep during a session, or it begins a new run when it wakes. `CLOCK_MONOTONIC` and `CLOCK_BOOTTIME` are never set either, but a time service changes their rate: usually by less than 500 parts per million, and some services by far more for a while ([chrony](https://chrony-project.org/doc/4.6/chrony.conf.html) by up to 83 333, unless it is configured otherwise). `CLOCK_REALTIME` can be set, and it jumps. Linux often timestamps images with `CLOCK_MONOTONIC`. Convert such a stamp to the device clock: read both clocks in immediate succession, and apply the difference to the stamp. Repeat this for every image, because the two clocks run at different rates and the difference changes. Any error that this conversion can have belongs to the own figure ([S1](#s1-one-clock), [S4](#s4-every-stream-states-its-own-figure)).
3. *Put a guard into the one function that reads the clock.* The guard stores the last reading. If a new reading is smaller, it increases `clock_run` by one, so that the rows before and after are never confused. The function `device_time` in [`tools/follower.c`](../tools/follower.c) shows how. The guard misses a clock that is set back by less than the time since the last reading. On the leader, and on a device that records alone, a new run is not enough: there the session ends, as described under *A restart* below.
4. *If the device has a second counter, compare the two* from time to time, and begin a new run if they jump apart.

If the clock is set back nevertheless, [S21](#s21-signs-of-a-fault) detects many such cases in the file.

*Two cases from practice.* Clocks are set back both by accident and on purpose. On 1 January 2017 a leap second caused programs of a large DNS service to measure a negative duration, and at the peak about 0.2% of the queries it received went wrong. Its engineers named the cause: the belief that time cannot go backwards ([Cloudflare's report](https://blog.cloudflare.com/how-and-why-the-leap-second-affected-cloudflare-dns/)). Attackers have also set the date of computers back by years, so that a malicious driver with an expired certificate would load ([Stroz Friedberg, 2024](https://www.levelblue.com/blogs/spiderlabs-blog/bypassing-edr-through-retrosigned-drivers-and-system-time-manipulation)). Both cases concerned the time of day, a clock that programs are allowed to set. For that reason the device clock is a different counter.

*A clock that advances in steps.* Some device clocks do not show every nanosecond; they jump from one value to the next. Such a clock may show 5 000 000 ns, stay there for a while, and then show 5 001 000 ns: it advances in steps of 1000 ns. Between two jumps, the value it shows is out of date by up to one step. A reading of such a clock can therefore be too low by almost one step, but it is never too high.

A device with such a clock does three things:

1. It states the step size, `clock_step_ns`.
2. It includes one step in the own figure of every stream (S4), because a row can be timestamped up to one step too early.
3. It adds one step to every receive stamp of an exchange ([S10](#s10-stamps-on-the-safe-side)), because a receive stamp must never be too early.

With these three measures, everything else in this standard works as if the clock showed every nanosecond. A reader can use `clock_step_ns` as a check, because an own figure that is smaller than the step cannot be correct.

*An example.* A clock with steps of 1 ms shows 5 ms for a whole millisecond. A tap on the device near the end of that millisecond, at 5.999 ms, is still timestamped 5 ms, which is almost one step too early. The own figure of that stream is therefore at least 1 ms, and every row of it has a gap of at least 1 ms. The rows of a coarse clock are still correct to within their gaps, but these gaps are large.

- *Why.* If a stamp can be off by one step and this is not declared, the gap does not include the error. Stating the step brings it into the gap.
- *The exact meaning.* Such a clock can be regarded as a fine clock that shows every nanosecond but is read coarsely: what it shows is the last whole step that the fine clock has passed. In this standard, "what the device clock showed" always refers to the fine clock, and [the proof](proof.md) is about the fine clock. This assumes that the clock is never more than one step behind the fine clock. If it can fall further behind, for example because a busy processor advances the counter late, the device states that larger amount as the step.

*A restart.* When a device restarts, its clock starts anew. What it showed before is unrelated to what it shows afterwards: the same number now refers to another moment. This standard calls the interval from one start of the device clock to the next a *run* of the clock.

**Every row belongs to one run.** Every row, including every row of a log of exchanges, carries the number of its run, `clock_run`. The number is 0 at the start of a session and increases by one each time the device clock starts anew. Times of different runs are never compared, and a row is only ever computed from exchanges of its own run ([S16](#s16-time-and-gap)). A device that cannot restart within a session may omit `clock_run`, which then counts as 0.

- *Why.* After a restart the clock may show 3 seconds again, as it did an hour before. Without the run number the two readings cannot be told apart, and a row of the first run could be computed from an exchange of the second. That row would receive a small gap and the mark `inside`, although its leader time would be wrong by an hour. A model would be shown a hand from one moment beside an image from another, and nothing in the file would indicate the error.

**If the leader's clock starts anew, the session ends.** This also applies to a device that records alone, because it is its own leader. What is recorded afterwards is a new session with a new name. The rows of a leader therefore have one run only, and a second one is a sign of a fault (S21). The leader ignores messages that still carry the old name ([S12](#s12-only-confirmed-exchanges-count)), so no row of the old session is ever computed from a stamp of the leader's new clock. A follower continues under the old name until it learns the new one. Its rows from that interval receive no new exchanges, and their gaps grow ([S14](#s14-a-lost-message-never-stops-a-recording)).

- *Why.* The leader's clock is the timeline of the session. When it starts anew, there are two timelines, and no reading connects them. In one file with two timelines, a leader time would no longer show which of two rows came first. Ending the session preserves what makes a session file useful for training: within one file, two rows with close leader times were recorded close together, and the leader times show which of two rows came first, as far as their gaps allow (P3).

**A follower keeps its place across a restart.** A follower that restarts within a session keeps two things across the restart, in storage that survives it: the session name and its last `clock_run`. A follower that cannot do this starts a recording of its own after the restart ([S8](#s8-one-leader)).

- *Why.* Without the stored number, the follower would begin at 0 again, and rows of two runs would look like rows of one. Without the stored name, it could not state which session its new rows belong to. A recording of its own avoids both errors: nothing is lost, and nothing is joined that does not belong together.

**For the rule as a whole.**

- *Why.* One jump of the clock shifts every later row relative to the other devices. A restart is the largest possible jump, so it has a number of its own.
- *Check.* While the device records, set its time of day several times, by every means the device offers, and leave its time service running. The spacing of the rows of every stream stays as regular as before. Test [T5](tests.md#t5-break-it-on-purpose), case h, does the same during a session with other devices.

### S3. Every stream names its instant

A time alone is ambiguous. "This image has time 5.000 s" can refer to the moment the shutter opened, the middle of the exposure, or the moment the image reached the processor, and these can lie many milliseconds apart. Every stream therefore states which instant its device times refer to. The label is one of these:

| Label | The device time refers to the instant when … | Typical for |
|---|---|---|
| `exposure_start` | the shutter opened | cameras |
| `exposure_mid` | half of the exposure had passed | cameras |
| `trigger` | the electrical signal that starts a measurement changed | cameras started by a pulse |
| `sample` | the measured quantity had this value. Known filter delays are already subtracted | motion, force, touch, joint angles |
| `block_start` | the first sample of a block was taken. The others follow at the stated rate | sound |
| `arrival` | the data reached the recorder. The measurement happened earlier, by an unknown amount | data with no better stamp |
| `packet` | a network or a bus stamped the packet that carried the data | data from another maker's component |

Two further rules apply:

- A row of a stream with the label `arrival` or `packet` always receives the mark `unknown`. For these two labels it is not known how long before the stamp the measurement happened. A gap would then be a bound for the wrong instant, so the row receives none. A maker who can bound the delay subtracts the usual delay, uses the label `sample`, and includes the remainder in the own figure ([S4](#s4-every-stream-states-its-own-figure)).
- A stream with the label `trigger` states the delay from the trigger to the start of the exposure, `trigger_to_exposure_ns`. If the maker does not know it, the value is `null`. A reader then knows that the images are later than their times by an amount that has not been measured.

- *Why.* Two makers who both write "timestamp" can mean instants that are 10 ms apart. A model trained on both learns the difference as if it were motion.
- *Check.* The session record contains the label for every stream. Test [T2](tests.md#t2-light-clock) measures whether the label is true.

### S4. Every stream states its own figure

The own figure, `own_ns`, is a guarantee: a bound on the difference between a row's device time and what the device clock showed at the named instant. It covers every error that arises inside the device: a stamp taken slightly late, a filter delay that was not subtracted, the step size of the clock, and the conversion from a sensor's own clock to the device clock ([S1](#s1-one-clock)). It is a bound and not a typical value. A maker whose figure rests on measurement alone takes the largest error that the test cannot rule out, multiplies it by a safety factor, and states both. The error that the test cannot rule out is larger than the largest one observed, because every comparison has an error of its own and a test sees only some of the rows. [`tools/kit.py`](../tools/kit.py) computes this figure for [T2](tests.md#t2-light-clock) and [T3](tests.md#t3-tap). It takes the stamp of the lamps or of the contact as true, so the own figure of that stamp has to be known first ([how to determine it](tests.md#what-t2-and-t3-compare-with)).

A stream has one own figure for a whole session. A single row may carry a figure of its own, which then replaces the stream's figure for that row. This is intended for a row whose time is less certain than usual, for example one that was timestamped late because the processor was busy.

- *Why.* A gap of 0.2 ms between devices does not help if the device's own stamps can be off by 3 ms without this being stated.
- *Check.* The statement names the test behind each figure: what was measured, on how many units, when, and under which conditions ([C2](claims.md#c2-a-statement-comes-first)). Tests T2 and T3 can show that a figure is too small.

### S5. Images carry their exposure

Every row of an image stream carries the exposure time of that image, `exposure_ns`. If the device knows only the value it last requested, and not the value the sensor used, the stream states `exposure_exact: false`.

Some cameras expose the whole image at once. Others read it line by line, each line slightly later than the one above it (rolling shutter). Every image stream states the line-to-line delay, `line_ns`, which is 0 if all lines are exposed together. If it is not 0, the instant of the stream refers to the first line. If the maker does not know the value, it is `null`, and a reader must not assume that the lines are exposed together.

- *Why.* In dim light an exposure lasts many milliseconds, and a reader who wants the middle of the exposure needs the exposure time of each image. In an image that was read line by line, the bottom is later than the top, often by many milliseconds.
- *Check.* Change the light quickly while recording, with the gain of the sensor held fixed. With `exposure_exact: true`, the brightness of each image fits its own `exposure_ns` and not that of a neighbouring image.

### S6. Filled-in times are marked

A time is measured if it was computed from a stamp of that very row: a reading of the device clock, or a stamp from the sensor's own clock that was converted to the device clock ([S1](#s1-one-clock)). Sometimes a device has no such stamp for a row and fills in a time, for example from the neighbouring rows. Such a row has `filled: true`, and the own figure must still hold for it. If the device cannot guarantee a figure for a filled-in time, the row has `own_ns: null`, and its mark is `unknown`.

- *Why.* A filled-in time looks exactly like a measured one, so the reader has to be told.
- *Check.* Disturb the source of the stamps briefly during a test recording. The statement describes how a tester can do this. The rows from that interval carry `filled: true`.

### S7. The time of day is kept apart

A session may record the time of day in one sentence: "when the leader's clock showed this, the time of day was that, give or take so much". It names the source of the time of day. The time of day is never used to order rows, and it is never used to align two streams or two devices. A device that does not know the time of day states `null` and never invents one.

- *Why.* The time of day comes from a network or a phone. It can be wrong by tens of milliseconds, and it jumps when it is corrected. Streams aligned by it appear to be aligned but are not.
- *Check.* Start a device where it has no network and no phone. Its session record has `time_of_day: null`.

## Time between devices

These rules place the rows of several devices on one timeline: the clock of one of them, the leader. The devices do not set their clocks for this purpose. [Related work](related-work.md#why-the-clocks-are-not-set) gives the reasons and the differences from PTP and NTP.

### S8. One leader

A session has exactly one leader, and the leader's device clock is the timeline of the session. Every other device is a follower. Which device leads is determined before the recording starts, and every device writes this into its recording. A device that records alone is its own leader.

The leader gives the session a name of 128 random bits, written as 32 characters, each a digit or a letter from `a` to `f`. The bits come from a source that does not produce the same values again after a restart ([S12](#s12-only-confirmed-exchanges-count)). Every device writes the session name into its recording.

A device that has no session name, for example a follower that starts to record before it has heard from the leader, records as its own leader under a name of its own. The converter, the program that creates the session file, does not join such a recording to a session.

- *Why.* With two timelines in one session, every reader has to choose one, and readers choose differently.
- *Check.* The session record names one leader. All device recordings carry the same session name.

### S9. The exchange

An exchange consists of two messages between a follower and the leader: one from the follower to the leader, and one from the leader to the follower. Four clock readings, called stamps, are taken:

| Stamp | Whose clock | When it is read |
|---|---|---|
| `f_send` | the follower's | before the follower's message leaves |
| `l_recv` | the leader's | after the follower's message has arrived |
| `l_send` | the leader's | before the leader's message leaves |
| `f_recv` | the follower's | after the leader's message has arrived |

![One exchange between a hand and a head camera, with its four stamps](../figures/one-exchange.svg)

In the figure, 1 is `f_send`, 2 is `l_recv`, 3 is `l_send` and 4 is `f_recv`. There the follower sends first. The leader may also send first and the follower answer, and the four stamps have the same meaning in both orders.

**What the four stamps show.** Everything else rests on this step. With the numbers of the figure, it is as follows:

- The follower reads its clock, which shows 10 000.000 ms. This is `f_send`. Then its message leaves.
- The message arrives at the leader. Then the leader reads its clock, which shows 25 000.300 ms. This is `l_recv`.
- A message cannot arrive before it was sent. Therefore, at the instant when the follower's clock showed 10 000.000 ms, the leader's clock showed 25 000.300 ms *or less*. The leader's clock was ahead of the follower's by **at most** `l_recv − f_send`, here 15 000.300 ms.
- The leader's message gives the other bound in the same way. At the instant when `f_recv` was read, the leader's clock was ahead by **at least** `l_send − f_recv`.

The offset therefore lies between two bounds: it was at most the first at the instant of `f_send`, and at least the second at the instant of `f_recv`. In the short time between, the clocks can drift slightly, and [the arithmetic](#the-arithmetic) adds this drift, so it is accounted for. The bounds are valid however long the messages travelled, and whether or not the two directions took equally long. A slow message moves the two bounds apart, but it never makes them wrong.

Version 0.1 does not specify the form of the messages on the radio or the wire. Any carrier is suitable if [S10](#s10-stamps-on-the-safe-side) to [S12](#s12-only-confirmed-exchanges-count) hold for it. [Layouts](layouts.md#the-messages-of-an-exchange) shows one form that works, and the programs in [`tools`](../tools/) use it.

- *Why.* A single estimate computed from the four stamps is correct only if both directions take equally long, and on a radio they often do not. The two bounds are valid whatever the delays were. Working with bounds instead of a single estimate is an old idea ([related work](related-work.md#limits-instead-of-estimates)). This standard applies it by writing the bound into the file, for every row.
- *Check.* The logs of [S11](#s11-both-sides-keep-a-log) contain the four stamps of every exchange, so anyone can recompute the two bounds.

### S10. Stamps on the safe side

A send stamp is read *before* the message is handed on, and a receive stamp is read *after* the message has arrived. In case of doubt, a send stamp is taken earlier and a receive stamp later.

- A stamp that errs on the safe side moves the two bounds apart. The gap grows, and it remains valid.
- A stamp that errs on the other side, for example a send stamp read after the message has already left, makes the bounds wrong. The file shows this only if the error is large enough for two exchanges to contradict each other, or for one exchange to contradict itself ([S21](#s21-signs-of-a-fault)).

**A message should carry the stamps of its sender.** The question then contains `f_send`, and the answer contains `l_recv` and `l_send`. If the leader sends first, the question contains `l_send`, and the answer contains `f_recv` and `f_send`. A message carries exactly the values that its sender writes into its own log, and the other side writes them into its own log under the same names ([S11](#s11-both-sides-keep-a-log)). Where a stamp is in both logs, the two values have to be the same, or the exchange does not count ([S12](#s12-only-confirmed-exchanges-count)). *Why:* a stamp that travels inside a message was read before that message left, because a program that reads its clock after sending cannot put the reading into the message. This mistake is therefore impossible, and a reader of the file can see that it was not made. A radio that stamps a message while it leaves cannot put this stamp into the same message. Such a stamp is only logged, and it is made safe as described below.

Two cases need care.

- *Stamps made by radio hardware.* Some radios record by themselves when a message leaves or arrives, more precisely than a program can. Such a stamp aims at the exact instant and can err in either direction. It is made safe first: the stated error of the hardware is subtracted from every send stamp and added to every receive stamp. If the radio counts time on a counter of its own, the stamp has to be converted to the device clock, and any error that this conversion can have is added on the safe side too. If the radio repeats a message by itself until it gets through, the send stamp must not be later than the first attempt (S12).
- *A clock that advances in steps.* If the device clock advances in steps larger than 1 ns, send stamps are left as they were read, and one step is added to every receive stamp ([S2](#s2-the-clock-is-never-set)).

- *Why.* This one practice is what makes the gap a bound. A processor that is slow to hand a message on, or slow to notice one, then costs accuracy and nothing else.
- *Check.* The maker shows where in its program the two stamps are read, or lets a tester read that part. Test [T5](tests.md#t5-break-it-on-purpose) loads the device heavily: the gaps grow, and no row turns out wrong.

### S11. Both sides keep a log

A follower writes one row for every exchange into its stream `{place}/sync`: its two stamps and two random numbers ([S12](#s12-only-confirmed-exchanges-count)). The leader writes one row for every question that it answers into its own `sync` stream: which follower sent it, the leader's own two stamps and the same two random numbers. If the leader sends first ([S9](#s9-the-exchange)), it writes one row for every question that it sends, and the follower one for every question that it answers. A message that is ignored under S12, for example because its number was used before, is not logged. If the messages carry the stamps of their sender ([S10](#s10-stamps-on-the-safe-side)), each side also logs the stamps that it was sent. The logs are kept raw: nothing is averaged, filtered or discarded on the device. An exchange that was started and never finished is logged too, with `null` in place of the missing values. The same happens to an exchange if a new run of the clock begins while it is under way. One exception is allowed: a limit against a flood of forged messages (S12). Every sending has a row of its own, because a message that is sent again starts a new exchange (S12).

- *Why.* The stamps are the evidence. If a device writes only the result of its own arithmetic, that result has to be taken on trust.
- *Check.* Compare the number of rows in the logs with the rate of exchanges that the statement gives.

### S12. Only confirmed exchanges count

A message that claims to come from the leader could come from anyone, and it could be an old message that is replayed. Every exchange is therefore tied together by random numbers, which both sides log.

On the devices:

1. Each message of an exchange names the session, and it carries a fresh random number generated by its sender. The number is at least 64 bits long, which is 16 characters in the [layouts](layouts.md). It comes from a source that an outsider cannot predict and that does not produce the same numbers again after a restart. The statement names the source.
2. The second message of an exchange also repeats the number of the first.
3. Each side writes both numbers into its log, together with its own two stamps.
4. A device ignores a message that names another session. It accepts the first message that repeats its number, and ignores later ones. The leader answers a given number once.
5. **One number, one send stamp.** A number is sent with the stamp that was read before it first left the device, and with no other. A message that has to be sent again receives a new number and is a new exchange, with a new row in the log. A device never writes a later stamp with a number that has already left it. If the radio repeats a message by itself until it gets through, the send stamp is no later than the first attempt.
6. **One number, one receive stamp.** The receive stamp that a device logs with the other side's number is the stamp of the very message that carried that number.

When the converter creates the session file, it compares only logs with the same session name. An exchange between a follower and the leader counts only if **both logs contain it exactly once**. This means five things:

- The follower's log and the leader's log each have exactly one row with the same pair of random numbers.
- Neither of the two numbers occurs in any other row, as the follower's number or as the leader's: not in this follower's log, and nowhere in the leader's log. Rows of every run are examined for this, and so are rows of the leader's log that name another follower.
- The leader's row names this follower.
- All four stamps are present. If one of them is `null`, the exchange was never finished, and it is not confirmed.
- A stamp that is in both logs has the same value in both ([S10](#s10-stamps-on-the-safe-side)).

The follower's two stamps are then taken from the follower's log, and the leader's two stamps from the leader's log. The run of a confirmed exchange is the `clock_run` of the follower's row ([S2](#s2-the-clock-is-never-set)). Every other exchange is left out and counted in the session record.

- *Why.* A random number cannot be repeated before its sender has sent it. A receive stamp that is logged with the other side's number was therefore read after that number left its sender, whoever carried the message and however often it was copied. The send stamp that is logged with a device's own number was read before the number left, because it is the only stamp that number ever had. Together with S10, these two facts provide what [the conditions](#the-five-conditions) A2 and A4 require: the stamps of an exchange belong together, and each message was stamped as sent before it was stamped as received. Point 5 of the first list is needed for this. If a device sent a number twice and kept the later stamp, somebody could hold back the second message and deliver the first. The other side's receive stamp would then be earlier than the send stamp in the log, and the bound would be wrong. A forged or mismatched message leaves the two logs in disagreement, and the exchange does not count. This requires no shared secret and no encryption on the radio. All of this is an argument in words, and not one of the [machine proofs](proof.md#what-is-not-proved-by-machine).
- *Limits.* An outsider can still delay messages, which makes gaps larger but never wrong. An outsider can also answer faster than the leader, with a forged message, and that exchange is then left out. If this is done to every exchange, the follower is left without a confirmed exchange, and its rows are `unknown`: the session loses its timing, and the file states this. A device may refuse to log more than a stated number of rows per second, so that forged messages cannot fill its storage. Finally, somebody who can change a device's recording can change its log. Signatures address this ([C2](claims.md#c2-a-statement-comes-first)). The lock does not, because anyone who has a recipient can create an encrypted file ([L8](lock.md#l8-the-limits-are-stated)).
- *Check.* Test [T5](tests.md#t5-break-it-on-purpose), cases d and e.

Some carriers have messages of their own that are stamped by hardware and that, as they are usually sent, carry no such numbers. [Related work](related-work.md) names two cases: the messages of PTP, and Wi-Fi fine timing measurement. Something else then has to tie those messages to this session and to these two devices, and the statement names it. In place of the random numbers, both sides write into `f_rand` and `l_rand` what identifies the two messages, for example the sender and the number of the message, in the form that the [layouts](layouts.md#the-messages-of-an-exchange) give for these fields. No value may occur twice in a session. The five points above therefore hold for these exchanges too. If nothing ties the messages to the session and the devices, the exchanges are not confirmed, and the follower's rows are `unknown`.

### S13. Every device states its clock figure

Every device states a clock figure, `clock_ppm`, a whole number that bounds the rate error of the clock. Over any part of a session, the clock gains or loses at most that many parts per million of the true time that passed. A figure with a fraction is rounded up: a data sheet that states 2.5 gives a clock figure of 3. Rounded down, the figure would promise more than the data sheet does. The figure must hold over the whole temperature range that the statement gives.

The allowance of a follower is the sum of its own clock figure and the leader's, plus 2:

```
allowance_ppm = clock_ppm of the follower + clock_ppm of the leader + 2
```

It must not be more than 1000. With a clock figure of 20 for each device, the allowance is 42. The two clocks themselves move apart by at most 40 parts per million, and the arithmetic allows 42. The additional 2 covers readings in whole nanoseconds, and an interval that is measured on a clock which itself runs slightly fast or slow ([the proof](proof.md#why-the-allowance-is-the-two-clock-figures-plus-2) has the argument).

- *Where the figure comes from.* The data sheet of the crystal that drives the clock states how far off the crystal can be when it is new, how much temperature changes this, and how much ageing does. The sum is the clock figure. A test against a reference clock can take the place of the data sheet.
- *Why.* Between two exchanges the clocks continue to drift, and the allowance states how much a reader has to add for this.
- *Check.* The statement gives the test or the data sheet behind the clock figure. Test [T4](tests.md#t4-long-run) runs for at least an hour: if the two clocks of the test move apart faster than their allowance, exchanges start to contradict each other, and rows turn `unknown`. T4 cannot show that one clock keeps its clock figure, because two clocks that are wrong by the same amount in the same direction stay together. That requires the data sheet, or a test against a reference clock over the stated temperature range.

### S14. A lost message never stops a recording

If exchanges fail, every device continues to record. Its rows receive larger gaps, and then the mark `outside`. If a run of a follower has no confirmed exchange at all, its rows receive the mark `unknown`. A device never drops rows, and never invents a time, to appear synchronised.

- *Why.* An hour of work with correct marks is worth more than no recording, and more than an hour with invented marks.
- *Check.* Test [T5](tests.md#t5-break-it-on-purpose) blocks the radio for a minute. The recording has no lost rows and no missing interval, and the marks change as described.

## The arithmetic

These rules determine how the three values that every row carries, its leader time, its gap and its mark, are computed from the stamps. They are exact on purpose: two programs that follow them give the same numbers for the same inputs, down to the last nanosecond. The [test vectors](proof.md#the-test-vectors) contain inputs with their results, and test [T1](tests.md#t1-test-vectors) uses them. The function `follower_row` in [`reference/mutual_sync.py`](../reference/mutual_sync.py) implements these rules in about 40 lines. [S21](#s21-signs-of-a-fault) comes last because it examines a whole run of a device and not a single row.

**Who performs the arithmetic.** It is performed by the program that combines the recordings of the devices. This is usually the converter, the program that creates [the session file](record.md#the-session-file). Only this program has all exchanges of the session, including those that came after a row. A device may compute a preliminary result while it records, from the exchanges it has seen so far, for example to warn its user. Such a result is a *first look* and nothing more. The session file carries the result computed by the rules of this section.

Later exchanges nevertheless do not overturn a first look if three requirements are met: every exchange of the first look is confirmed in the end ([S12](#s12-only-confirmed-exchanges-count)), the device used for each of them the same four stamps that the logs contain, and it used the device time, the own figure and the allowance that the session file uses. Whatever leader time the row receives later, from those exchanges and more, then lies within the gap of the first look (Theorem 32 in [the proof](proof.md)). Three things can still happen. An exchange of the first look may turn out not to be confirmed; it is then left out, and the first look was based on something that does not count. A stamp or a figure may differ between the device and the logs, in which case nothing is promised. Finally, the finished recording may show what the device could not see yet, namely a sign of a fault (S21) or a stamp outside the limits of [S15](#s15-whole-numbers), and the row then ends as `unknown`.

### S15. Whole numbers

All values are whole numbers of nanoseconds. "Rounded down" means rounded towards the smaller number, also for negative numbers: −1.5 becomes −2.

| Value | Limit in version 0.1 |
|---|---|
| Every device time and every stamp | at least 0, below 2^52 ns (about 52 days) |
| Own figure | at least 0, below 2^32 ns (about 4.3 seconds) |
| Allowance | a whole number from 0 to 1000 ppm |
| Bar | at least 0 |

A row receives the mark `unknown` if one of the values from which it is computed is outside these limits. For a row of the leader, these values are its device time, its own figure and the bar. For a row of a follower, they are those three, the allowance, and every stamp of every confirmed exchange of the row's run. The leader has no allowance, so none is checked for its rows. Exchanges of another run are not considered for a row at all, so a stamp outside the limits there does not affect it. Within a run, one stamp outside the limits makes every row of that run `unknown`. The exchange is not silently left out, because a stamp outside the limits means that something is wrong with a log, and this should be visible. These are the limits of the arithmetic; an allowance formed by the rule of [S13](#s13-every-device-states-its-clock-figure) is never below 2.

The bar has no upper limit. No gap reaches 2^54 (Theorem 33), so with a bar of 2^54 or more every row that is written is `inside`. A program that computes with 64-bit integers may therefore treat any larger bar as 2^54. Similarly, a finer estimate ([S18](#s18-a-finer-estimate)) with a magnitude of 2^54 or more is never used, because `LO` and `HI` are smaller in magnitude than that.

A leader time can be below 0. This happens to a row that lies within its gap of the start of the leader's clock. It is not an error, and the row keeps its mark.

- *Why.* The processors in devices compute with 64-bit integers. A step whose result does not fit gives a wrong number without any warning. Inside these limits every step fits. This is proved for the largest step, the multiplication in the drift (Theorem 24 in [the proof](proof.md)). It is also proved for the two numbers `LO` and `HI` of [S16](#s16-time-and-gap), for the leader time and for the gap: none of them reaches 2^54, however many exchanges there are (Theorem 33). In addition, the version in C was examined step by step, for every possible input with up to three exchanges ([what was checked about programs](proof.md#what-was-checked-about-programs)). There is a second reason: many programs read the numbers of a file in a way that is exact only below 2^53. Device times and stamps stay below 2^52, and every leader time of a real session is far below 2^53. A leader time can reach 2^53 only at the extreme corner of the limits, where the leader's own clock is past its limit or a message of an exchange was under way for weeks.
- *Check.* The test vectors include values at the limits and beyond them.

### S16. Time and gap

The inputs, besides the bar ([S19](#s19-the-mark)), are:

- `x`, the row's device time,
- `f`, the own figure of the row ([S4](#s4-every-stream-states-its-own-figure)),
- `R`, the follower's allowance ([S13](#s13-every-device-states-its-clock-figure)),
- all confirmed exchanges between the row's device and the leader ([S12](#s12-only-confirmed-exchanges-count)) that have the row's `clock_run` ([S2](#s2-the-clock-is-never-set)), those before the row and those after it. Exchanges of other followers are not used.

The row is computed from them in these steps:

1. **The drift.** `D` is an auxiliary function for the next step. Its value is the amount by which the two clocks can have moved apart while `w` nanoseconds passed: `D(w) = (R × w / 1 000 000, rounded down) + 2`.
2. **Two limits from every exchange.**
   `upper = (l_recv − f_send) + D(|x − f_send| + f)`
   `lower = (l_send − f_recv) − D(|x − f_recv| + f)`
   Here `|a − b|` is the distance between `a` and `b`. The two formulas are used as they stand, whichever side spoke first ([S9](#s9-the-exchange)). The stamps of an exchange are not put in order, and no exchange is left out because its `f_recv` is earlier than its `f_send`.
3. **The tightest limits.** `HI` is the smallest `upper` of all exchanges. `LO` is the largest `lower` of all exchanges.
4. **No result.** If there is no confirmed exchange, if `LO` is larger than `HI`, or if the run or the leader shows a sign of a fault ([S21](#s21-signs-of-a-fault)), the mark is `unknown`. The row receives no leader time and no gap.
5. **The leader time.** `E = (LO + HI) / 2`, rounded down. `leader_ns = x + E`.
6. **The gap.** `gap_ns = (HI − LO) / 2, rounded up, plus f`.
7. **The mark.** See S19.

In words: step 2 takes the two bounds of S9 and moves each of them outwards, by as much as the clocks can have drifted between that exchange and the row. Every exchange thus gives an interval for the offset, which is wide if the exchange is far from the row and narrow if it is near. Step 3 forms the intersection of these intervals: it keeps the tightest limit on each side, and the two may come from different exchanges. Step 5 takes the midpoint. Step 6 states how far the truth can be from that midpoint: half the distance between `LO` and `HI`, plus the own figure. The order in which the exchanges are listed does not matter, and an exchange that is listed twice changes nothing (Theorem 29).

If `LO` is larger than `HI`, two exchanges contradict each other, or one exchange contradicts itself: according to its stamps, the side that answered held the message for longer than the whole round trip lasted. Neither can happen while [the five conditions](#the-five-conditions) hold. A condition was therefore violated, and `unknown` is the correct mark.

- *Why the midpoint.* The true offset can be anywhere from `LO` to `HI`. Of all values in this interval, the midpoint is the one that is nearest to the farther end. It therefore gives the smallest gap that is still a valid bound, and no other choice allows a smaller one (Theorem 31).
- *Check.* Test [T1](tests.md#t1-test-vectors) runs a program on [the test vectors](proof.md#the-test-vectors). Test [T7](tests.md#t7-round-trip) recomputes the rows of a session file from the logs, except those with a finer estimate ([S18](#s18-a-finer-estimate)).

### S17. Rows of the leader

For a row of the leader, `leader_ns = device_ns`, and `gap_ns` is the own figure of the row. The leader's rows have a gap as well, because its own stamps are not perfect either. A row of the leader needs no exchange and no allowance. The rules of [S3](#s3-every-stream-names-its-instant) and [S6](#s6-filled-in-times-are-marked) and the limits of [S15](#s15-whole-numbers) apply to it as to any row, and its mark follows from its gap and the bar ([S19](#s19-the-mark)). If the leader shows a sign of a fault ([S21](#s21-signs-of-a-fault)), its rows are `unknown` like all others.

### S18. A finer estimate

A maker may have a better estimate of the offset than the midpoint, for example from a straight line fitted to many exchanges. Whether to offer such an estimate for a row is the maker's choice. How an offered estimate is treated is not a choice: it is used if it is not below `LO` and not above `HI`, and otherwise the midpoint is taken. An estimate that is equal to `LO` or to `HI` is therefore used, and two programs that receive the same estimate write the same row.

If the estimate is used, `leader_ns = x + the estimate`, and `gap_ns` is the distance from the estimate to the farther of `LO` and `HI`, plus `f`. The row carries `estimate: "fine"`. A row that was computed with the midpoint has no field `estimate`, and neither has a row that ends as `unknown`.

- *Why.* A good fit can be closer to the truth than the midpoint. The gap remains a valid bound, because the estimate never leaves the proven interval. The gap of such a row is never smaller than the gap of the midpoint (Theorem 31). A finer method moves the leader time, but it cannot promise more than the exchanges allow.

### S19. The mark

The bar is 1 000 000 ns (1 ms) unless the session record gives another value.

| Mark | When |
|---|---|
| `inside` | `gap_ns` is at most the bar |
| `outside` | `gap_ns` is larger than the bar |
| `unknown` | nothing can be guaranteed. For any row: an instant of the kind `arrival` or `packet`, no own figure, or a value outside the limits of [S15](#s15-whole-numbers). For a row of a follower also: no confirmed exchange in the row's run, or exchanges that contradict each other. In addition, every row of a run that shows a sign of a fault, or of a session whose leader shows one ([S21](#s21-signs-of-a-fault)) |

The mark is a convenience. The gap is given on every row, so a user with stricter or looser requirements applies their own bar.

### S20. An exchange every 2 seconds

A follower should complete an exchange with the leader at least every 10 seconds, and every 2 seconds is better. It should begin before the first row of the session and continue until after the last row.

- *Why.* First, a clock fault is detected sooner: in our simulation, a clock that was set back by 2 ms between two exchanges was always noticed with an exchange every 2 seconds, whereas with one every 10 seconds it went unnoticed in about 1 session of 10 ([the table](#what-the-file-shows-and-what-it-does-not) has the numbers). Second, the gap of a row grows with its distance from the nearest exchanges. The table below shows by how much, for an allowance of 42, exchanges like the one in the worked example, and a stream with an own figure of 0. The own figure of a stream is added to these values.

| Exchanges every … | Largest gap between two of them |
|---|---|
| 1 s | 0.22 ms |
| 2 s | 0.24 ms |
| 5 s | 0.30 ms |
| 10 s | 0.41 ms |
| 20 s | 0.62 ms |
| 30 s | 0.83 ms |
| 40 s | 1.04 ms, so some rows are `outside` |

After the last exchange of a session, the gap of later rows grows by 0.042 ms every second. About 19 seconds after it, rows become `outside`.

![The gap grows between exchanges, and rows whose gap is above 1 ms are marked outside](../figures/gap-between-exchanges.svg)

### S21. Signs of a fault

The converter looks for three signs that a device broke a rule. The first two cannot appear while [the five conditions](#the-five-conditions) hold and the rows are counted as [F5](record.md#f5-lost-rows-can-be-detected) requires. The third cannot appear while the leader keeps [S2](#s2-the-clock-is-never-set).

1. **The device time falls back.** The rows of one stream and one run are taken in the order of `seq`. A row that was measured later cannot have an earlier device time, except by as much as the own figures of the two rows allow together. The sign is therefore that row B has a larger `seq` than row A, and

   ```
   device_ns of B + own figure of B  <  device_ns of A − own figure of A
   ```

   Three kinds of rows are not examined: rows of a stream with the instant `arrival` or `packet`, rows without an own figure, and the logs of exchanges.
2. **Two exchanges contradict each other.** `LO` and `HI` of [S16](#s16-time-and-gap) are computed for an own figure of 0, at the `f_send` of every confirmed exchange of the run. The sign is that `LO` is larger than `HI` at one of them. If a stamp of the run is outside the limits of [S15](#s15-whole-numbers), that rule has already marked the rows of the run, and this sign is not looked for.
3. **The leader's clock began anew.** The leader has one run, run 0 (S2). A row of the leader with another `clock_run` is a sign.

If there is a sign, the run is not trusted. **Every row of that run of that device receives the mark `unknown`,** including the rows before the fault. Under `doubtful`, the session record states which run it is, which sign was found, where it appeared and, for the first two signs, by how much ([a session record](layouts.md#a-session-record)). If the sign is in the rows of the leader, the session has no timeline, and every row of every device is `unknown`.

- *Why the whole run.* A sign shows that something was wrong, but it does not show when that began.
- *What to check before the clock.* A counter `seq` that is too short and starts again also gives the first sign. The rows are then counted incorrectly, and the clock may be correct (F5).
- *Why it is needed.* S16 alone marks a row only if the contradiction appears at that very row. Far from the exchanges the interval is wide, and a contradiction can disappear there. The row would keep a wrong time with a small gap, and nothing would indicate this.
- *Check.* `python3 tools/kit.py try --fault set-back` sets the clock of a simulated device back by 20 ms in the middle of a recording and shows the result of the converter.

### A worked example

The numbers are example values. A hand device is the follower, and it has completed one exchange with the leader.

- **The clock figures.** Each of the two clocks has a clock figure of 20, so in one second it gains or loses at most 20 microseconds.
- **The allowance.** After the exchange the two clocks drift apart, and the allowance bounds how fast. It is the sum of the two clock figures, plus 2 ([S13](#s13-every-device-states-its-clock-figure)), which is 20 + 20 + 2 = 42 here. For every second between the exchange and a row, a reader therefore adds 42 microseconds.
- **The two clocks.** The leader was switched on earlier than the hand device, so its clock shows a larger number.

| Stamp | Clock | Reading |
|---|---|---|
| `f_send` | follower | 10 000.000 ms |
| `l_recv` | leader | 25 000.300 ms |
| `l_send` | leader | 25 000.500 ms |
| `f_recv` | follower | 10 000.600 ms |

The follower's message shows that the leader's clock was ahead by at most 25 000.300 − 10 000.000 = **15 000.300 ms**.
The leader's message shows that it was ahead by at least 25 000.500 − 10 000.600 = **14 999.900 ms**.

At the time of the exchange, the offset therefore lies in an interval that is 0.4 ms wide. This is the round trip that the follower measured (0.6 ms) minus the time for which the leader held the message (0.2 ms).

One second later the hand device takes an image. Its device time is 11 000.600 ms, and its stream has an own figure of 0.

- Drift for the upper limit: the image is 1 000.6 ms after `f_send`, and 42 parts per million of that are 0.042 025 ms. With the added 2 ns, the drift is 0.042 027 ms. Upper limit: 15 000.342 027 ms.
- Drift for the lower limit: the image is 1 000.0 ms after `f_recv`, which gives 0.042 002 ms. Lower limit: 14 999.857 998 ms.
- The midpoint, rounded down: 15 000.100 012 ms.
- **Leader time:** 11 000.600 + 15 000.100 012 = **26 000.700 012 ms**.
- **Gap:** half of the distance between the lower and the upper limit, rounded up: **0.242 015 ms**.
- **Mark:** `inside`, because 0.242 ms is less than 1 ms.

The image was therefore taken when the leader's clock showed 26 000.700 ms, plus or minus 0.242 ms. This case is the first of [the test vectors](proof.md#the-test-vectors).

If the same stream had an own figure of 0.08 ms, the leader time would be the same and the gap 0.322 018 ms.

## What a reader may rely on

### The promise

For every row with the mark `inside` or `outside`:

- **P1.** At the row's instant, the leader's clock showed a value that differs from `leader_ns` by at most `gap_ns`.
- **P2.** If the mark is `inside`, that difference is at most the bar.

For any two such rows, from the same device or from two devices:

- **P3.** If they describe the same instant, their leader times differ by at most the sum of their gaps.
  If they describe two instants, the time between those instants, as the leader's clock counts it, equals the difference of the two leader times to within the sum of the two gaps. For example, if the leader times are 5.000 ms apart and the gaps are 0.2 ms and 0.3 ms, the instants were between 4.5 and 5.5 ms apart.
  Consequently, if `leader_ns + gap_ns` of row A is smaller than `leader_ns − gap_ns` of row B, then A came before B. If the two ranges overlap, the file does not show which came first.

For a whole stream:

- **P4.** While the conditions below hold and the rows are counted and numbered as [F5](record.md#f5-lost-rows-can-be-detected) and [S2](#s2-the-clock-is-never-set) require, a row of a follower is never `unknown` if four things are true: its run has at least one confirmed exchange, its stream has a measured instant (not `arrival` or `packet`), the row has an own figure ([S6](#s6-filled-in-times-are-marked)), and all values are inside the limits of [S15](#s15-whole-numbers). If such a row is `unknown` nevertheless, a condition was violated, or the rows were counted or numbered incorrectly, and the session merits a closer examination.
- **P5.** Within one stream, leader time never puts two rows in the wrong order: a row with a later device time never receives an earlier leader time. This holds for rows of the same `clock_run` with the same own figure, as long as the midpoint is used ([S16](#s16-time-and-gap)) and not a finer estimate ([S18](#s18-a-finer-estimate)).

For rows of a follower, P1 to P5 are proved by machine: they follow from [the arithmetic](#the-arithmetic) whenever the five conditions below hold ([the proof](proof.md)). For a row of the leader, P1 is condition A5 itself. The two rules that come before the arithmetic are part of what was proved: a row of a stream with the label `arrival` or `packet` ([S3](#s3-every-stream-names-its-instant)), and a row without an own figure (S6), is never given a leader time (Theorem 39). [S21](#s21-signs-of-a-fault) excludes no row while the conditions hold and the devices count and number their rows as F5 and S2 require, because none of its signs can appear then (Theorems 12, 19 and 37 for the exchanges; for the rows it follows from A1 and A5 in one step). Whether the conditions hold in a real device cannot be shown by a proof. The rules and [the tests](tests.md) serve that purpose.

### The five conditions

The promise holds if five conditions hold. Each of them is the task of a rule. What is listed under *Build it in* is advice.

**A1. No clock runs backwards** ([S2](#s2-the-clock-is-never-set)). A device clock is a counter, and a program can set it to an earlier value.

- *How it breaks.* A time service finds that the clock is ahead and sets it back. If, for example, the clock shows 20 000 ms and is set to 17 000 ms, the times from 17 000 to 20 000 ms occur a second time, and a row with the time 18 000 ms can be from before the jump or from after it.
- *Build it in.* Use a counter that no program can set, and a guard that notices a reading that is smaller than the last (S2).
- *What shows.* The device times in the file fall back, or the exchanges before the jump contradict those after it. The whole run is then `unknown` ([S21](#s21-signs-of-a-fault)). A small jump between two exchanges can remain hidden, and so can a larger one after the last exchange: there, a jump backwards shows only if it is longer than the time between two rows, and a jump forwards does not show at all. A restart is a different case: the rows carry a new `clock_run`, so the two runs are never mixed up.

**A2. Every stamp errs on the safe side** ([S10](#s10-stamps-on-the-safe-side)). A stamp is one reading of a device's clock, and there are two for every message. The device that sends the message reads its clock just before the message leaves, which gives the send stamp. The device that receives the message reads its own clock just after the message has arrived, which gives the receive stamp.

- *How it breaks.* A program hands the message to the radio first and reads the clock afterwards, so the send stamp is too late.
- *Build it in.* Put the send stamp into the message (S10), so that it cannot be read after the message has left.
- *What shows.* If a send stamp is late by more than the two messages of the exchange took together, the exchange contradicts itself. A smaller error shows only if two exchanges happen to contradict each other, and it can remain hidden.

**A3. The two clocks move apart no faster than the allowance** ([S13](#s13-every-device-states-its-clock-figure)). No two clocks run equally fast. The allowance states how far two clocks can move apart in a given time, and it is computed from the clock figures of the two devices. It is also proved that the allowance is large enough if each clock keeps its figure ([why the allowance is the two clock figures plus 2](proof.md#why-the-allowance-is-the-two-clock-figures-plus-2)).

- *How it breaks.* A clock runs faster or slower than its clock figure states, for example because the device is much colder than it was in the maker's test.
- *Build it in.* Take the clock figure from the data sheet of the crystal, for the whole temperature range in which the device is used, and round it up.
- *What shows.* Each exchange gives an interval for the difference between the two clocks. If the clocks move apart too fast, the intervals of two exchanges no longer overlap: one states, for example, that the difference is at most 5 ms, and the other that it is at least 6 ms, which cannot both be true. The longer the session, the more surely this shows.

**A4. The four stamps of an exchange belong together and come from these two devices** ([S12](#s12-only-confirmed-exchanges-count)).

- *How it breaks.* An answer is taken for the answer to another question, or somebody else sends a forged message.
- *Build it in.* Put a fresh random number into every message, and both numbers into both logs (S12).
- *What shows.* The two logs disagree, and the exchange does not count. A mixed-up exchange that is counted nevertheless usually contradicts the others. A forged exchange that nothing contradicts would make rows wrong, and nothing would show it. S12 is there to exclude it. The argument for this is made in words and is not a machine proof.

**A5. A row's device time is within the own figure of what the clock showed at the named instant** ([S3](#s3-every-stream-names-its-instant), [S4](#s4-every-stream-states-its-own-figure)).

- *How it breaks.* A program records the time at which an image reached it, and not the time at which the image was taken, and the own figure does not include that delay.
- *Build it in.* Let the sensor or its driver supply the time, for example with an interrupt line that marks each measurement. Subtract known delays, and include what remains in the own figure.
- *What shows.* Usually nothing. Irregularly spaced rows are a hint, and if the row after a late one receives an earlier time, the device time falls back (S21). A delay that is always the same leaves no trace in the file at all. The board of test [T2](tests.md#t2-light-clock) and the contact of test [T3](tests.md#t3-tap) reveal it.

### What the file shows, and what it does not

In a simulation, we deliberately violated one condition at a time, in 400 sessions of 60 seconds for every line of the table and each of the two intervals between exchanges. The clock figures were 20, a message took 0.04 to 0.6 ms and one in ten up to 5 ms, and the device had 200 rows per second with an own figure of 0.03 ms. *Noticed* is the share of sessions in which [S21](#s21-signs-of-a-fault) found a sign. *Wrong rows* is, for the sessions without a sign, the share of rows whose error was larger than their gap states, followed by the largest amount by which an error exceeded the gap. *None left* means that every session was noticed.

| Violated condition | Size of the fault | Exchange every 2 s: noticed | Wrong rows | Exchange every 10 s: noticed | Wrong rows |
|---|---|---|---|---|---|
| A1. The follower's clock is set back between two exchanges | by 0.2 ms | 0% | under 0.1%, up to 0.05 ms | 0% | under 0.1%, up to 0.04 ms |
|  | by 0.5 ms | 0.8% | 5.3%, up to 0.34 ms | 0% | 1.6%, up to 0.30 ms |
|  | by 1 ms | 64.5% | 28.4%, up to 0.71 ms | 6.5% | 21.8%, up to 0.81 ms |
|  | by 2 ms | 100% | none left | 89.2% | 49.6%, up to 1.61 ms |
|  | by 3 ms | 100% | none left | 98.5% | 36.2%, up to 2.45 ms |
|  | by 5 ms | 100% | none left | 99.2% | 30.4%, up to 4.76 ms |
|  | by 100 ms | 100% | none left | 100% | none left |
| A1. The same, after the last exchange of the session | by 1 ms | 0% | 3.3%, up to 0.75 ms | not run | not run |
|  | by 5 ms | 0% | 3.3%, up to 4.83 ms | not run | not run |
|  | by 6 ms | 100% | none left | not run | not run |
|  | by 100 ms | 100% | none left | not run | not run |
| A2. Every send stamp is read after the message has left | 0.05 to 0.1 ms late | 0% | 0.1%, up to 0.05 ms | 0% | under 0.1%, up to 0.03 ms |
|  | 0.15 to 0.3 ms late | 2% | 16.3%, up to 0.25 ms | 0% | 3.5%, up to 0.22 ms |
|  | 0.25 to 0.5 ms late | 38% | 66.9%, up to 0.40 ms | 5.5% | 21.3%, up to 0.41 ms |
|  | 0.5 to 1 ms late | 100% | none left | 79.5% | 76.2%, up to 0.74 ms |
|  | 1.5 to 3 ms late | 100% | none left | 100% | none left |
| A3. The clocks move apart faster than allowed | 1.2 times as fast | 7.5% | 50%, up to 0.37 ms | 0% | 16%, up to 0.37 ms |
|  | 1.5 times as fast | 99.2% | 92.5%, up to 0.63 ms | 48.2% | 77.1%, up to 0.89 ms |
|  | 2 times as fast | 100% | none left | 100% | none left |
|  | 3 times as fast | 100% | none left | 100% | none left |
| A4. The stamps of two exchanges are mixed up |  | 100% | none left | 100% | none left |
| A5. Every row is stamped late, by the same amount | 1 ms late | 0% | 100%, up to 0.93 ms | not run | not run |
|  | 10 ms late | 0% | 100%, up to 9.92 ms | not run | not run |
| A5. 3 rows in 10 wait before they are stamped, in a queue that keeps their order, so the rows behind them wait too | up to 1 ms late | 0% | 17.3%, up to 0.87 ms | not run | not run |
|  | up to 10 ms late | 0% | 38.4%, up to 9.85 ms | not run | not run |
| A5. 3 rows in 10 are stamped late, and they need not stay in order | up to 1 ms late | 0% | 17.3%, up to 0.90 ms | not run | not run |
|  | up to 10 ms late | 100% | none left | not run | not run |

When no condition was violated, no session showed a sign and no row was wrong.

The table shows four things.

- **Large faults do not pass** if there is an exchange every 2 seconds. A clock that is set back by 2 ms or more between two exchanges, send stamps that are all 0.5 to 1 ms late, and clocks that drift twice as fast as allowed were found every time.
- **Smaller faults of these three kinds can remain hidden,** and the times are then wrong by more than their gap states: by up to about 0.7 ms more with an exchange every 2 seconds. With one every 10 seconds, larger faults pass too, and the error can be nearly as large as the jump of the clock.
- **After the last exchange, much larger jumps of the clock pass:** backwards up to the time between two rows, and forwards any. For this reason the exchanges continue until after the last row ([S20](#s20-an-exchange-every-2-seconds)).
- **Rows that are stamped late show only if a later row receives an earlier time.** A delay that is always the same never shows, and neither does a queue that keeps the rows in order, however long they wait in it. Only a test on the device finds these ([T2](tests.md#t2-light-clock), [T3](tests.md#t3-tap)).

The program is [`reference/broken.py`](../reference/broken.py), and `python3 broken.py 400` generates the table again.

**A device that is built to deceive.** Somebody who writes the program of a device can create a file in which everything is consistent and nothing is true. No rule about files can prevent that. External evidence helps: the lamps of test T2, or an event that several devices record. A clap at the beginning and at the end of a session is such an event. It appears in the images, in the sound and in the motion of the hands, and it can be examined in every single recording.

A maker who claims that a product meets mutual Sync thereby states that the five conditions hold in its devices, and also states how it knows this ([claims](claims.md)).

### What is not promised

- That two cameras on different devices expose at the same instant. Each camera exposes when its own sensor is ready, and mutual Sync does not move those instants. It states when each of them was, on one timeline, and how certain that time is. A reader therefore knows how far apart two images with a leader time were taken, to within the sum of their two gaps (P3). If two cameras each take 30 images a second and are not started together, the image of one that is nearest to an image of the other can be up to about 17 ms away. The file gives this distance for every such pair, and [U4](training.md#u4-build-each-step-around-one-image) describes how to build training steps from it. For cameras on different devices to expose together, the devices need a shared trigger, which version 0.1 does not define ([open points](open-points.md)).
- Anything about the time of day ([S7](#s7-the-time-of-day-is-kept-apart)).
- That the gap is small. A poor radio link gives large gaps. The promise is that the gap is valid.
- Anything, if a condition is violated.
- Anything about a log that was changed after the device wrote it ([S12](#s12-only-confirmed-exchanges-count)).
- That the proof covers the program inside a device. The proof is about the arithmetic. [What was checked about programs](proof.md#what-was-checked-about-programs) is a separate list.
