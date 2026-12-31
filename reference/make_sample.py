#!/usr/bin/env python3
"""Writes the device recordings of one synthetic session, and the truth about it.

    python3 make_sample.py OUT_FOLDER

Everything here is synthetic: two devices that do not exist, clocks that follow
a formula, sensor values that follow a pattern. Nothing is a measurement.

The session lasts 30 seconds. A head camera leads, and a device on the left hand
follows. Several faults are introduced deliberately, so that every mark and every
counter of the standard appears once:

    0.0 s          both devices record; an exchange every half second
    3.0 s          the hand camera loses three images, while the radio works
    6.0 -  8.0 s   the leader receives the messages of the follower, but its
                   answers are lost
    8.0 - 22.0 s   the radio is blocked: no message gets through, and no row
                   is lost (rule S14)
   24.25 s         a third device forges an answer
   25.0 - 25.4 s   the hand device restarts: its clock starts anew (run 1)
   28.0 - 28.3 s   it restarts again (run 2), and its radio stays silent
   30.0 s          end

The files go to OUT_FOLDER/device-recordings/{head,hand_left}/. The layout is
the "simpler layout of its own" that rule F11 allows a device. The README
describes it. OUT_FOLDER/truth.json contains what the leader's clock showed at the
true instant of every row, which no real device knows. check_session.py uses it
to test the promise of the standard on this sample.

The same program always writes the same bytes.
"""

import hashlib
import json
import os
import random
import sys

SECOND = 1_000_000_000
MS = 1_000_000
LENGTH = 30 * SECOND

SESSION_SEED = 20261228
LEADER = "head"
FOLLOWER = "hand_left"

# The stated clock figures, which are bounds. The clocks of this sample run
# much closer to true time than their figures allow, as a clock does at room
# temperature.
CLOCK_PPM = {LEADER: 50, FOLLOWER: 50}

ANSWERS_LOST_FROM = 6 * SECOND
RADIO_BLOCKED_FROM = 8 * SECOND
RADIO_BLOCKED_UNTIL = 22 * SECOND
# The missing interval lies where the exchanges work, so that a reader of the
# file can distinguish it from the blocked radio, during which no row may be lost
# (rule S14).
HOLE_FROM = 3 * SECOND
HOLE_UNTIL = 3 * SECOND + 100 * MS
FORGED_AT = 24 * SECOND + 250 * MS

# The runs of the follower: (true time at which its clock started, what the
# clock showed then, first true instant with rows, end of the rows).
RUNS = [
    (0, 10 * SECOND, 0, 25 * SECOND),
    (25 * SECOND, 0, 25 * SECOND + 400 * MS, 28 * SECOND),
    (28 * SECOND, 0, 28 * SECOND + 300 * MS, LENGTH),
]


def leader_clock(t: int) -> int:
    """The leader's clock at true time t. It gains 3 parts per million."""
    return 25 * SECOND + t + (3 * t) // 1_000_000


def follower_clock(run: int, t: int) -> int:
    """The follower's clock at true time t, in the given run. It loses 2 parts
    per million."""
    started, shows, _, _ = RUNS[run]
    return shows + (t - started) - (2 * (t - started)) // 1_000_000


def run_at(t: int):
    for run, (_, _, rows_from, rows_until) in enumerate(RUNS):
        if rows_from <= t < rows_until:
            return run
    return None


