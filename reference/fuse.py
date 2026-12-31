#!/usr/bin/env python3
"""Makes a mutual Fusion session file from device recordings.

    python3 fuse.py DEVICE_RECORDINGS_FOLDER OUT.mcap [BAR_NS]

This is the "converter" of rule F11, for the simple device layout that
make_sample.py writes. It performs these steps, in this order:

  1. Delivery (D1, D2). Each device folder has a list of its files with sizes
     and SHA-256 hashes. A file that does not match its list is reported
     and not used. If the lock was on, the list names encrypted files. Decrypt
     them first, and store each decrypted file beside the encrypted one:
     motion.jsonl beside motion.jsonl.age.
  2. One session (F1). Recordings with another session name are left out.
  3. Who took part (D5). The leader's log of exchanges names the followers.
     A follower without a recording makes the session incomplete.
  4. Confirmed exchanges (S12). An exchange counts only if the follower's log
     and the leader's log each contain its pair of random numbers exactly once,
     neither number occurs in any other row of either log, and the leader's
     row names this follower.
  5. The arithmetic (S15 to S19), with mutual_sync.py, for every row.
     A row of a follower is computed from the exchanges of its own run (S2).
     Two rules come before the arithmetic. A row of a stream whose instant is
     "arrival" or "packet" is marked unknown (S3), and so is a row without an
     own figure (S6). One rule comes after it: a run that shows a sign of a
     fault is not trusted, and every row of it is marked unknown (S21). If it
     is a run of the leader, every row of every device is marked unknown.
  6. Images, video and sound. Each row of such a stream points to its piece
     of one data file, and the pieces go into a second channel beside the rows
     (F8). A row that points to a wrong place is a fault: no file is made.
  7. The session record (F10) and the session file (F8, F9). The session file
     is not encrypted. If the lock was on, encrypt it for the owner before it is
     stored (L11).

This program holds no key, and it neither encrypts nor decrypts. Use a
published program for the age format for that (L1).

Standard library only. BAR_NS is the bar of the session, 1 000 000 if left out.
"""

import hashlib
import json
import mmap
import os
import sys
from typing import Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mcap_min  # noqa: E402
import payload  # noqa: E402
from mutual_sync import NO_LIMIT_INSTANTS, UNKNOWN, Exchange, Run, contradiction, fall_back, leader_row, no_limit  # noqa: E402

STANDARD = "mutual-sync-fusion/0.1"
MADE_BY = "mutual-sync-reference fuse.py 0.1"
LAYOUT = "example-device-recording/1"
AGE = "age-encryption.org/v1"
#: The kinds of recipients that withstand a large quantum computer as well (L3).
POST_QUANTUM = ("mlkem768x25519", "mlkem768p256tag", "mlkem768p256tagv2")


def json_bytes(doc, pretty: bool = False) -> bytes:
    if pretty:
        return (json.dumps(doc, indent=2) + "\n").encode()
    return json.dumps(doc, separators=(",", ":")).encode()


def read_lines(data: bytes) -> List[dict]:
    return [json.loads(line) for line in data.decode().split("\n") if line]


# --- 1. delivery ----------------------------------------------------------------

def read_file(path: str):
    """The bytes of a file. A file that is not JSON can contain hours of video, so
    it is mapped and not read into memory."""
    with open(path, "rb") as fh:
        if path.endswith((".json", ".jsonl")) or not os.fstat(fh.fileno()).st_size:
            return fh.read()
        return mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)


def age_header(data) -> Tuple[Optional[List[str]], int]:
    """The readable head of a file in the age format, version 1 (L1): the kinds of
    its recipients, one entry for each, and the length of the head in bytes. The
    first is None if this is not such a file."""
    lines = bytes(data[:1 << 20]).split(b"\n")
    if lines[0] != AGE.encode():
        return None, 0
    kinds, at = [], len(lines[0]) + 1
    for line in lines[1:-1]:
        at += len(line) + 1
        if line.startswith(b"-> "):
            kinds.append(line.split(b" ")[1].decode("ascii", "replace"))
        elif line.startswith(b"--- "):
            return kinds, at
    return None, 0


