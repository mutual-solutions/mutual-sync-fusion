# mutual Fusion, record and delivery: rules F1 to F13 and D1 to D8

*This document is a part of the standard [mutual Sync and mutual Fusion](../sync-fusion-standard-v0.1.md), version 0.1. It contains the F and D rules in full.*

[F1](#f1-one-session-name) to [F7](#f7-tags-are-data) specify what a device records so that an outsider can read it later. [F8](#f8-one-open-file) to [F13](#f13-what-a-person-adds-later-is-kept-apart) specify how the recordings of all devices of a session become one file. [D1](#d1-a-list-of-files) to [D8](#d8-a-refusal-names-its-reason) specify how the files reach their owner: all of them, unchanged, and without a missing device going unnoticed.

## One session, many streams

These rules bind every device.

### F1. One session name

Every device writes the session name ([S8](time.md#s8-one-leader)) into its recording. Everything that carries the same session name belongs together, and nothing else does.

- *Why.* Counters and dates repeat, so two recordings with the same number from two memory cards cannot be told apart. 128 random bits from a good source do not repeat in practice.
- *Check.* Two sessions recorded on two fresh cards have different names.

### F2. One stream for every sensor

A stream name has two or three parts, separated by `/`: the place on the body or in the room, the kind of sensor, and, if there are several of that kind, a detail.

```
head/image/left      head/motion      hand_left/image      hand_left/sync
```

Names use lower-case letters, digits and `_` only. [Names](layouts.md#names) lists the places and kinds. Each stream belongs to exactly one device, and a stream of a sensor belongs to exactly one sensor.

The place is also the name of the device in a session. All streams of one device begin with the same place, and no two devices of a session share one ([names of places](layouts.md#places)). This name is the `id` of the device in the session record ([F10](#f10-the-session-record)) and is part of the names of the attachments of [F8](#f8-one-open-file). The leader's log identifies a follower by it ([S11](time.md#s11-both-sides-keep-a-log)).

- *Why.* A reader should be able to find the left head camera in any maker's file without a manual.
- *Check.* The names in the session record follow [the lists](layouts.md#names).

### F3. Nothing is mixed

A stream contains what its sensor measured, in the order in which it was measured and with its own times. A device does **not**:

- join the images of several cameras into one image;
- move rows in time so that streams line up;
- drop or repeat rows so that streams have the same length;
- replace a measurement with a value computed from other sensors.

Compression is allowed, and it must be declared ([F4](#f4-changes-are-declared)). A value computed from several sensors, such as depth from two cameras, may be stored as an *additional* stream. That stream is marked `derived: true`, names the streams from which it was computed under `derived_from`, and never replaces them.

Computing the device time of a row does not count as moving it: converting a sensor's own stamps to the device clock ([S1](time.md#s1-one-clock)) and subtracting a known delay are part of stamping. The rule forbids changing a time afterwards so that one stream fits another.

- *Why.* Every mixing step builds in an assumption about timing or geometry, and if the assumption was wrong, it cannot be removed afterwards. Raw measurements can always be processed later, whereas processed data cannot be turned back into measurements.
- *Check.* Compare the number of rows in each stream with the sensor's rate and the length of the session. This shows dropped and repeated rows as far as the rate is known: a sensor with a clock of its own runs slightly fast or slow, and the count deviates in proportion. A row that was moved in time fails [T2](tests.md#t2-light-clock) or [T3](tests.md#t3-tap). For the rest, the maker gives an assurance in the statement.

### F4. Changes are declared

Anything that changes a measurement before it is stored is declared in the session record, for each stream that it affects:

- what was done (for example `face_blur`, `crop`, `resample`, `noise_filter`, `lossy_compression`);
- where it was done (on the device, or in which program);
- with which settings, and from which row on (`from_seq`, which refers to run 0 unless `from_run` names another run);
- whether an unchanged copy exists anywhere, and who holds it.

What a camera's image processor does to an image is also such a change. Its fixed steps, such as the colour settings or a rotation of the image by 180 degrees, may be declared once, by the name and version of the tuning. A step that adjusts itself from image to image, such as automatic white balance, is declared as automatic.

For a change that is made for privacy, such as face blurring, the statement gives measured figures: how often a face is missed, by size of the face, on a named test; how long after a face appears the blurring starts; and what happens to the images while the detector is not working.

- *Why.* A model trained on blurred faces behaves differently, and a buyer who is answerable for privacy needs to know what "blurred" meant in this recording.
- *Check.* The session record lists the change, and the test named in the statement can be repeated.

### F5. Lost rows can be detected

Every row has a counter, `seq`. It counts what the sensor measured and not what was written, so it skips a value when a measurement is lost. For a sensor with a fixed rate, it also skips the measurements that were due while the sensor was silent, for example because its plug was pulled. Where a sensor supplies no count of its own, the device computes the counter, for example from the sensor's own stamps. Within a stream, `seq` increases from row to row and never repeats. Rows are never renumbered. For each stream, the session record gives the number of rows and the number lost.

After a restart ([S2](time.md#s2-the-clock-is-never-set)), a device may start `seq` again. In that case `clock_run` and `seq` together identify a row, and this rule applies run by run: `seq` increases and never repeats within a run, and lost rows are counted within each run.

The number lost is computed as follows. For every two neighbouring rows of one run, the values of `seq` that were skipped between them are counted, and these counts are added up over the whole stream, run by run. The step from the last row of one run to the first row of the next is not counted, so what a sensor could not measure while its device was restarting does not count as lost. The change of `clock_run` shows that interval, and the session record states how many runs each device had ([F10](#f10-the-session-record)). A measurement that was lost before the first row of a run, or after its last row, leaves no skipped value behind. It cannot be seen in the file, and it is not counted.

Sensors of one device that are started by the same trigger give their rows the same `seq`. The session record states which streams these are: each of them names the others in its entry, under `same_trigger` (F10). A left and a right image with the same `clock_run` and the same `seq` belong together. They are paired by these numbers and not by their order in the file.

- *Why.* A single undetected loss in the left camera shifts every later stereo pair by one, and the data still look correct.
- *Check.* Test [T11](tests.md#t11-hole) disturbs one sensor for a moment. The missing interval shows as a skipped `seq` and in the count of lost rows.

### F6. The calibration is included

To convert a pixel into a position in space, a reader needs the calibration of the camera. To relate what the camera recorded to what a motion or force sensor measured, the reader also needs the pose of one relative to the other, that is, their relative position and rotation. A device that has a camera, or several sensors of the kinds `image`, `depth`, `motion` and `force`, therefore includes its calibration in every session. The device is calibrated as a unit, and the calibration contains:

1. **Intrinsic parameters of every camera:** image size, focal length, principal point, and the lens distortion with the name of its model. A stream of the kind `depth` counts as a camera, even if the device computes it from other images.
2. **Extrinsic parameters:** the pose (position and rotation) of every other camera, motion sensor and force sensor, all relative to one and the same *reference camera* of the device. A stereo pair has one such pose, and a six-camera rig has five. A device without a camera takes one of its sensors as the reference.
3. **Quality:** the reprojection error of every camera with measured values, and of every pair of cameras whose pose was measured. The calibration predicts where the corners of a printed pattern appear in an image. The reprojection error is the root-mean-square distance, in pixels, between these places and the corners that are found in the image. It is computed from images that were not used to compute the calibration. For a pair, both images share one pose of the pattern, and the stored values are held fixed ([T13](tests.md#t13-calibration-target)).
4. **Provenance:** the serial number of the unit, the date, the method, and for every value its unit of measurement and its source: `measured` on this unit, taken from the `design`, or `unknown`. A value from a drawing is never presented as `measured`.

[A calibration](layouts.md#a-calibration) shows the layout, the names of the values and the axes. Six points require care:

- **It belongs to one unit.** If a sensor is displaced, replaced, or repaired in a way that may affect its optics or mounting, or if the device has had a hard fall, the calibration is checked and, where necessary, renewed.
- **It describes the images as they are stored.** If the device crops, scales, rotates or undistorts its images, the values are those of the result, and the change is declared ([F4](#f4-changes-are-declared)).
- **It is valid for the whole session.** Autofocus, zoom and image stabilisation change the intrinsic parameters from one image to the next. The device switches them off, or every row of the stream carries its own values under the same names. The calibration then contains those of the first row.
- **It contains no delays.** Programs that calibrate a camera together with a motion sensor often report the delay between the two. The device subtracts that delay from its times ([S3](time.md#s3-every-stream-names-its-instant), [S4](time.md#s4-every-stream-states-its-own-figure)).
- **It contains nothing about a person.** Finger lengths that a glove has measured, for example, are treated like a tag ([F7](#f7-tags-are-data)), because the calibration may stay readable when the lock is on ([L6](lock.md#l6-what-is-encrypted)).
- **Cameras without a common view** never see the same point at once. The maker states how their relative pose was obtained and checked, for example with a rigid target of known geometry. If their reprojection error has not been measured, its source is `unknown`.

The standard sets no limit for these errors, as it sets none for the gap. The statement gives the largest reprojection error that a unit may have, and the test behind it ([C2](claims.md#c2-a-statement-comes-first)). If the rotation of a motion sensor was measured, the statement also gives the largest angle by which it can be wrong (T13).

The pose of one *device* relative to another changes with every movement of a hand, so it is not part of the calibration. If somebody computes it, the result is a stream of the kind `pose` with `derived: true` ([F3](#f3-nothing-is-mixed)). Two cameras with separate clocks are two devices, even if they share one stand.

- *Why.* Two units of one model differ, and a unit changes in use. Project Aria, a research project of Meta, shows an example in which taking off a pair of recording glasses rotated the left camera relative to the right one by 0.4 degrees ([arXiv 2308.13561](https://arxiv.org/abs/2308.13561), figure 9). At a distance of 60 cm, that shifts a point sideways by 4 mm, and with two cameras 6 cm apart it can change the computed depth by 4 to 5 cm. Nothing in the images shows this to a reader. DROID, a large public dataset of robot recordings, was released with noisy camera calibrations, and better ones were computed later for 36,000 of its recordings ([annotations](https://huggingface.co/KarlP/droid)).
- *Check.* The kit compares the serial number with that of the recording, and the image size with the stored images if they are JPEG or PNG. For video, it asks the user to compare the size. It reports values that are missing or impossible, poses that do not share one reference, and measured cameras without an entry for the reprojection error. A calibration that stays readable while the lock is on is checked in the same way, without the size of the encrypted images. Whether the values are true is determined by test T13.

### F7. Tags are data

Tags, such as the task or the operator, are part of the recording, which carries the session name ([F1](#f1-one-session-name)). When the lock is on, they are encrypted like the rows of the sensors ([L6](lock.md#l6-what-is-encrypted)).

- *Why.* Tags state who did what and where. This information is personal, and it has commercial value.
- *Check.* With the lock on, no tag can be read without the private key.

## The session file

These rules bind the converter, the program that creates the session file. [F11](#f11-a-device-may-write-a-layout-of-its-own) binds the maker who publishes it.

### F8. One open file

All streams of a session and its session record are stored in one file, which is an MCAP file. MCAP is an open container format for timestamped streams. It is widely used in robotics, and free programs in several programming languages read it.

MCAP has terms of its own. A *channel* is one stream of *messages*, and its *topic* is its name. A *schema* describes the structure of the messages of a channel. An *attachment* is a small file carried inside the MCAP file. *JSON* is a common format for writing named values as text. The examples in [layouts](layouts.md) are in JSON, except for the statement.

Inside the MCAP file:

| What | How |
|---|---|
| The profile name in the file header | `mutual_fusion` |
| One metadata record named `mutual_fusion` | `version` = `0.1`, `session` = the session name |
| Each stream | one channel. Its topic is `/` followed by the stream name |
| Each row | one message in JSON (message encoding `json`), with a JSON schema (schema encoding `jsonschema`), carrying the fields of [F9](#f9-five-fields-on-every-row) |
| Large contents: images, video, sound, depth or touch images | may be stored in a second channel beside the rows, with `/data` added to the topic ([below](#images-video-and-sound)) |
| The time of a message (`log_time`) | the row's `leader_ns`, or 0 if that is below 0. For a row marked `unknown`: the message time of the message before it in the same channel, or 0 if it is the first. `publish_time` has the same value |
| The time of a message in a log of exchanges | in the leader's log: `l_recv`. In a follower's log: the leader time that [S15](time.md#s15-whole-numbers) and [S16](time.md#s16-time-and-gap) give for the device time `f_send` with an own figure of 0, from all confirmed exchanges of the row's run, whether or not the row's own exchange is confirmed. It is 0 if the result is below 0. If the stamp is `null`, or if S15 and S16 give no leader time: as for a row marked `unknown` |
| The session record | an attachment named `session.json` |
| Calibrations and file lists | attachments named `calibration/{device}.json` and `files/{device}.json` |

The `sequence` number of a row's message is its `seq`. This field of MCAP holds only numbers below 2^32. A larger `seq` starts again from 0 in that field, and the row itself keeps the full value. This standard does not fix the order of the messages of different channels in the file, and it assigns no meaning to the time of an attachment. A reader must not depend on either.

**Readers take times from the fields of the row, never from `log_time`.** The message time is intended for sorting and for seeking to a place in the file. A channel whose rows are all `unknown` has the message time 0 throughout. Its rows keep their order in the file, but they cannot be found by time. They have no place on the timeline, and the file states this.

#### Images, video and sound

A row contains the time at which an image was taken. The image itself may be stored in a second channel, named like the stream with `/data` added: `/hand_left/image` contains the rows, and `/hand_left/image/data` the images. Such a channel is not a stream. It has no entry of its own in the session record, and no stream name ends in `/data`.

It contains one message for every row of its stream, in the same order: the first message belongs to the first row in the file, the second to the second, and so on. Each message has the `log_time` and the `sequence` number of its row. If the image of a row was lost, the row is left out as well, and `seq` skips ([F5](#f5-lost-rows-can-be-detected)).

The messages use three public schemas of Foxglove, encoded as `protobuf`, so that binary data are stored as bytes. An image written as text would be a third larger.

| What | `encoding` of the stream | Schema |
|---|---|---|
| Still images | `jpeg` or `png` | `foxglove.CompressedImage` |
| Video, one image in each message | `h264` or `h265` | `foxglove.CompressedVideo`. This schema also requires that every message with a key frame carries the parameter sets of the video, and it allows no B-frames: images that need a later image to be decoded |
| Sound | `pcm-s16` | `foxglove.RawAudio`. The time in this schema refers to the beginning of the block, so the stream has the instant `block_start`. Every block contains whole samples of all channels |

The messages comply with all rules of their schema. The time field of these schemas contains the same value as `log_time`. For a row marked `unknown`, it therefore does not state when the image was taken.

Depth images, touch images and contents in any other encoding can be stored in the same way. The statement then names the schema and the encoding of the messages. If that schema has a time field, it also contains the value of `log_time`.

- *Why.* One file is easy to move, to check and to keep, and an open format outlives the tools of one maker.
- *Check.* Open the file with a free MCAP reader. List the channels, and leave out those whose topic ends in `/data`. The rest match the session record.

### F9. Five fields on every row

Every row of the session file, except the rows of the logs of exchanges, carries these five fields:

| Field | Meaning | From |
|---|---|---|
| `seq` | the counter of the stream | [F5](#f5-lost-rows-can-be-detected) |
| `device_ns` | the device time | [S1](time.md#s1-one-clock) |
| `leader_ns` | the leader time, or `null` if the mark is `unknown` | [S16](time.md#s16-time-and-gap), [S17](time.md#s17-rows-of-the-leader) |
| `gap_ns` | the gap, or `null` if the mark is `unknown` | S16, S17 |
| `mark` | `inside`, `outside` or `unknown` | [S19](time.md#s19-the-mark) |

A row of an image stream also carries `exposure_ns` ([S5](time.md#s5-images-carry-their-exposure)). A row may carry `clock_run` ([S2](time.md#s2-the-clock-is-never-set)), `own_ns` ([S4](time.md#s4-every-stream-states-its-own-figure)), `filled` ([S6](time.md#s6-filled-in-times-are-marked)) and `estimate` ([S18](time.md#s18-a-finer-estimate)). The values of the sensor itself follow these fields. [Layouts](layouts.md#the-rows-of-a-session-file) has examples.

Rows of the kinds `health` and `tag` are rows like any other. They carry the five fields, and their stream names its instant: `sample` for a counter that the device reads, or for a tag that the device stamps when it is set, and `arrival` for a tag that reached the device from elsewhere after an unknown delay.

Rows of a log of exchanges (kind `sync`) are the one exception. They carry `seq`, `clock_run` where it is needed, and the stamps and random numbers of [S11](time.md#s11-both-sides-keep-a-log) and [S12](time.md#s12-only-confirmed-exchanges-count), as in [one exchange](layouts.md#one-exchange-in-the-two-logs). If the messages carry the stamps of their sender ([S10](time.md#s10-stamps-on-the-safe-side)), the log also contains the stamps received from the other side, under the same names. A value that the device never obtained is `null`. These rows carry no `leader_ns`, no `gap_ns` and no `mark`, because they are the data from which those three are computed.

- *Why.* Every row carries its own time, its own gap and its own mark. A row can therefore be used by itself, and a reader needs no second file to know how far its time can be trusted.

### F10. The session record

The session record is one JSON document. It states:

- the version of this standard (written `mutual-sync-fusion/0.1`), the session name, the leader, the bar;
- for each device: its name in the session, `id` ([F2](#f2-one-stream-for-every-sensor)), its role, maker, model, serial number, software version, clock figure, the step size of its clock, and how many runs its clock had, `clock_runs` ([S2](time.md#s2-the-clock-is-never-set): the largest `clock_run` plus one, so 1 for a device that never restarted). For a follower, also its allowance, how many exchanges its own log contains, and how many of them were confirmed. If a run of the device shows a sign of a fault ([S21](time.md#s21-signs-of-a-fault)): the run, the sign, where it appeared and, where this can be determined, by how much, under `doubtful`;
- for each stream: its name, device, kind, instant, own figure, rate, the encoding of images or sound (for sound also the samples per second, `sample_rate_hz`, and the number of `channels`), number of rows, number lost, and declared changes. For an image stream, also what [S3](time.md#s3-every-stream-names-its-instant) and [S5](time.md#s5-images-carry-their-exposure) require (`trigger_to_exposure_ns`, `exposure_exact`, `line_ns`). For a derived stream, `derived: true` and, under `derived_from`, the names of the streams from which it was computed ([F3](#f3-nothing-is-mixed)). A stream that shares its trigger with other streams of its device names them, under `same_trigger` ([F5](#f5-lost-rows-can-be-detected)). For a log of exchanges: its name, device, kind and number of rows;
- the time of day, with its source and a bound on its error, or `null`;
- the state of the lock: off, or on with the recipients and their kinds, whether it was on from the first row to the last ([L7](lock.md#l7-who-can-switch-it)), and which files stay readable;
- whether the session is complete and, if it is not, the device concerned and what is missing from it ([a session record](layouts.md#a-session-record));
- what a person added afterwards, if anything ([F13](#f13-what-a-person-adds-later-is-kept-apart));
- which program created the session file, and its version.

The session record is created by a program from the device recordings. No value in it is typed by hand. The one exception is the list of what a person added afterwards (F13), and that list states this.

- *Why.* A reader should be able to learn from one small document whether the session is usable, without opening a single image.
- *Check.* Every stream in the file has an entry, and every entry has a stream.

### F11. A device may write a layout of its own

A device may write its recording in a simpler layout of its own. The maker then publishes two things: a description of that layout, and a free program that converts device recordings into the session file. The program must work without the maker's servers. The statement names the program and its version.

The [starter layout](layouts.md#the-starter-layout-for-the-recording-of-a-device) is one that may be used as it is, and the converter in [`reference`](../reference/) reads it. For a device that writes the starter layout, both the description and the program exist already, and the maker only names them.

- *Why.* It is sensible for a small device to write simple files. Without a published converter, however, the data are tied to the maker in practice, whatever the format is called.
- *Check.* Run the named program on a sample device recording, on a computer that is not connected to any network. The result passes the checks of [F8](#f8-one-open-file) and [F10](#f10-the-session-record), and every row has the five fields of [F9](#f9-five-fields-on-every-row).

### F12. A long session may be split

A long session may be split by time into numbered parts. Each part is an MCAP file and carries the whole session record. The metadata record `mutual_fusion` of each part states which part it is and of how many, as `part` and `parts`.

- *Why.* A recording of several hours is too large to move and to check as one file. Because each part carries the session record, one part can be read without the others.
- *Check.* Open one part alone. It names the session, states which part it is, and contains the session record.

### F13. What a person adds later is kept apart

Some information about a recording is not measured by any device. A person adds it later, often on a computer: the task that was performed, the place, who wore the devices. Such information is kept apart from what the devices recorded.

- It is carried inside the session file, as attachments whose names begin with `added/`.
- The session record lists each of these attachments under `added`: its name, who added it, and when. Who added it, and when, is that person's own assertion.
- It names the session to which it belongs.
- It is never written into a row, and it never changes a value that a device wrote.

It is part of the session file, so with the lock on it is encrypted with the file ([L11](lock.md#l11-the-session-file-is-encrypted-again)). Before that, it is handled as carefully as tags are ([F7](#f7-tags-are-data)).

- *Why.* What a person types can be wrong, and it can be changed later without a trace, whereas what a device measured cannot be typed in afterwards. A reader has to be able to distinguish the two, and so does whoever pays for recordings. A recording site that cannot decrypt its own recordings can still tell one recording from another when it adds such notes: by the session name and the serial number of the device, which the readable description of every recording gives ([L6](lock.md#l6-what-is-encrypted), [L7](lock.md#l7-who-can-switch-it)), and by the time of day where the device knows it ([S7](time.md#s7-the-time-of-day-is-kept-apart)).
- *Check.* Every attachment whose name begins with `added/` is listed in the session record, and every listed one is in the file.

## Delivery and completeness

*SHA-256* is a hash function. The SHA-256 hash of a file is a value of 32 bytes that is computed from the content of the file. If one bit of the file changes, the hash is different.

### D1. A list of files

Each device keeps a list of all files of its recording, with name, size and SHA-256. A file is added to the list when it is closed, so a device that loses power during a recording still has a list of what it finished.

### D2. Delivered means confirmed

A file counts as delivered when the receiver has read it back from the place where it is stored and has found the size and the SHA-256 given in the list.

- *Why.* That a file was sent does not mean that it arrived whole. Only reading it back from storage shows that.

### D3. Deleted only after the confirmation

If a device deletes files at all, it deletes a file only after that file has been delivered in the sense of [D2](#d2-delivered-means-confirmed). The device learns of this from a confirmation that names the file and its SHA-256. The statement specifies when the device deletes files, and how the device knows that a confirmation is genuine.

- *Why.* A recording exists only once. If the device deletes its copy before the other copy is known to be whole, one failed upload loses the recording permanently.

### D4. Nothing is overwritten

A stored file is never replaced by another file for the same session, device and name. If a second such file arrives, it is kept beside the first, or it is refused if the first was confirmed ([D2](#d2-delivered-means-confirmed)).

- *Why.* A second file under a name that is already taken can be a repeat, a mistake or an attack. If it replaced the first, a recording would be lost and nothing would show it.

### D5. Complete, or marked as not complete

A session is complete when every device that took part has delivered every file on its list. Which devices took part is known from the leader's recording: from a list of devices, if the set was fixed before the recording and the leader wrote it down (the starter layout has no field for such a list yet, [an open point](open-points.md#open-points-for-version-02)), and from the leader's log, which names every follower with which the leader exchanged messages ([S11](time.md#s11-both-sides-keep-a-log)). If anything is missing, the session record states `complete: false` and lists what is missing. An incomplete session is never silently passed on as complete.

This check can be wrong in three cases. A follower that is on no list, and whose messages never reached the leader, is not missed. A file that a device was still writing when it lost power was never closed, so it is on no list ([D1](#d1-a-list-of-files)) and is not missed either. A forged message can put an invented name into the leader's log. The session is then marked as not complete, which is the safe side, and a person has to examine it.

- *Why.* A session that lacks a device looks exactly like a session that was recorded with fewer devices. Somebody who trains on it, or pays for it, would never learn that a part is missing.

### D6. Decrypted in one place

If the lock is on, the session file is created where the private key is used, and nowhere else. Between a device and that place, only encrypted files and the readable files that [L6](lock.md#l6-what-is-encrypted) allows are transferred.

- *Why, for [D1](#d1-a-list-of-files) to D6.* Large recordings are transferred over poor networks and handled by many people. A device whose files never arrived, a file cut short, a copy overwritten by a later one: each of these faults is easy to detect if the rule is fixed beforehand, and hard to notice afterwards. The list of files reveals damage and loss on the way. It does not show whether a file was changed on purpose, because whoever can change a file can also change the list. Showing that requires signatures ([C2](claims.md#c2-a-statement-comes-first)).
- *Check.* Tests [T7](tests.md#t7-round-trip) to [T9](tests.md#t9-changed-byte), for D1, [D2](#d2-delivered-means-confirmed) and [D5](#d5-complete-or-marked-as-not-complete). Version 0.1 has no test for [D3](#d3-deleted-only-after-the-confirmation), [D4](#d4-nothing-is-overwritten) and D6. The statement and the receiver's own records show whether these rules are followed.

### D7. Counted once

A receiver keeps a register of what it has accepted: for every session name the devices, and for every device the name and the SHA-256 of every file. A file that arrives a second time, with the same session name, device, name and SHA-256, is reported as a repeat. It is neither stored nor counted a second time. If the register knows the session of a file but does not contain the file yet, the file is not a repeat, because recordings arrive file by file. A file whose SHA-256 the register already contains under another session name is reported, and a person examines it. It is not refused for that reason alone, because some files are the same in every session, for example a readable calibration.

- *Why.* Recording work is often paid by the accepted hour, so a card that is uploaded twice, by mistake or on purpose, would be paid for twice. A session that appears twice in a training set is weighted twice. If one copy is on the training side and the other on the test side, the test makes the model look better than it is ([U11](training.md#u11-split-by-session)).
- *Check.* Deliver the files of one session twice. The second delivery is reported as a repeat. `kit.py receive` is a small receiver with a folder as its storage. It follows [D2](#d2-delivered-means-confirmed), [D4](#d4-nothing-is-overwritten), D7 and [D8](#d8-a-refusal-names-its-reason), writes the confirmation that [D3](#d3-deleted-only-after-the-confirmation) requires, and reports which devices of a session have not arrived ([D5](#d5-complete-or-marked-as-not-complete)).

What the register finds, and what it does not:

| Case | Is it found? |
|---|---|
| The same files are delivered again | Yes, by their SHA-256. This also holds with the lock on: a device encrypts each file once, so a copied card contains exactly the same encrypted files |
| One session is passed on to two buyers | Each copy is encrypted again ([L12](lock.md#l12-a-buyer-gets-a-copy-for-the-buyers-own-key)), so the files differ, but the session name stays the same. Two buyers who compare their lists of session names find the repeat, and neither has to show the other an image |
| The images were compressed again, cut or mirrored, and the session was given a new name | Not by the register. The readings of a motion sensor can help. They are small, and they are usually left unchanged when images are changed: a receiver may keep the SHA-256 of the motion values of every session, and compare. Where a maker signs recordings on the device ([C2](claims.md#c2-a-statement-comes-first)), a changed copy no longer matches its signature |
| Two devices recorded the same work side by side | These are two recordings and not a repeat. Nothing in the files shows it, except times of day that are close together ([S7](time.md#s7-the-time-of-day-is-kept-apart)) |

### D8. A refusal names its reason

Whoever refuses a session, or a portion of one, should state which check it failed, and for which rows: the session name, the stream, the `clock_run`, and the first and the last `seq`.

- *Why.* A recording site that is told only "refused" cannot correct the cause, and it has to accept the refusal on trust. The names and counters of this standard make a reason exact enough to investigate.

### What can be checked on arrival

Most receivers check a session before they accept it. The table lists common questions, where a file made to this standard answers them, and whether the private key is needed for that. It is guidance and not a rule. Every receiver decides for itself what it accepts.

| Question | Where the answer is | Is the private key needed? |
|---|---|---|
| Did every file on the list arrive, undamaged? | The list of files with its hashes ([D1](#d1-a-list-of-files), [D2](#d2-delivered-means-confirmed)) | No |
| Has this recording been delivered before? | The register of [D7](#d7-counted-once) | No |
| Was it encrypted for the owner, and only for the owner? | For the owner: the owner's private key decrypts it. Only for the owner: the number of entries in the header of each encrypted file ([L9](lock.md#l9-the-owner-decides-where-the-private-key-lives)), and the recipients that the description of the recording names ([L7](lock.md#l7-who-can-switch-it)). The description is the device's own assertion | Yes for the first half. Counting the entries needs no key |
| Are all devices of the session present? | `complete` and `missing` in the session record ([D5](#d5-complete-or-marked-as-not-complete)) | No, where the session record is kept readable ([L6](lock.md#l6-what-is-encrypted), [L11](lock.md#l11-the-session-file-is-encrypted-again)) |
| How long is it, and how many rows were lost? | Rows, rate and number lost of every stream ([F5](#f5-lost-rows-can-be-detected), [F10](#f10-the-session-record)) | No, where the session record is kept readable |
| Was a measurement changed before it was stored: blurred, cut, compressed? | Declared changes ([F4](#f4-changes-are-declared)) | No, where the session record is kept readable |
| How good is the timing between the devices? | The marks of the rows. Without the key: test [T12](tests.md#t12-timing-without-the-key), from the logs of exchanges | No, where the logs are kept readable |
| Do a left and a right image belong together? | `same_trigger`, `clock_run` and `seq` (F5) | Yes |
| Did the device move at all? Are the hands in view? Is it the work that was ordered? | In no field. The streams can be examined: the motion stream for the first question, the images for the others | Yes |
| Which task, which place, which person? | Tags ([F7](#f7-tags-are-data)), and what a person added afterwards ([F13](#f13-what-a-person-adds-later-is-kept-apart)). Both are somebody's assertion and not a measurement | Yes |

The session record exists only once the session file has been created ([D6](#d6-decrypted-in-one-place)). Before that, a receiver without the private key can determine most of these answers from the descriptions of the recordings, the lists of files, the logs of exchanges and the stream `health`, where these are kept readable (L6).