class Dice:
    """Repeatable pseudo-random numbers."""

    def __init__(self, seed: int) -> None:
        self._r = random.Random(seed)

    def between(self, lo: int, hi: int) -> int:
        return lo + self._r.getrandbits(48) % (hi - lo + 1)

    def hex(self, bits: int) -> str:
        return "%0*x" % (bits // 4, self._r.getrandbits(bits))


def motion_values(k: int, salt: int):
    accel = [(k * 7 + salt) % 401 - 200, -9810 + (k * 3 + salt) % 61 - 30, (k * 5 + salt) % 301 - 150]
    gyro = [(k * 11 + salt) % 81 - 40, (k * 13 + salt) % 41 - 20, (k * 17 + salt) % 21 - 10]
    return [v / 1000 for v in accel], [v / 1000 for v in gyro]


def head_rows(dice: Dice):
    """Rows of the leader. Left and right image share one trigger, so they
    share one seq and one stamp."""
    left, right, motion, truth = [], [], [], []
    for k in range(30 * 30):
        t = (k * SECOND) // 30
        stamp = leader_clock(t) + dice.between(-60_000, 60_000)
        row = {"seq": k, "device_ns": stamp, "exposure_ns": 4_000_000}
        left.append(row)
        right.append(dict(row))
        truth.append({"stream": "head/image/left", "clock_run": 0, "seq": k, "leader_clock_ns": leader_clock(t)})
        truth.append({"stream": "head/image/right", "clock_run": 0, "seq": k, "leader_clock_ns": leader_clock(t)})
    for k in range(30 * 100):
        t = 3 * MS + k * 10 * MS
        accel, gyro = motion_values(k, 0)
        motion.append({"seq": k, "device_ns": leader_clock(t) + dice.between(-22_000, 22_000),
                       "accel_mps2": accel, "gyro_radps": gyro})
        truth.append({"stream": "head/motion", "clock_run": 0, "seq": k, "leader_clock_ns": leader_clock(t)})
    return left, right, motion, truth


def hand_rows(dice: Dice):
    """Rows of the follower. After a restart its counters begin again."""
    image, motion, truth = [], [], []
    seq = [0, 0, 0]
    for k in range(30 * 30):
        t = 11 * MS + (k * SECOND) // 30
        run = run_at(t)
        if run is None:
            continue
        s = seq[run]
        seq[run] += 1
        if HOLE_FROM <= t < HOLE_UNTIL:
            continue                       # measured, and lost on the way to the file
        image.append({"seq": s, "clock_run": run,
                      "device_ns": follower_clock(run, t) + dice.between(-60_000, 60_000),
                      "exposure_ns": 4_000_000})
        truth.append({"stream": "hand_left/image", "clock_run": run, "seq": s, "leader_clock_ns": leader_clock(t)})
    seq = [0, 0, 0]
    for k in range(30 * 100):
        t = 7 * MS + k * 10 * MS
        run = run_at(t)
        if run is None:
            continue
        s = seq[run]
        seq[run] += 1
        accel, gyro = motion_values(k, 97)
        motion.append({"seq": s, "clock_run": run,
                       "device_ns": follower_clock(run, t) + dice.between(-22_000, 22_000),
                       "accel_mps2": accel, "gyro_radps": gyro})
        truth.append({"stream": "hand_left/motion", "clock_run": run, "seq": s, "leader_clock_ns": leader_clock(t)})
    return image, motion, truth


def exchange_rows(dice: Dice):
    """The two logs of exchanges. Stamps are read on the safe side (rule
    S10): before a message leaves, after a message has arrived."""
    f_log, l_log = [], []
    f_seq = [0, 0, 0]
    i = 0
    while True:
        t = 250 * MS + i * 500 * MS
        i += 1
        if t >= LENGTH:
            break
        run = run_at(t)
        if run is None:
            continue
        f_rand = dice.hex(64)
        row = {"seq": f_seq[run], "clock_run": run, "f_rand": f_rand, "l_rand": None,
               "f_send": follower_clock(run, t - dice.between(1_000, 20_000)), "f_recv": None}
        f_seq[run] += 1
        heard = run != 2 and not RADIO_BLOCKED_FROM <= t < RADIO_BLOCKED_UNTIL
        answer_arrives = heard and not ANSWERS_LOST_FROM <= t < RADIO_BLOCKED_FROM
        if heard:
            read_at = t + dice.between(100_000, 400_000) + dice.between(1_000, 30_000)
            leave = read_at + dice.between(100_000, 300_000)
            l_rand = dice.hex(64)
            l_log.append({"seq": len(l_log), "follower": FOLLOWER, "f_rand": f_rand, "l_rand": l_rand,
                          "l_recv": leader_clock(read_at),
                          "l_send": leader_clock(leave - dice.between(1_000, 20_000))})
            if answer_arrives:
                if t == FORGED_AT:
                    # A third device answers first, with a number of its own.
                    # The follower accepts the first answer and ignores the real one.
                    row["l_rand"] = dice.hex(64)
                    row["f_recv"] = follower_clock(run, t + dice.between(50_000, 90_000))
                else:
                    arrive = leave + dice.between(100_000, 400_000)
                    row["l_rand"] = l_rand
                    row["f_recv"] = follower_clock(run, arrive + dice.between(1_000, 30_000))
        f_log.append(row)
    return f_log, l_log


def lines(rows) -> bytes:
    return "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows).encode()


def pretty(doc) -> bytes:
    return (json.dumps(doc, indent=2) + "\n").encode()


def write_device(folder: str, files: dict, session: str, device: str) -> None:
    os.makedirs(folder, exist_ok=True)
    listing = []
    for name in sorted(files):
        with open(os.path.join(folder, name), "wb") as fh:
            fh.write(files[name])
        listing.append({"name": name, "bytes": len(files[name]),
                        "sha256": hashlib.sha256(files[name]).hexdigest()})
    with open(os.path.join(folder, "files.json"), "wb") as fh:
        fh.write(pretty({"session": session, "device": device, "files": listing}))


def main(argv) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    out = argv[1]
    dice = Dice(SESSION_SEED)
    session = dice.hex(128)

    left, right, head_motion, truth = head_rows(dice)
    image, hand_motion, hand_truth = hand_rows(dice)
    f_log, l_log = exchange_rows(dice)

    def image_stream(name, file, instant, **more):
        entry = {"name": name, "file": file, "kind": "image", "instant": instant}
        entry.update(more)
        entry.update({"own_ns": 80_000, "line_ns": 0, "rate_hz": 30, "encoding": None, "changes": []})
        return entry

    def motion(name, file):
        return {"name": name, "file": file, "kind": "motion", "instant": "sample",
                "own_ns": 30_000, "rate_hz": 100, "changes": []}

    def intrinsics(stream, size, focal, centre, model, distortion, source):
        """The values of one camera (rule F6)."""
        return [{"stream": stream, "what": what, "value": value, "unit": unit, "source": by} for what, value, unit, by in (
            ("image_size", size, "px", "design"), ("focal_length", focal, "px", source), ("principal_point", centre, "px", source),
            ("distortion_model", model, None, "design"), ("distortion", distortion, None, source))]

    def fits(stream, pixels, **pair):
        """How well measured values fit: the reprojection error."""
        return {"stream": stream, **pair, "what": "reprojection_error", "value": pixels, "unit": "px", "source": "measured"}

    def extrinsics(stream, other, translation, rotation, source):
        """The pose of one sensor relative to another. None: it has not been measured."""
        return [{"stream": stream, "relative_to": other, "what": what, "value": value, "unit": unit,
                 "source": "unknown" if value is None else source}
                for what, value, unit in (("translation", translation, "m"), ("rotation", rotation, "rad"))]

    head = {
        "recording.json": pretty({
            "layout": "example-device-recording/1",
            "session": session,
            "device": {"id": LEADER, "role": "leader", "maker": "Example Maker",
                       "model": "Example Head Camera", "serial": "EX-000123", "software": "1.4.0",
                       "clock_ppm": CLOCK_PPM[LEADER], "clock_step_ns": 1},
            "streams": [
                image_stream("head/image/left", "image_left.jsonl", "exposure_start", exposure_exact=True,
                        same_trigger=["head/image/right"]),
                image_stream("head/image/right", "image_right.jsonl", "exposure_start", exposure_exact=True,
                        same_trigger=["head/image/left"]),
                motion("head/motion", "motion.jsonl"),
                {"name": "head/sync", "file": "sync.jsonl", "kind": "sync"},
            ],
            "time_of_day": {"device_ns": 25 * SECOND, "utc_ns": "1798452000000000000",
                            "unc_ns": 20_000_000, "source": "network"},
        }),
        "image_left.jsonl": lines(left),
        "image_right.jsonl": lines(right),
        "motion.jsonl": lines(head_motion),
        "sync.jsonl": lines(l_log),
        "calibration.json": pretty({
            "device": LEADER, "serial": "EX-000123", "date": "2026-11-30",
            "method": "A printed checkerboard, 40 images from 0.3 to 1.2 m. The reprojection errors are from 20 other images.",
            "values": [
                *intrinsics("head/image/left", [1920, 1200], [1010.5, 1011.2], [958.1, 601.7],
                            "plumb_bob", [-0.1121, 0.0314, 0.0002, -0.0004, 0.0], "measured"),
                fits("head/image/left", 0.21),
                *intrinsics("head/image/right", [1920, 1200], [1009.8, 1010.9], [961.4, 598.9],
                            "plumb_bob", [-0.1098, 0.0297, -0.0003, 0.0001, 0.0], "measured"),
                fits("head/image/right", 0.23),
                *extrinsics("head/image/right", "head/image/left", [0.0641, 0.0002, -0.0003],
                            [0.0012, -0.0031, 0.0007], "measured"),
                fits("head/image/right", 0.31, relative_to="head/image/left"),
                *extrinsics("head/motion", "head/image/left", [0.032, -0.011, -0.006], None, "design"),
            ],
        }),
    }
    hand = {
        "recording.json": pretty({
            "layout": "example-device-recording/1",
            "session": session,
            "device": {"id": FOLLOWER, "role": "follower", "maker": "Example Maker",
                       "model": "Example Glove", "serial": "EX-004567", "software": "0.9.2",
                       "clock_ppm": CLOCK_PPM[FOLLOWER], "clock_step_ns": 1},
            "streams": [
                image_stream("hand_left/image", "image.jsonl", "trigger", trigger_to_exposure_ns=None,
                        exposure_exact=False),
                motion("hand_left/motion", "motion.jsonl"),
                {"name": "hand_left/sync", "file": "sync.jsonl", "kind": "sync"},
            ],
        }),
        "image.jsonl": lines(image),
        "motion.jsonl": lines(hand_motion),
        "sync.jsonl": lines(f_log),
        "calibration.json": pretty({
            "device": FOLLOWER, "serial": "EX-004567", "date": "2026-11-30",
            "method": "Taken from the drawings. This unit was not measured.",
            "values": [
                *intrinsics("hand_left/image", [1280, 800], [402.0, 402.0], [639.5, 399.5],
                            "kannala_brandt", [0.0, 0.0, 0.0, 0.0], "design"),
                *extrinsics("hand_left/motion", "hand_left/image", [0.012, 0.0, -0.004],
                            [0.0, 0.0, 1.5708], "design"),
            ],
        }),
    }
    write_device(os.path.join(out, "device-recordings", LEADER), head, session, LEADER)
    write_device(os.path.join(out, "device-recordings", FOLLOWER), hand, session, FOLLOWER)
    by_stream = {}
    for item in truth + hand_truth:
        by_stream.setdefault(item["stream"], []).append(
            [item["clock_run"], item["seq"], item["leader_clock_ns"]])
    note = ("Made up. For each row [run, seq, what the leader's clock showed at the true "
            "instant of the row]. No real device knows this.")
    body = ",\n".join(json.dumps(name) + ": " + json.dumps(rows, separators=(",", ":"))
                      for name, rows in by_stream.items())
    with open(os.path.join(out, "truth.json"), "wb") as fh:
        fh.write(('{\n"note": ' + json.dumps(note) + ',\n"rows": {\n' + body + "\n}\n}\n").encode())
    print(f"session {session}: {len(left) + len(right) + len(head_motion)} rows of the leader, "
          f"{len(image) + len(hand_motion)} rows of the follower, "
          f"{len(f_log)} and {len(l_log)} rows in the two logs of exchanges")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