def decrypted_bytes(data) -> int:
    """The length of the content of an encrypted file. The head is followed by 16
    bytes, and then by the content in chunks of 65 536 bytes, each with a tag of 16
    bytes."""
    rest = len(data) - age_header(data)[1] - 16
    return rest - 16 * max(1, -(-rest // (65_536 + 16)))


def load_device(folder: str) -> Tuple[Optional[dict], Dict[str, bytes], Dict[str, str], bytes]:
    """Returns (recording.json or None, the good files, the bad files with the
    reason, the list of files as delivered).

    If the lock was on, the list covers the encrypted file. Its content is taken
    from the decrypted file beside it, and is returned under that file's name."""
    listing_path = os.path.join(folder, "files.json")
    if not os.path.isfile(listing_path):
        return None, {}, {"files.json": "is missing"}, b""
    with open(listing_path, "rb") as fh:
        listing_bytes = fh.read()
    good: Dict[str, bytes] = {}
    bad: Dict[str, str] = {}
    for entry in json.loads(listing_bytes)["files"]:
        path = os.path.join(folder, entry["name"])
        if not os.path.isfile(path):
            bad[entry["name"]] = "is missing"
            continue
        data = read_file(path)
        if len(data) != entry["bytes"]:
            bad[entry["name"]] = "has another size than its list says"
        elif hashlib.sha256(data).hexdigest() != entry["sha256"]:
            bad[entry["name"]] = "has another SHA-256 than its list says"
        elif not path.endswith(".age"):
            good[entry["name"]] = data
        elif age_header(data)[0] is None:
            bad[entry["name"]] = "is not a file in the age format, version 1"
        elif not os.path.isfile(path[:-4]):
            bad[entry["name"]] = "is encrypted, and no decrypted copy lies beside it"
        else:
            content = read_file(path[:-4])
            if len(content) != decrypted_bytes(data):
                bad[entry["name"]] = "does not match the length of the decrypted copy beside it"
            else:
                good[entry["name"][:-4]] = content
    recording = json.loads(good["recording.json"]) if "recording.json" in good else None
    for stream in recording["streams"] if recording else []:
        # Without this, a file that is not listed would be lost without a message.
        for name in (stream["file"], stream.get("data")):
            if name and name not in good and name + ".age" not in bad:
                bad.setdefault(name, "is not in the list of files")
    return recording, good, bad, listing_bytes


# --- 4. confirmed exchanges -------------------------------------------------------

def confirm(follower_log: List[dict], leader_log: List[dict],
            follower: str) -> Dict[int, List[Exchange]]:
    """The confirmed exchanges of one follower, by run (rule S12).

    An exchange counts if the follower's log and the leader's log each have
    exactly one row with its pair of random numbers, neither number occurs in
    any other row of either log, and the leader's row names this follower. A
    message may carry its sender's stamps. The other side then logs them too,
    under the same names, and they must be the same in both logs."""
    def places(log):
        """How often each number occurs in a log, in either of the two fields."""
        out: Dict[str, int] = {}
        for row in log:
            for field in ("f_rand", "l_rand"):
                if row.get(field) is not None:
                    out[row[field]] = out.get(row[field], 0) + 1
        return out

    in_follower, in_leader = places(follower_log), places(leader_log)
    theirs = {(row.get("f_rand"), row.get("l_rand")): row for row in leader_log}
    by_run: Dict[int, List[Exchange]] = {}
    for row in follower_log:
        f, l = row.get("f_rand"), row.get("l_rand")
        other = theirs.get((f, l))
        if f is None or l is None or other is None or other.get("follower") != follower:
            continue
        if not (in_follower[f] == in_follower[l] == in_leader[f] == in_leader[l] == 1):
            continue
        stamps = (row.get("f_send"), other.get("l_recv"), other.get("l_send"), row.get("f_recv"))
        if not all(isinstance(v, int) and not isinstance(v, bool) for v in stamps):
            continue
        if any(row.get(k) is not None and other.get(k) is not None and row[k] != other[k]
               for k in ("f_send", "l_recv", "l_send", "f_recv")):
            continue                             # one stamp with two values: one of them is incorrect
        by_run.setdefault(row.get("clock_run", 0), []).append(Exchange(*stamps))
    return by_run


# --- 5. rows -------------------------------------------------------------------------

def lost_rows(rows: List[dict]) -> int:
    """The number of rows that the sensor measured and the file does not contain:
    the skipped values of seq, run by run (rule F5)."""
    by_run: Dict[int, List[int]] = {}
    for row in rows:
        by_run.setdefault(row.get("clock_run", 0), []).append(row["seq"])
    return sum(max(seqs) - min(seqs) + 1 - len(seqs) for seqs in by_run.values())


def signs_of_a_fault(streams, by_run: Dict[int, List[Exchange]], allowance: Optional[int]) -> List[dict]:
    """The runs of one device that cannot be trusted, and the sign (rule S21).

    streams is a list of (stream entry, rows). A run is not trusted if the device
    times of a stream fall back in it, or if two of its exchanges contradict each
    other. The leader has no exchanges and no allowance of its own. Its clock is
    the timeline, so it has one run, and a second one is a sign too."""
    out = {}
    for stream, rows in streams if allowance is None else []:
        for row in rows:
            run = row.get("clock_run", 0)
            if run and run not in out:
                out[run] = {"clock_run": run, "sign": "the leader's clock began anew", "stream": stream["name"],
                            "seq": row["seq"]}
    for stream, rows in streams:
        if stream["kind"] == "sync" or stream.get("instant") in NO_LIMIT_INSTANTS:
            continue
        runs: Dict[int, list] = {}
        for row in rows:
            own = row.get("own_ns", stream.get("own_ns"))
            if own is not None:
                runs.setdefault(row.get("clock_run", 0), []).append((row["seq"], row["device_ns"], own))
        for run, triples in runs.items():
            hit = fall_back(triples)
            if hit and run not in out:
                out[run] = {"clock_run": run, "sign": "device time falls back", "stream": stream["name"],
                            "seq": hit[0], "by_ns": hit[1]}
    for run, exchanges in by_run.items():
        hit = contradiction(allowance, exchanges)
        if hit and run not in out:
            out[run] = {"clock_run": run, "sign": "exchanges contradict each other",
                        "device_ns": hit[0], "by_ns": hit[1]}
    return [out[run] for run in sorted(out)]


def place_row(row: dict, placed: dict) -> dict:
    """The row as the session file carries it (rule F9)."""
    out = {"seq": row["seq"]}
    if "clock_run" in row:
        out["clock_run"] = row["clock_run"]
    out["device_ns"] = row["device_ns"]
    out["leader_ns"] = placed["leader_ns"]
    out["gap_ns"] = placed["gap_ns"]
    out["mark"] = placed["mark"]
    if placed.get("estimate") == "fine":
        out["estimate"] = "fine"
    for key, value in row.items():
        if key not in out:
            out[key] = value
    return out


def place(role: str, instant: Optional[str], device_ns: int, own_ns: Optional[int], run: Optional[Run],
          bar_ns: int, trusted: bool) -> dict:
    """Leader time, gap and mark of one row: the whole rule, in the order of the standard."""
    if no_limit(instant, own_ns) or not trusted:
        return dict(UNKNOWN)                     # S3, S6, S21
    if role == "leader":
        return leader_row(device_ns, own_ns, bar_ns)
    return run.row(device_ns, own_ns) if run else dict(UNKNOWN)


def message_times(rows: List[dict], times: List[Optional[int]]) -> List[int]:
    """log_time of each row's message (rule F8): its leader time, or 0 if
    that is below 0. A row with no leader time gets the time of the row
    before it, or 0."""
    out, last = [], 0
    for t in times:
        last = last if t is None else max(t, 0)
        out.append(last)
    return out


# --- schemas ---------------------------------------------------------------------------

INTEGER = {"type": "integer"}
OR_NULL = {"type": ["integer", "null"]}
TEXT_OR_NULL = {"type": ["string", "null"]}
THREE = {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3}


def row_schema(kind: str) -> dict:
    properties = {"seq": INTEGER, "clock_run": INTEGER, "device_ns": INTEGER, "leader_ns": OR_NULL,
                  "gap_ns": OR_NULL, "mark": {"enum": ["inside", "outside", "unknown"]},
                  "own_ns": OR_NULL, "filled": {"type": "boolean"}, "estimate": {"enum": ["fine"]}}
    required = ["seq", "device_ns", "leader_ns", "gap_ns", "mark"]
    if kind == "image":
        properties["exposure_ns"] = INTEGER
        required.append("exposure_ns")       # every image row carries it (S5)
    if kind == "motion":
        properties["accel_mps2"] = THREE
        properties["gyro_radps"] = THREE
    return {"title": "mutual_fusion.row." + kind, "type": "object", "properties": properties,
            "required": required}


SYNC_FOLLOWER = {"title": "mutual_fusion.sync.follower", "type": "object",
                 "properties": {"seq": INTEGER, "clock_run": INTEGER, "f_rand": TEXT_OR_NULL,
                                "l_rand": TEXT_OR_NULL, "f_send": OR_NULL, "f_recv": OR_NULL},
                 "required": ["seq", "f_rand", "l_rand", "f_send", "f_recv"]}
SYNC_LEADER = {"title": "mutual_fusion.sync.leader", "type": "object",
               "properties": {"seq": INTEGER, "follower": {"type": "string"},
                              "f_rand": TEXT_OR_NULL, "l_rand": TEXT_OR_NULL,
                              "l_recv": OR_NULL, "l_send": OR_NULL},
               "required": ["seq", "follower", "f_rand", "l_rand", "l_recv", "l_send"]}


# --- the whole job --------------------------------------------------------------------

class CannotFuse(Exception):
    pass


def contents_of(stream: dict, rows: List[dict], data: Optional[bytes]) -> Optional[List[memoryview]]:
    """The images, the video or the sound of a stream: for each row its piece of
    the data file, as a view and not as a copy. None if the file is not usable.
    The two numbers are removed from the rows, because they point into a file that
    does not become part of the session file."""
    places = [(row.pop("data_at", None), row.pop("data_bytes", None)) for row in rows]
    if data is None:
        return None
    name, encoding = stream["name"], stream.get("encoding")
    if encoding not in payload.SCHEMAS:
        raise CannotFuse(f"{name}: {stream['data']} has the encoding {encoding}, and this program "
                         f"knows only {', '.join(payload.SCHEMAS)}")
    if encoding == "pcm-s16" and not all(type(stream.get(k)) is int and 0 < stream[k] < 2**32
                                         for k in ("sample_rate_hz", "channels")):
        raise CannotFuse(f"{name}: a stream of sound needs its sample_rate_hz and its channels")
    taken = []
    for row, (at, size) in zip(rows, places):
        which = f"seq {row['seq']}" + (f" of run {row['clock_run']}" if "clock_run" in row else "")
        if not (type(at) is type(size) is int and 0 <= at <= at + size <= len(data)):
            raise CannotFuse(f"{name}, {which}: its content is stated as {size} bytes from byte {at} on, "
                             f"but {stream['data']} has {len(data)} bytes")
        if encoding == "pcm-s16" and size % (2 * stream["channels"]):
            raise CannotFuse(f"{name}, {which}: {size} bytes are not a whole number of samples, with 2 bytes for "
                             f"each of the {stream['channels']} channels")
        taken.append((at, at + size, which))
    taken.sort()
    for (_, end, one), (at, _, other) in zip(taken, taken[1:]):
        if at < end:
            raise CannotFuse(f"{name}, {other}: its content begins inside the content of {one}")
    return [memoryview(data)[at:at + size] for at, size in places]


def lock_of(recordings: List[dict]) -> dict:
    """The state of the lock in the session record (F10), from the entry `lock` of
    every device's own description. `readable` names files that lie beside an
    encrypted session file. This program writes none."""
    locks = [r.get("lock") or {} for r in recordings]
    on = [lock for lock in locks if lock.get("state") == "on"]
    if not on:
        return {"state": "off"}
    recipients, kinds = (list(dict.fromkeys(x for lock in on for x in lock.get(key) or []))
                         for key in ("recipients", "recipient_kinds"))
    return {"state": "on", "format": AGE, "recipients": recipients, "recipient_kinds": kinds,
            "post_quantum": bool(kinds) and all(k in POST_QUANTUM for k in kinds),
            "on_for_whole_session": all(lock.get("on_for_whole_session") is True for lock in locks),
            "readable": []}


def fuse(folder: str, bar_ns: int = 1_000_000, loaded: Optional[dict] = None):
    """Returns (session record, streams, attachments, notes).

    loaded contains the recordings, if they have already been read: for the name
    of every folder, the return value of load_device.

    streams is a list of (stream entry, rows, message times, schema). A stream
    with a usable data file has a fifth part: its contents, one for each row.
    attachments is a list of (name, bytes). notes are lines for the person who
    runs this."""
    notes: List[str] = []
    devices = dict(loaded or {})
    if loaded is None and os.path.isfile(os.path.join(folder, "recording.json")):
        devices[os.path.basename(os.path.abspath(folder))] = load_device(folder)      # one device that recorded alone
    elif loaded is None:
        for name in sorted(os.listdir(folder)):
            if os.path.isdir(os.path.join(folder, name)):
                devices[name] = load_device(os.path.join(folder, name))

    leaders = [n for n, d in devices.items() if d[0] and d[0]["device"]["role"] == "leader"]
    if len(leaders) != 1:
        why = "".join(f". {n}: {k} {v}" for n, d in devices.items() if d[0] is None for k, v in d[2].items())
        raise CannotFuse(f"exactly one recording of a leader is needed, found {len(leaders)}{why}")
    leader = leaders[0]
    session = devices[leader][0]["session"]
    leader_info = devices[leader][0]["device"]

    missing: List[dict] = []
    part: List[str] = [leader]          # folders of the devices of this session
    for name, (recording, _good, bad, _listing) in devices.items():
        if name == leader:
            continue
        if recording is None:
            notes.append(f"{name}: no usable recording.json ({'; '.join(f'{k} {v}' for k, v in bad.items())})")
            continue
        if recording["session"] != session:
            notes.append(f"{name}: left out, because it belongs to another session (F1)")
            continue
        part.append(name)
    ids = {devices[name][0]["device"]["id"] for name in part}

    # Who took part, according to the leader's own log (D5).
    leader_good = devices[leader][1]
    leader_streams = devices[leader][0]["streams"]
    leader_sync_file = next((s["file"] for s in leader_streams if s["kind"] == "sync"), None)
    leader_log = read_lines(leader_good[leader_sync_file]) if leader_sync_file in leader_good else []
    if leader_sync_file not in leader_good and (leader_sync_file or len(part) > 1):
        notes.append("the leader's log of exchanges is not usable: no exchange can be confirmed")
    for name in sorted({row["follower"] for row in leader_log if row.get("follower")}):
        if name not in ids:
            missing.append({"device": name, "what": "the whole recording"})
            notes.append(f"{name}: the leader exchanged messages with it, but its recording is missing (D5)")
    for name in part:
        for file_name, why in sorted(devices[name][2].items()):
            missing.append({"device": devices[name][0]["device"]["id"], "what": file_name, "why": why})
            notes.append(f"{name}/{file_name} {why}: not used (D2)")

    device_entries, streams, attachments = [], [], []
    leader_trusted = True               # the leader comes first in `part`
    for name in part:
        recording, good, _bad, listing = devices[name]
        info = recording["device"]
        entry = {"id": info["id"], "role": info["role"], "maker": info["maker"],
                 "model": info["model"], "serial": info["serial"], "software": info["software"],
                 "clock_ppm": info["clock_ppm"], "clock_step_ns": info["clock_step_ns"],
                 "clock_runs": 1}
        is_leader = name == leader
        by_run: Dict[int, List[Exchange]] = {}
        allowance = None
        sync_stream = next((s for s in recording["streams"] if s["kind"] == "sync"), None)
        if not is_leader:
            allowance = info["clock_ppm"] + leader_info["clock_ppm"] + 2          # S13
            entry["allowance_ppm"] = allowance
            follower_log = (read_lines(good[sync_stream["file"]])
                            if sync_stream and sync_stream["file"] in good else [])
            by_run = confirm(follower_log, leader_log, info["id"])
            entry["exchanges"] = {"logged": len(follower_log),
                                  "confirmed": sum(len(v) for v in by_run.values())}
        device_entries.append(entry)

        # Signs of a fault (S21). If the leader's clock shows one, the session has no timeline.
        read = [(s, read_lines(good[s["file"]])) for s in recording["streams"] if s["file"] in good]
        doubtful = signs_of_a_fault(read, by_run, allowance)
        if doubtful:
            entry["doubtful"] = doubtful
            for d in doubtful:
                where = f"{d['stream']}, seq {d['seq']}" if "seq" in d else f"device time {d['device_ns']}"
                by = f", by {d['by_ns']} ns more than the figures allow" if "by_ns" in d else ""
                notes.append(f"{name}: run {d['clock_run']} is not trusted (S21): {d['sign']} ({where}{by})")
        if is_leader and doubtful:
            leader_trusted = False
            notes.append("the leader's clock is not trusted: the session has no timeline, and every row is unknown (S21)")
        untrusted = {d["clock_run"] for d in doubtful}
        placer = {run: Run(allowance, bar_ns, ex) for run, ex in by_run.items()}

        last_run = 0
        for stream, rows in read:
            last_run = max([last_run] + [row.get("clock_run", 0) for row in rows])
            contents = None
            if stream["kind"] == "sync":
                if is_leader:
                    times = [row.get("l_recv") for row in rows]
                    schema = SYNC_LEADER
                else:
                    # The leader time of the first stamp, computed as in S16
                    # with an own figure of 0.
                    times = [placer[row.get("clock_run", 0)].row(row["f_send"], 0)["leader_ns"]
                             if isinstance(row.get("f_send"), int) and leader_trusted
                             and row.get("clock_run", 0) in placer
                             and row.get("clock_run", 0) not in untrusted else None for row in rows]
                    schema = SYNC_FOLLOWER
                out_rows = rows
                stream_entry = {"name": stream["name"], "device": info["id"], "kind": "sync",
                                "rows": len(rows)}
            else:
                if stream.get("data"):
                    contents = contents_of(stream, rows, good.get(stream["data"]))
                # The whole rule for a row: the instant of the stream (S3) and a
                # missing own figure (S6) first, then the arithmetic.
                if stream.get("own_ns") is None:
                    notes.append(f"{name}/{stream['name']}: the stream states no own figure (S4), "
                                 "so a row without a figure of its own is unknown")
                placed = [place(info["role"], stream.get("instant"), row["device_ns"],
                                row.get("own_ns", stream.get("own_ns")), placer.get(row.get("clock_run", 0)),
                                bar_ns, leader_trusted and row.get("clock_run", 0) not in untrusted)
                          for row in rows]
                out_rows = [place_row(row, p) for row, p in zip(rows, placed)]
                times = [p["leader_ns"] for p in placed]
                schema = row_schema(stream["kind"])
                stream_entry = {"name": stream["name"], "device": info["id"]}
                stream_entry.update({k: v for k, v in stream.items() if k not in ("name", "file", "data")})
                stream_entry["rows"] = len(rows)
                stream_entry["lost"] = lost_rows(rows)
            parts = (stream_entry, out_rows, message_times(out_rows, times), schema)
            streams.append(parts if contents is None else parts + (contents,))

        entry["clock_runs"] = last_run + 1                      # S2, F10
        if "calibration.json" in good:
            attachments.append((f"calibration/{info['id']}.json", good["calibration.json"]))
        attachments.append((f"files/{info['id']}.json", listing))

    time_of_day = devices[leader][0].get("time_of_day")
    if time_of_day:
        time_of_day = {"leader_ns": time_of_day["device_ns"], "utc_ns": time_of_day["utc_ns"],
                       "unc_ns": time_of_day["unc_ns"], "source": time_of_day["source"]}
    record = {
        "standard": STANDARD,
        "session": session,
        "leader": leader_info["id"],
        "bar_ns": bar_ns,
        "made_by": MADE_BY,
        "devices": device_entries,
        "streams": [s[0] for s in streams],
        "time_of_day": time_of_day or None,
        "lock": lock_of([devices[name][0] for name in part]),
        "complete": not missing,
        "missing": missing,
    }
    return record, streams, attachments, notes


def write_session_file(path: str, record: dict, streams, attachments) -> None:
    """Writes the session file. A row or a content becomes a message only at the
    moment when it is written, so that a long session needs no second copy."""
    places, about = [], []
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        w = mcap_min.Writer(fh, "mutual_fusion", MADE_BY)
        w.metadata("mutual_fusion", {"version": "0.1", "session": record["session"]})
        schema_ids: Dict[str, int] = {}
        for order, (entry, rows, times, schema, *contents) in enumerate(streams):
            title = schema["title"]
            if title not in schema_ids:
                schema_ids[title] = w.schema(title, "jsonschema", json_bytes(schema))
            info = {"device": entry["device"], "kind": entry["kind"]}
            channel, beside = w.channel(schema_ids[title], "/" + entry["name"], "json", info), None
            if contents:
                title = payload.SCHEMAS[entry["encoding"]]
                if title not in schema_ids:
                    schema_ids[title] = w.schema(title, "protobuf", payload.description(title))
                beside = w.channel(schema_ids[title], f"/{entry['name']}/data", "protobuf", info)
            about.append((channel, beside))
            places += [(t, order, index) for index, (t, _row) in enumerate(zip(times, rows))]
        places.sort()
        for t, order, index in places:
            entry, rows, _times, _schema, *contents = streams[order]
            channel, beside = about[order]
            w.message(channel, rows[index]["seq"], t, json_bytes(rows[index]))
            if contents:                         # a content follows directly after its row
                w.message(beside, rows[index]["seq"], t, payload.message(entry, t, contents[0][index]))
        first = next((t for t, _order, _index in places if t), 0)
        w.attachment("session.json", "application/json", json_bytes(record, pretty=True), first)
        for name, data in attachments:
            w.attachment(name, "application/json", data, first)
        w.finish()
    os.replace(tmp, path)


def summary(record: dict, streams) -> List[str]:
    lines = [f"session {record['session']}, leader {record['leader']}, bar {record['bar_ns']} ns"]
    for d in record["devices"]:
        extra = f", {d['clock_runs']} run" + ("" if d["clock_runs"] == 1 else "s")
        if d["role"] == "follower":
            extra += (f", allowance {d['allowance_ppm']} ppm, exchanges logged "
                      f"{d['exchanges']['logged']}, confirmed {d['exchanges']['confirmed']}")
        lines.append(f"  device {d['id']}: {d['role']}{extra}")
    for entry, rows, _times, _schema, *contents in streams:
        if entry["kind"] == "sync":
            lines.append(f"  stream {entry['name']}: {entry['rows']} rows")
            continue
        marks = {"inside": 0, "outside": 0, "unknown": 0}
        largest = 0
        for row in rows:
            marks[row["mark"]] += 1
            if row["gap_ns"] is not None:
                largest = max(largest, row["gap_ns"])
        lines.append(f"  stream {entry['name']}: {entry['rows']} rows, {entry['lost']} lost, "
                     f"inside {marks['inside']}, outside {marks['outside']}, "
                     f"unknown {marks['unknown']}, largest gap {largest} ns"
                     + (f", {sum(map(len, contents[0]))} bytes of {entry['encoding']}" if contents else ""))
    lines.append(f"  complete: {'yes' if record['complete'] else 'NO'}")
    for m in record["missing"]:
        lines.append(f"    missing: {m['device']}, {m['what']}" + (f" ({m['why']})" if "why" in m else ""))
    return lines


def main(argv) -> int:
    if len(argv) not in (3, 4):
        print(__doc__)
        return 2
    bar = int(argv[3]) if len(argv) == 4 else 1_000_000
    try:
        record, streams, attachments, notes = fuse(argv[1], bar)
    except FileNotFoundError as err:
        print(f"no session file: there is no {err.filename}")
        return 1
    except CannotFuse as err:
        print(f"no session file: {err}")
        return 1
    write_session_file(argv[2], record, streams, attachments)
    for line in notes:
        print("note:", line)
    for line in summary(record, streams):
        print(line)
    digest = hashlib.sha256()
    with open(argv[2], "rb") as fh:              # in pieces, because images make it large
        for piece in iter(lambda: fh.read(1 << 20), b""):
            digest.update(piece)
        print(f"written: {os.path.basename(argv[2])}, {fh.tell()} bytes, SHA-256 {digest.hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
