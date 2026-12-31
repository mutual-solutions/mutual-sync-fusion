# Instructions for AI agents

You are helping someone implement mutual Sync and mutual Fusion, version 0.1, on a recording device or in a converter. This file gives the order of work and the commands. It adds no rules. The rules are in [`sync-fusion-standard-v0.1.md`](sync-fusion-standard-v0.1.md) in short form and in [`details/`](details/) in full. Where they differ, the full text counts.

## Before you write code

1. Run `python3 tools/kit.py try` from the root of this repository. It needs Python 3.9 or later and no packages. You will see a report card for a recording without faults.
2. Run `python3 tools/kit.py try --fault set-back` to see the card for a faulty one.
3. Find out these facts from the user, the code or the data sheets. Do not guess them:
   - Does the device record alone, or with others? If with others, does it lead or follow?
   - Which hardware counter can nothing set, and what is its step size?
   - What is the clock figure in parts per million, over the whole temperature range?
   - At which moment does each sensor measure, and where can the clock be read closest to it?
   - Which cameras and other sensors does the device have, and how was each unit calibrated?
   - Should recordings be encrypted, and who holds the private key?
4. Pick the level:

| The device or product | Level | Rules |
|---|---|---|
| records alone | 1, mutual Sync Device | S1 to S8, S13, S15, S17, S19, S21 |
| records together with others | 2, mutual Sync Session | S1 to S21 |
| makes recordings that others read, buy or train on | 3, mutual Fusion Record | level 1 (alone) or 2 (several), and F1 to F13, D1 to D8 |
| records people, homes or workplaces, and the owner wants encryption | 4, mutual Fusion Locked | level 3, and L1 to L12 |

## Build order

Each step has its full instructions in [`how-to-meet-the-standard.md`](how-to-meet-the-standard.md). Finish a step before you start the next.

| Step | Build | Read | Check |
|---|---|---|---|
| 1.1 | One function that reads one counter, with a guard that starts a new `clock_run` if it falls back | [S1](details/time.md#s1-one-clock), [S2](details/time.md#s2-the-clock-is-never-set), [S13](details/time.md#s13-every-device-states-its-clock-figure) | |
| 1.2 | Stamps taken at the sensor, minus known delays | [S3](details/time.md#s3-every-stream-names-its-instant), [S4](details/time.md#s4-every-stream-states-its-own-figure), [S6](details/time.md#s6-filled-in-times-are-marked) | |
| 1.3 | `recording.json`, one `.jsonl` file per stream, `files.json` | [starter layout](details/layouts.md#the-starter-layout-for-the-recording-of-a-device), [F5](details/record.md#f5-lost-rows-can-be-detected) | `python3 tools/kit.py check FOLDER` |
| 2.1, 2.2 | Exchanges with the leader every 2 seconds, logged on both sides. Start from [`tools/follower.c`](tools/follower.c) and change what is marked `CHANGE`. Also add what it leaves out: going on after a restart (S2), and recording alone under a name of its own if no leader answers (S8) | [S8](details/time.md#s8-one-leader) to [S14](details/time.md#s14-a-lost-message-never-stops-a-recording), [S20](details/time.md#s20-an-exchange-every-2-seconds) | `python3 tools/kit.py lead session-1`, then `check session-1` |
| 3.1 | The session file. Use the converter that is here | [S15](details/time.md#s15-whole-numbers) to [S19](details/time.md#s19-the-mark), [F8](details/record.md#f8-one-open-file) | `python3 reference/fuse.py session-1 session.mcap`, then `python3 tools/kit.py check session.mcap` |
| 3.2 | Declared changes and `calibration.json` | [F4](details/record.md#f4-changes-are-declared), [F6](details/record.md#f6-the-calibration-is-included), [a calibration](details/layouts.md#a-calibration) | `check` again |
| 3.3 | Delivery: list, store, read back, confirm, only then delete | [D1](details/record.md#d1-a-list-of-files) to [D8](details/record.md#d8-a-refusal-names-its-reason) | `python3 tools/kit.py receive store session-1` |
| 4 | Encryption with a published `age` library | [L1](details/lock.md#l1-an-open-format) to [L12](details/lock.md#l12-a-buyer-gets-a-copy-for-the-buyers-own-key) | T7 and T9 again with encrypted files, T10, and T12 if the logs of exchanges stay readable |

If you write a converter of your own, it has to give the same results as `reference/vectors.json`, to the nanosecond. `python3 reference/mutual_sync.py reference/vectors.json` shows the expected result for the reference.

## Calibration

Every device with a camera, or with several sensors of the kinds image, depth, motion and force, supplies its calibration ([F6](details/record.md#f6-the-calibration-is-included)). In the starter layout the file is `calibration.json`. [A calibration](details/layouts.md#a-calibration) has the names, the units, the axes and an example. A layout of your own ([F11](details/record.md#f11-a-device-may-write-a-layout-of-its-own)) needs a documented equivalent.

- For each camera: image size, focal length, principal point, the lens model and its parameters. They describe the images as they are stored.
- For every other camera, motion sensor and force sensor: translation and rotation relative to one reference camera of the device. Without a camera, one of the sensors is the reference.
- For each camera and each pair of cameras with measured values: the reprojection error, from images that were not used for the calibration.
- For every value: its unit, and one word, `measured`, `design` or `unknown`.
- For the whole calibration: the serial number of the unit, the date and the method.

`python3 tools/kit.py check` finds what is missing and what does not fit the recording. It compares `image_size` with the stored images only if they are JPEG or PNG; for video, compare it yourself. It cannot tell whether a value is true.

Never write `measured` for a value from a drawing or a data sheet. If you do not know a value, write `null` and `unknown`. OpenCV's `stereoCalibrate` returns the inverse of the pose that is stored here: see [the note](details/layouts.md#a-calibration).

## Mistakes to avoid

- Do not use the time of day (`CLOCK_REALTIME`) or `CLOCK_MONOTONIC` for `device_ns`. On Linux and macOS use `CLOCK_MONOTONIC_RAW`.
- Do not stamp a row when it reaches your program. If only the arrival time is known, the instant is `arrival`.
- Do not count only the rows that came. `seq` counts the readings that were due.
- Do not average, drop or tidy exchanges. Log all of them, including those without an answer.
- Do not store times as floating point numbers. They are whole nanoseconds.
- Do not merge, resample or repeat rows to make streams fit.
- Do not write your own encryption, and do not put a private key on a device.
- Do not change a figure, a bar or a test to turn `FAIL` into `ok`. Fix the device or the program.

## What you cannot confirm from files

`kit.py` reads files. It cannot see whether a time is true. The light clock (T2), the tap (T3), the long run (T4), the break test (T5), the test of a lock that cannot encrypt (T10), the hole (T11) and the calibration target (T13) need the real device and a person. Tell the user which of them are still open.

Never say that a product *meets* the standard because the report card has no `FAIL`. That claim needs a level, a version, and a published statement with the test reports ([C1](details/claims.md#c1-the-claim-names-levels-and-versions), [C2](details/claims.md#c2-a-statement-comes-first)). `python3 tools/kit.py statement FOLDER` writes a draft with blanks. Leave a blank open if you have no measurement for it.

## When you change this repository

- `python3 training-test/check_numbers.py` compares the numbers in the texts with the result files.
- `python3 tools/test_kit.py` runs the tests of `kit.py`, in about half a minute.
- `sh reference/check.sh` runs the checks of the reference programs, in about a minute.
- Keep rule numbers and headings in `details/` as they are. Many links point to them.
