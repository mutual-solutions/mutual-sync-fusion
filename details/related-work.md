# Related work

*This document belongs to the standard [mutual Sync and mutual Fusion](../sync-fusion-standard-v0.1.md), version 0.1. It explains, and it holds no rules.*

This standard builds on existing work. The nearest pieces are named below, each with what is taken over from it and what differs.

## Why the clocks are not set

It would be simpler to set all clocks to the same time. mutual Sync does not do this, for two reasons.

*Setting a clock hides the error.* A device that corrects its clock computes an estimate of the offset and moves its clock by that amount. From then on every timestamp contains the estimate. If the estimate was wrong, as it is when a message takes longer in one direction than in the other, nothing in the file shows it, and the error cannot be removed afterwards. mutual Sync does the opposite: it leaves the clocks alone and records what was observed. The bound on the error then follows by arithmetic, and anyone can repeat that arithmetic years later, from the file alone. Whether the readings in the file were honest is a separate question ([the five conditions](time.md#the-five-conditions)).

*A recording needs the common timeline when it is read, not while it is made.* A correction that is made during the recording can use only the exchanges that have happened so far. [The arithmetic](time.md#the-arithmetic) is done afterwards, and for every row it uses both the exchanges before the row and those after it ([S16](time.md#s16-time-and-gap)). Consider a row that lies 9 seconds after one exchange and 1 second before the next. During the recording only the earlier exchange is known, and the two clocks can have drifted apart for 9 seconds since then. Afterwards the later exchange is known as well, and from that one the clocks have had 1 second to drift. Each further exchange can only tighten the limits of a row and never loosens them (S16, step 3), and afterwards all exchanges of the session are known.

*What this costs.* While they record, the devices share no clock. A device can compute a first result from the exchanges it has seen so far, for example to warn its user. The times in the session file exist only afterwards, when the logs of the follower and of the leader have been brought together ([the arithmetic](time.md#the-arithmetic)). In addition, a device that runs a time service needs a counter that the service does not touch, or a clock figure that covers what the service does to the rate of its clock ([S2](time.md#s2-the-clock-is-never-set)).

## Is this PTP or NTP?

No. mutual Sync uses neither and needs neither, although it starts from the same measurement. PTP (IEEE 1588) and NTP also send a message in each direction and take four timestamps. From these they estimate the offset between two clocks, and then they correct the clock, repeatedly. mutual Sync differs in three ways.

- **No clock is corrected.** Nothing sets the device clock, and nothing should steer its rate ([S2](time.md#s2-the-clock-is-never-set)). The offset is applied afterwards, when the leader times are computed ([the arithmetic](time.md#the-arithmetic)).
- **An error bound instead of one estimate.** The estimate of PTP and NTP is exact only if a message takes equally long in both directions, and on a radio it often does not. mutual Sync keeps the whole interval that the four timestamps allow. Its error bound, the gap, holds however the delay is split between the two directions. NTP computes a bound of this kind as well. It uses the bound to choose between time servers ([below](#limits-instead-of-estimates)), and a program can request it from the operating system. mutual Sync writes its bound on every row of the recording.
- **The bound is stored with the data.** It is written on every row, and the timestamps stay in the file, so anyone can compute it again from the file alone.

A device may still run PTP or NTP, as long as neither touches the device clock. NTP can give the time of day ([S7](time.md#s7-the-time-of-day-is-kept-apart)), and two of PTP's timed messages, `Sync` and `Delay_Req`, can supply the four timestamps of an exchange. The next section describes how, and what requires care.

## PTP (IEEE 1588)

This protocol makes the clocks of a network agree. It takes four stamps much like those of [S9](time.md#s9-the-exchange), computes one estimate on the assumption that both directions take equally long, and corrects each device's clock repeatedly. mutual Sync can run on top of it, because the four events of a PTP exchange are the four events of S9. The differences are those named above: mutual Sync does not let a correction touch the clock that stamps the rows ([S2](time.md#s2-the-clock-is-never-set)), and it writes an error bound on every row. A device that runs PTP therefore keeps a second clock that is never corrected. It stamps its rows with that clock, and it logs each PTP exchange with readings of the same clock ([S1](time.md#s1-one-clock), [S10](time.md#s10-stamps-on-the-safe-side)).

A plain PTP message carries no random number of the kind that [S12](time.md#s12-only-confirmed-exchanges-count) requires, because its fixed part has only a sequence number of 16 bits. PTP allows extension fields to be added to a message, and such a field could carry the numbers. RFC 10030 of August 2026 uses one to carry NTP messages inside PTP's timed messages. An ordinary PTP implementation, however, sends none. The last paragraph of S12 states what follows from this.

One form of PTP, IEEE 802.1AS, was first made for audio and video networks and is used today for time-sensitive networks in general. In this form each device measures the delay to its neighbour only, and the time is passed on in one direction. A device has a four-stamp exchange only with its neighbour. Unless that neighbour is the clock at the top of the hierarchy (the grandmaster), this form does not by itself give the exchanges of S9.

## NTP

NTP takes the same four stamps, turns them into one estimate and one error bound, and then corrects the clock. Its bound is half the round trip plus an allowance that grows with time. mutual Sync corrects nothing, keeps the stamps, and writes the bound on every row. The time of day that NTP delivers falls under [S7](time.md#s7-the-time-of-day-is-kept-apart).

## Limits instead of estimates

Keeping an interval that is sure to contain the true time, and widening it by a drift allowance between measurements, is not new. NTP uses such intervals to choose between time servers, with a method that goes back to work by Marzullo in the 1980s. TrueTime, the clock interface of the Spanner database, gives programs an earliest and a latest possible time instead of one value. mutual Sync uses the same idea in another place: the interval is computed for every row of a recording, from raw stamps that stay in the file, with no clock corrected, and with a machine-checked proof of the arithmetic.

## Limits from messages between clocks that are never set

The idea behind [the arithmetic](time.md#the-arithmetic) is older than this standard. Two clocks run freely, messages go in both directions, and each message is stamped when it leaves and when it arrives. Afterwards the stamps give bounds on how far apart the two clocks were. Duda and others described this in 1987. Poirier, Roy and Dagenais used it in 2010 to place the traces of two computers on one timeline after the fact, with accuracy bounds for every point of a trace. TICSync (Harrison and Newman, 2011) does it incrementally while a robot runs.

Those methods draw straight lines along the stamps, which treats the rate of a clock as constant over a stretch. mutual Sync draws no line for its bounds. It assumes only a limit on how fast two clocks move apart ([S13](time.md#s13-every-device-states-its-clock-figure)). A maker may draw a line for a finer estimate ([S18](time.md#s18-a-finer-estimate)), and the bounds do not depend on it. The bounds of mutual Sync are wider as a result, and what it promises is simpler to state and to prove. What it adds lies around the arithmetic: the bound is written on every row, the rules specify how stamps are taken and which exchanges count, the stamps stay in the file, and the arithmetic has a machine-checked proof.

## Wi-Fi fine timing measurement (IEEE 802.11)

In this method the radio hardware itself stamps short messages, and the device that was asked sends the first of them. This standard covers both: either side may send first ([S9](time.md#s9-the-exchange)), and hardware stamps are made safe before use ([S10](time.md#s10-stamps-on-the-safe-side)). Two points require care. The stamps are readings of the radio's own counter and have to be converted to the device clock (S10). In addition, as they are usually sent, the short messages carry no random numbers: the measurement message has two counters of one byte each, and the acknowledgement has no content of its own. The last paragraph of [S12](time.md#s12-only-confirmed-exchanges-count) therefore applies.

## A word about time on every measurement

Power grids are measured by devices in many places, and each frame of readings that such a device sends carries a code for the quality of its time (IEEE C37.118.2). As far as we know, this is the nearest relative of the gap: a value for the error of a time, which travels with every measurement. Two things differ. There the code is the device's own assertion, in coarse steps. Here the gap is a number for each row, and it is computed from stamps that stay in the file, so that anyone can compute it again ([T7](tests.md#t7-round-trip)). A study of eight such devices around the leap second of 2015 examined another part of the same field, the two flags for a leap second. Five of the eight never set them, and none of the other three set and cleared them at the right times (NIST IR 8077). That is a reason for rules such as [C7](claims.md#c7-anyone-can-repeat-the-test): a figure about time is worth something when somebody else can check it.

## One counter that runs free, and a sequence number for every channel

The standard for flight-test recorders (IRIG 106, Chapter 11) asks for one counter that is common to all channels of a recorder and runs freely during a recording, and for a sequence number in every channel. [S1](time.md#s1-one-clock), [S2](time.md#s2-the-clock-is-never-set) and [F5](record.md#f5-lost-rows-can-be-detected) ask the same of every device. That standard covers one recorder, whereas mutual Sync adds the step from one device to several.

## Clocks left alone, offsets kept in the file

The XDF format, which laboratories use to record brain signals together with other sensors, stores every stream with the times of its own clock. The offsets that were measured between the clocks are stored with them, and the program that reads the file applies them. mutual Fusion uses the same arrangement: device times and the stamps of the exchanges stay in the file ([S11](time.md#s11-both-sides-keep-a-log), [F9](record.md#f9-five-fields-on-every-row)). It adds an error bound for every row.

## MCAP

The session file is an MCAP file that follows the rules of [F8](record.md#f8-one-open-file). A reader that knows MCAP and nothing of this standard should be able to list and read every stream. This has been tried with the reader of the reference package, with one more that was written separately, and with the command line tool of the MCAP project ([the files of the proof](proof.md#the-files-and-how-to-run-them-again)).

## age

The lock is the `age` format, unchanged.

## Lists of files, and declared changes

[D1](record.md#d1-a-list-of-files), [D2](record.md#d2-delivered-means-confirmed) and [D5](record.md#d5-complete-or-marked-as-not-complete) follow a pattern that archives use: a list of files with a checksum for each, and two questions that are kept apart, whether every file is there (D5) and whether every file is intact (D2). BagIt (RFC 8493) calls a set of files complete when every listed file is there, and valid when every checksum matches as well. [F4](record.md#f4-changes-are-declared) follows a pattern from the provenance of images, in which the changes made to an image are listed with it (C2PA). This standard uses neither format.

## Layouts for training sets

Robot-learning data is usually shared as episodes of steps at a fixed rate (for example in RLDS and in the LeRobot dataset format). The layouts that we examined have no field for a bound on the error of a time, and some have no measured time at all. RLDS itself defines neither a time nor a rate for a step. In LeRobot's layout the time of a step is its number divided by the rate. [U10](training.md#u10-keep-time-and-gap-in-another-layout) describes how a session file is converted into such a layout without losing the leader time and the gap.

## Claims

The rule that the claim to meet the standard needs a published statement ([C2](claims.md#c2-a-statement-comes-first)) follows EMVA 1288, a standard for measuring cameras. Whoever publishes figures in the name of that standard has to provide the full data sheet, online or on request. C2 is stricter, because the statement has to be published.

## The post "one clock" of October 2026

This post introduced the named instants, the gap, and the bar of 1 ms. This standard keeps them and makes them exact. Three things changed. The five labels of the post became the seven of [S3](time.md#s3-every-stream-names-its-instant). The post showed an offset and a drift on each row, whereas here the offset is `leader_ns − device_ns`, and the drift is part of the gap. The post let the other clocks keep adjusting to the leader's, whereas here no clock is adjusted. What a reader gets is the same: a time on the leader's timeline, with a gap. What is new compared with the post is that the gap is now a bound, with a machine-checked proof of its arithmetic.

## Public first-person recordings

At least one widely used set of tools for such recordings already keeps two times apart: the time at which a sensor measured, and the time at which the data reached a computer. It advises users to work with the first. [S3](time.md#s3-every-stream-names-its-instant) makes that separation a rule and gives each kind of time a name.

## Standards in the making

Two bodies are working on standards for robot data. ISO has a draft on data sets for humanoid robots (ISO 26264-1). IEEE has a project on acquiring and processing training data for embodied-intelligence robots (P3927.1, approved in February 2026). Neither draft is public yet. Both titles are wider than this standard, which covers the recording device: how it stamps time, what bound it gives, what it stores, and what its maker may claim. A data set that has to state its time base and its method of synchronisation can refer to a statement under this standard ([C2](claims.md#c2-a-statement-comes-first)).

## Proofs about clocks

Proofs about clock synchronisation have been given to machines to check since the late 1980s, and the reason is instructive. Rushby and von Henke took the published proof of an algorithm that keeps the clocks of a flight computer together, and gave it to a proof checker. They report (1993) that four of its five lemmas were false or flawed, and that its main step did not hold as written. Work by Shankar, by Miner, by Schwier and von Henke, and later proofs in Isabelle followed. All of it concerns methods that correct clocks while they run. We found no machine-checked proof of bounds of the kind that mutual Sync computes, for clocks that are left alone. That we found none does not show that there is none.
