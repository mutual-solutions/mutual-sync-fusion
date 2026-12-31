#!/usr/bin/env python3
"""Tests of the kit. The rules that the report card checks are broken one by one, on purpose.

    python3 test_kit.py

The sample recording of the reference package is copied, and one thing is changed in each copy. The card must then
name the rule that was broken, and no rule that holds. The tests T2 and T3 are run on tables made from the true times of
the sample, which no real device knows. A leader and a follower also exchange messages on this computer: the follower of
the kit, and the program follower.c if a C compiler is found. The recordings are also delivered to a store, whole and
damaged, once and twice. Nothing is written outside a temporary folder, and the kit leaves no copy of a recording there."""

import contextlib
import io
import json
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
import test_fusion  # noqa: E402  (its function `locked` makes recordings that look like encrypted ones)

SAMPLE = os.path.join(HERE, "..", "reference", "sample")
failed = 0


def report(ok: bool, what: str, detail: str = "") -> None:
    global failed
    failed += not ok
    print(("PASS  " if ok else "FAIL  ") + what + (f": {detail}" if detail and not ok else ""))


def run(*argv) -> tuple:
    """(exit code, what the kit printed)"""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = kit.main([str(a) for a in argv])
    return code, out.getvalue()


def labels(text: str, result: str) -> list:
    """The rules that a report card gives this result."""
    return sorted(set(re.findall(rf"^    {result} +(\S+)", text, re.M)))


def says(text: str, level: int, who: str, label: str) -> str:
    """What a report card says about one rule of one device, in one line."""
    part = re.search(rf"^LEVEL {level},[^\n]*\n(?:(?!^LEVEL).)*?^  {who}\n(.*?)(?=^  \S|^LEVEL|^SUMMARY|\Z)", text, re.M | re.S)
    found = re.findall(rf"^    (?:ok  |look|FAIL)  {label} .*?(?=^    \S|\Z)", part[1] if part else "", re.M | re.S)
    return " ".join(" ".join(found).split())


class Copy:
    """A copy of the sample that can be changed. The lists of files are written again at the end, as a device would."""

    def __init__(self, work: str, n: int) -> None:
        self.folder = os.path.join(work, f"copy{n}")
        shutil.copytree(os.path.join(SAMPLE, "device-recordings"), self.folder)

    def path(self, device: str, name: str) -> str:
        return os.path.join(self.folder, device, name)

    def doc(self, device: str, change, name: str = "recording.json") -> None:
        with open(self.path(device, name)) as fh:
            doc = json.load(fh)
        change(doc)
        with open(self.path(device, name), "w") as fh:
            json.dump(doc, fh)

    def rows(self, device: str, name: str, change) -> None:
        with open(self.path(device, name)) as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
        rows = change(rows) or rows
        with open(self.path(device, name), "w") as fh:
            fh.writelines(json.dumps(r) + "\n" for r in rows)

    def seal(self) -> None:
        for device in os.listdir(self.folder):
            folder = os.path.join(self.folder, device)
            if os.path.isfile(os.path.join(folder, "recording.json")):
                with open(os.path.join(folder, "recording.json")) as fh:
                    kit.write_list(folder, json.load(fh)["session"], device)


def each(rows, key, change):
    for r in rows:
        if isinstance(r.get(key), int):
            r[key] = change(r[key], r)


def set_back(copy, device, by_ns):
    """The clock is set back by by_ns when it shows a certain time, in the middle of run 0."""
    at = {"hand_left": 13_000_000_000, "head": 35_000_000_000}[device]
    for name in ("image.jsonl", "image_left.jsonl", "image_right.jsonl", "motion.jsonl", "sync.jsonl"):
        if os.path.isfile(copy.path(device, name)):
            for key in ("device_ns", "f_send", "f_recv", "l_recv", "l_send"):
                copy.rows(device, name, lambda rows: each(rows, key, lambda v, r: v - by_ns if v >= at and not r.get("clock_run") else v))


