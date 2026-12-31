#!/usr/bin/env python3
"""Runs the mutual Fusion tests that need no device, on the synthetic sample.

    python3 test_fusion.py

It writes the sample recordings into a temporary folder, makes the session
file, and then introduces deliberate faults:

    T7   the round trip: recordings -> session file -> every row computed again
    T8   a missing device: the session is marked as not complete. Without the
         leader's recording no session file is made, and the program states why
    T9   a changed byte: the file is reported and not used
    T11  the hole: the skipped seq is visible, and the lost rows are counted
    T12  timing from the logs of exchanges alone
    S12  the rule for confirmed exchanges, on small cases, and what the sample
         would look like if the forged answer in it were accepted
    and  the checker itself: a changed gap, a repeated seq, an incorrect count of
         runs and a damaged file must each make the check fail
    S3   a stream whose instant is "arrival": every row is marked unknown, and
         a file that gives such rows a leader time fails the check. The same
         applies to a stream of the leader whose instant is "packet"
    S6   a filled-in row without an own figure is marked unknown, and a file
         that gives such a row a leader time fails the check
    S21  signs of a fault: a clock that is set back, on a follower and on the
         leader, a leader whose clock begins anew, exchanges that contradict each
         other, and one stamp with two values. Also the fast form of the
         arithmetic (the class Run), compared with the plain one on the test
         vectors and on random cases
    D1   a file of rows that is not on the list is named as missing
    L6   recordings with the lock on: the converter reads the decrypted files
         beside the encrypted ones, and names the files that were not decrypted
    S18  rows with a finer estimate, which the sample itself does not have:
         at the lower end of the interval, between the two ends and at the
         upper end they pass, 1 ns outside they fail, and so does such a row
         with a value outside the limits of S15
    F8   images, video and sound, which the sample itself does not have.
         Synthetic ones are read back byte for byte from their /data channels, a
         second reader finds the fields of the public definitions, a data file
         that is not usable is named as missing, and the checker detects the
         faults of a /data channel. It does not detect two contents that changed
         places

Nothing is encrypted or decrypted here, and nothing is written outside the
temporary folder.
"""

import contextlib
import hashlib
import io
import json
import os
import random
import shutil
import struct
import sys
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_session  # noqa: E402
import fuse  # noqa: E402
import make_sample  # noqa: E402
import mcap_min  # noqa: E402
import payload  # noqa: E402
from mutual_sync import Exchange, Run, contradiction, exchanges_of_run, fall_back, follower_row, interval  # noqa: E402

failed = 0


def report(ok: bool, what: str, detail: str = "") -> None:
    global failed
    if not ok:
        failed += 1
    print(("PASS  " if ok else "FAIL  ") + what + (f": {detail}" if detail and not ok else ""))


