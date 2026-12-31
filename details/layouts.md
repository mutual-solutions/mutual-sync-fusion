# Names and layouts

*This document is a part of the standard [mutual Sync and mutual Fusion](../sync-fusion-standard-v0.1.md), version 0.1. The names are fixed. The layouts show what the rows and files look like when they are written out.*

The names come first, followed by what a device writes (a starter layout for its recording, and the messages between two devices) and by what the converter creates from it (the session file and its parts). All numbers in the examples are synthetic, and they are consistent with the [worked example](time.md#a-worked-example).

## Names

Stream names are composed of fixed words ([F2](record.md#f2-one-stream-for-every-sensor)), and the labels for instants and marks are fixed as well. The files of two makers therefore use the same word for the same thing.

### Places

The place is the first part of a stream name.

| Place | Meaning |
|---|---|
| `head` | worn on the head |
| `chest` | worn on the chest |
| `hand_left`, `hand_right` | worn on or held in a hand |
| `scene` | standing in the room, not worn |

A maker who needs another place names it in the statement. If two devices have the same place, a number is added: `scene_1`, `scene_2`.

### Kinds

The kind is the second part of a stream name.

| Kind | What the rows hold | Units |
|---|---|---|
| `image` | images | as encoded |
| `depth` | distance for each pixel | metres |
| `motion` | acceleration and angular rate | m/s², rad/s |
| `sound` | blocks of sound samples | as encoded |
| `touch` | pressure or contact readings | as stated by the stream |
| `force` | forces and torques | N, N·m |
| `joint` | joint angles | rad |
| `pose` | position and rotation, computed (`derived: true`) | m, rad |
| `sync` | the log of exchanges | ns |
| `health` | counters: lost rows, temperature, free space | as stated |
| `tag` | tags | text |

### Details

The detail is the third part of a stream name, if one is needed: `left`, `right`, `front`, `thumb`, and so on. The maker chooses the details and lists them in the statement. The detail `data` is not used, because this word is reserved for the channels of large contents ([F8](record.md#f8-one-open-file)).

### Instants

The seven labels of [S3](time.md#s3-every-stream-names-its-instant) are `exposure_start`, `exposure_mid`, `trigger`, `sample`, `block_start`, `arrival` and `packet`.

### Marks

The marks are `inside`, `outside` and `unknown` ([S19](time.md#s19-the-mark)).

### Encodings

The entry of a stream states the encoding of its images, video or sound ([F8](record.md#f8-one-open-file)):

| `encoding` | Meaning |
|---|---|
| `jpeg`, `png` | still images |
| `h264`, `h265` | video |
| `pcm-s16` | sound: signed samples of 16 bits, little-endian (the low byte first). With several channels the samples are interleaved: one sample of each channel, then the next of each |
| `null` | the device stored only the rows, and no contents. If contents were stored and did not arrive, the stream keeps its encoding, and the session record names the lost file under `missing` |

A maker who needs another encoding names it, and its schema, in the statement.

## The starter layout for the recording of a device

A device may write its recording in a layout of its own ([F11](record.md#f11-a-device-may-write-a-layout-of-its-own)). The starter layout is one such layout, and it is ready to use: [`kit.py`](../tools/kit.py) checks it, [`follower.c`](../tools/follower.c) writes it, and the converter [`reference/fuse.py`](../reference/fuse.py) creates the session file from it. The name of the layout is `example-device-recording/1`.

Each device writes one folder:

| File | What it holds |
|---|---|
| `recording.json` | the device that recorded, its streams and their figures |
| one file for every stream, such as `motion.jsonl` | one line of JSON for every row |
| one data file for every stream with images, video or sound, such as `image.bin` | the contents of its rows, one after another ([below](#images-video-and-sound)) |
| `sync.jsonl` | the log of exchanges ([S11](time.md#s11-both-sides-keep-a-log)). A device that records alone has none |
| `calibration.json` | the [calibration](#a-calibration) ([F6](record.md#f6-the-calibration-is-included)): the intrinsic parameters of every camera, and the poses (position and rotation) of the sensors. A device that needs no calibration, for example one with a single sensor that is not a camera, has none |
| `files.json` | the list of all the other files ([D1](record.md#d1-a-list-of-files)). Each file is added when it is closed |

The `recording.json` of a glove with one motion sensor:

```json
{
  "layout": "example-device-recording/1",
  "session": "5b1f0c6e9a7d4e21b3a8c4d2e6f70911",
  "device": {
    "id": "hand_left", "role": "follower",
    "maker": "Example Maker", "model": "Example Glove",
    "serial": "EX-004567", "software": "0.9.2",
    "clock_ppm": 20, "clock_step_ns": 1
  },
  "streams": [
    { "name": "hand_left/motion", "file": "motion.jsonl", "kind": "motion",
      "instant": "sample", "own_ns": 30000, "rate_hz": 200, "changes": [] },
    { "name": "hand_left/sync", "file": "sync.jsonl", "kind": "sync" }
  ],
  "time_of_day": null
}
```

The leader has `"role": "leader"`. A device that records alone is its own leader: it has the same role, and no entry for a log of exchanges. `rate_hz` is the number of rows per second, or `null` for a stream without a fixed rate, such as the stream of a contact.

An image stream has further entries: `exposure_exact` and `line_ns` ([S5](time.md#s5-images-carry-their-exposure)) and, with the instant `trigger`, also `trigger_to_exposure_ns` ([S3](time.md#s3-every-stream-names-its-instant)). If the device knows the time of day, `time_of_day` holds `device_ns`, `utc_ns` as text, `unc_ns` and `source` ([S7](time.md#s7-the-time-of-day-is-kept-apart)). The converter takes this entry from the leader's recording, because the leader's clock is the timeline. What a follower knows about the time of day stays in its own recording.

The following is one line of `motion.jsonl`. The converter adds `leader_ns`, `gap_ns` and `mark` later:

```json
{ "seq": 11000, "device_ns": 11000601000, "accel_mps2": [0.12, -9.79, 0.31], "gyro_radps": [0.001, -0.020, 0.004] }
```

`clock_run` may be left out as long as the clock never starts anew. A row whose time was not measured has `"filled": true`, and a row may have a separate own figure, `own_ns`. The lines of `sync.jsonl` are the rows shown under [one exchange, in the two logs](#one-exchange-in-the-two-logs).

Rows of other sensors have the same form. The following are a touch row, a force row and a joint row:

```json
{ "seq": 5500, "device_ns": 11000602000, "pressure_kpa": [0.0, 1.8, 12.4, 0.6] }
{ "seq": 5500, "device_ns": 11000602000, "force_n": [0.4, -0.1, 9.7], "torque_nm": [0.01, 0.0, -0.02] }
{ "seq": 1100, "device_ns": 11000603000, "angle_rad": [0.12, 0.48, 0.55] }
```

Version 0.1 does not fix the names of these values. Put the unit into the name, as in these rows.

### Images, video and sound

The contents of a stream are stored one after another in a separate file. The entry of the stream names this file under `data`, and the `encoding` in the entry is one of the [listed values](#encodings):

```json
{ "name": "hand_left/image", "file": "image.jsonl", "kind": "image", "instant": "trigger",
  "trigger_to_exposure_ns": null, "own_ns": 80000, "exposure_exact": false, "line_ns": 0,
  "rate_hz": 30, "encoding": "jpeg", "data": "image.bin",
  "changes": [ { "what": "lossy_compression", "where": "device", "from_seq": 0,
                 "settings": "JPEG, quality 90", "unchanged_copy": "none" } ] }
```

Each row contains the position of the first byte of its content, and the length of the content in bytes:

```json
{ "seq": 330, "device_ns": 11000600000, "exposure_ns": 4000000, "data_at": 16283610, "data_bytes": 49522 }
```

The converter splits the file at these positions and stores the contents in the session file ([F8](record.md#f8-one-open-file)). `data_at` and `data_bytes` are not in the session file, because the contents themselves are.

A row of sound is a block of samples, and `rate_hz` counts the blocks. The entry also has `sample_rate_hz` and `channels`. In this example every block holds 960 samples of 2 bytes, and there are 50 blocks per second:

```json
{ "name": "hand_left/sound", "file": "sound.jsonl", "kind": "sound", "instant": "block_start",
  "own_ns": 60000, "rate_hz": 50, "encoding": "pcm-s16", "sample_rate_hz": 48000, "channels": 1,
  "data": "sound.bin", "changes": [] }
```

```json
{ "seq": 550, "device_ns": 11000620000, "data_at": 1056000, "data_bytes": 1920 }
```

Video has rules of its own (F8): the content of a row is one image, there are no B-frames, and the content of every row with a key frame begins with the parameter sets of the video.

### The list of files

The file `files.json`:

```json
{
  "session": "5b1f0c6e9a7d4e21b3a8c4d2e6f70911",
  "device": "hand_left",
  "files": [
    { "name": "motion.jsonl", "bytes": 75989890, "sha256": "…64 characters…" },
    { "name": "recording.json", "bytes": 567, "sha256": "…64 characters…" },
    { "name": "sync.jsonl", "bytes": 286693, "sha256": "…64 characters…" }
  ]
}
```

Write the new list beside the old one and then rename it, so that a loss of power never leaves a partially written list.

### After a restart

A follower that restarts in the middle of a session continues in the same files. It removes the last line if that line is incomplete, and begins a new run: every further row carries `clock_run`, one higher than before. For this purpose it keeps the session name and the last run number where a restart does not affect them ([S2](time.md#s2-the-clock-is-never-set)). If it cannot, it begins a recording of its own, with a new session name ([S8](time.md#s8-one-leader)). A leader always does this. The old files are then closed and entered in their list.

This layout has one file for each stream, and an encrypted file cannot be continued. With the lock on, a restart therefore ends the recording. A device that has to continue needs a layout of its own, with several files for a stream.

### With the lock on

Every file with measurements, contents or tags is encrypted ([L6](lock.md#l6-what-is-encrypted)), and its name ends in `.age`, as in `motion.jsonl.age`. The list names the encrypted files, with their sizes and their SHA-256. In `recording.json` the names stay as they are, without `.age`. That file stays readable (L6) and has one further entry, which names every recipient in full ([L7](lock.md#l7-who-can-switch-it)):

```json
{
  "lock": {
    "state": "on",
    "recipients": ["age1pq1…about 1 960 characters in all…"],
    "recipient_kinds": ["mlkem768x25519"],
    "on_for_whole_session": true
  }
}
```

The converter and the kit hold no key. The owner first decrypts every file and stores the result beside the encrypted file, here with the program `age`:

```
for f in session-1/*/*.age; do age -d -i owner.key -o "${f%.age}" "$f"; done
```

Both programs then compare the encrypted files with the list and read the decrypted ones. Afterwards the session file is encrypted, and the decrypted files are deleted ([L11](lock.md#l11-the-session-file-is-encrypted-again)).

### The confirmation of a delivery

A device deletes a file only after a confirmation that names the file and its SHA-256 ([D3](record.md#d3-deleted-only-after-the-confirmation)). Version 0.1 does not fix the form of the confirmation. `kit.py receive` writes the following one:

```json
{
  "session": "5b1f0c6e9a7d4e21b3a8c4d2e6f70911",
  "device": "hand_left",
  "confirmed": [
    { "name": "motion.jsonl", "sha256": "…64 characters…" },
    { "name": "recording.json", "sha256": "…64 characters…" }
  ],
  "refused": [
    { "name": "sync.jsonl", "why": "has another SHA-256 than its list says" }
  ]
}
```

### For a trial on one computer

If the leader and the follower are two programs on one computer, the true times can be known. The follower then writes one further field into every row, `raw_ns`: the value that the counter of the computer (`CLOCK_MONOTONIC_RAW`) showed at the instant. The leader writes `raw_start_ns` into its entry `device`: the value that the counter showed when the leader's own clock was at 0. `kit.py check` then compares every time with the true one. `kit.py lead` and [`follower.c`](../tools/follower.c) with `--simulate` write both. A product writes neither.

## The messages of an exchange

Version 0.1 does not fix the form of the messages. The form shown here is an example that follows [S9](time.md#s9-the-exchange) to [S12](time.md#s12-only-confirmed-exchanges-count), and the programs in [`tools`](../tools/) use it: `kit.py lead` as the leader, [`follower.c`](../tools/follower.c) as the follower, and `kit.py try` as both. Each message is one line of JSON in one UDP packet. `kit.py lead` listens on port 47123, unless another port is given with `--port`. A device that has no UDP can carry the same lines over any other link. It then needs a leader of its own; the class `Leader` in [`kit.py`](../tools/kit.py) implements one in about 70 lines.

To join, a follower sends its place, and the leader answers with the name of the session ([S8](time.md#s8-one-leader)):

```json
{ "mutual_sync": "0.1", "join": true, "from": "hand_left" }
```

```json
{ "mutual_sync": "0.1", "session": "5b1f0c6e9a7d4e21b3a8c4d2e6f70911", "leader": "head" }
```

Every exchange then consists of one question and one answer. The question carries a fresh random number of the follower and the send stamp, which was read just before ([S10](time.md#s10-stamps-on-the-safe-side), S12):

```json
{
  "mutual_sync": "0.1",
  "session": "5b1f0c6e9a7d4e21b3a8c4d2e6f70911",
  "from": "hand_left",
  "f_rand": "9f2c41d87a0be653",
  "f_send": 10000000000
}
```

The answer repeats that number and carries a fresh random number of the leader and the leader's two stamps:

```json
{
  "mutual_sync": "0.1",
  "session": "5b1f0c6e9a7d4e21b3a8c4d2e6f70911",
  "from": "head",
  "to": "hand_left",
  "f_rand": "9f2c41d87a0be653",
  "l_rand": "04d1b7e2c95a3f18",
  "l_recv": 25000300000,
  "l_send": 25000500000
}
```

The follower accepts the first answer that names its session and repeats its number, and no other. It chooses how long it waits; the followers of the kit wait until the next question is due. A late answer does no harm, because it only gives wider bounds. If no answer arrives, the follower logs the question without one ([S11](time.md#s11-both-sides-keep-a-log)) and asks again with a new number.

A random number is written as 16 to 64 lower-case hexadecimal characters, that is, the digits 0 to 9 and the letters a to f (S12). A session name is written in the same way, with 32 characters (S8).

## The rows of a session file

### An image row

An image row of a follower, in a stream with an own figure of 0.08 ms:

```json
{
  "seq": 330,
  "device_ns": 11000600000,
  "leader_ns": 26000700012,
  "gap_ns": 322018,
  "mark": "inside",
  "exposure_ns": 4000000
}
```

### A motion row

A motion row of the same follower, with an own figure of 0.03 ms:

```json
{
  "seq": 11000,
  "device_ns": 11000601000,
  "leader_ns": 26000701012,
  "gap_ns": 272016,
  "mark": "inside",
  "accel_mps2": [0.12, -9.79, 0.31],
  "gyro_radps": [0.001, -0.020, 0.004]
}
```

### A row with no place on the timeline

The follower has restarted, and no exchange of its new run has been confirmed yet ([S2](time.md#s2-the-clock-is-never-set)):

```json
{
  "seq": 4,
  "clock_run": 1,
  "device_ns": 133933000,
  "leader_ns": null,
  "gap_ns": null,
  "mark": "unknown"
}
```

### An image row of the leader

The own figure is 0.08 ms, and the leader time of the row is its device time:

```json
{
  "seq": 780,
  "device_ns": 26000700000,
  "leader_ns": 26000700000,
  "gap_ns": 80000,
  "mark": "inside",
  "exposure_ns": 4000000
}
```

### One exchange, in the two logs

The row in `hand_left/sync`, written by the follower:

```json
{
  "seq": 12,
  "f_rand": "9f2c41d87a0be653",
  "l_rand": "04d1b7e2c95a3f18",
  "f_send": 10000000000,
  "f_recv": 10000600000,
  "l_recv": 25000300000,
  "l_send": 25000500000
}
```

The row in `head/sync`, written by the leader:

```json
{
  "seq": 25,
  "follower": "hand_left",
  "f_rand": "9f2c41d87a0be653",
  "l_rand": "04d1b7e2c95a3f18",
  "f_send": 10000000000,
  "l_recv": 25000300000,
  "l_send": 25000500000
}
```

This exchange is confirmed ([S12](time.md#s12-only-confirmed-exchanges-count)), because the two rows hold the same pair of random numbers, each log holds that pair once, neither number appears in any other row, the leader's row names the follower, and all four stamps are present.

In this example the messages carried the stamps of their sender ([S10](time.md#s10-stamps-on-the-safe-side)), so the follower also logged `l_recv` and `l_send`, and the leader logged `f_send`. These stamps have to be the same in both logs. Where messages carry no stamps, each side logs only its own two. After a restart the rows also carry `clock_run` ([S2](time.md#s2-the-clock-is-never-set)).

An exchange that received no answer is logged too, and its row in `hand_left/sync` has `null` where a value never arrived. The two stamps of the leader may also be left out:

```json
{
  "seq": 13,
  "f_rand": "51c09e77a2d4b830",
  "l_rand": null,
  "f_send": 12000000000,
  "f_recv": null,
  "l_recv": null,
  "l_send": null
}
```

## A session record

The attachment `session.json` of a session file ([F10](record.md#f10-the-session-record)), shortened:

```json
{
  "standard": "mutual-sync-fusion/0.1",
  "session": "5b1f0c6e9a7d4e21b3a8c4d2e6f70911",
  "leader": "head",
  "bar_ns": 1000000,
  "made_by": "example-converter 1.0",
  "devices": [
    {
      "id": "head", "role": "leader",
      "maker": "Example Maker", "model": "Example Head Camera",
      "serial": "EX-000123", "software": "1.4.0",
      "clock_ppm": 20, "clock_step_ns": 1, "clock_runs": 1
    },
    {
      "id": "hand_left", "role": "follower",
      "maker": "Example Maker", "model": "Example Glove",
      "serial": "EX-004567", "software": "0.9.2",
      "clock_ppm": 20, "clock_step_ns": 1, "clock_runs": 1,
      "allowance_ppm": 42,
      "exchanges": { "logged": 1801, "confirmed": 1797 }
    }
  ],
  "streams": [
    {
      "name": "hand_left/image", "device": "hand_left", "kind": "image",
      "instant": "trigger", "trigger_to_exposure_ns": null,
      "own_ns": 80000, "exposure_exact": false, "line_ns": 0,
      "rate_hz": 30, "encoding": "h264",
      "rows": 107990, "lost": 10,
      "changes": [
        { "what": "lossy_compression", "where": "device", "from_seq": 0,
          "settings": "H.264, 8 Mbit/s", "unchanged_copy": "none" }
      ]
    }
  ],
  "time_of_day": {
    "leader_ns": 25000000000,
    "utc_ns": "1798452000000000000",
    "unc_ns": 20000000,
    "source": "network"
  },
  "lock": { "state": "off" },
  "complete": true,
  "missing": []
}
```

The entry `time_of_day` expresses the one sentence of [S7](time.md#s7-the-time-of-day-is-kept-apart): when the leader's clock showed `leader_ns`, the time of day was `utc_ns`, plus or minus `unc_ns`. The time of day is written as text, because the number is too large for many programs that read numbers from JSON. It counts the nanoseconds since the start of the year 1970 in UTC, the world's common time of day, as computers usually count them (Unix time): every day has 86 400 seconds, and leap seconds are not counted. A reader who needs the time of day of another instant adds the distance in leader time, and adds to `unc_ns` the leader's clock figure times that distance.

A stream that shares its trigger with another stream of its device states this in its entry ([F5](record.md#f5-lost-rows-can-be-detected)). The entry of `head/image/left` then holds `"same_trigger": ["head/image/right"]`, and the entry of `head/image/right` names `head/image/left`.

If something is missing, `complete` is `false` and `missing` names it. The entry for a device whose recording never arrived:

```json
{ "missing": [ { "device": "hand_right", "what": "the whole recording" } ] }
```

The entry for one file, with the reason: `{ "device": "hand_left", "what": "motion.jsonl", "why": "has another SHA-256 than its list says" }`.

If a run of a device shows a sign of a fault ([S21](time.md#s21-signs-of-a-fault)), the entry of the device states this under `doubtful`. In this example the device time fell back in one run, and in another run two exchanges contradict each other:

```json
{
  "doubtful": [
    { "clock_run": 0, "sign": "device time falls back",
      "stream": "hand_left/motion", "seq": 8211, "by_ns": 19940000 },
    { "clock_run": 1, "sign": "exchanges contradict each other",
      "device_ns": 7503045585, "by_ns": 19610473 }
  ]
}
```

The first entry names the row at which the time is earlier than before. Its `by_ns` states by how much more the time fell back than the own figures of the two rows allow. The second entry names the `f_send` at which the two exchanges are furthest apart, and its `by_ns` states how far `LO` is above `HI` there. If the leader's clock began anew, the entry names the first row of the new run and has no `by_ns`: `{ "clock_run": 1, "sign": "the leader's clock began anew", "stream": "head/motion", "seq": 0 }`.

Each run has one entry, even if it shows several signs. The entry names the sign that comes first in this order: the clock that began anew, the time that falls back, the exchanges that contradict each other. An entry `doubtful` is present only if there was a sign.

If a person added something afterwards ([F13](record.md#f13-what-a-person-adds-later-is-kept-apart)), the session record lists it:

```json
{ "added": [ { "name": "added/tasks.csv", "by": "site office, shift B", "at": "2026-12-30 09:15 UTC" } ] }
```

Who added it, and when, is that person's own assertion and not a stamp of any device.

With the lock on, the entry `lock` has this form:

```json
{
  "state": "on",
  "format": "age-encryption.org/v1",
  "recipients": ["age1pq1…about 1 960 characters in all…"],
  "recipient_kinds": ["mlkem768x25519"],
  "post_quantum": true,
  "on_for_whole_session": true,
  "readable": ["session.json", "sync/head.jsonl", "sync/hand_left.jsonl", "files/head.json", "files/hand_left.json"]
}
```

The list `recipients` names in full every recipient for which the recordings of the devices were encrypted ([L7](lock.md#l7-who-can-switch-it)). It says nothing about the file in which it is stored: a session file or a copy can be encrypted for other recipients ([L11](lock.md#l11-the-session-file-is-encrypted-again), [L12](lock.md#l12-a-buyer-gets-a-copy-for-the-buyers-own-key)). A recipient is not secret. The list `readable` names the files that are kept readable beside the encrypted session file ([L6](lock.md#l6-what-is-encrypted), L11).

## A list of files

The list `files/hand_left.json` ([D1](record.md#d1-a-list-of-files)). In this example the lock is on, as in the second form of the entry `lock` above, so the name of the file ends in `.age`:

```json
{
  "session": "5b1f0c6e9a7d4e21b3a8c4d2e6f70911",
  "device": "hand_left",
  "files": [
    { "name": "image/000000.h264.age", "bytes": 75312904,
      "sha256": "…64 characters…" }
  ]
}
```

## A declared change

A declared change is stored inside the entry of a stream ([F4](record.md#f4-changes-are-declared)):

```json
{
  "what": "face_blur",
  "where": "device",
  "from_seq": 0,
  "settings": "see the statement, section on face blur",
  "unchanged_copy": "none"
}
```

## A calibration

The attachment `calibration/hand_left.json` ([F6](record.md#f6-the-calibration-is-included)). In the starter layout it is the file `calibration.json` of the device:

```json
{
  "device": "hand_left",
  "serial": "EX-004567",
  "date": "2026-11-30",
  "method": "Taken from the drawings. This unit was not measured.",
  "values": [
    { "stream": "hand_left/image", "what": "image_size",
      "value": [1280, 800], "unit": "px", "source": "design" },
    { "stream": "hand_left/image", "what": "focal_length",
      "value": [402.0, 402.0], "unit": "px", "source": "design" },
    { "stream": "hand_left/image", "what": "principal_point",
      "value": [639.5, 399.5], "unit": "px", "source": "design" },
    { "stream": "hand_left/image", "what": "distortion_model",
      "value": "kannala_brandt", "unit": null, "source": "design" },
    { "stream": "hand_left/image", "what": "distortion",
      "value": [0.0, 0.0, 0.0, 0.0], "unit": null, "source": "design" },
    { "stream": "hand_left/motion", "relative_to": "hand_left/image",
      "what": "translation", "value": [0.012, 0.0, -0.004], "unit": "m", "source": "design" },
    { "stream": "hand_left/motion", "relative_to": "hand_left/image",
      "what": "rotation", "value": [0.0, 0.0, 1.5708], "unit": "rad", "source": "design" }
  ]
}
```

The device writes this file again for every session, with the stream names of that session. `date` has the form YYYY-MM-DD. `source` is `measured`, `design` or `unknown`, and an unknown value is `null`. Every `translation` and `rotation` names the same sensor under `relative_to`: the reference camera of the device or, if it has no camera, one of its sensors. A `reprojection_error` may also belong to a pair of two other cameras. If every row of a stream carries its own values (F6), this file holds those of the first row.

| `what` | `value` | `unit` |
|---|---|---|
| `image_size` | width and height of the stored image | `px` |
| `focal_length` | fx, fy | `px` |
| `principal_point` | cx, cy. The centre of the top left pixel is (0, 0) | `px` |
| `distortion_model` | `plumb_bob`, `rational_polynomial`, `kannala_brandt`, or another one that the statement describes | `null` |
| `distortion` | the parameters of the model, in this order. `plumb_bob`: k1, k2, p1, p2, k3. `rational_polynomial`: k1, k2, p1, p2, k3, k4, k5, k6. `kannala_brandt`: k1, k2, k3, k4 | `null` |
| `translation` | x, y, z: the position of the sensor, in the frame of the sensor named under `relative_to` | `m` |
| `rotation` | a rotation vector. Its direction is the axis, its length is the angle, and the right-hand rule gives the sense of the rotation | `rad` |
| `reprojection_error` | one number: the reprojection error of the camera or, with `relative_to`, that of the pair (F6). Its source is `measured` or `unknown` | `px` |

The frame of a camera has its origin in the optical centre, with x to the right, y down and z forward. The axes of a motion or force sensor are those in which its rows are written.

With R as the rotation matrix of `rotation`, and t as `translation`, a point p in the frame of `stream` is **R p + t** in the frame of `relative_to`. In the example, the motion sensor is 12 mm to the right of the camera and 4 mm behind it, and it is rotated by 90 degrees about the optical axis, so that its x axis points down in the image.

The glove of this example was not measured, so it has no reprojection errors. The head camera of the [sample](../reference/sample/), which is synthetic, is described as measured, and its second camera has two reprojection errors, one for itself and one for the pair:

```json
[
  { "stream": "head/image/right", "what": "reprojection_error",
    "value": 0.23, "unit": "px", "source": "measured" },
  { "stream": "head/image/right", "relative_to": "head/image/left", "what": "reprojection_error",
    "value": 0.31, "unit": "px", "source": "measured" }
]
```

Two notes on programs that may be used:

- The function `stereoCalibrate` of OpenCV returns the inverse pose: its R and T map a point from the frame of the first camera into that of the second. For the pose of the second camera relative to the first, write the rotation Rᵀ and the translation −RᵀT.
- The names of the distortion models and the order of their parameters are those of [`foxglove.CameraCalibration`](https://docs.foxglove.dev/docs/sdk/schemas/camera-calibration). In a [`foxglove.FrameTransform`](https://docs.foxglove.dev/docs/sdk/schemas/frame-transform), `relative_to` is the parent frame and `stream` is the child frame.

A maker may add values under other names, for example the scale and the zero point of a sensor whose rows hold raw readings.

## A statement

This example is shortened ([C2](claims.md#c2-a-statement-comes-first)). The product and all its figures are synthetic.

```
Statement for     Example Glove, software 0.9.2. Converter: example-converter 1.0.
Date              15 December 2026.
Levels            mutual Sync Session, mutual Fusion Record.
Clock             One counter that is never set. No time service touches it.
                  If a reading is smaller than the last, a new run begins.
                  Steps of 1 ns. Clock figure 20 ppm between 0 and 45 °C
                  (data sheet of the crystal).
hand_left/image   Instant: trigger. Delay from trigger to exposure: unknown.
                  Own figure 80 000 ns. Behind it: test report 7, of November
                  2026. 3 units, 10 sessions of 30 minutes each, released
                  software. Largest error that the test cannot rule out:
                  52 000 ns, times a safety factor of 1.5, rounded up.
hand_left/motion  Instant: sample. Own figure 30 000 ns. Test report 7.
Calibration       All values come from the design. No unit is measured, and
                  test T13 was not done. We do not say how exact positions
                  are that somebody computes from the images.
Between devices   Exchanges over the radio, every 2 seconds. Stamps are read by
                  the processor, before sending and after receiving. The
                  messages carry the stamps of their sender. Confirmed as in
                  S12. The random numbers come from the hardware generator of
                  the processor. Tested as a follower
                  of Example Head Camera, software 1.4.0. Test report 8, of
                  November 2026: one hour, two devices 1 m apart. 99 of 100
                  rows had a gap below 0.31 ms. The largest gap was 0.74 ms.
Lock              Not claimed.
Declared changes  Images are compressed (H.264). Nothing else.
Signatures        None.
Deleting          The device never deletes a recording by itself.
Not claimed       That its camera exposes together with any other camera.
                  Anything about the time of day.
```

## An example of roles: the devices of mutual

This is an example of how a maker applies the standard to its products. It gives the role that each of mutual's own devices would have in a session.

| Device | Role in a session |
|---|---|
| AnchorCam Stereo or AnchorCam Pro, on the head | leader |
| mutual Hand, left and right | followers |
| A session without a head camera | one device is named leader before the recording starts |

The streams that AnchorCam Stereo would write under this standard:

| Stream | Instant | Note |
|---|---|---|
| `head/image/left`, `head/image/right` | `trigger` | one pulse starts both cameras. Each of the two streams names the other under `same_trigger`, and images are paired by `clock_run` and `seq`. The delay from the pulse to the exposure is stated, or `null` |
| `head/motion` | `sample` | the delay of the sensor's filter is subtracted |
| `head/sound` | `block_start` | |
| `head/sync` | | the leader's log of exchanges |