def run_fast(copy, device, millionths):
    for name in ("image.jsonl", "motion.jsonl", "sync.jsonl"):
        for key in ("device_ns", "f_send", "f_recv"):
            copy.rows(device, name, lambda rows: each(rows, key, lambda v, r: v + v * millionths // 1_000_000))


def stream(doc, name):
    return next(s for s in doc["streams"] if s["name"] == name)


def every_image_late(copy, by_ns):
    for device, name in (("head", "image_left.jsonl"), ("head", "image_right.jsonl"), ("hand_left", "image.jsonl")):
        copy.rows(device, name, lambda rows: each(rows, "device_ns", lambda v, r: v + by_ns))


def send_stamps_late(copy, by_ns, leader_holds=0):
    """The send stamps of the follower are too late by `by_ns`, in its messages and therefore in both logs, for example
    because its program corrects them in the wrong direction."""
    copy.rows("hand_left", "sync.jsonl", lambda rows: each(rows, "f_send", lambda v, r: v + by_ns))
    with open(copy.path("hand_left", "sync.jsonl")) as fh:
        sent = {r["f_rand"]: r["f_send"] for r in map(json.loads, fh)}
    copy.rows("head", "sync.jsonl", lambda rows: [r.update(f_send=sent[r["f_rand"]] + leader_holds) for r in rows if r["f_rand"] in sent] and None)


def short_counter(copy):
    copy.rows("head", "motion.jsonl", lambda rows: each(rows, "seq", lambda v, r: v % 256))


def no_answer(copy):
    """The radio was blocked all the time: the follower asked, and the leader received none of its messages."""
    copy.rows("hand_left", "sync.jsonl", lambda rows: [r.update(l_rand=None, f_recv=None) for r in rows] and None)
    copy.rows("head", "sync.jsonl", lambda rows: rows.clear() or [])


def no_sensor(copy):
    """The leader only keeps the time of the session. It has no sensor."""
    copy.doc("head", lambda d: d.update(streams=[s for s in d["streams"] if s["kind"] == "sync"]))
    for name in ("image_left.jsonl", "image_right.jsonl", "motion.jsonl", "calibration.json"):
        os.remove(copy.path("head", name))


def second_restart(copy):
    """The follower of the sample restarts twice. Here it restarts four times, and has no row in the runs 1 and 3."""
    for name in ("image.jsonl", "motion.jsonl", "sync.jsonl"):
        copy.rows("hand_left", name, lambda rows: each(rows, "clock_run", lambda v, r: 2 * v))


def with_stream(copy, name, times, own_ns=10_000, **more):
    """One more stream for a device: a contact, the lamps of a board, a microphone. times are the device times of its rows."""
    device, _, rest = name.partition("/")
    entry = {"name": name, "file": rest.replace("/", "_") + ".jsonl", "kind": rest.split("/")[0], "instant": "sample", "own_ns": own_ns, "rate_hz": None, "changes": []}
    copy.doc(device, lambda d: d["streams"].append({**entry, **more}))
    with open(copy.path(device, entry["file"]), "w") as fh:
        fh.writelines(json.dumps({"seq": n, "device_ns": t}) + "\n" for n, t in enumerate(times))


def ten_at_once(copy, apart):
    """Ten readings of the motion sensor wait until the last of them has arrived. The program then stamps them, each
    `apart` after the one before."""
    def change(rows):
        there = [r["device_ns"] for r in rows]
        for n, r in enumerate(rows):
            r["device_ns"] = there[min(n // 10 * 10 + 9, len(rows) - 1)] + n % 10 * apart + 1_000_000
    copy.rows("head", "motion.jsonl", change)


def silence(copy, burst=False):
    """The motion sensor falls silent for two seconds, and `seq` counts the rows that came. With `burst` nothing is lost: the rows
    of 50 ms are stamped late, all at once."""
    def change(rows):
        if burst:
            for n, r in enumerate(rows[1000:1005]):
                r["device_ns"] = rows[1005]["device_ns"] - (5 - n) * 1_000_000
            return None
        rows = rows[:1000] + rows[1200:]
        for n, r in enumerate(rows):
            r["seq"] = n
        return rows
    copy.rows("head", "motion.jsonl", change)


def one_sensor(copy):
    """The glove has no camera: a single sensor, and no calibration."""
    copy.doc("hand_left", lambda d: d.update(streams=[s for s in d["streams"] if s["kind"] != "image"]))
    for name in ("image.jsonl", "calibration.json"):
        if os.path.isfile(copy.path("hand_left", name)):
            os.remove(copy.path("hand_left", name))


def value(cal, stream_name, what):
    """One value of a calibration."""
    return next(v for v in cal["values"] if (v["stream"], v["what"]) == (stream_name, what))


def without(cal, stream_name, what):
    cal["values"].remove(value(cal, stream_name, what))


def rename(copy, device, old, new):
    """A stream gets another name, in the recording and in the calibration."""
    copy.doc(device, lambda d: stream(d, old).update(name=new))
    copy.doc(device, lambda d: [v.update({k: new}) for v in d["values"] for k in ("stream", "relative_to") if v.get(k) == old] and None, "calibration.json")


def with_images(copy, size):
    """The glove stores its images, and its calibration is for images of this size. The synthetic images of this test
    have 4 x 4 pixels."""
    def change(rows):
        at = 0
        with open(copy.path("hand_left", "image.bin"), "wb") as fh:
            for n, r in enumerate(rows):
                r.update(data_at=at, data_bytes=fh.write(test_fusion.png(n)))
                at += r["data_bytes"]
    copy.rows("hand_left", "image.jsonl", change)
    copy.doc("hand_left", lambda d: stream(d, "hand_left/image").update(encoding="png", data="image.bin"))
    copy.doc("hand_left", lambda d: value(d, "hand_left/image", "image_size").update(value=size), "calibration.json")


def as_video(copy):
    """The same, declared as video. The kit cannot read the size of a video."""
    with_images(copy, [4, 4])
    copy.doc("hand_left", lambda d: stream(d, "hand_left/image").update(encoding="h264", changes=[{"what": "lossy_compression", "where": "device", "from_seq": 0, "to_seq": None, "settings": "made up"}]))


def change_byte(copy):
    path = copy.path("head", "motion.jsonl")
    with open(path, "r+b") as fh:
        fh.seek(500)
        fh.write(b"7")


# What is done, the rules that must fail, and the change. `sealed`: the lists of files are written after the change.
CASES = [
    ("a row has no device time", ["S1"], True, lambda c: c.rows("head", "motion.jsonl", lambda rows: rows[5].pop("device_ns") and None)),
    ("the times of a stream are in microseconds", ["S1"], True, lambda c: c.rows("head", "motion.jsonl", lambda rows: each(rows, "device_ns", lambda v, r: v // 1000))),
    ("the clock of the follower is set back by half a second", ["S2", "S21"], True, lambda c: set_back(c, "hand_left", 500_000_000)),
    ("the clock of the follower is set back by 5 ms", ["S21"], True, lambda c: set_back(c, "hand_left", 5_000_000)),
    ("the clock of the leader is set back by half a second", ["S2", "S21"], True, lambda c: set_back(c, "head", 500_000_000)),
    ("a sensor delivers ten readings at once, all with one stamp", ["S1"], True, lambda c: ten_at_once(c, 0)),
    ("a sensor delivers ten readings at once, 0.2 ms apart", ["S1"], True, lambda c: ten_at_once(c, 200_000)),
    ("a stream names an instant that does not exist", ["S3"], True, lambda c: c.doc("head", lambda d: stream(d, "head/motion").update(instant="timestamp"))),
    ("a stream has no own figure", ["S4"], True, lambda c: c.doc("head", lambda d: stream(d, "head/motion").pop("own_ns"))),
    ("the own figure is smaller than a step of the clock", ["S4"], True, lambda c: c.doc("head", lambda d: d["device"].update(clock_step_ns=50_000))),
    ("an image has no exposure", ["S5"], True, lambda c: c.rows("hand_left", "image.jsonl", lambda rows: rows[7].pop("exposure_ns") and None)),
    ("a row without an own figure is not marked as filled in", ["S6"], True, lambda c: c.rows("head", "motion.jsonl", lambda rows: rows[9].update(own_ns=None))),
    ("the time of day has no error bound", ["S7"], True, lambda c: c.doc("head", lambda d: d["time_of_day"].pop("unc_ns"))),
    ("the session name is a word", ["S8"], True, lambda c: [c.doc(x, lambda d: d.update(session="monday")) for x in ("head", "hand_left")]),
    ("both devices lead", ["S2", "S8"], True, lambda c: c.doc("hand_left", lambda d: d["device"].update(role="leader"))),
    ("the devices name different sessions", ["S8"], True, lambda c: c.doc("hand_left", lambda d: d.update(session="0" * 32))),
    ("the follower keeps no log of exchanges", ["S11"], True, lambda c: c.rows("hand_left", "sync.jsonl", lambda rows: rows.clear() or [])),
    ("the follower uses one number twice", ["S12"], True, lambda c: c.rows("hand_left", "sync.jsonl", lambda rows: rows[4].update(f_rand=rows[3]["f_rand"]))),
    ("the two logs contain different send stamps", ["S10", "S12"], True, lambda c: send_stamps_late(c, 0, leader_holds=100_000)),
    ("the send stamps are 5 ms too late", ["S10", "S21"], True, lambda c: send_stamps_late(c, 5_000_000)),
    ("the random numbers are too short", ["S12"], True, lambda c: [c.rows(x, "sync.jsonl", lambda rows: [r.update(f_rand=r["f_rand"][:4]) for r in rows if r["f_rand"]] and None) for x in ("head", "hand_left")]),
    ("the clock figure has a fraction", ["S13"], True, lambda c: c.doc("head", lambda d: d["device"].update(clock_ppm=2.5))),
    ("the clock of the follower runs 400 ppm fast, and the stated figure is 50 ppm", ["S13", "S21"], True, lambda c: run_fast(c, "hand_left", 400)),
    ("a stream name violates the pattern", ["F2"], True, lambda c: rename(c, "hand_left", "hand_left/motion", "IMU1")),
    ("the detail of a stream name is `data`", ["F2"], True, lambda c: rename(c, "head", "head/motion", "head/motion/data")),
    ("the calibration uses another name for a stream", ["F6"], True, lambda c: c.doc("head", lambda d: value(d, "head/motion", "translation").update(stream="head/imu"), "calibration.json")),
    ("changes are not declared", ["F4"], True, lambda c: c.doc("head", lambda d: stream(d, "head/motion").pop("changes"))),
    ("images are stored as JPEG, and the compression is not declared", ["F4"], True, lambda c: c.doc("hand_left", lambda d: stream(d, "hand_left/image").update(encoding="jpeg"))),
    ("the counter `seq` has 8 bits and begins again", ["F5", "S21"], True, short_counter),
    ("the counter repeats", ["F5"], True, lambda c: c.rows("head", "motion.jsonl", lambda rows: rows[100].update(seq=rows[99]["seq"]))),
    ("the calibration has no units", ["F6"], True, lambda c: c.doc("head", lambda d: [v.pop("unit") for v in d["values"]], "calibration.json")),
    ("the calibration contains no values", ["F6"], True, lambda c: c.doc("head", lambda d: d.update(values=[]), "calibration.json")),
    ("the calibration was made for another unit of the same model", ["F6"], True, lambda c: c.doc("head", lambda d: d.update(serial="EX-000124"), "calibration.json")),
    ("the calibration names another device", ["F6"], True, lambda c: c.doc("head", lambda d: d.update(device="hand_left"), "calibration.json")),
    ("the calibration has no date", ["F6"], True, lambda c: c.doc("head", lambda d: d.pop("date"), "calibration.json")),
    ("a camera has no focal length", ["F6"], True, lambda c: c.doc("head", lambda d: without(d, "head/image/right", "focal_length"), "calibration.json")),
    ("the distortion has fewer parameters than its model needs", ["F6"], True, lambda c: c.doc("hand_left", lambda d: value(d, "hand_left/image", "distortion")["value"].pop(), "calibration.json")),
    ("the position of the second camera is not stated", ["F6"], True, lambda c: c.doc("head", lambda d: [without(d, "head/image/right", w) for w in ("translation", "rotation")] and None, "calibration.json")),
    ("a rotation is given without its translation", ["F6"], True, lambda c: c.doc("hand_left", lambda d: without(d, "hand_left/motion", "translation"), "calibration.json")),
    ("a rotation is in degrees", ["F6"], True, lambda c: c.doc("hand_left", lambda d: value(d, "hand_left/motion", "rotation").update(value=[0, 0, 90], unit="deg"), "calibration.json")),
    ("a value does not state its source", ["F6"], True, lambda c: c.doc("head", lambda d: value(d, "head/image/left", "focal_length").pop("source"), "calibration.json")),
    ("a value is marked as measured, and it is empty", ["F6"], True, lambda c: c.doc("head", lambda d: value(d, "head/motion", "rotation").update(source="measured"), "calibration.json")),
    ("the images were scaled down, and the calibration was not adapted", ["F6"], True, lambda c: with_images(c, [1280, 800])),
    ("the calibration does not state how it was made", ["F6"], True, lambda c: c.doc("head", lambda d: d.pop("method"), "calibration.json")),
    ("a camera was measured, and its reprojection error is not stated", ["F6"], True, lambda c: c.doc("head", lambda d: without(d, "head/image/left", "reprojection_error"), "calibration.json")),
    ("a pair of cameras was measured, and its reprojection error is not stated", ["F6"], True, lambda c: c.doc("head", lambda d: d["values"].remove(
        next(v for v in d["values"] if v["what"] == "reprojection_error" and "relative_to" in v)), "calibration.json")),
    ("a reprojection error comes from the design", ["F6"], True, lambda c: c.doc("head", lambda d: value(d, "head/image/left", "reprojection_error").update(source="design"), "calibration.json")),
    ("positions are stated relative to two different cameras", ["F6"], True, lambda c: c.doc("head", lambda d: [value(d, "head/motion", w).update(relative_to="head/image/right")
                                                                                                             for w in ("translation", "rotation")] and None, "calibration.json")),
    ("the reference is not a camera, although the device has one", ["F6"], True, lambda c: c.doc("hand_left", lambda d: [v.update(stream="hand_left/image", relative_to="hand_left/motion")
                                                                                                                for v in d["values"] if "relative_to" in v] and None, "calibration.json")),
    ("positions are stated relative to a stream that does not exist", ["F6"], True, lambda c: c.doc("hand_left", lambda d: [v.update(relative_to="hand_left/camera")
                                                                                                                         for v in d["values"] if "relative_to" in v] and None, "calibration.json")),
    ("the calibration has a date that does not exist", ["F6"], True, lambda c: c.doc("head", lambda d: d.update(date="2026-13-40"), "calibration.json")),
    ("a focal length is negative", ["F6"], True, lambda c: c.doc("head", lambda d: value(d, "head/image/left", "focal_length").update(value=[-1462.8, 1463.1]), "calibration.json")),
    ("the parameters of the distortion have a unit", ["F6"], True, lambda c: c.doc("head", lambda d: value(d, "head/image/left", "distortion").update(unit="px"), "calibration.json")),
    ("a glove with a camera has no calibration", ["F6"], True, lambda c: os.remove(c.path("hand_left", "calibration.json"))),
    ("a change is a word and not an object", ["F4"], True, lambda c: c.doc("head", lambda d: stream(d, "head/motion").update(changes=["compressed"]))),
    ("the step of the clock is missing", ["S2"], True, lambda c: c.doc("head", lambda d: d["device"].pop("clock_step_ns"))),
    ("the time of day has no source", ["S7"], True, lambda c: c.doc("head", lambda d: d["time_of_day"].update(source=None))),
    ("an exposure is negative", ["S5"], True, lambda c: c.rows("hand_left", "image.jsonl", lambda rows: rows[7].update(exposure_ns=-1))),
    ("`changes` is a number", ["F4"], True, lambda c: c.doc("head", lambda d: stream(d, "head/motion").update(changes=5))),
    ("an own figure is a text", ["S4"], True, lambda c: c.doc("head", lambda d: stream(d, "head/motion").update(own_ns="80000"))),
    ("the `id` of a device is a number", ["F10"], True, lambda c: c.doc("head", lambda d: d["device"].update(id=5))),
    ("a stream has no kind", ["F11"], True, lambda c: c.doc("head", lambda d: stream(d, "head/motion").pop("kind"))),
    ("a row is a list", ["F11"], True, lambda c: c.rows("head", "motion.jsonl", lambda rows: rows[:9] + [[1, 2]] + rows[10:])),
    ("the recording names another layout", ["F11"], True, lambda c: c.doc("head", lambda d: d.update(layout="mine-1"))),
    ("the list of files names another session", ["D1"], True, lambda c: None),
    ("a file in a subfolder is not on the list", ["D1"], False, lambda c: [os.mkdir(c.path("head", "more")), open(c.path("head", "more/notes.txt"), "w").close()] and None),
    ("one byte of recording.json is changed", ["D1"], False, lambda c: c.doc("head", lambda d: d["device"].update(model="Another"))),
    ("one byte of a file is changed", ["D1", "D5"], False, change_byte),
    ("a file is not on the list", ["D1"], False, lambda c: open(c.path("head", "notes.txt"), "w").close()),
    ("the recording of a follower is missing", ["D5"], False, lambda c: shutil.rmtree(os.path.join(c.folder, "hand_left"))),
    ("the recording of the leader is missing", ["D5"], False, lambda c: shutil.rmtree(os.path.join(c.folder, "head"))),
]


def age_file(path: str, kinds: list) -> None:
    """The readable header of an encrypted file, written according to the public description of the age format. The
    bodies and the contents are synthetic, so nothing can be decrypted with it."""
    with open(path, "wb") as fh:
        fh.write(b"age-encryption.org/v1\n" + b"".join(b"-> " + k.encode() + b" bWFkZSB1cA\nbWFkZSB1cA\n" for k in kinds) + b"--- bWFkZSB1cA\n" + bytes(range(256)))


def framed(folder: str) -> bool:
    """Whether the first exchange came before the first row, and the last one after the last row (S20)."""
    with open(os.path.join(folder, "sync.jsonl")) as fh:
        sent = [(r.get("clock_run", 0), r["f_send"]) for r in map(json.loads, fh) if r["f_recv"] is not None]
    with open(os.path.join(folder, "tick.jsonl")) as fh:
        rows = [(r.get("clock_run", 0), r["device_ns"]) for r in map(json.loads, fh)]
    return sent[0] < rows[0] and sent[-1] > rows[-1]


def main() -> int:
    work, running = tempfile.mkdtemp(), {}
    kit.tempfile.tempdir = scrap = os.path.join(work, "tmp")          # what the kit leaves in temporary folders is visible here
    os.mkdir(scrap)

    def start(name, *argv):
        running[name] = subprocess.Popen([str(a) for a in argv], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def finish(name) -> tuple:
        text = running[name].communicate(timeout=60)[0]
        return running[name].returncode, text

    os.chdir(work)
    try:
        me = [sys.executable, "-I", "-B", os.path.join(HERE, "kit.py")]
        start("try", *me, "try", "--seconds", 5, "--out", os.path.join(work, "try"))
        for fault in kit.FAULTS:
            start(fault, *me, "try", "--seconds", 5, "--fault", fault, "--out", os.path.join(work, fault))
        start("deaf", *me, "lead", os.path.join(work, "deaf"), "--bind", "127.0.0.1", "--port", "0", "--seconds", "2")
        port = int(re.search(r"UDP port (\d+)", running["deaf"].stdout.readline() + running["deaf"].stdout.readline())[1])
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            for bad in ("hello", '{"from": "Left Hand"}', '{"from": "hand_left", "session": "monday"}'):
                sock.sendto(bad.encode(), ("127.0.0.1", port))
            sock.sendto(b'{"from": "hand_left", "join": true}', ("127.0.0.1", port))
            sock.settimeout(5)
            name = json.loads(sock.recv(2048))["session"]
            for number in ("ABCDEF0123456789", "abcdef0123456789", "abcdef0123456789"):
                sock.sendto(json.dumps({"from": "hand_left", "session": name, "f_rand": number, "f_send": 5}).encode(), ("127.0.0.1", port))
        cc = shutil.which("cc")
        if cc:
            built = subprocess.run([cc, "-std=c99", "-O2", "-Wall", "-Wextra", "-Werror", "-o", os.path.join(work, "follower"), os.path.join(HERE, "follower.c")], capture_output=True, text=True)
            report(built.returncode == 0, "follower.c is built without a warning", built.stderr)
            for name, more in (("c", []), ("guard", ["--set-back"])):
                start("lead " + name, *me, "lead", os.path.join(work, name), "--bind", "127.0.0.1", "--port", "0", "--seconds", "12")
                port = re.search(r"UDP port (\d+)", running["lead " + name].stdout.readline() + running["lead " + name].stdout.readline())[1]
                start("follow " + name, os.path.join(work, "follower"), "127.0.0.1", port, "hand_left", os.path.join(work, name, "hand_left"), "5", "--simulate", *more)

        code, text = run("check", os.path.join(SAMPLE, "device-recordings"), "--out", os.path.join(work, "sample.mcap"))
        report(code == 0 and not labels(text, "FAIL"), "the sample as it is: no rule is violated", text)
        parts = re.search(r"half a round trip ([\d.]+) ms, drift halfway between two exchanges ([\d.]+) ms, own figure ([\d.]+) ms to ([\d.]+) ms", " ".join(text.split()))
        smallest, middle = (float(x) for x in re.search(r"motion: .*?median ([\d.]+) ms, 99 of 100 below ([\d.]+) ms", " ".join(text.split())).groups())
        report(bool(parts) and abs(sum(map(float, parts.groups()[:3])) - smallest) < smallest / 3, "the sum of the three parts of the gap is about the usual gap", text)
        code, text = run("check", os.path.join(work, "sample.mcap"))
        report(code == 0 and "F8" in labels(text, "ok"), "the session file made from it: the same", text)
        copy, before = Copy(work, 95), kit.size_and_sha(os.path.join(work, "sample.mcap"))
        shutil.rmtree(copy.path("head", ""))
        code, text = run("check", copy.folder, "--out", os.path.join(work, "sample.mcap"))
        report(code == 1 and "No session file was written" in text and "is an older one" in text and before == kit.size_and_sha(os.path.join(work, "sample.mcap")),
               "no session file can be created, and an older one exists: the card states this and does not change the older file", text)
        shutil.rmtree(copy.folder)
        code, text = run("check", os.path.join(SAMPLE, "device-recordings", "head"))
        report(code == 0 and labels(text, "look") == ["D5"] and "hand_left: the whole recording" in text, "one device of the two: no rule is violated, and the card states that the other is missing", text)

        os.chdir(os.path.join(SAMPLE, "device-recordings", "head"))
        code, text = run("check", ".")
        report(code == 0 and "head leads. Only its own recording is here" in " ".join(text.split()), "the kit started inside the folder of a device: the same result", text)
        os.chdir(work)

        for n, (what, want, sealed, change) in enumerate(CASES):
            copy = Copy(work, n)
            change(copy)
            if sealed:
                copy.seal()
            if "names another session" in what:
                copy.doc("head", lambda d: d.update(session="0" * 32), "files.json")
            code, text = run("check", copy.folder)
            report(code == 1 and labels(text, "FAIL") == want, f"{what}: {', '.join(want)}", f"the card says {labels(text, 'FAIL')}")
            shutil.rmtree(copy.folder)

        for apart in (0, 200_000):
            copy = Copy(work, 92)
            ten_at_once(copy, apart)
            copy.seal()
            code, text = run("check", copy.folder)
            report("are missing, and nothing counts them" not in text and "stamped when they arrive" in " ".join(says(text, 1, "head", "S4").split()),
                   f"ten readings at once, {apart} ns apart: the card names the cause and counts no missing readings", text)
            shutil.rmtree(copy.folder)

        # What is allowed must not be reported as broken.
        for n, (what, change, words) in enumerate((("a radio that was blocked all the time", no_answer, "asked 58 times and received no answer, and the leader received none of its messages"),
                                                   ("a leader without a sensor", no_sensor, "it has no stream of a sensor"),
                                                   ("restarts without a row between them", second_restart, "The clock began anew 4 times"))):
            copy = Copy(work, 90 + n)
            change(copy)
            copy.seal()
            code, text = run("check", copy.folder)
            report(code == 0 and words in " ".join(text.split()), f"{what}: nothing is broken, and the card says what it sees", text)
            shutil.rmtree(copy.folder)
        for n, (what, change, good) in enumerate((
                ("a sensor stops for a while, and `seq` does not count the missing readings", silence, lambda t: "look F5 Lost rows can be detected head/motion: 2010.042 ms passed between seq 999 and 1000. In all, "
                 "about 200 readings are missing, and nothing counts them" in says(t, 3, "head", "F5") and "nothing was lost" not in says(t, 3, "head", "F5")),
                ("rows are stamped late, all at once", lambda c: silence(c, burst=True), lambda t: "look S4 head/motion: rows come every 10.000 ms, and once" in says(t, 1, "head", "S4")
                 and says(t, 3, "head", "F5").startswith("ok F5") and "nothing was lost" in says(t, 3, "head", "F5")),
                ("a glove with one sensor needs no calibration", one_sensor, lambda t: says(t, 3, "hand_left", "F5") and not says(t, 3, "hand_left", "F6") and says(t, 3, "head", "F6")),
                ("the stored images have the size that the calibration names", lambda c: with_images(c, [4, 4]), lambda t: "Values: 1 measured" not in t
                 and "ok F6 Calibration made on 2026-11-30 for the unit EX-004567. Values: 7 from the design" in says(t, 3, "hand_left", "F6") and "T13" in t),
                ("the images are video, so their size was not compared with the calibration", as_video,
                 lambda t: "look F6" in says(t, 3, "hand_left", "F6") and "Not compared: the size of the images of hand_left/image" in says(t, 3, "hand_left", "F6")))):
            copy = Copy(work, 930 + n)
            change(copy)
            copy.seal()
            code, text = run("check", copy.folder)
            report(code == 0 and good(text), f"{what}: nothing is broken, and the card says what it sees", text)
            shutil.rmtree(copy.folder)
        code, text = run("statement", os.path.join(SAMPLE, "device-recordings"), "--device", "head")
        said = " ".join(text.split())
        report(code == 0 and "Unknown: rotation of head/motion. " in said and "Its largest reprojection error in this recording: 0.31 px." in said and "A printed checkerboard, 40 images" in said,
               "the draft of the statement states which values of the calibration were measured and which are unknown", text)
        whole_session, one_glove = (run("check", os.path.join(SAMPLE, *path))[1] for path in (("sample-session.mcap",), ("device-recordings", "hand_left")))
        report("T13" in whole_session and "T13" not in one_glove, "test T13 is requested if a value of the calibration was measured, and only then", whole_session + one_glove)
        copy = Copy(work, 97)
        copy.doc("head", lambda d: value(d, "head/motion", "rotation").update(value=[0.0, 0.0, 1.57], source="measured"), "calibration.json")
        copy.seal()
        code, text = run("statement", copy.folder, "--device", "head")
        report(code == 0 and "No motion sensor is turned by more than" in " ".join(text.split()) and "No motion sensor" not in said,
               "the draft of the statement requests an angle if the rotation of a motion sensor was measured", text)
        shutil.rmtree(copy.folder)
        copy = Copy(work, 98)
        copy.rows("head", "motion.jsonl", lambda rows: rows[300].update(own_ns=None, filled=True, device_ns=rows[300]["device_ns"] - 400_000_000))
        copy.seal()
        code, text = run("check", copy.folder)
        report(code == 0, "a filled-in time without an own figure may have any value: no rule is violated", text)
        shutil.rmtree(copy.folder)
        late = Copy(work, 97)
        with open(late.path("hand_left", "sync.jsonl")) as fh:
            stamps = [json.loads(line)["f_send"] for line in fh]
        late.rows("hand_left", "sync.jsonl", lambda rows: [r for r in rows if r.get("clock_run") or r["f_send"] >= stamps[0] + 12_000_000_000])
        late.rows("hand_left", "image.jsonl", lambda rows: [r for r in rows if r.get("clock_run") or r["device_ns"] >= stamps[0] + 11_000_000_000])
        late.seal()
        code, text = run("check", late.folder)
        pause = float(re.search(r"without a confirmed exchange was ([\d.]+) s", " ".join(text.split()))[1])
        report("S20" in labels(text, "look") and pause > 11, "the exchanges begin 12 s after the first row of one stream: the card states this", text)
        shutil.rmtree(late.folder)

        copy = Copy(work, 96)
        for place in (copy.folder, copy.path("head", "")):
            for name in (".MUTUAL_SYNC_Store", "._motion.jsonl"):
                with open(os.path.join(place, name), "wb") as fh:
                    fh.write(b"left by a computer")
        code, text = run("check", copy.folder)
        report(code == 0 and not labels(text, "FAIL"), "hidden files that a computer created while copying are not part of the recording", text)
        shutil.rmtree(copy.folder)

        cut, code = os.path.join(work, "cut.mcap"), None
        for size in (9, 5000, 400_000):
            with open(os.path.join(work, "sample.mcap"), "rb") as fh, open(cut, "wb") as out:
                out.write(fh.read(size))
            for command in (["check", cut], ["statement", cut], ["tap", cut, cut]):
                try:
                    code, text = run(*command)
                except SystemExit as stopped:
                    code, text = 2, str(stopped)
                report(code != 0 and "Traceback" not in text, f"a session file that was cut off after {size} bytes: {command[0]} reports it", text)

        # The usual mistakes in a command are answered with one plain line.
        nowhere, there = os.path.join(work, "nowhere"), os.path.join(work, "there")
        os.mkdir(there)
        answers = [run("check", nowhere), run("statement", nowhere), run("receive", there, nowhere), run("tap", nowhere, nowhere), run("lead", there), run("check", there)]
        report(all(code == 2 for code, _ in answers) and all("nowhere." in text for _, text in answers[:4]) and "exists already" in answers[4][1] and "no recording" in answers[5][1],
               "a folder that is missing, exists already or is empty: the kit reports it in one line", str(answers))

        # T2 and T3, from the true times of the sample.
        with open(os.path.join(SAMPLE, "truth.json")) as fh:
            truth = {name: {(r, q): t for r, q, t in rows} for name, rows in json.load(fh)["rows"].items()}
        table, dice = os.path.join(work, "table.csv"), random.Random(1230)
        cameras = ("head/image/left", "head/image/right", "hand_left/image")
        lit = [(st, q) for st in cameras for q in [q for q in range(60, 500) if (0, q) in truth[st]][::4][:100]]
        with open(os.path.join(SAMPLE, "device-recordings", "hand_left", "motion.jsonl")) as fh:
            shown = [(r.get("clock_run", 0), truth["hand_left/motion"][(r.get("clock_run", 0), r["seq"])], r["device_ns"]) for r in map(json.loads, fh)]
        clock = {run: sorted((t, d) for its, t, d in shown if its == run) for run in {x[0] for x in shown}}

        def hand_clock(t: int, run: int = 0) -> int:
            """What the clock of the hand showed at this moment, from the two rows of its motion sensor around it."""
            (t0, d0), (t1, d1) = next((a, b) for a, b in zip(clock[run], clock[run][1:]) if a[0] <= t <= b[0])
            return d0 + (d1 - d0) * (t - t0) // (t1 - t0)

        def one_run(copy):
            for name in ("image.jsonl", "motion.jsonl", "sync.jsonl"):
                copy.rows("hand_left", name, lambda rows: [r for r in rows if not r.get("clock_run")])

        def alone(copy):
            """The head camera without its log of exchanges: a device that records alone."""
            copy.doc("head", lambda d: d.update(streams=[s for s in d["streams"] if s["kind"] != "sync"]))

        def after_restart(st: str) -> list:
            """The images that a camera took while the clock of the hand was in run 1."""
            return [q for (r, q), t in truth[st].items() if r == (1 if st.startswith("hand") else 0) and clock[1][0][0] <= t <= clock[1][-1][0]]

        def lights(change=None, board: str = "", line: int = 0, line_ns=0, with_line: bool = True, images=lit, part: str = "", figure=None, columns=None, lamps_off: int = 0) -> tuple:
            """One run of T2. The lamps are a stream of the device `board`. The instant of hand_left/image is `trigger`,
            and the sample does not state its delay, but the copy used here does. `line`: the lamp is found in this line
            of the images of head/image/left. `lamps_off`: the lamps are this much ahead of their clock at one image,
            and this much behind it at the next."""
            copy = Copy(work, "lights")
            copy.doc("hand_left", lambda d: stream(d, "hand_left/image").update(trigger_to_exposure_ns=0))
            copy.doc("head", lambda d: stream(d, "head/image/left").update(line_ns=line_ns))
            its_clock = hand_clock if board == "hand_left" else lambda t: t
            if board:
                with_stream(copy, board + "/health/lamps", [its_clock(t) for t in range(26_000_000_000, 49_000_000_000, 1_000_000_000)])
            if change:
                change(copy)
            copy.seal()
            with open(table, "w") as fh:
                fh.write("stream,seq,board_ns" + (",line" if with_line and not columns else "") + "".join("," + c for c in columns or ()) + "\n")
                for n, (st, q) in enumerate(images):
                    if columns:                # the clock of the hand is in run 1
                        its_run = 1 if st.startswith("hand") else 0
                        fh.write(f"{st},{q},{hand_clock(truth[st][(its_run, q)], 1) // 5000 * 5000}," + ",".join(str({"clock_run": its_run, "board_run": 1}[c]) for c in columns) + "\n")
                        continue
                    extra = line if st == "head/image/left" else 0
                    fh.write(f"{st},{q},{its_clock(truth[st][(0, q)] + extra * (line_ns or 0)) // 5000 * 5000 + (-lamps_off if n % 2 else lamps_off)}" + (f",{extra}" if with_line else "") + "\n")
            of_the_board = (["--board", board + "/health/lamps"] if board else ["--board-ppm", 20]) if figure is None else figure
            answer = run("light", os.path.join(copy.folder, part), table, "--step-ns", 5000, *of_the_board)
            shutil.rmtree(copy.folder)
            return answer

        def one_late(copy):
            copy.rows("head", "image_left.jsonl", lambda rows: each(rows, "device_ns", lambda v, r: v + 3_000_000))

        all_late = lambda copy: every_image_late(copy, 3_000_000)  # noqa: E731
        code, text = lights()
        report(code == 0 and " 0 failed" in text and "nothing failed, but that is half of T2" in text, "T2: correct times pass, and without the board in the session the kit states that this is half of the test", text)
        code, text = lights(one_late)
        report(code == 1 and re.search(r"head/image/left is stamped (2.9|3.0)\d+ ms later than hand_left/image", text), "T2: a camera whose images are stamped 3 ms late is detected", text)
        code, text = lights(all_late)
        report(code == 0 and "half of T2" in text, "T2: if the images of all cameras are stamped 3 ms late, the images alone do not reveal it", text)
        for board in ("head", "hand_left"):
            code, text = lights(board=board)
            report(code == 0 and text.count("images against the board") == 3 and "RESULT: pass\n" in text and re.search(r"Smallest room: 0\.\d+ ms against the board, 0\.\d+ ms between two images", text),
                   f"T2: correct times pass against a board that takes part in the session ({board})", text)
            code, text = lights(all_late, board)
            report(code == 1 and len(re.findall(r"stamped (2.9|3.0)\d+ ms too late \(median\)", text)) == 3, f"T2: all cameras 3 ms late: a board that takes part in the session reveals it ({board})", text)
        code, text = lights(lambda c: [all_late(c), c.doc("head", lambda d: stream(d, "head/motion").update(own_ns=5_000_000))], "head")
        report(code == 1, "T2: the same if another stream of the board's device has a large own figure, because only the stream of the lamps counts", text)
        code, text = lights(no_answer, "hand_left")
        report(code == 0 and "nothing failed, but T2 asks for at least 100 images from every camera, and hand_left/image has 0, and 200 images could not be compared with the board" in text,
               "T2: the board has no confirmed exchange, so nothing was compared with it, and the test does not pass", text)
        code, text = lights(images=lit[::5], board="head")
        report(code == 0 and "T2 asks for at least 100 images from every camera, and hand_left/image has 20" in text, "T2: 20 images from every camera are not enough, and the kit states this", text)
        code, text = lights(images=lit[:200], board="head")
        report(code == 0 and "RESULT: pass, for the streams in the table. Not in it: hand_left/image" in text, "T2: the kit names a camera that is not in the table", text)
        code, text = lights(images=lit[:200], part="head")
        report(code == 0 and "half of T2" in text, "T2: one recording of a session with two devices is not treated as a device that records alone", text)
        code, text = lights(alone, images=lit[:200], part="head")
        report(code == 0 and "half of T2" in text, "T2: a device that records alone: without the lamps in its recording this is half of the test", text)
        code, text = lights(alone, "head", images=lit[:200], part="head")
        report(code == 0 and "RESULT: pass\n" in text, "T2: a device that records alone and stamps the lamps itself passes", text)
        code, text = lights(lambda c: [alone(c), all_late(c)], "head", images=lit[:200], part="head")
        report(code == 1 and len(re.findall(r"stamped (2.9|3.0)\d+ ms too late \(median\)", text)) == 2, "T2: the same with all images 3 ms late: the lamps reveal it", text)
        code, text = lights(one_run, "hand_left", images=lit[200:], part="hand_left")
        report(code == 0 and "RESULT: pass\n" in text and "This is the recording of hand_left without its leader" in text, "T2: the recording of a follower without its leader is enough if the device stamps the lamps itself", text)

        # The figure from which the own figure follows. Its correct value is computed here from the true times.
        def can_be_off(text: str, name: str) -> float:
            return float((re.search(rf"^{name} against the board: its times can be off by up to ([\d.]+) ms, as far as 100 images can show", text, re.M) or [0, "nan"])[1])

        errors = {}
        for st, device, file in (("head/image/left", "head", "image_left.jsonl"), ("hand_left/image", "hand_left", "image.jsonl")):
            clock_at = hand_clock if device == "hand_left" else lambda t: t
            with open(os.path.join(SAMPLE, "device-recordings", device, file)) as fh:
                shown = {r["seq"]: r["device_ns"] for r in map(json.loads, fh) if not r.get("clock_run")}
            errors[st] = max(abs(shown[q] - clock_at(truth[st][(0, q)]) // 5000 * 5000) for name, q in lit if name == st)
        _, by_head = lights(board="head")
        _, by_hand = lights(board="hand_left")
        for st, sharp, wide in (("head/image/left", by_head, by_hand), ("hand_left/image", by_hand, by_head)):
            report(0 <= can_be_off(sharp, st) - (errors[st] + 10_000 + 5_000) / 1e6 < 0.001, f"T2: if the device stamps the lamps itself, the figure is the sum of the observed error, the own figure of the lamps and one step ({st})", sharp)
            report(can_be_off(wide, st) > can_be_off(sharp, st) + 0.1, f"T2: if the board is another device, the figure includes the uncertainty that the messages leave ({st})", wide)
        report("if the own figure of the lamps is correct: 0.010 ms" in by_head, "T2: the kit states that the figure relies on the own figure of the lamps", by_head)

        # Single images, and what was not compared.
        def unlucky(copy, by_ns=3_000_000):
            """One image of 900 is stamped 3 ms late. It is not among those that were read."""
            copy.rows("head", "image_left.jsonl", lambda rows: each(rows, "device_ns", lambda v, r: v + by_ns * (r["seq"] == 251)))

        report(("head/image/left", 251) not in lit and (0, 251) in truth["head/image/left"], "T2: the image of the next two tests was not read")
        code, text = lights(unlucky, "head")
        report(code == 0 and "RESULT: nothing failed, but head/image/left seq 251 deviates further from an even pace than all its images in the table: read the board from it too" in text,
               "T2: one late image in which the board was not read: the kit names it and does not print `pass`", text)
        code, text = lights(lambda c: unlucky(c, -3_000_000), "head")
        report(code == 0 and "head/image/left seq 251 deviates further" in text, "T2: the same for an image that is stamped too early", text)
        code, text = lights(unlucky, "head", images=lit + [("head/image/left", 251)])
        report(code == 1 and "head/image/left seq 251" in text, "T2: when this image is read, the test fails", text)
        code, text = lights(lambda c: c.doc("hand_left", lambda d: stream(d, "hand_left/image").update(trigger_to_exposure_ns=None)), "head")
        report(code == 0 and "RESULT: nothing failed, but hand_left/image does not state its delay from trigger to exposure, so its images were compared only with each other" in text,
               "T2: with a camera that was not compared with the lamps the test does not pass, and the kit names the camera", text)
        code, text = lights(lambda c: c.doc("head", lambda d: stream(d, "head/health/lamps").update(own_ns=100_000)), "head", images=lit[:200], lamps_off=100_000)
        report(code == 0 and "RESULT: pass, " in text, "T2: lamps that are wrong by their own figure do not make a correct image fail, alone or in pairs", text)
        code, text = lights(board="head", images=lit[::10] * 10)
        report(code == 0 and "hand_left/image has 10" in text, "T2: an image that is in the table ten times counts once", text)
        try:
            answer = str(lights(lambda c: c.doc("head", lambda d: stream(d, "head/health/lamps").update(instant="arrival")), "head"))
        except SystemExit as stopped:
            answer = str(stopped)
        shutil.rmtree(os.path.join(work, "copylights"))
        report("head/health/lamps has no bound on its error" in answer, "T2: lamps that are stamped when their data arrives are rejected", answer)
        report("It becomes smaller if the device stamps the lamps itself" in by_head, "T2: the kit states how the figure can be made smaller", by_head)
        code, text = lights(lambda c: c.doc("head", lambda d: stream(d, "head/image/left").update(own_ns=100_000)), "head")
        report(re.search(r"^head/image/left against the board: .* It states 0\.100 ms, and this test confirms that$", text, re.M) and re.search(r"^hand_left/image against the board: .* It states 0\.080 ms: this test cannot confirm that$", text, re.M),
               "T2: the kit states whether the test confirms the own figure that a camera states", text)
        code, text = lights(lambda c: c.doc("hand_left", lambda d: stream(d, "hand_left/image").update(own_ns=1)), "hand_left", images=lit[200:])
        report(code == 1 and "hand_left/image seq" in text, "T2: an own figure that is too small is detected, although the gap of the session would hide it", text)
        code, text = lights(board="head", figure=["--board", "head/health/lamps", "--board-ppm", 400_000])
        report((code, text) == (0, by_head), "T2: the clock figure of the board is taken from the session if its lamps are a stream there", text)
        of_hand, of_head = ([(st, q) for q in after_restart(st)] for st in ("hand_left/image", "head/image/left"))
        code, text = lights(board="hand_left", images=of_hand, columns=["clock_run"])
        report(code == 0 and f"T2: {len(of_hand)} images" in text and " 0 failed" in text and re.search(r"hand_left/image against the board: its times can be off by up to 0\.[01]\d+ ms", text) and len(of_hand) > 20,
               "T2: after a restart, lamps that a device stamps itself need only the column clock_run", text)
        code, text = lights(board="hand_left", images=of_hand + of_head, columns=["clock_run", "board_run"])
        report(code == 0 and f"T2: {len(of_hand) + len(of_head)} images" in text and " 0 failed" in text and "could not be compared" not in text and len(of_head) > 20,
               "T2: after a restart of the board, the images of another device can be compared with the column board_run", text)
        code, text = lights(board="hand_left", images=of_head, columns=["clock_run"])
        report(code == 1 and "FAIL" in text, "T2: without this column the test fails", text)
        try:
            answer = str(lights(figure=[]))
        except SystemExit as stopped:
            answer = str(stopped)
        shutil.rmtree(os.path.join(work, "copylights"))
        report("(--board)" in answer and "(--board-ppm)" in answer, "T2: with neither of the two options the kit states what it needs", answer)
        code, text = lights(board="head", line=400, line_ns=15_000)
        report(code == 0 and "RESULT: pass\n" in text, "T2: a camera that reads line by line passes, with the line in which the lamp was seen", text)
        code, text = lights(board="head", line=0, line_ns=15_000, with_line=False)
        report(code == 0 and "The first line is assumed" in text, "T2: the same for a lamp in the first line, and the kit states that no line was given", text)
        code, text = lights(board="head", line=400, line_ns=None)
        report(code == 0 and "Left out: 100 images, because their stream does not state the line-to-line delay" in text and "head/image/left has 0" in text,
               "T2: the time from line to line is unknown: such images count only with a lamp in line 0", text)
        code, text = lights(board="head", line=0, line_ns=None)
        report(code == 0 and "RESULT: pass\n" in text, "T2: with a lamp in line 0 they count", text)
        for board, words in (("head", "head has 4 streams"), ("board/health/lamps", "no stream board/health/lamps")):
            copy = Copy(work, "board")
            with_stream(copy, "head/health/lamps", [26_000_000_000])
            copy.seal()
            try:
                answer = str(run("light", copy.folder, table, "--step-ns", 5000, "--board", board))
            except SystemExit as stopped:
                answer = str(stopped)
            shutil.rmtree(copy.folder)
            report(words in answer, f"T2: --board {board}: the kit asks for the name of a stream", answer)

        # T3: 25 taps. A contact of the hammer is wired to the head camera, so its rows are the taps themselves.
        taps = sorted(dice.randrange(27_000_000_000, 34_000_000_000) for _ in range(25))
        first_block, block, metres = 26_500_000_000, 20_000_000, 0.5
        sensors = ("head/touch/contact", "head/sound", "head/motion", "hand_left/motion", "head/image/left", "head/image/right", "hand_left/image")

        def tapping(change=None, count: int = 25, leave_out=(), sound_late: int = 0, with_sample: bool = True, line: int = 0, line_ns=0,
                    with_line: bool = True, contact_on: str = "head", part: str = "", times: int = 1) -> tuple:
            """One run of T3. A sensor shows a tap in the first row after it, a camera in the first image whose exposure
            ends after it, in the line where the lamp is. A microphone half a metre away picks it up, in one sample of a
            block."""
            copy = Copy(work, "taps")
            copy.doc("hand_left", lambda d: stream(d, "hand_left/image").update(trigger_to_exposure_ns=0))
            copy.doc("head", lambda d: stream(d, "head/image/left").update(line_ns=line_ns))
            with_stream(copy, contact_on + "/touch/contact", [hand_clock(t) if contact_on == "hand_left" else t for t in taps])
            with_stream(copy, "head/sound", [first_block + n * block + sound_late for n in range(400)], own_ns=20_000, instant="block_start",
                        rate_hz=50, encoding=None, sample_rate_hz=48_000, channels=1)
            exposure = {}
            for st, device, file in (("head/image/left", "head", "image_left.jsonl"), ("head/image/right", "head", "image_right.jsonl"), ("hand_left/image", "hand_left", "image.jsonl")):
                with open(copy.path(device, file)) as fh:
                    exposure[st] = {(r.get("clock_run", 0), r["seq"]): r["exposure_ns"] for r in map(json.loads, fh)}
            if change:
                change(copy)
            copy.seal()
            with open(table, "w") as fh:
                fh.write("tap,stream,last_without,first_with,sample,metres" + (",line" if with_line else "") + "\n")
                for n, t in list(enumerate(taps[:count])) * times:
                    heard = t + int(metres / 343 * 1e9) - first_block
                    entries = {contact_on + "/touch/contact": f",{n},,,", "head/sound": f",{heard // block},{heard % block * 48_000 // 10**9 if with_sample else ''},{metres},"}
                    for st in sensors[2:]:
                        rows, at = sorted(q for (r, q) in truth[st] if r == 0), line if st == "head/image/left" else 0
                        i = next(i for i, q in enumerate(rows) if truth[st][(0, q)] + at * (line_ns or 0) + exposure.get(st, {}).get((0, q), 0) >= t)
                        entries[st] = f"{rows[i - 1]},{rows[i]},,,{at}"
                    fh.writelines(f"{n},{st},{entry if with_line else entry.rpartition(',')[0]}\n" for st, entry in entries.items() if st not in leave_out and st.startswith(part))
            answer = run("tap", os.path.join(copy.folder, part), table)
            shutil.rmtree(copy.folder)
            return answer

        def motion_late(copy):
            copy.rows("hand_left", "motion.jsonl", lambda rows: each(rows, "device_ns", lambda v, r: v + 12_000_000))

        def off_by(text: str, name: str) -> float:
            """How far the times of a sensor on the device of the contact can be off according to the kit, in ms."""
            return float((re.search(rf"^{name} against the contact: its times can be off by up to ([\d.]+) ms, as far as \d+ taps can show", text, re.M) or [0, "nan"])[1])

        code, text = tapping()
        report(code == 0 and "RESULT: pass\n" in text and "T3: 25 taps, 0 failed" in text and text.count("are stamped alike, as far as 25 taps can show") == 21,
               "T3: correct times pass, and the kit states how large a constant delay could still be", text)
        with open(os.path.join(SAMPLE, "device-recordings", "head", "motion.jsonl")) as fh:
            shown = [json.loads(row)["device_ns"] for row in fh]
        real = sorted(truth["head/motion"].values())
        early, after = max(max(d for d, r in zip(shown, real) if r < t) - t for t in taps), min(min(d for d, r in zip(shown, real) if r >= t) - t for t in taps)
        parts = re.search(r"^head/motion against the contact: .* can show: ([\d.]+) ms for a delay that all its rows share, and ([\d.]+) ms because", text, re.M) or [0, "nan", "nan"]
        report(0 <= float(parts[1]) - (max(-early, after) + 10_000) / 1e6 < 0.001 and 0.02 < float(parts[2]) < 0.06 and abs(off_by(text, "head/motion") - float(parts[1]) - float(parts[2])) < 1e-9
               and off_by(text, "head/sound") < 0.1 and "if the own figure of the contact is correct: 0.010 ms" in text,
               "T3: for the sensors on the device of the contact the kit prints the figure from which the own figure follows, in its two parts", text)
        for what, late in (("one row in 50", lambda q: 2_500_000 * (q % 50 == 7)), ("every row by another amount", lambda q: q * 7919 % 1000 * 300), ("ten rows in a row", lambda q: 2_500_000 * (q % 700 > 689))):
            code, text = tapping(lambda copy: copy.rows("head", "motion.jsonl", lambda rows: each(rows, "device_ns", lambda v, r: v + late(r["seq"]))))
            largest = max(d + late(q) - r for q, (d, r) in enumerate(zip(shown, real))) / 1e6
            report(largest <= off_by(text, "head/motion") < largest + 1, f"T3: {what} is late: the figure is as large as the largest error of a row", f"{largest} ms\n" + text)
        code, text = tapping(lambda copy: copy.doc("head", lambda d: stream(d, "head/motion").update(own_ns=500_000)))
        report("It states 0.500 ms, and this test confirms that" in text and "It states 0.020 ms: this test cannot confirm that" in text, "T3: the same for the other sensors", text)
        code, text = tapping(lambda copy: copy.doc("head", lambda d: stream(d, "head/motion").update(rate_hz=None)))
        report(code == 0 and "head/motion against the contact: a delay that all its rows share is 0." in text and "It has no fixed rate" in text and off_by(text, "head/sound") < 0.1,
               "T3: a sensor without a fixed rate: the kit states that a changing delay is not detected", text)
        code, text = tapping(lambda copy: copy.doc("head", lambda d: stream(d, "head/motion").update(rate_hz=None)), leave_out=["head/sound"])
        report(code == 0 and "It has no fixed rate" in text and "multiplied by a safety factor" not in text, "T3: if there is no figure for any sensor, the kit offers none", text)
        for every, most in ((50, 0.5), (3, 1.5)):          # one row in three: many taps fall beside such a row
            code, text = tapping(lambda copy: copy.rows("head", "motion.jsonl", lambda rows: [r.update(device_ns=r["device_ns"] + 2_500_000, own_ns=2_600_000) for r in rows if r["seq"] % every == 1] and None))
            report(code == 0 and "RESULT: pass\n" in text and off_by(text, "head/motion") < most, f"T3: rows that state a larger own figure do not increase the figure of the stream (one row in {every})", text)
        code, text = tapping(count=1)
        report(code == 0 and "nothing failed, but T3 asks for at least 20 taps" in text, "T3: one tap is not enough, and the kit states this", text)
        code, text = tapping(count=10, times=2)
        report(code == 0 and "T3 asks for at least 20 taps from every sensor, and hand_left/image has 10" in text, "T3: a tap that is in the table twice counts once", text)
        code, text = tapping(leave_out=["head/touch/contact"])
        report(code == 0 and "nothing failed, but T3 asks for a contact that stamps every tap" in text, "T3: without the contact the test does not pass", text)
        code, text = tapping(leave_out=["head/sound"])
        report(code == 0 and "RESULT: pass, for the streams in the table. Not in it: head/sound\n" in text, "T3: the kit names a sensor that is not in the table", text)
        code, text = tapping(leave_out=[x for x in sensors if x.startswith("hand_left")])
        report(code == 0 and "All these sensors belong to head, so this shows nothing about the time between two devices" in text, "T3: the sensors of one device give no information about the time between two devices, and the kit states this", text)
        code, text = tapping(motion_late)
        failed_taps = {x for x in re.findall(r"^FAIL  tap (\d+)", text, re.M)}
        report(code == 1 and "hand_left/motion is stamped" in text and "later than head/touch/contact" in text and f"T3: 25 taps, {len(failed_taps)} failed." in text, "T3: a motion sensor whose rows are 12 ms late is detected", text)
        code, text = tapping(lambda copy: copy.rows("head", "motion.jsonl", lambda rows: each(rows, "device_ns", lambda v, r: v + 9_000_000 * (r["seq"] // 40 % 2))))
        report(code == 1 and "head/motion and head/touch/contact: no single delay explains these 25 taps" in text and 9.03 < off_by(text, "head/motion") < 10.5,
               "T3: a delay that comes and goes is reported as such, and the figure covers the late rows too", text)
        code, text = tapping(lambda copy: copy.rows("head", "motion.jsonl", lambda rows: each(rows, "device_ns", lambda v, r: v + (v - 25_000_000_000) // 1000)))
        report(code == 1 and re.search(r"head/motion against the contact: its times are off by [\d.]+ ms or more, and by [\d.]+ ms more at some taps than at others", text) and "can be off by up to 0.0" in text,
               "T3: a delay that grows evenly, because a program counts rows and does not read the clock: the kit prints no figure for it", text)
        code, text = tapping(lambda copy: every_image_late(copy, 20_000_000))
        report(code == 1 and "hand_left/image is stamped" in text and "head/image/left is stamped" in text, "T3: all cameras 20 ms late: the tap reveals it", text)
        code, text = tapping(one_run, contact_on="hand_left", part="hand_left")
        report(code == 0 and "RESULT: pass\n" in text and "This is the recording of hand_left without its leader" in text and "nothing about the time between two devices" in text and 0 < off_by(text, "hand_left/motion") < 5,
               "T3: the recording of a follower without its leader: its own clock is enough, and the kit states what this does not show", text)
        try:
            answer = str(tapping(contact_on="hand_left", part="hand_left"))
        except SystemExit as stopped:
            answer = str(stopped)
        shutil.rmtree(os.path.join(work, "copytaps"))
        report("began anew in this recording" in answer, "T3: the same with a restart in it: the kit requests another recording", answer)
        code, text = tapping(line=400, line_ns=15_000)
        report(code == 0 and "RESULT: pass\n" in text, "T3: a camera that reads line by line passes, with the line in which the lamp was seen", text)
        code, text = tapping(line=400, line_ns=15_000, with_line=False)
        report(code == 1 and "The first line is assumed" in text, "T3: without that line the test fails, and the kit names the missing column", text)
        code, text = tapping(line=400, line_ns=None)
        report(code == 0 and text.count("does not state the line-to-line delay") == 25 and "head/image/left has 0" in text, "T3: the time from line to line is unknown: such images are left out", text)
        code, text = tapping(with_sample=False)
        report(code == 0 and "RESULT: pass" in text, "T3: sound without the number of the sample: the whole block counts, and correct times pass", text)
        code, text = tapping(sound_late=300_000)
        report(code == 1 and re.search(r"head/sound is stamped 0\.\d+ ms to 0\.\d+ ms later than head/touch/contact", text), "T3: sound that is stamped 0.3 ms late is detected with the number of the sample", text)
        code, text = tapping(sound_late=300_000, with_sample=False)
        report(code == 0, "T3: without that number it passes, because the block is too long to reveal the delay", text)
        code, text = tapping(sound_late=5_000_000, with_sample=False)
        report(code == 1 and "head/sound is stamped" in text, "T3: a delay of 5 ms is detected without that number too", text)
        run("check", os.path.join(SAMPLE, "device-recordings"), "--out", os.path.join(work, "sample.mcap"))
        session = os.path.join(work, "sample.mcap")

        for line, words in (("1,head/imu,5,6", "no row with stream head/imu"), ("1,head/motion,five,6", "a whole number"), ("1,head/motion,5,999999", "seq 999999")):
            with open(table, "w") as fh:
                fh.write("tap,stream,last_without,first_with\n" + line + "\n")
            try:
                answer = str(run("tap", session, table))
            except SystemExit as stopped:
                answer = str(stopped)
            report(words in answer, f"a table with a wrong entry ({line}): the kit names it", answer)

        # The lock: the readable header of a file.
        for kinds, code_want, note in ((["mlkem768x25519"], 0, "one post-quantum recipient"), (["mlkem768x25519", "X25519"], 0, "two kinds are mixed: a line to look at"),
                                       (["scrypt"], 1, "a passphrase is refused")):
            age_file(os.path.join(work, "x.age"), kinds)
            code, text = run("check", os.path.join(work, "x.age"))
            report(code == code_want and (("L4" in labels(text, "look")) == (len(set(kinds)) > 1)), f"an encrypted file: {note}", text)
        with open(os.path.join(work, "x.age"), "wb") as fh:
            fh.write(b"\x00\x00\x00\x18ftypmp42" * 40)
        code, text = run("check", os.path.join(work, "x.age"))
        report(code == 1 and "L1" in labels(text, "FAIL"), "a file whose name ends in .age, and that is not encrypted: L1", text)

        # Recordings with the lock on: decrypted beside the encrypted files, and not decrypted.
        shut = test_fusion.locked(os.path.join(SAMPLE, "device-recordings"), os.path.join(work, "locked"))
        code, text = run("check", shut, "--out", os.path.join(work, "of the owner.mcap"))
        report(code == 0 and {"L1", "L3", "L6", "L7"} <= set(labels(text, "ok")) and "L11" in labels(text, "look") and "T12" in text, "locked recordings, decrypted: all rules are checked, and the kit asks for the session file to be encrypted", text)
        code, text = run("statement", shut, "--device", "head")
        report(code == 0 and "Recipients of the kinds mlkem768x25519" in " ".join(text.split()) and "Files that stay readable: calibration.json, recording.json, sync.jsonl, files.json, because" in " ".join(text.split()),
               "locked recordings: the draft of the statement names the kinds of recipients and the files that stay readable", text)
        shutil.rmtree(shut)
        shut = test_fusion.locked(os.path.join(SAMPLE, "device-recordings"), os.path.join(work, "locked"), open_it=False)
        code, text = run("check", shut)
        said = " ".join(text.split())
        report(code == 0 and all(f"assessed without the key, run {r}: {words}" in said for r, words in enumerate(("over 24.", "over 2.", "it has no confirmed exchange"))) and {"L6", "F8"} <= set(labels(text, "look")) and not labels(text, "FAIL"),
               "locked recordings, not decrypted: the timing can be assessed without the key, run by run", text)
        report("ok F6" in says(text, 3, "head", "F6") and "ok F6" in says(text, 3, "hand_left", "F6") and "T13" in text, "locked recordings, not decrypted: a calibration that stays readable is checked", text)
        with open(os.path.join(shut, "head", "calibration.json")) as fh:
            right = fh.read()
        for what, words, now in (("belongs to another unit", "was made for the unit EX-000124", right.replace("EX-000123", "EX-000124")), ("is missing", "calibration.json is missing", None)):
            with open(os.path.join(shut, "head", "files.json")) as fh:
                before = fh.read()
            listing = json.loads(before)
            entry = next(e for e in listing["files"] if e["name"] == "calibration.json")
            if now is None:
                os.remove(os.path.join(shut, "head", "calibration.json"))
                listing["files"].remove(entry)
            else:
                with open(os.path.join(shut, "head", "calibration.json"), "w") as fh:
                    fh.write(now)
                entry["bytes"], entry["sha256"] = kit.size_and_sha(os.path.join(shut, "head", "calibration.json"))
            with open(os.path.join(shut, "head", "files.json"), "w") as fh:
                json.dump(listing, fh)
            code, text = run("check", shut)
            report(code == 1 and "FAIL F6" in says(text, 3, "head", "F6") and words in says(text, 3, "head", "F6"), f"locked recordings, not decrypted: the calibration {what}: F6", text)
            with open(os.path.join(shut, "head", "files.json"), "w") as fh:
                fh.write(before)
        with open(os.path.join(shut, "head", "calibration.json"), "w") as fh:
            fh.write(right)
        with open(os.path.join(shut, "hand_left", "sync.jsonl")) as fh:
            log = [json.loads(row) for row in fh]
        for r in [r for r in log if not r.get("clock_run")][-10:]:
            r.update(l_rand=None, f_recv=None)                        # the last ten questions of the first run received no answer
        with open(os.path.join(shut, "hand_left", "sync.jsonl"), "w") as fh:
            fh.writelines(json.dumps(r) + "\n" for r in log)
        kit.write_list(os.path.join(shut, "hand_left"), json.load(open(os.path.join(shut, "head", "recording.json")))["session"], "hand_left")
        largest = [float(re.search(r"assessed without the key, run 0: over ([\d.]+) s.*?at most ([\d.]+) ms", x)[k]) for x in (said, " ".join(run("check", shut)[1].split())) for k in (1, 2)]
        report(largest[0] == largest[2] and largest[3] > largest[1], "locked recordings: questions without an answer count too, so the time after the last answer becomes visible", str(largest))
        with open(os.path.join(shut, "head", "recording.json")) as fh:
            doc = json.load(fh)
        doc["lock"]["recipients"] = ["the owner"]
        with open(os.path.join(shut, "head", "recording.json"), "w") as fh:
            json.dump(doc, fh)
        shutil.copyfile(os.path.join(SAMPLE, "device-recordings", "head", "motion.jsonl"), os.path.join(shut, "head", "motion.jsonl"))
        os.remove(os.path.join(shut, "head", "motion.jsonl.age"))
        kit.write_list(os.path.join(shut, "head"), doc["session"], "head")
        code, text = run("check", shut)
        report(code == 1 and labels(text, "FAIL") == ["L6", "L7"], "locked recordings: a stream that is not encrypted, and a recipient that is not named in full: L6, L7", text)

        # Delivery (D1 to D8): the store is a folder.
        store, sent = os.path.join(work, "store"), os.path.join(SAMPLE, "device-recordings")

        def stored() -> dict:
            return {os.path.relpath(os.path.join(r, n), store): kit.size_and_sha(os.path.join(r, n)) for r, _, names in os.walk(store) for n in names}

        code, text = run("receive", store, os.path.join(sent, "head"))
        report(code == 0 and "New sessions: 1." in text and "is not complete: nothing has arrived from hand_left, which took part" in text, "delivery: the leader alone, and the card names the missing follower", text)
        code, text = run("receive", store, sent)
        first = stored()
        report(code == 0 and "New sessions: 0." in text and "not complete" not in text and "refused" not in text, "delivery: the follower arrives later, and nothing is missing any longer", text)
        code, text = run("receive", store, sent)
        report(code == 0 and "delivered" not in text and "New sessions: 0." in text and stored() == first, "delivery: the same recordings again are a repeat, and the store does not change", text)
        where = os.path.dirname(next(k for k in first if k.endswith("head/recording.json")))
        with open(os.path.join(store, where, "motion.jsonl"), "r+b") as fh:
            fh.write(b"damaged")
        os.remove(os.path.join(store, where, "calibration.json"))
        copy = Copy(work, 204)
        os.remove(copy.path("head", "motion.jsonl"))
        code, text = run("receive", store, os.path.join(copy.folder, "head"))
        report(code == 1 and "motion.jsonl: is on the list, and it did not arrive. The copy in the store is damaged or missing" in " ".join(text.split()),
               "delivery: a file whose copy in the store is damaged is not confirmed as a repeat", text)
        code, text = run("receive", store, sent)
        whole_again = kit.size_and_sha(os.path.join(store, where, "motion.jsonl.2")) == kit.size_and_sha(os.path.join(sent, "head", "motion.jsonl"))
        report(code == 0 and "It is stored again" in text and whole_again and "New sessions: 0." in text and stored()[os.path.join(where, "calibration.json")] == first[os.path.join(where, "calibration.json")],
               "delivery: this file is stored anew when it arrives again", text)
        code, text = run("receive", store, sent)
        report(code == 0 and "delivered" not in text and "stored again" not in text, "delivery: after that, the file is a repeat again", text)
        first = stored()
        code, text = run("receive", os.path.join(work, "store 5"), os.path.join(sent, "hand_left"))
        report(code == 0 and "the recording of its leader has not arrived" in text, "delivery: a follower alone, and the card states that the leader is missing", text)
        copy = Copy(work, 205)
        os.remove(copy.path("hand_left", "files.json"))
        code, text = run("receive", os.path.join(work, "store 6"), copy.folder)
        report(code == 1 and "hand_left has no list of files" in text, "delivery: the kit names a recording without a list of files", text)
        copy = Copy(work, 200)
        change_byte(copy)
        code, text = run("receive", os.path.join(work, "store 2"), copy.folder)
        with open(os.path.join(work, "store 2", json.load(open(copy.path("head", "files.json")))["session"], "head.confirmation.json")) as fh:
            answer = json.load(fh)
        report(code == 1 and answer["refused"] == [{"name": "motion.jsonl", "why": "has another SHA-256 than its list says"}] and "motion.jsonl" not in [f["name"] for f in answer["confirmed"]],
               "delivery: a file with a changed byte is rejected with the reason, and the device must not delete it", text)
        copy = Copy(work, 201)
        copy.rows("head", "motion.jsonl", lambda rows: rows[:-1])
        copy.seal()
        code, text = run("receive", store, copy.folder)
        now = stored()
        report(code == 1 and "another file of this name was confirmed before" in text and all(now[k] == v for k, v in first.items() if not k.endswith("confirmation.json")),
               "delivery: another file under a name that was confirmed is rejected, and the first file is kept", text)
        copy = Copy(work, 202)
        for device in ("head", "hand_left"):
            copy.doc(device, lambda d: d.update(session="ab" * 16))
            copy.rows(device, "motion.jsonl", lambda rows: each(rows, "device_ns", lambda v, r: v + 1))
        copy.seal()
        code, text = run("receive", store, copy.folder)
        report(code == 0 and text.count("the sensors measured exactly the same in session") == 2 and "New sessions: 1 (1 of them may be a recording that arrived before under another name" in text,
               "delivery: one recording under a new name and with new times is reported", text)
        copy = Copy(work, 203)
        copy.doc("head", lambda d: d["files"].append({"name": "../../../out.txt", "bytes": 3, "sha256": "0" * 64}), "files.json")
        with open(os.path.join(work, "out.txt"), "w") as fh:
            fh.write("own")
        os.symlink(os.path.join(work, "out.txt"), copy.path("head", "link.txt"))
        copy.doc("head", lambda d: d["files"].append({"name": "link.txt", "bytes": 3, "sha256": kit.size_and_sha(os.path.join(work, "out.txt"))[1]}), "files.json")
        code, text = run("receive", os.path.join(work, "store 3"), copy.folder)
        with open(os.path.join(work, "out.txt")) as fh:
            report(code == 1 and "is not the name of a file inside a recording" in text and "link.txt: is on the list, and it did not arrive" in text and fh.read() == "own",
                   "delivery: a name that leads out of the store is rejected, and so is a link that leads out of the delivery", text)
        store = os.path.join(work, "store 4")
        half = os.path.join(store, json.load(open(os.path.join(sent, "head", "files.json")))["session"], "head", "motion.jsonl")
        os.makedirs(os.path.dirname(half))
        with open(half, "w") as fh:
            fh.write("half a file")
        code, text = run("receive", store, os.path.join(sent, "head"))
        with open(half) as fh:
            report(code == 0 and fh.read() == "half a file" and kit.size_and_sha(half + ".2") == kit.size_and_sha(os.path.join(sent, "head", "motion.jsonl")) and '"stored_as": "motion.jsonl.2"' in open(os.path.join(store, "register.jsonl")).read(),
                   "delivery: a file that was never confirmed is not replaced either. The new file is kept beside it", text)

        code, text = run("statement", os.path.join(SAMPLE, "device-recordings"), "--device", "hand_left")
        report(code == 0 and "Example Glove, software 0.9.2" in text and "Own figure 80000 ns" in " ".join(text.split()) and "________" in text,
               "a draft of the statement, with the figures of the recording and with blanks", text)

        report(not os.listdir(scrap), "the kit leaves nothing in the temporary folder", str(os.listdir(scrap)))
        text = finish("deaf")[1]
        report(all(words in text for words in ("is not a JSON object", "'Left Hand'", "names another session", "lower-case letters from a to f (S12)", "used a random number again")),
               "the leader of the kit states why it does not answer a message", text)

        # A leader and a follower on this computer. They have been running since the start of this program.
        code, text = finish("try")
        held = re.search(r"For (\d+) of (\d+)\s+rows", " ".join(text.split()))
        report(code == 0 and held and held[1] == held[2] and int(held[1]) > 200, "two devices of the kit exchange messages, and every row satisfies the promise", text)
        report(framed(os.path.join(work, "try", "hand_left")), "its exchanges begin before the first row and end after the last one")
        for fault, want, words in (("set-back", ["S21"], "fell back against the leader's"), ("too-fast", ["S13", "S21"], "runs faster than the leader's all the time")):
            code, text = finish(fault)
            report(code == 1 and labels(text, "FAIL") == want and words in " ".join(text.split()) and "For 0 of" not in text,
                   f"the same with a fault set on purpose ({fault}): {', '.join(want)}", text)
        if cc:
            for name, what, words in (("c", "follower.c trades messages with the leader of the kit, and every row keeps the promise", "(1 run of the clock)"),
                                      ("guard", "the clock of follower.c is set back: its guard starts a new run, and every row keeps the promise", "The clock began anew 1 time")):
                finish("lead " + name), finish("follow " + name)
                code, text = run("check", os.path.join(work, name))
                held = re.search(r"For (\d+) of (\d+)\s+rows", " ".join(text.split()))
                report(code == 0 and held and held[1] == held[2] and int(held[1]) > 200 and words in " ".join(text.split()), what, text)
                report(framed(os.path.join(work, name, "hand_left")), "its exchanges begin before the first row and end after the last one")
            for argv in (("hand", "x", "1", "--set-back"), ("Hand-Left", "x", "1"), ("hand", "x", "1", "--what")):
                answer = subprocess.run([os.path.join(work, "follower"), "127.0.0.1", "9", *argv], capture_output=True, text=True)
                report(answer.returncode == 2 and answer.stderr.count("\n") == 1, f"follower.c rejects `{' '.join(argv)}` with a message of one line", answer.stderr)
        else:
            print("SKIP  follower.c (no C compiler found)")
    finally:
        for p in running.values():
            p.poll() is None and p.kill()
        shutil.rmtree(work)
    print("\nRESULT:", "all tests pass" if not failed else f"{failed} tests failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