def quiet(function, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        result = function(*args)
    return result, out.getvalue()


def sha(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def same_tree(a: str, b: str) -> bool:
    names = lambda root: sorted(os.path.relpath(os.path.join(d, f), root)
                                for d, _, files in os.walk(root) for f in files)
    return names(a) == names(b) and all(sha(os.path.join(a, n)) == sha(os.path.join(b, n))
                                        for n in names(a))


def make_file(recordings: str, path: str, change=None):
    record, streams, attachments, notes = fuse.fuse(recordings)
    if change:
        change(record, streams)
    fuse.write_session_file(path, record, streams, attachments)
    return record, notes


def failing(path: str):
    rep = check_session.check(path)
    return [line[6:] for line in rep.lines if line.startswith("FAIL")]


def with_changed_file(recordings: str, into: str, device: str, name: str, change) -> str:
    """A copy of the recordings in which one file of one device was changed by
    the device itself: the list of files has the new size and SHA-256, so the
    file counts as delivered intact. `change` receives the bytes of the file and
    returns the new ones."""
    shutil.copytree(recordings, into)
    folder = os.path.join(into, device)
    with open(os.path.join(folder, name), "rb") as fh:
        data = change(fh.read())
    with open(os.path.join(folder, name), "wb") as fh:
        fh.write(data)
    with open(os.path.join(folder, "files.json")) as fh:
        listing = json.load(fh)
    for entry in listing["files"]:
        if entry["name"] == name:
            entry["bytes"] = len(data)
            entry["sha256"] = hashlib.sha256(data).hexdigest()
    with open(os.path.join(folder, "files.json"), "w") as fh:
        json.dump(listing, fh, indent=2)
        fh.write("\n")
    return into


def rows_of(streams, name: str):
    """(stream entry, rows, message times) of one stream."""
    return next((e, rows, times) for e, rows, times, *_ in streams if e["name"] == name)


def confirmation_cases() -> str:
    """Small cases of rule S12. Returns the cases that failed, or an empty text."""
    f = {"seq": 0, "f_rand": "aa", "l_rand": "bb", "f_send": 100, "f_recv": 900}
    l = {"seq": 0, "follower": "hand_left", "f_rand": "aa", "l_rand": "bb", "l_recv": 5000, "l_send": 5100}
    one = {0: [Exchange(100, 5000, 5100, 900)]}
    cases = [
        ("the pair once in each log", [f], [l], one),
        ("the leader's row names another follower", [f], [dict(l, follower="hand_right")], {}),
        ("the pair twice in the leader's log", [f], [l, dict(l, seq=1)], {}),
        ("the pair twice in the follower's log", [f, dict(f, seq=1)], [l], {}),
        ("the follower sent its number twice, and kept the later stamp",
         [dict(f, l_rand=None, f_send=50, f_recv=None), dict(f, seq=1)], [l], {}),
        ("the leader used its number for two followers",
         [f], [l, dict(l, seq=1, follower="hand_right", f_rand="dd")], {}),
        ("the follower's number comes back as the leader's", [dict(f, l_rand="aa")],
         [dict(l, l_rand="aa")], {}),
        ("the answer never arrived", [dict(f, l_rand=None, f_recv=None)], [l], {}),
        ("another number in the answer", [dict(f, l_rand="cc")], [l], {}),
        ("the leader's log does not hold it", [f], [], {}),
        ("a stamp is missing", [dict(f, f_recv=None)], [l], {}),
        ("both logs hold all four stamps, and they agree",
         [dict(f, l_recv=5000, l_send=5100)], [dict(l, f_send=100, f_recv=900)], one),
        ("the leader received another send stamp than the follower logged", [f], [dict(l, f_send=101)], {}),
        ("the follower received another stamp than the leader logged", [dict(f, l_send=5099)], [l], {}),
        ("an exchange of run 1", [dict(f, clock_run=1)], [l], {1: one[0]}),
    ]
    return "; ".join(name for name, f_log, l_log, want in cases
                     if fuse.confirm(f_log, l_log, "hand_left") != want)


def fast_against_plain(cases: int) -> str:
    """Compares the class Run with follower_row(), on the vectors and on random
    cases in which the row often lies exactly at a stamp of an exchange. Returns
    what differs, or an empty text."""
    def differs(x, own, allowance, bar, exchanges):
        fast, plain = Run(allowance, bar, exchanges), follower_row(x, own, allowance, bar, exchanges)
        return fast.row(x, own) != plain or (fast.usable and fast.interval(x, own) != interval(x, own, allowance, exchanges))

    tried = 0
    with open(os.path.join(HERE, "vectors.json")) as fh:
        vectors = json.load(fh)["vectors"]
    for v in vectors:
        if v.get("role", "follower") != "follower" or "fine_offset_ns" in v or v["own_ns"] is None or "instant" in v:
            continue
        ex = [Exchange(*e) for e in v["exchanges"]]
        if "exchange_clock_runs" in v:
            ex = exchanges_of_run(ex, v["exchange_clock_runs"], v.get("clock_run", 0))
        tried += 1
        if differs(v["device_ns"], v["own_ns"], v["allowance_ppm"], v["bar_ns"], ex):
            return f"vector {v['name']}"
    rng = random.Random(20261230)
    for n in range(cases):
        big = rng.choice([10**4, 10**10, 2**52 - 1])
        ex = []
        for _ in range(rng.randrange(0, 9)):
            a, b = rng.randrange(big), rng.randrange(big)
            ex.append(Exchange(a, b, min(b + rng.randrange(1000), big), min(a + rng.randrange(3000), big)))
        if ex and rng.random() < 0.1:
            ex.append(rng.choice(ex))
        x = rng.choice([v for e in ex for v in (e.f_send, e.f_recv)]) if ex and rng.random() < 0.3 else rng.randrange(big)
        if differs(x, rng.choice([0, 1, 80_000, 2**32 - 1]), rng.choice([0, 1, 2, 42, 999, 1000]), 10**6, ex):
            return f"random case {n}"
    return "" if tried >= 30 else f"only {tried} vectors were usable"


def set_back(recordings: str, into: str, device: str, after_ns: int, by_ns: int) -> str:
    """A copy of the recordings in which the clock of one device was set back by
    by_ns at the moment when it showed after_ns, in run 0. Every device time and
    every stamp that was read later is smaller by this amount."""
    shutil.copytree(recordings, into)
    folder = os.path.join(into, device)
    with open(os.path.join(folder, "files.json")) as fh:
        listing = json.load(fh)
    for entry in listing["files"]:
        if not entry["name"].endswith(".jsonl"):
            continue
        path = os.path.join(folder, entry["name"])
        with open(path) as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
        for row in rows:
            for key in ("device_ns", "f_send", "f_recv", "l_recv", "l_send"):
                if row.get("clock_run", 0) == 0 and isinstance(row.get(key), int) and row[key] >= after_ns:
                    row[key] -= by_ns
        data = "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows).encode()
        with open(path, "wb") as fh:
            fh.write(data)
        entry["bytes"], entry["sha256"] = len(data), hashlib.sha256(data).hexdigest()
    with open(os.path.join(folder, "files.json"), "w") as fh:
        json.dump(listing, fh, indent=2)
    return into


def locked(recordings: str, into: str, *, open_it: bool = True) -> str:
    """A copy of the recordings as a device writes them with the lock on: the list
    names NAME.age for every file except the description, the log of exchanges and
    the calibration. With open_it, the decrypted file is stored beside each of them.

    Nothing is encrypted here. The files that stand for encrypted ones have the head
    and the length of an encrypted file, and random bytes in place of the content.
    The converter compares their size and SHA-256 with the list, and otherwise
    uses only the head and the length."""
    rng = random.Random(1230)
    shutil.copytree(recordings, into)
    for device in sorted(os.listdir(into)):
        folder = os.path.join(into, device)
        with open(os.path.join(folder, "files.json")) as fh:
            listing = json.load(fh)
        with open(os.path.join(folder, "recording.json")) as fh:
            doc = json.load(fh)
        doc["lock"] = {"state": "on", "format": fuse.AGE, "recipients": ["age1pq1" + "q" * 100],
                       "recipient_kinds": ["mlkem768x25519"], "post_quantum": True, "on_for_whole_session": True}
        with open(os.path.join(folder, "recording.json"), "wb") as fh:
            fh.write(make_sample.pretty(doc))
        for entry in listing["files"]:
            path = os.path.join(folder, entry["name"])
            if entry["name"] not in ("recording.json", "sync.jsonl", "calibration.json"):
                size = os.path.getsize(path)
                chunks = max(1, -(-size // 65_536))
                head = b"age-encryption.org/v1\n-> mlkem768x25519 " + b"A" * 60 + b"\n" + b"B" * 43 + b"\n--- " + b"C" * 43 + b"\n"
                if not open_it:
                    os.remove(path)
                entry["name"], path = entry["name"] + ".age", path + ".age"
                with open(path, "wb") as fh:
                    fh.write(head + rng.getrandbits(8 * (16 + size + 16 * chunks)).to_bytes(16 + size + 16 * chunks, "little"))
            entry["bytes"], entry["sha256"] = os.path.getsize(path), sha(path)
        with open(os.path.join(folder, "files.json"), "w") as fh:
            json.dump(listing, fh, indent=2)
    return into


def without_signs(function):
    """Runs a function while the converter does not look for signs of a fault, like
    a converter that does not apply rule S21."""
    keep, fuse.signs_of_a_fault = fuse.signs_of_a_fault, lambda *a: []
    try:
        return function()
    finally:
        fuse.signs_of_a_fault = keep


def against_truth(recordings: str, truth_path: str, careless_pairing: bool):
    """Computes the rows of the sample and compares them with the truth. Returns
    (rows whose true time is outside their gap, rows marked unknown).

    With careless_pairing the two logs are paired by the follower's number
    alone. Such a converter accepts the forged answer of the sample."""
    def careless(follower_log, leader_log, follower):
        theirs = {row.get("f_rand"): row for row in leader_log}
        out = {}
        for row in follower_log:
            other = theirs.get(row.get("f_rand"))
            if other is not None and row.get("f_recv") is not None:
                out.setdefault(row.get("clock_run", 0), []).append(
                    Exchange(row["f_send"], other["l_recv"], other["l_send"], row["f_recv"]))
        return out

    careful = fuse.confirm
    if careless_pairing:
        fuse.confirm = careless
    try:
        _record, streams, _attachments, _notes = fuse.fuse(recordings)
    finally:
        fuse.confirm = careful
    with open(truth_path) as fh:
        truth = json.load(fh)["rows"]
    wrong = unknown = 0
    for entry, rows, _times, _schema in streams:
        if entry["kind"] == "sync":
            continue
        real = {(run, seq): v for run, seq, v in truth[entry["name"]]}
        for row in rows:
            if row["mark"] == "unknown":
                unknown += 1
            elif abs(real[(row.get("clock_run", 0), row["seq"])] - row["leader_ns"]) > row["gap_ns"]:
                wrong += 1
    return wrong, unknown


# --- images, video and sound (F8) -------------------------------------------------

def png(k: int) -> bytes:
    """A complete PNG image of 4 x 4 grey pixels. The first 65536 all differ."""
    def part(name, body):
        return struct.pack(">I", len(body)) + name + body + struct.pack(">I", zlib.crc32(name + body))

    points = b"".join(bytes([0, k // 256 % 256, k % 256, 85 * line, 170]) for line in range(4))
    return (b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 0, 0, 0, 0))
            + part(b"IDAT", zlib.compress(points)) + part(b"IEND", b""))


def jpeg(k: int) -> bytes:
    """A complete JPEG image of 8 x 8 pixels, all of the same grey. There are 256
    different ones."""
    def part(mark, body):
        return bytes([0xFF, mark]) + struct.pack(">H", len(body) + 2) + body

    def code(place, symbol):                     # a table with one code in it: a single 0
        return part(0xC4, bytes([place, 1] + 15 * [0] + [symbol]))

    # "Eight bits follow", the eight bits, "nothing else follows", and ones to fill the byte.
    points = int("0" + format(k % 256, "08b") + "0" + "111111", 2)
    return (b"\xff\xd8" + part(0xDB, b"\0" + 64 * b"\4") + part(0xC0, b"\x08\0\x08\0\x08\1\1\x11\0")
            + code(0x00, 8) + code(0x10, 0) + part(0xDA, b"\1\1\0\0\x3f\0") + struct.pack(">H", points)
            + b"\xff\xd9")


def with_contents(recordings: str, into: str) -> dict:
    """A copy of the recordings in which four streams have a data file: images as
    PNG and as JPEG, random bytes in place of video, and a new stream of sound.
    The calibration receives the sizes of the synthetic images (F6).
    Returns the contents: {name of the stream: [one for each row]}."""
    rng = random.Random(20261230)

    def noise(size):
        return rng.getrandbits(8 * size).to_bytes(size, "little")

    def video(k):
        # From 128 and from 16384 on, the length in a message takes one byte more.
        # The third content is larger than a chunk of the session file.
        return noise({0: 16_383, 1: 16_384, 2: 1_200_000}.get(k) or rng.choice([1, 127, 128, 900]))

    made = {"hand_left/image": ("png", png), "head/image/right": ("jpeg", jpeg),
            "head/image/left": ("h264", video), "hand_left/sound": ("pcm-s16", lambda k: noise(640))}
    sizes = {"hand_left/image": [4, 4], "head/image/right": [8, 8]}
    out = {}
    for device in ("head", "hand_left"):
        files = {}
        for name in os.listdir(os.path.join(recordings, device)):
            if name != "files.json":
                with open(os.path.join(recordings, device, name), "rb") as fh:
                    files[name] = fh.read()
        doc = json.loads(files["recording.json"])
        if device == "hand_left":                # 25 seconds of sound in blocks of 0.1 s, all in run 0
            doc["streams"].append({"name": "hand_left/sound", "file": "sound.jsonl", "kind": "sound",
                                   "instant": "block_start", "own_ns": 50_000, "sample_rate_hz": 1600,
                                   "channels": 2, "changes": []})
            files["sound.jsonl"] = make_sample.lines(
                {"seq": k, "clock_run": 0, "device_ns": 10**10 + k * 10**8} for k in range(250))
        for stream in doc["streams"]:
            if stream["name"] not in made:
                continue
            stream["encoding"], make = made[stream["name"]]
            if stream["encoding"] in ("jpeg", "h264"):                  # rule F4
                stream["changes"] = [{"what": "lossy_compression", "where": "device", "from_seq": 0,
                                      "settings": "synthetic example", "unchanged_copy": "none"}]
            stream["data"] = stream["file"].replace(".jsonl", ".bin")
            rows, at = fuse.read_lines(files[stream["file"]]), 0
            pieces = out[stream["name"]] = [make(k) for k in range(len(rows))]
            for row, piece in zip(rows, pieces):
                row.update(data_at=at, data_bytes=len(piece))
                at += len(piece)
            files[stream["file"]], files[stream["data"]] = make_sample.lines(rows), b"".join(pieces)
        files["recording.json"] = make_sample.pretty(doc)
        cal = json.loads(files["calibration.json"])
        for value in cal["values"]:
            if value["what"] == "image_size":
                value["value"] = sizes.get(value["stream"], value["value"])
        files["calibration.json"] = make_sample.pretty(cal)
        make_sample.write_device(os.path.join(into, device), files, doc["session"], device)
    return out


def decode_raw(data: bytes) -> list:
    """A second reader of protobuf, written separately from payload.py and in a
    different way. It knows no schema, and returns only [(number of the field,
    value)]."""
    rest, out = io.BytesIO(data), []

    def number():
        bits = ""
        while True:
            byte = format(rest.read(1)[0], "08b")
            bits = byte[1:] + bits
            if byte[0] == "0":
                return int(bits, 2)

    while rest.tell() < len(data):
        tag = number()
        layouts = {0: number, 2: lambda: rest.read(number()), 5: lambda: struct.unpack("<I", rest.read(4))[0]}
        out.append((tag // 8, layouts[tag % 8]()))
    return out


# The public definitions, written out again for this test from the files that payload.py names.
PUBLIC = {
    "google/protobuf/timestamp.proto":
        "proto3 package google.protobuf import nothing message Timestamp "
        "int64 seconds = 1; int32 nanos = 2;",
    "foxglove/CompressedImage.proto":
        "proto3 package foxglove import google/protobuf/timestamp.proto message CompressedImage "
        "google.protobuf.Timestamp timestamp = 1; string frame_id = 4; bytes data = 2; string format = 3;",
    "foxglove/CompressedVideo.proto":
        "proto3 package foxglove import google/protobuf/timestamp.proto message CompressedVideo "
        "google.protobuf.Timestamp timestamp = 1; string frame_id = 2; bytes data = 3; string format = 4;",
    "foxglove/RawAudio.proto":
        "proto3 package foxglove import google/protobuf/timestamp.proto message RawAudio "
        "google.protobuf.Timestamp timestamp = 1; bytes data = 2; string format = 3; "
        "fixed32 sample_rate = 4; fixed32 number_of_channels = 5;",
}


def as_proto(description: bytes) -> list:
    """Turns a FileDescriptorSet back into .proto files: [(path, text as in PUBLIC)]."""
    types = {3: "int64", 5: "int32", 7: "fixed32", 9: "string", 12: "bytes"}       # descriptor.proto
    out = []
    for _, raw in decode_raw(description):
        file = {number: value for number, value in decode_raw(raw)}
        name, *fields = [value for _, value in decode_raw(file[4])]
        text = (f"{file[12].decode()} package {file[2].decode()} import {file.get(3, b'nothing').decode()} "
                f"message {name.decode()}")
        for field in (dict(decode_raw(f)) for f in fields):
            kind = types[field[5]] if field[5] != 11 else field[6].decode()[1:]    # the name begins with a dot
            text += f" {kind} {field[1].decode()} = {field[3]};" if field[4] == 1 else " not optional"
        out.append((file[1].decode(), text))
    return out


def rewritten(path: str, into: str, change) -> list:
    """Reads a session file, applies `change` to what was read, and writes it again,
    as a converter with that fault would: every checksum and every index matches.
    Returns the checks that fail."""
    f = mcap_min.read(path)
    change(f)
    with open(into, "wb") as fh:
        w = mcap_min.Writer(fh, f["profile"], f["library"])
        for name, mapping in f["metadata"].items():
            w.metadata(name, mapping)
        for _, schema in sorted(f["schemas"].items()):
            w.schema(*schema)
        for _, c in sorted(f["channels"].items()):
            w.channel(c["schema_id"], c["topic"], c["message_encoding"], c["metadata"])
        for cid, sequence, log_time, _publish_time, data in f["messages"]:
            w.message(cid, sequence, log_time, data)
        for name, a in f["attachments"].items():
            w.attachment(name, a["media_type"], a["data"], a["log_time"])
        w.finish()
    return failing(into)


def images_and_sound(recordings: str, session: str, work: str) -> None:
    """The tests of F8. `session` is the file without images, for comparison."""
    full, path, bad = (os.path.join(work, name) for name in ("f8", "f8.mcap", "f8-bad.mcap"))
    made = with_contents(recordings, full)
    record, notes = make_file(full, path)
    _, streams, _, _ = fuse.fuse(full)
    _, plain, _, _ = fuse.fuse(recordings)
    entries = {e["name"]: e for e in record["streams"]}
    f = mcap_min.read(path)
    channels = {ch["topic"]: cid for cid, ch in f["channels"].items()}

    # The round trip. For each stream: the number of the field with the content,
    # and what the other fields contain. The time is always field 1.
    fields = {"hand_left/image": (2, {3: b"png", 4: b"hand_left/image"}),
              "head/image/right": (2, {3: b"jpeg", 4: b"head/image/right"}),
              "head/image/left": (3, {2: b"head/image/left", 4: b"h264"}),
              "hand_left/sound": (2, {3: b"pcm-s16", 4: 1600, 5: 2})}
    wrong = []
    for name, pieces in made.items():
        rows, messages = ([m[1:] for m in f["messages"] if m[0] == channels[topic]]
                          for topic in (f"/{name}", f"/{name}/data"))
        if not len(pieces) == len(rows) == len(messages):
            wrong.append(f"{name}: {len(pieces)} contents, {len(rows)} rows, {len(messages)} messages")
        for piece, (*place, row), (*same_place, data) in zip(pieces, rows, messages):
            number, others = fields[name]
            time = [(n, v) for n, v in ((1, place[1] // 10**9), (2, place[1] % 10**9)) if v]
            got = decode_raw(data)
            if (place != same_place or place[0] != json.loads(bytes(row))["seq"] or decode_raw(got[0][1]) != time
                    or got != sorted({**others, 1: got[0][1], number: piece}.items())):
                wrong.append(f"{name} seq {place[0]}")
    same = all(rows_of(streams, e["name"])[1] == rows
               and dict(entries[e["name"]], encoding=None, changes=None) == dict(e, encoding=None, changes=None)
               for e, rows, *_ in plain)
    passed = [sum(line.startswith("PASS") for line in check_session.check(p).lines) for p in (session, path)]
    report(not wrong and same and record["complete"] and not notes and not failing(path)
           and passed[1] == passed[0] + 1 and not any("data" in e for e in record["streams"])
           and not any("data_at" in r or "data_bytes" in r for r in rows_of(streams, "hand_left/sound")[1]),
           f"F8  images, sound, and random bytes in place of video: all {sum(map(len, made.values()))} "
           "contents are read back byte for byte, each with the number and the time of its row, the rows are "
           "unchanged, and the file passes the check",
           "; ".join(wrong[:5] + failing(path)) or f"checks passed: {passed}, notes: {notes}, same rows: {same}")
    found = {name: as_proto(data) for name, encoding, data in f["schemas"].values() if encoding == "protobuf"}
    time, *others = PUBLIC.items()
    want = {path[:-6].replace("/", "."): [time, (path, text)] for path, text in others}
    report(found == want, "     a second reader of protobuf turns the schema records back into the public "
           "definitions", json.dumps(found))

    # A data file that cannot be used.
    got = []
    for why in ("is missing", "has another SHA-256 than its list says", "is not in the list of files"):
        folder = os.path.join(work, "f8 " + why)
        shutil.copytree(full, folder)
        target, listing = (os.path.join(folder, "hand_left", name) for name in ("image.bin", "files.json"))
        if why == "is missing":
            os.remove(target)
        elif why.startswith("has"):
            with open(target, "r+b") as fh:
                fh.write(b"X")
        else:
            with open(listing) as fh:
                doc = json.load(fh)
            doc["files"] = [entry for entry in doc["files"] if entry["name"] != "image.bin"]
            with open(listing, "w") as fh:
                json.dump(doc, fh)
        record, notes = make_file(folder, bad)
        topics = {ch["topic"] for ch in mcap_min.read(bad)["channels"].values()}
        now, before = (rows_of(which, "hand_left/image")[1] for which in (fuse.fuse(folder)[1], plain))
        got.append(record["missing"] == [{"device": "hand_left", "what": "image.bin", "why": why}]
                   and record["complete"] is False and len(notes) == 1 and not failing(bad)
                   and now == before and set(channels) - topics == {"/hand_left/image/data"})
    report(got == [True] * 3, "     a data file that is missing, changed or not listed: the rows are written "
           "without a /data channel, the file is named as missing, and the session is not complete", f"{got}")

    # Faults in the recording.
    def rows_with(n, file="image.jsonl", **change):
        def new(data):
            rows = fuse.read_lines(data)
            rows[n].update({key: rows[n][key] + by if by else None for key, by in change.items()})
            return make_sample.lines(rows)
        return file, new

    def entry_with(name, **change):
        def new(data):
            doc = json.loads(data)
            next(s for s in doc["streams"] if s["name"] == name).update(change)
            return make_sample.pretty(doc)
        return "recording.json", new

    said = []
    for n, ((name, change), words) in enumerate([
            (rows_with(-1, data_bytes=1), ["hand_left/image, seq 50 of run 2:", "image.bin has"]),
            (rows_with(17, data_at=-1), ["hand_left/image, seq 17 of run 0:", "content of seq 16 of run 0"]),
            (rows_with(17, data_at=None), ["hand_left/image, seq 17 of run 0:"]),
            (entry_with("hand_left/image", encoding="webp"), ["hand_left/image:", "webp"]),
            (entry_with("hand_left/sound", channels=0), ["hand_left/sound:", "channels"]),
            (rows_with(9, "sound.jsonl", data_bytes=-1), ["hand_left/sound, seq 9 of run 0:", "whole number of samples"])]):
        folder = with_changed_file(full, os.path.join(work, f"f8-fault-{n}"), "hand_left", name, change)
        try:
            fuse.fuse(folder)
            said.append("a session was made")
        except fuse.CannotFuse as err:
            said += [] if all(word in str(err) for word in words) else [str(err)]
    report(not said, "     a content that ends 1 byte after the end of its data file, one that shares 1 byte with its "
           "neighbour, one without a place, an unknown encoding, sound without its channels, sound that ends in "
           "the middle of a sample: no session file is written, "
           "and the program names the stream, and also the seq if the fault concerns one row", "; ".join(said))

    # What the checker detects. Each fault is introduced into the finished file.
    image, sound = entries["hand_left/image"], entries["hand_left/sound"]
    piece = made["hand_left/image"][100]
    cid = channels["/hand_left/image/data"]
    ids = {name: sid for sid, (name, _encoding, _data) in f["schemas"].items()}

    def at_100(new, cid=cid):
        """Replaces the message of row 100 with new(message)."""
        def change(f):
            k = [k for k, m in enumerate(f["messages"]) if m[0] == cid][100]
            f["messages"][k:k + 1] = new(*f["messages"][k])
        return change

    def says(entry, content, later=0):
        return lambda c, seq, t, p, data: [(c, seq, t, p, payload.message(entry, t + later, content))]

    def channel(**new):
        return lambda f: f["channels"][cid].update(new)

    def schema(name, *more):
        return lambda f: f["schemas"].update({ids[name]: (name, *more)})

    def twice(f):
        """Adds the whole /data channel again, as another channel with the same topic."""
        new = max(f["channels"]) + 1
        f["channels"][new] = f["channels"][cid]
        f["messages"] = [n for m in f["messages"] for n in ([m, (new, *m[1:])] if m[0] == cid else [m])]

    for what, faults in [
            ("a missing message, a wrong time inside a message, a schema that does not fit the encoding, and a "
             "/data channel without a stream", [
                 (at_100(lambda *m: []), "875 messages for 876 rows"),
                 (at_100(says(image, piece, later=1)), "seq 103: its timestamp is"),
                 (channel(schema_id=ids["foxglove.CompressedVideo"]),
                  "foxglove.CompressedVideo does not fit the encoding png"),
                 (channel(topic="/hand_right/image/data"), "there is no such stream")]),
            ("another number or time than the row has, an empty content, a JPEG among PNG images, another "
             "format, sample rate or number of channels than the stream names, sound that ends in the middle of "
             "a sample, a message cut short, a schema "
             "record that does not describe its schema, another message encoding, and two channels with the "
             "same topic", [
                 (at_100(lambda c, seq, t, p, data: [(c, seq + 1, t, p, data)]), "not the sequence number"),
                 (at_100(lambda c, seq, t, p, data: [(c, seq, t + 1, p, payload.message(image, t + 1, piece))]),
                  "not the sequence number and the times of its row"),
                 (at_100(says(image, b"")), "it is empty"),
                 (at_100(says(image, jpeg(1))), "it does not begin as png does"),
                 (at_100(says(dict(image, encoding="jpeg"), piece)), "its format is jpeg, and not png"),
                 (at_100(says(dict(sound, sample_rate_hz=800, channels=1), made["hand_left/sound"][100]),
                         channels["/hand_left/sound/data"]),
                  "its sample_rate is 800, and not 1600 and its number_of_channels is 1, and not 2"),
                 (at_100(says(sound, made["hand_left/sound"][100][:-1]), channels["/hand_left/sound/data"]),
                  "its bytes are not a whole number of samples"),
                 (at_100(lambda c, seq, t, p, data: [(c, seq, t, p, data[:-1])]), "it is not a complete protobuf"),
                 (schema("foxglove.CompressedVideo", "protobuf", b""), "its schema record does not describe"),
                 (schema("foxglove.RawAudio", "jsonschema", payload.description("foxglove.RawAudio")),
                  "its schema record does not describe"),
                 (channel(message_encoding="json"), "its schema record does not describe"),
                 (twice, "it has more than one channel")])]:
        missed = []
        for change, words in faults:
            got = rewritten(path, bad, change)
            if len(got) != 1 or not got[0].startswith("every /data channel") or words not in got[0]:
                missed.append(f"{words}: {got}")
        report(not missed and rewritten(path, bad, lambda f: None) == [], "     the checker notices " + what,
               "; ".join(missed))

    def another_encoding(*more):
        """For the images, the record states an encoding that the checker does not know."""
        def change(f):
            entry = f["attachments"]["session.json"]
            record = json.loads(entry["data"])
            next(e for e in record["streams"] if e["name"] == "hand_left/image")["encoding"] = "webp"
            entry["data"] = json.dumps(record).encode()
            for one in more:
                one(f)
        return change

    passes = rewritten(path, bad, another_encoding())
    says_so = any("does not know the encoding: hand_left/image (webp)" in line for line in check_session.check(bad).lines)
    short = rewritten(path, bad, another_encoding(at_100(lambda *m: [])))
    report(not passes and says_so and len(short) == 1 and "875 messages for 876 rows" in short[0],
           "     an encoding that the checker does not know: it states that it did not read these contents, and it "
           "still detects a missing one", f"{passes} {says_so} {short}")

    def swap(record, streams):
        contents = next(s[4] for s in streams if s[0]["name"] == "hand_left/image")
        contents[100], contents[101] = contents[101], contents[100]

    # The list of files (D1) has the SHA-256 of the whole data file. If that file consists
    # of the contents in the order of the rows and nothing else, a checker could join them
    # and compare. This one does not, because the converter does not require that order.
    make_file(full, bad, swap)
    there = [decode_raw(m[4])[1][1] for m in mcap_min.read(bad)["messages"] if m[0] == cid][100:102]
    report(there == [made["hand_left/image"][101], piece] and not failing(bad),
           "     two images that changed places are NOT detected, and the file passes: only the order in the "
           "two channels shows which content belongs to which row")


def main() -> int:
    work = tempfile.mkdtemp()
    try:
        quiet(make_sample.main, ["", work])
        recordings = os.path.join(work, "device-recordings")
        session = os.path.join(work, "session.mcap")

        # T7, without the lock.
        record, notes = make_file(recordings, session)
        rep = check_session.check(session, os.path.join(work, "truth.json"))
        report(rep.failed == 0 and record["complete"] and not notes,
               "T7  recordings -> session file -> all checks, and the promise against the truth "
               f"({sum(1 for l in rep.lines if l.startswith('PASS'))} checks)",
               "; ".join(l for l in rep.lines if l.startswith("FAIL")))

        shipped = os.path.join(HERE, "sample")
        if os.path.isdir(shipped):
            report(same_tree(recordings, os.path.join(shipped, "device-recordings"))
                   and sha(session) == sha(os.path.join(shipped, "sample-session.mcap"))
                   and sha(os.path.join(work, "truth.json")) == sha(os.path.join(shipped, "truth.json")),
                   "     the sample in this package is byte for byte what the programs write")

        # T8: a missing device.
        less = os.path.join(work, "t8")
        shutil.copytree(recordings, less)
        shutil.rmtree(os.path.join(less, "hand_left"))
        record, notes = make_file(less, os.path.join(work, "t8.mcap"))
        report(record["complete"] is False
               and record["missing"] == [{"device": "hand_left", "what": "the whole recording"}]
               and not failing(os.path.join(work, "t8.mcap")),
               "T8  a missing device: complete is false, and the device is named",
               json.dumps(record["missing"]))

        # T8, second half: the leader's recording is missing.
        headless = os.path.join(work, "t8-leader")
        shutil.copytree(recordings, headless)
        shutil.rmtree(os.path.join(headless, "head"))
        try:
            make_file(headless, os.path.join(work, "t8-leader.mcap"))
            said = "a session file was made"
        except fuse.CannotFuse as err:
            said = str(err)
        report("leader" in said and "found 0" in said
               and not os.path.exists(os.path.join(work, "t8-leader.mcap")),
               "     the leader's recording is missing: no session file is written, and the program states the reason",
               said)

        # T9: a changed byte.
        changed = os.path.join(work, "t9")
        shutil.copytree(recordings, changed)
        target = os.path.join(changed, "head", "motion.jsonl")
        with open(target, "r+b") as fh:
            fh.seek(1000)
            byte = fh.read(1)
            fh.seek(1000)
            fh.write(bytes([byte[0] ^ 1]))
        record, notes = make_file(changed, os.path.join(work, "t9.mcap"))
        report(record["complete"] is False
               and [m["what"] for m in record["missing"]] == ["motion.jsonl"]
               and "head/motion" not in [s["name"] for s in record["streams"]]
               and any("not used" in n for n in notes)
               and not failing(os.path.join(work, "t9.mcap")),
               "T9  a changed byte: the file is reported and not used, and the session is not complete",
               json.dumps(record["missing"]))

        # T11: the hole.
        record, _ = make_file(recordings, session)
        entry = next(s for s in record["streams"] if s["name"] == "hand_left/image")
        rows = [r[0] for r in check_session.Session(session).rows["hand_left/image"]]
        jumps = [(a["seq"], b["seq"]) for a, b in zip(rows, rows[1:])
                 if a["clock_run"] == b["clock_run"] and b["seq"] != a["seq"] + 1]
        report(entry["lost"] == 3 and len(jumps) == 1 and jumps[0][1] - jumps[0][0] == 4,
               "T11 a hole: seq skips three values, and the record counts three lost rows",
               f"lost {entry['lost']}, jumps {jumps}")

        # T12: timing without the other streams.
        _, text = quiet(check_session.timing, session)
        report("run 0" in text and "run 2" in text and "unknown" in text,
               "T12 timing from the session record and the logs of exchanges alone")

        # S12: the rule, and its purpose.
        wrong_cases = confirmation_cases()
        report(not wrong_cases, "S12 the rule for confirmed exchanges, on fifteen small cases", wrong_cases)
        truth_file = os.path.join(work, "truth.json")
        good = against_truth(recordings, truth_file, careless_pairing=False)
        wrong, unknown = without_signs(lambda: against_truth(recordings, truth_file, careless_pairing=True))
        report(good[0] == 0 and wrong > 0,
               f"S12 a converter that accepted the forged answer, and that did not apply rule S21, would give {wrong} "
               f"rows of the sample an error larger than their gap (this converter: {good[0]})",
               "the sample cannot tell the two apart")
        found = against_truth(recordings, truth_file, careless_pairing=True)
        report(found[0] == 0 and found[1] > unknown,
               f"S21 the forged answer contradicts the true ones. With rule S21, therefore, even that converter writes no "
               f"row with an error larger than its gap: it marks {found[1]} rows as unknown", f"{found}")

        # S21: signs of a fault.
        wrong_cases = fast_against_plain(20_000)
        report(not wrong_cases, "S21 the fast form of the arithmetic gives the same rows as the plain one, on the "
               "vectors and on 20 000 random cases", wrong_cases)
        rows = [(n, 1000 * n, 100) for n in range(50)]
        report(fall_back(rows) is None and fall_back(rows[:20] + [(20, 18_800, 100)] + rows[21:]) is None
               and fall_back(rows[:20] + [(20, 18_799, 100)] + rows[21:]) == (20, 1)
               and fall_back(list(reversed(rows))) is None,
               "     a device time may be earlier than the one before by the sum of the two own figures, and not by 1 ns more")
        near = [Exchange(0, 1000, 1000, 100), Exchange(10_000, 11_000, 11_000, 10_100)]
        report(contradiction(0, near) is None
               and contradiction(0, near + [Exchange(20_000, 20_895, 20_895, 20_100)]) == (0, 1)
               and contradiction(0, near + [Exchange(20_000, 20_896, 20_896, 20_100)]) is None,
               "     the intervals of two exchanges may have a single point in common, and may not be 1 ns apart")
        log = os.path.join(recordings, "hand_left", "motion.jsonl")
        with open(log) as fh:
            motion = [r for r in (json.loads(line) for line in fh if line.strip()) if r.get("clock_run", 0) == 0]
        middle = motion[len(motion) // 5]["device_ns"]
        for by_ms, sign in ((5, "exchanges contradict each other"), (500, "device time falls back")):
            back = set_back(recordings, os.path.join(work, f"s21-{by_ms}"), "hand_left", middle, by_ms * 1_000_000)
            record, _ = make_file(back, os.path.join(work, "s21.mcap"))
            _, rows_now, _, _ = fuse.fuse(back)
            marks = [(r.get("clock_run", 0), r["mark"]) for e, rs, _, _ in rows_now
                     if e["device"] == "hand_left" and e["kind"] != "sync" for r in rs]
            entry = next(d for d in record["devices"] if d["id"] == "hand_left")
            report([(d["clock_run"], d["sign"]) for d in entry.get("doubtful", [])] == [(0, sign)]
                   and all(m == "unknown" for run, m in marks if run == 0)
                   and any(m == "inside" for run, m in marks if run == 1)
                   and not failing(os.path.join(work, "s21.mcap")),
                   f"     a follower's clock is set back by {by_ms} ms: {sign}. Every row of that run is unknown, "
                   "the next run is unchanged, and the file passes the check",
                   json.dumps(entry.get("doubtful")) + "; ".join(failing(os.path.join(work, "s21.mcap"))))
            without_signs(lambda: make_file(back, os.path.join(work, "s21-old.mcap")))
            got = failing(os.path.join(work, "s21-old.mcap"))
            report(any("S21" in g and "record names" in g for g in got),
                   "     the checker detects a file whose converter did not look for signs of a fault", "; ".join(got) or "it passed")
        head = set_back(recordings, os.path.join(work, "s21-head"), "head", 10**9 * 10 + min(
            json.loads(line)["device_ns"] for line in open(os.path.join(recordings, "head", "motion.jsonl"))), 500_000_000)
        make_file(head, os.path.join(work, "s21.mcap"))
        _, rows_now, _, _ = fuse.fuse(head)
        report(all(r["mark"] == "unknown" for e, rs, _, _ in rows_now if e["kind"] != "sync" for r in rs)
               and not failing(os.path.join(work, "s21.mcap")),
               "     the leader's clock is set back: the session has no timeline, every row of every device is "
               "unknown, and the file passes the check", "; ".join(failing(os.path.join(work, "s21.mcap"))))

        # A leader whose clock began anew, and that continued under the same session name.
        def second_run(data):
            rows = [json.loads(line) for line in data.decode().split("\n") if line]
            for row in rows[len(rows) // 2:]:
                row["clock_run"] = 1
                row["device_ns"] -= rows[0]["device_ns"]
            return make_sample.lines(rows)

        again = with_changed_file(recordings, os.path.join(work, "s21-run"), "head", "motion.jsonl", second_run)
        record, _ = make_file(again, os.path.join(work, "s21.mcap"))
        _, rows_now, _, _ = fuse.fuse(again)
        signs = [(d["clock_run"], d["sign"], d["stream"]) for e in record["devices"] for d in e.get("doubtful", [])]
        report(signs == [(1, "the leader's clock began anew", "head/motion")]
               and all(r["mark"] == "unknown" for e, rs, _, _ in rows_now if e["kind"] != "sync" for r in rs)
               and not failing(os.path.join(work, "s21.mcap")),
               "     the leader's clock begins anew inside the session: this is a sign of a fault too, every row of every device is "
               "unknown, and the file passes the check", "; ".join(map(str, signs + failing(os.path.join(work, "s21.mcap")))))

        # A file that the description names and the list does not.
        got = []
        for name in ("motion.jsonl", "image.jsonl"):
            unlisted = os.path.join(work, "unlisted " + name)
            shutil.copytree(recordings, unlisted)
            listing = os.path.join(unlisted, "hand_left", "files.json")
            with open(listing) as fh:
                doc = json.load(fh)
            doc["files"] = [entry for entry in doc["files"] if entry["name"] != name]
            with open(listing, "w") as fh:
                json.dump(doc, fh)
            record, notes = make_file(unlisted, os.path.join(work, "unlisted.mcap"))
            got.append(record["complete"] is False and len(notes) == 1 and not failing(os.path.join(work, "unlisted.mcap"))
                       and record["missing"] == [{"device": "hand_left", "what": name, "why": "is not in the list of files"}])
        report(got == [True, True], "D1  the rows of a stream lie in a file that is not on the list: it is named as missing, "
               "and the session is not complete", f"{got}")

        # The lock. The list covers the encrypted files, and the converter reads the decrypted ones beside them.
        opened = locked(recordings, os.path.join(work, "locked"))
        record, notes = make_file(opened, os.path.join(work, "locked.mcap"))
        _, plain, _, _ = fuse.fuse(recordings)
        _, now, _, _ = fuse.fuse(opened)
        report(record["lock"] == {"state": "on", "format": fuse.AGE, "recipients": ["age1pq1" + "q" * 100],
                                  "recipient_kinds": ["mlkem768x25519"], "post_quantum": True,
                                  "on_for_whole_session": True, "readable": []}
               and record["complete"] and not notes and [s[:3] for s in now] == [s[:3] for s in plain]
               and not failing(os.path.join(work, "locked.mcap")),
               "L6  recordings with the lock on, decrypted beside the encrypted files: the same rows as without the lock, "
               "the record states for whom they were encrypted, and the file passes the check",
               "; ".join(notes[:3] + failing(os.path.join(work, "locked.mcap"))))
        closed = locked(recordings, os.path.join(work, "closed"), open_it=False)
        record, notes = make_file(closed, os.path.join(work, "closed.mcap"))
        whys = {m["why"] for m in record["missing"]}
        with open(os.path.join(opened, "head", "motion.jsonl"), "ab") as fh:
            fh.write(b"\n")
        longer, _ = make_file(opened, os.path.join(work, "longer.mcap"))
        report(whys == {"is encrypted, and no decrypted copy lies beside it"} and not record["complete"]
               and len(record["missing"]) == len(notes) == 5 and [s["kind"] for s in record["streams"]] == ["sync", "sync"]
               and longer["missing"] == [{"device": "head", "what": "motion.jsonl.age",
                                          "why": "does not match the length of the decrypted copy beside it"}],
               "     without the decrypted files, or with one that is 1 byte too long: each is named as missing, and the "
               "session is not complete", f"{record['missing']} {longer['missing']}")

        def no_names(record, streams):
            record["lock"] = {"state": "on", "format": fuse.AGE, "recipients": ["age1..."], "recipient_kinds": ["X25519"],
                              "post_quantum": True, "on_for_whole_session": True, "readable": []}

        make_file(recordings, os.path.join(work, "bad.mcap"), no_names)
        got = failing(os.path.join(work, "bad.mcap"))
        report(len(got) == 1 and "not named in full" in got[0] and "does not fit the kinds" in got[0],
               "     the checker detects a recipient that is not named in full (L7), and a lock that is called post-quantum "
               "and is not (L4)", "; ".join(got))

        # The checker must detect these faults.
        def bump_gap(record, streams):
            row = next(r for e, rows, _, _ in streams if e["name"] == "hand_left/motion"
                       for r in rows if r["mark"] == "inside")
            row["gap_ns"] -= 1

        def repeat_seq(record, streams):
            rows = next(rows for e, rows, _, _ in streams if e["name"] == "head/motion")
            rows[10]["seq"] = rows[9]["seq"]

        def drop_exchange(record, streams):
            rows = next(rows for e, rows, _, _ in streams if e["name"] == "head/sync")
            del rows[3]

        def one_run(record, streams):
            record["devices"][1]["clock_runs"] = 1

        def one_sided(record, streams):
            entry = next(e for e, _, _, _ in streams if e["name"] == "head/image/right")
            del entry["same_trigger"]

        def no_exposure(record, streams):
            rows = next(rows for e, rows, _, _ in streams if e["name"] == "head/image/left")
            del rows[7]["exposure_ns"]

        bad = os.path.join(work, "bad.mcap")
        make_file(recordings, bad, bump_gap)
        got = failing(bad)
        report(len(got) == 1 and "computed again from the logs" in got[0],
               "     the checker detects a gap that is 1 ns too small", "; ".join(got))
        make_file(recordings, bad, repeat_seq)
        got = failing(bad)
        report(any("seq rises" in g for g in got),
               "     the checker detects a seq that repeats", "; ".join(got))
        make_file(recordings, bad, drop_exchange)
        got = failing(bad)
        report(any("computed again from the logs" in g for g in got) and any("exchanges logged" in g for g in got),
               "     the checker detects rows that are based on an exchange the leader's log does not contain",
               "; ".join(got))
        make_file(recordings, bad, one_run)
        got = failing(bad)
        report(len(got) == 1 and "runs" in got[0],
               "     the checker detects a wrong count of runs", "; ".join(got))
        make_file(recordings, bad, one_sided)
        got = failing(bad)
        report(len(got) == 1 and "share a trigger" in got[0],
               "     the checker detects a stream that names a partner which does not name this stream (F5)",
               "; ".join(got))
        make_file(recordings, bad, no_exposure)
        got = failing(bad)
        report(len(got) == 1 and "carries its exposure" in got[0],
               "     the checker detects an image row without its exposure (S5)", "; ".join(got))

        # F6: a calibration that is missing, that lacks something, or that cannot fit the recording.
        def calibration_says(source, device, change) -> str:
            """What the checker reports about the session file after one change to a calibration."""
            record, streams, attachments, _ = fuse.fuse(source)
            name = f"calibration/{device}.json"
            cal = json.loads(dict(attachments)[name])
            kept = change(cal)
            fuse.write_session_file(bad, record, streams, [(n, make_sample.pretty(cal) if n == name else data)
                                                           for n, data in attachments if n != name or kept is not False])
            return "; ".join(failing(bad))

        def value(cal, stream, what):
            return next(v for v in cal["values"] if (v["stream"], v["what"]) == (stream, what))

        def without(cal, stream, what):
            cal["values"].remove(value(cal, stream, what))

        images = os.path.join(work, "f6-images")
        with_contents(recordings, images)
        got = {what: calibration_says(source, device, change) for what, source, device, change in (
            ("no calibration", recordings, "head", lambda c: False),
            ("was made for the unit EX-000124, and this device is EX-000123", recordings, "head", lambda c: c.update(serial="EX-000124")),
            ("head/image/right: distortion missing", recordings, "head", lambda c: without(c, "head/image/right", "distortion")),
            ("rational_polynomial has 8 parameters", recordings, "head",
             lambda c: value(c, "head/image/left", "distortion_model").update(value="rational_polynomial")),
            ("translation and rotation belong together", recordings, "hand_left", lambda c: without(c, "hand_left/motion", "rotation")),
            ("hand_left/motion: no position relative to hand_left/image is stated", recordings, "hand_left",
             lambda c: c.update(values=[v for v in c["values"] if "relative_to" not in v])),
            ("a value is null if its source is unknown", recordings, "hand_left",
             lambda c: value(c, "hand_left/image", "focal_length").update(source="unknown")),
            ("it needs 2 numbers in px", recordings, "hand_left", lambda c: value(c, "hand_left/image", "focal_length").update(unit="mm")),
            ("does not state how it was made", recordings, "head", lambda c: c.pop("method")),
            ("the calibration has no date", recordings, "head", lambda c: c.update(date="2026-13-40")),
            ("both numbers have to be above 0", recordings, "head", lambda c: value(c, "head/image/left", "focal_length").update(value=[-1462.8, 1463.1])),
            ("it has no unit", recordings, "hand_left", lambda c: value(c, "hand_left/image", "distortion").update(unit="px")),
            ("no reprojection_error states how well they fit", recordings, "head", lambda c: without(c, "head/image/left", "reprojection_error")),
            ("all of them need the same reference", recordings, "head",
             lambda c: [value(c, "head/motion", w).update(relative_to="head/image/right") for w in ("translation", "rotation")]),
            ("are for images of 1280 x 800 pixels, and stored images have 4 x 4", images, "hand_left",
             lambda c: value(c, "hand_left/image", "image_size").update(value=[1280, 800])),
            ("are for images of 1920 x 1200 pixels, and stored images have 8 x 8", images, "head",
             lambda c: value(c, "head/image/right", "image_size").update(value=[1920, 1200])))}
        missed = [f"{what}: {said or 'it passed'}" for what, said in got.items() if what not in said or said.count("(F6)") != 1 or ") - " in said]
        make_file(images, bad)
        report(not missed and not failing(bad),
               f"F6  the checker detects {len(got)} faults in a calibration: none exists, it belongs to another unit, a value "
               "is missing or cannot fit, positions have two references, or the stored images have another size", "; ".join(missed + failing(bad)))

        with open(session, "rb") as fh:
            data = bytearray(fh.read())
        data[len(data) // 2] ^= 1
        with open(bad, "wb") as fh:
            fh.write(data)
        got = failing(bad)
        report(bool(got), "     the checker detects one changed bit in the session file",
               "it passed")

        # S3: a stream whose instant is "arrival" or "packet".
        _, plain_streams, _, _ = fuse.fuse(recordings)

        def relabel(data):
            doc = json.loads(data)
            for st in doc["streams"]:
                if st["name"] == "hand_left/motion":
                    st["instant"] = "arrival"
            return (json.dumps(doc, indent=2) + "\n").encode()

        arrival = with_changed_file(recordings, os.path.join(work, "s3"), "hand_left",
                                    "recording.json", relabel)
        record, notes = make_file(arrival, os.path.join(work, "s3.mcap"))
        _, s3_streams, _, _ = fuse.fuse(arrival)
        _, got_rows, _ = rows_of(s3_streams, "hand_left/motion")
        others_same = all(rows_of(s3_streams, n)[1] == rows_of(plain_streams, n)[1]
                          for n in ("hand_left/image", "head/motion"))
        report(len(got_rows) == 2930
               and all(r["mark"] == "unknown" and r["leader_ns"] is None and r["gap_ns"] is None
                       for r in got_rows)
               and others_same and record["complete"]
               and not failing(os.path.join(work, "s3.mcap")),
               "S3  a stream with the instant \"arrival\": all 2930 rows are unknown, the other "
               "streams are unchanged, and the file passes the check",
               "; ".join(failing(os.path.join(work, "s3.mcap"))))

        def only_the_label(record, streams):
            # What a converter writes that does not apply rule S3: the rows are
            # computed as usual, and the stream states "arrival".
            rows_of(streams, "hand_left/motion")[0]["instant"] = "arrival"

        make_file(recordings, bad, only_the_label)
        got = failing(bad)
        report(len(got) == 1 and "computed again from the logs" in got[0],
               "     the checker detects rows of such a stream that have a leader time",
               "; ".join(got) or "it passed")

        def relabel_leader(data):
            doc = json.loads(data)
            for st in doc["streams"]:
                if st["name"] == "head/motion":
                    st["instant"] = "packet"
            return (json.dumps(doc, indent=2) + "\n").encode()

        packet = with_changed_file(recordings, os.path.join(work, "s3-leader"), "head",
                                   "recording.json", relabel_leader)
        record, notes = make_file(packet, os.path.join(work, "s3-leader.mcap"))
        _, s3_streams, _, _ = fuse.fuse(packet)
        _, got_rows, _ = rows_of(s3_streams, "head/motion")
        report(len(got_rows) == 3000
               and all(r["mark"] == "unknown" and r["leader_ns"] is None and r["gap_ns"] is None
                       for r in got_rows)
               and all(rows_of(s3_streams, n)[1] == rows_of(plain_streams, n)[1]
                       for n in ("head/image/left", "hand_left/motion"))
               and not failing(os.path.join(work, "s3-leader.mcap")),
               "     the same for a stream of the leader with the instant \"packet\": all 3000 "
               "rows are unknown, and the file passes the check",
               "; ".join(failing(os.path.join(work, "s3-leader.mcap"))))

        # S6: a filled-in row without an own figure.
        def fill_one(data):
            rows = [json.loads(line) for line in data.decode().split("\n") if line]
            rows[1200]["filled"] = True
            rows[1200]["own_ns"] = None
            return "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows).encode()

        filled = with_changed_file(recordings, os.path.join(work, "s6"), "hand_left",
                                   "motion.jsonl", fill_one)
        record, notes = make_file(filled, os.path.join(work, "s6.mcap"))
        _, s6_streams, _, _ = fuse.fuse(filled)
        _, got_rows, _ = rows_of(s6_streams, "hand_left/motion")
        _, plain_rows, _ = rows_of(plain_streams, "hand_left/motion")
        report(plain_rows[1200]["mark"] == "inside"
               and got_rows[1200]["mark"] == "unknown" and got_rows[1200]["leader_ns"] is None
               and got_rows[1200]["filled"] is True and got_rows[1200]["own_ns"] is None
               and got_rows[:1200] == plain_rows[:1200] and got_rows[1201:] == plain_rows[1201:]
               and not failing(os.path.join(work, "s6.mcap")),
               "S6  a filled-in row without an own figure: that row is unknown, its neighbours "
               "are unchanged, and the file passes the check",
               "; ".join(failing(os.path.join(work, "s6.mcap"))))

        def keep_the_time(record, streams):
            row = rows_of(streams, "hand_left/motion")[1][1200]
            row["filled"] = True
            row["own_ns"] = None

        def not_filled(record, streams):
            _, rows, times = rows_of(streams, "hand_left/motion")
            rows[1200].update(own_ns=None, leader_ns=None, gap_ns=None, mark="unknown")
            times[1200] = times[1199]

        make_file(recordings, bad, keep_the_time)
        got = failing(bad)
        make_file(recordings, bad, not_filled)
        got2 = failing(bad)
        report(len(got) == 1 and "computed again from the logs" in got[0]
               and len(got2) == 1 and "filled-in" in got2[0],
               "     the checker detects such a row that has a leader time, and a row without "
               "an own figure that is not marked as filled in",
               "; ".join(got + got2) or "both passed")

        # S18: rows with a finer estimate. The converter of this package never
        # writes one, so they are put into the rows here.
        follower = next(d for d in record["devices"] if d["id"] == "hand_left")
        bar = record["bar_ns"]

        def fine_row(position, own_ns=None):
            """Returns a change that turns row 1200 of hand_left/motion into a
            row with a finer estimate. position states where the estimate lies:
            "lo", "hi", "mid", "below" (1 ns below LO) or "above" (1 ns above HI)."""
            def change(record, streams):
                _, rows, times = rows_of(streams, "hand_left/motion")
                row = rows[1200]
                by_run = fuse.confirm(rows_of(streams, "hand_left/sync")[1],
                                      rows_of(streams, "head/sync")[1], "hand_left")
                own = 30_000 if own_ns is None else own_ns
                if own_ns is not None:
                    row["own_ns"] = own_ns
                lo, hi = interval(row["device_ns"], own, follower["allowance_ppm"],
                                  by_run[row.get("clock_run", 0)])
                g = {"lo": lo, "hi": hi, "mid": (lo + hi) // 2 + 7, "below": lo - 1,
                     "above": hi + 1}[position]
                row["estimate"] = "fine"
                row["leader_ns"] = row["device_ns"] + g
                row["gap_ns"] = max(hi - g, g - lo) + own
                row["mark"] = "inside" if row["gap_ns"] <= bar else "outside"
                times[1200] = max(row["leader_ns"], 0)
            return change

        passed = []
        for position in ("lo", "mid", "hi"):
            make_file(recordings, bad, fine_row(position))
            passed.append(failing(bad))
        report(passed == [[], [], []],
               "S18 a row with a finer estimate at the lower end of the interval, between the two "
               "ends and at the upper end passes the check",
               "; ".join(f for got in passed for f in got))
        def unknown_and_fine(record, streams):
            next(r for r in rows_of(streams, "hand_left/motion")[1]
                 if r["mark"] == "unknown")["estimate"] = "fine"

        refused = []
        for change in (fine_row("below"), fine_row("above"), fine_row("lo", own_ns=2**32),
                       unknown_and_fine):
            make_file(recordings, bad, change)
            refused.append(failing(bad))
        report(all(len(got) == 1 and "computed again from the logs" in got[0] for got in refused),
               "     the checker detects a finer estimate 1 ns below the lower end and 1 ns "
               "above the upper end, such a row with an own figure outside the limits of "
               "S15, and an unknown row that names a finer estimate",
               "; ".join(str(got) for got in refused))

        images_and_sound(recordings, session, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print()
    print("RESULT: all tests pass" if not failed else f"RESULT: {failed} tests failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
