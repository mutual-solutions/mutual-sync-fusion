#!/usr/bin/env python3
"""Checks a mutual Fusion session file against the standard.

    python3 check_session.py SESSION.mcap                 the checks below
    python3 check_session.py SESSION.mcap timing          timing from the logs alone (T12)
    python3 check_session.py SESSION.mcap truth TRUTH     also test the promise (sample only)

What is checked, with the rule it comes from:

    the file opens and its checksums match                        F8
    profile, metadata record, session record                      F8, F10
    every stream has a channel and every channel a stream         F8, F10
    stream names                                                  F2
    the fields of every row, and the mark against the bar         F9, S19, S6
    seq rises and never repeats; rows, lost rows and runs         F5, S2
    message time and sequence number of every message             F8
    the /data channels with images, video or sound, if any        F8
    the state of the lock, and for whom it was on                 F10, L4, L7
    the allowance                                                 S13
    exchanges logged and confirmed                                S12, F10
    signs of a fault, and whether the record names them           S21
    every row computed again from the logs of exchanges           S3, S6, S15 to S18, S21, T7
    a calibration for every device that needs one                 F6
    a list of files for every device                              D1
    complete, or marked as not complete                           D5

It decodes no image, no video and no sound. Of JPEG and PNG images it reads the
size, for the check of the calibration. It works for a file whose lock is off, or
after the file has been decrypted with the owner's private key.

Standard library only. Exit code 0 if every check passes.
"""

import json
import os
import re
import struct
import sys
from typing import Dict, List, Optional

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import calibration  # noqa: E402
import mcap_min  # noqa: E402
import payload  # noqa: E402
from mutual_sync import UNKNOWN, Exchange, Run, contradiction  # noqa: E402
from mutual_sync import row as row_rule  # noqa: E402
from fuse import POST_QUANTUM, confirm, place, signs_of_a_fault  # noqa: E402

KINDS = {"image", "depth", "motion", "sound", "touch", "force", "joint", "pose", "sync", "health", "tag"}
INSTANTS = {"exposure_start", "exposure_mid", "trigger", "sample", "block_start", "arrival", "packet"}
MARKS = {"inside", "outside", "unknown"}
FIRST_BYTES = {"jpeg": b"\xff\xd8\xff", "png": b"\x89PNG\r\n\x1a\n"}
NAME = re.compile(r"^[a-z0-9_]+/[a-z0-9_]+(/[a-z0-9_]+)?$")
RECORD_KEYS = ["standard", "session", "leader", "bar_ns", "made_by", "devices", "streams",
               "time_of_day", "lock", "complete", "missing"]


def whole(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


class Report:
    def __init__(self) -> None:
        self.failed = 0
        self.lines: List[str] = []

    def check(self, ok: bool, what: str, detail: str = "") -> bool:
        if ok:
            self.lines.append(f"PASS  {what}")
        else:
            self.failed += 1
            self.lines.append(f"FAIL  {what}" + (f": {detail}" if detail else ""))
        return ok


class Session:
    """A session file, read into memory."""

    def __init__(self, path: str) -> None:
        self.file = mcap_min.read(path)
        att = self.file["attachments"]
        self.record = json.loads(att["session.json"]["data"]) if "session.json" in att else None
        self.topics = {cid: ch["topic"] for cid, ch in self.file["channels"].items()}
        # A topic that ends in /data is not a stream. It belongs to the stream named in
        # front of /data (F8). contents[channel] = list of (bytes, and the rest as below)
        self.contents: Dict[int, list] = {c: [] for c, t in self.topics.items() if t.endswith("/data")}
        # rows[stream name] = list of (row, sequence, log_time, publish_time)
        self.rows: Dict[str, list] = {t[1:]: [] for c, t in self.topics.items() if c not in self.contents}
        for cid, sequence, log_time, publish_time, data in self.file["messages"]:
            if cid in self.contents:
                self.contents[cid].append((data, sequence, log_time, publish_time))
                continue
            self.rows[self.topics[cid][1:]].append((json.loads(bytes(data)), sequence, log_time, publish_time))

    def device(self, device_id: str) -> Optional[dict]:
        return next((d for d in self.record["devices"] if d["id"] == device_id), None)

    def sync_log(self, device_id: str) -> List[dict]:
        for s in self.record["streams"]:
            if s["kind"] == "sync" and s["device"] == device_id:
                return [r[0] for r in self.rows.get(s["name"], [])]
        return []

    def exchanges(self, follower_id: str) -> Dict[int, List[Exchange]]:
        return confirm(self.sync_log(follower_id), self.sync_log(self.record["leader"]), follower_id)


def expected_times(rows: List[dict], times: List[Optional[int]]) -> List[int]:
    """The message times that rule F8 gives: the leader time, or 0 if that
    is below 0; for a row without one, the time of the row before it."""
    out, last = [], 0
    for t in times:
        last = last if t is None else max(t, 0)
        out.append(last)
    return out


def image_in(stream: dict, data) -> bytes:
    """The image in one message of a /data channel, or nothing if the message cannot be read, which is a matter of F8."""
    try:
        return payload.read(payload.SCHEMAS[stream["encoding"]], data)["data"]
    except (KeyError, ValueError):
        return b""


def content_faults(s: Session, cid: int, stream: Optional[dict]) -> List[str]:
    """The faults of one /data channel (F8). `stream` is the entry of the stream
    named in front of /data, if the session record has one. The field frame_id is
    not examined, because in the public schema it names a coordinate frame. For an
    encoding that this program does not know, only the number, the order and the
    times of the messages are examined: the statement of the maker names the schema."""
    topic, channel, messages = s.topics[cid][1:], s.file["channels"][cid], s.contents[cid]
    if stream is None:
        return [f"{topic}: there is no such stream"]
    if list(s.topics.values()).count(s.topics[cid]) > 1:
        return [f"{topic}: it has more than one channel"]
    encoding, rows = stream.get("encoding"), s.rows.get(stream["name"], [])
    schema, written_in, about = s.file["schemas"].get(channel["schema_id"], ("no schema", "", b""))
    known = encoding in payload.SCHEMAS
    if known and schema != payload.SCHEMAS[encoding]:
        return [f"{topic}: {schema} does not fit the encoding {encoding}"]
    if known and ({written_in, channel["message_encoding"]} != {"protobuf"} or not payload.describes(about, schema)):
        return [f"{topic}: its schema record does not describe {schema} in protobuf"]
    out = [] if len(messages) == len(rows) else [f"{topic}: {len(messages)} messages for {len(rows)} rows"]
    for (data, *place), (_row, *row_place) in zip(messages, rows):
        want = {"timestamp": divmod(place[1], 10**9), "format": encoding,
                "sample_rate": stream.get("sample_rate_hz"), "number_of_channels": stream.get("channels")}
        faults = [] if place == row_place else ["not the sequence number and the times of its row"]
        try:
            got = payload.read(schema, data) if known else {"data": data}
            faults += [f"its {k} is {got[k]}, and not {want[k]}"
                       for k in want if k in got and got[k] != want[k]]
            if not len(got["data"]):
                faults.append("it is empty")
            elif not bytes(got["data"][:8]).startswith(FIRST_BYTES.get(encoding, b"")):
                faults.append(f"it does not begin as {encoding} does")
            elif encoding == "pcm-s16" and len(got["data"]) % (2 * max(1, got["number_of_channels"])):
                faults.append("its bytes are not a whole number of samples")
        except ValueError as err:
            faults.append(str(err))
        if faults:
            out.append(f"{topic} seq {place[0]}: {' and '.join(faults)}")
    return out


def check(path: str, truth_path: Optional[str] = None) -> Report:
    """All checks on one session file. A faulty file never raises an exception:
    a value of the wrong kind ends the checks with one more FAIL."""
    rep = Report()
    try:
        _check(rep, path, truth_path)
    except (TypeError, KeyError, AttributeError, IndexError, ValueError) as err:
        rep.check(False, "every value is of the kind that the standard states",
                  f"the checks stopped at a value they could not use ({type(err).__name__}: {err})")
    return rep


def _check(rep: Report, path: str, truth_path: Optional[str]) -> Report:
    try:
        s = Session(path)
    except (mcap_min.Malformed, OSError, ValueError, KeyError, struct.error) as err:
        rep.check(False, "the file opens as MCAP", str(err))
        return rep
    f = s.file
    rep.check(not f["problems"], "the file opens as MCAP and its checksums match (F8)",
              "; ".join(f["problems"]))
    rep.check(f["profile"] == "mutual_fusion", "the profile is mutual_fusion (F8)", repr(f["profile"]))
    rec = s.record
    if not rep.check(rec is not None and all(k in rec for k in RECORD_KEYS),
                     "the session record is present, with all its parts (F10)",
                     "session.json is missing" if rec is None else
                     "missing: " + ", ".join(k for k in RECORD_KEYS if k not in rec)):
        return rep
    meta = f["metadata"].get("mutual_fusion", {})
    rep.check(meta.get("version") == "0.1" and meta.get("session") == rec["session"],
              "the metadata record names version 0.1 and the session (F8)", repr(meta))
    rep.check(re.fullmatch(r"[0-9a-f]{32}", rec["session"]) is not None,
              "the session name is 128 bits, written as 32 hex digits (S8)", rec["session"])

    # Streams and channels.
    names = [st["name"] for st in rec["streams"]]
    rep.check(sorted(names) == sorted(s.rows) and len(set(names)) == len(names),
              "every stream has a channel and every channel a stream (F8, F10)",
              f"record: {sorted(names)}; file: {sorted(s.rows)}")
    bad = [cid for cid, ch in f["channels"].items() if cid not in s.contents
           and (ch["message_encoding"] != "json" or ch["schema_id"] not in f["schemas"]
                or f["schemas"][ch["schema_id"]][1] != "jsonschema")]
    rep.check(not bad, "every channel " + ("except those of /data " if s.contents else "")
              + "carries JSON rows with a JSON schema (F8)", f"channels {bad}")
    ids = {d["id"] for d in rec["devices"]}
    bad = [st["name"] for st in rec["streams"]
           if not NAME.match(st["name"]) or st["name"].split("/")[1] != st["kind"]
           or st["name"].endswith("/data") or st["kind"] not in KINDS or st["device"] not in ids
           or (st["kind"] != "sync" and (st.get("instant") not in INSTANTS
                                         or not whole(st.get("own_ns"))))]
    rep.check(not bad, "stream names, kinds, devices and instants are as the standard lists them, "
              "and every stream states its own figure (F2, S4)", ", ".join(bad))
    by_name = {st["name"]: st for st in rec["streams"]}
    bad = []
    for st in rec["streams"]:
        for other in st.get("same_trigger", []):
            partner = by_name.get(other)
            if (partner is None or partner is st or partner["device"] != st["device"]
                    or st["name"] not in partner.get("same_trigger", [])):
                bad.append(f"{st['name']} names {other}")
    rep.check(not bad, "streams that share a trigger belong to one device and name each other (F5, F10)",
              ", ".join(bad))
    lock = rec["lock"]
    bad = [] if lock.get("state") in ("on", "off") else [f"its state is {lock.get('state')!r}"]
    if lock.get("state") == "on":
        kinds, names = lock.get("recipient_kinds") or [], lock.get("recipients") or []
        bad += [f"it has no {k}" for k in ("format", "recipients", "recipient_kinds") if not lock.get(k)]
        bad += ["a recipient is not named in full"] if not all(str(n).startswith("age1") and len(n) > 60 for n in names) else []
        bad += [] if lock.get("post_quantum") is all(k in POST_QUANTUM for k in kinds) else ["post_quantum does not fit the kinds"]
        bad += [f"{k} is missing" for k in ("on_for_whole_session", "readable") if k not in lock]
    rep.check(not bad, "the record states whether the lock was on, and if so, for whom (F10, L4, L7)", "; ".join(bad))
    leaders = [d["id"] for d in rec["devices"] if d["role"] == "leader"]
    rep.check(leaders == [rec["leader"]], "the session has one leader (S8)", f"{leaders}")
    bar = rec["bar_ns"]

    # The allowance (S13).
    lead = s.device(rec["leader"])
    bad = [d["id"] for d in rec["devices"] if d["role"] == "follower"
           and (lead is None or d.get("allowance_ppm") != d["clock_ppm"] + lead["clock_ppm"] + 2
                or d["allowance_ppm"] > 1000)]
    rep.check(not bad, "each allowance is the two clock figures plus 2, and at most 1000 (S13)",
              ", ".join(bad))

    # Exchanges (S12, F10).
    confirmed: Dict[str, Dict[int, List[Exchange]]] = {}
    bad = []
    for d in rec["devices"]:
        if d["role"] != "follower":
            continue
        confirmed[d["id"]] = s.exchanges(d["id"])
        n = sum(len(v) for v in confirmed[d["id"]].values())
        said = d.get("exchanges", {})
        if said.get("logged") != len(s.sync_log(d["id"])) or said.get("confirmed") != n:
            bad.append(f"{d['id']}: the record states {said}, the logs give "
                       f"{len(s.sync_log(d['id']))} logged and {n} confirmed")
    rep.check(not bad, "exchanges logged and confirmed are counted as the logs show (S12, F10)",
              "; ".join(bad))

    # Signs of a fault (S21). A run that shows one is not trusted. If it is the
    # leader's, the session has no timeline, and no row is trusted.
    untrusted, bad = {}, []
    for d in rec["devices"]:
        own = [(st, [e[0] for e in s.rows.get(st["name"], [])]) for st in rec["streams"]
               if st["device"] == d["id"]]
        found = signs_of_a_fault(own, confirmed.get(d["id"], {}), d.get("allowance_ppm"))
        untrusted[d["id"]] = {f["clock_run"] for f in found}
        if d.get("doubtful", []) != found:
            bad.append(f"{d['id']}: the record states {d.get('doubtful', [])}, the rows and logs show {found}")
    timeline = not untrusted.get(rec["leader"])
    rep.check(not bad, "signs of a fault are looked for, and the record names each run that shows one (S21)",
              "; ".join(bad))
    placer = {d: {run: Run(s.device(d)["allowance_ppm"], bar, ex) for run, ex in runs.items()}
              for d, runs in confirmed.items()}

    # Rows.
    field_faults, seq_faults, count_faults, time_faults, place_faults = [], [], [], [], []
    table = []
    last_run: Dict[str, int] = {}
    for st in rec["streams"]:
        entries = s.rows.get(st["name"], [])
        rows = [e[0] for e in entries]
        dev = s.device(st["device"])
        last_run[st["device"]] = max([last_run.get(st["device"], 0)]
                                     + [r.get("clock_run", 0) for r in rows if whole(r.get("clock_run", 0))])
        if st["kind"] == "sync":
            if dev and dev["role"] == "leader":
                times = [r.get("l_recv") for r in rows]
            else:
                runs, no = placer.get(st["device"], {}), untrusted.get(st["device"], set())
                times = [runs[r.get("clock_run", 0)].row(r["f_send"], 0)["leader_ns"]
                         if dev and whole(r.get("f_send")) and timeline and r.get("clock_run", 0) in runs
                         and r.get("clock_run", 0) not in no else None for r in rows]
            if st.get("rows") != len(rows):
                count_faults.append(f"{st['name']}: {st.get('rows')} rows in the record, {len(rows)} in the file")
        else:
            times = [r.get("leader_ns") for r in rows]
            marks = {"inside": 0, "outside": 0, "unknown": 0}
            largest = 0
            for r in rows:
                ok = (whole(r.get("seq")) and whole(r.get("device_ns")) and r.get("mark") in MARKS
                      and "leader_ns" in r and "gap_ns" in r)
                if ok and r["mark"] == "unknown":
                    ok = r["leader_ns"] is None and r["gap_ns"] is None
                elif ok:
                    ok = (whole(r["leader_ns"]) and whole(r["gap_ns"])
                          and (r["mark"] == "inside") == (r["gap_ns"] <= bar))
                if ok and "own_ns" in r and r["own_ns"] is None:
                    ok = r.get("filled") is True      # only a filled-in row has no own figure (S6)
                if ok and st["kind"] == "image":
                    ok = whole(r.get("exposure_ns"))  # every image row carries its exposure (S5)
                if not ok:
                    field_faults.append(f"{st['name']} seq {r.get('seq')}")
                    continue
                marks[r["mark"]] += 1
                largest = max(largest, r["gap_ns"] or 0)
                own = r.get("own_ns", st.get("own_ns"))
                if dev:
                    # The whole rule for a row, as a converter must apply it: the
                    # instant of the stream (S3), a missing own figure (S6) and a
                    # run that is not trusted (S21) first, then the limits (S15)
                    # and the arithmetic.
                    run = r.get("clock_run", 0)
                    trusted = timeline and run not in untrusted.get(st["device"], set())
                    fine = None
                    if r.get("estimate") == "fine" and r["leader_ns"] is not None:
                        # The row states that a finer estimate was used (S18), so it
                        # is computed again with that estimate. If the estimate does
                        # not lie between LO and HI, the reference takes the midpoint,
                        # and the result is not the same as the row.
                        fine = r["leader_ns"] - r["device_ns"]
                    try:
                        if fine is None or not trusted:
                            want = place(dev["role"], st.get("instant"), r["device_ns"], own,
                                         placer.get(st["device"], {}).get(run), bar, trusted)
                        else:
                            want = row_rule(dev["role"], st.get("instant"), r["device_ns"], own,
                                            dev.get("allowance_ppm"), bar,
                                            confirmed.get(st["device"], {}).get(run, []), fine)
                    except TypeError:        # a value that is not a whole number
                        want = {"leader_ns": None, "gap_ns": None, "mark": None}
                    same = (r["leader_ns"], r["gap_ns"], r["mark"]) == (
                        want["leader_ns"], want["gap_ns"], want["mark"])
                    if "estimate" in r:      # a row carries the word only when it is "fine" (F9)
                        same = same and r["estimate"] == "fine" and want.get("estimate") == "fine"
                else:
                    same = False
                if not same:
                    place_faults.append(f"{st['name']} seq {r.get('seq')}")
            table.append((st["name"], len(rows), st.get("lost"), marks, largest))
            by_run: Dict[int, List[int]] = {}
            for r in rows:
                if whole(r.get("seq")):
                    by_run.setdefault(r.get("clock_run", 0), []).append(r["seq"])
            if any(b <= a for seqs in by_run.values() for a, b in zip(seqs, seqs[1:])):
                seq_faults.append(st["name"])
            lost = sum(max(q) - min(q) + 1 - len(q) for q in by_run.values())
            if st.get("rows") != len(rows) or st.get("lost") != lost:
                count_faults.append(f"{st['name']}: the record states {st.get('rows')} rows and "
                                    f"{st.get('lost')} lost, the file has {len(rows)} and {lost}")
        for (r, sequence, log_time, publish_time), t in zip(entries, expected_times(rows, times)):
            if (not whole(r.get("seq")) or sequence != r["seq"] % 2**32
                    or log_time != t or publish_time != t):
                time_faults.append(f"{st['name']} seq {r.get('seq')}")

    def some(faults):
        return ", ".join(faults[:5]) + (f" and {len(faults) - 5} more" if len(faults) > 5 else "")

    rep.check(not field_faults, "every row has its five fields, its mark fits the bar, an image "
              "row carries its exposure, and only a filled-in row is without an own figure "
              "(F9, S19, S5, S6)", some(field_faults))
    rep.check(not seq_faults, "seq rises and never repeats inside a run (F5)", some(seq_faults))
    rep.check(not count_faults, "rows and lost rows are counted as the file shows (F5, F10)",
              some(count_faults))
    bad = [f"{d['id']}: the record states {d.get('clock_runs')}, the rows show {last_run.get(d['id'], 0) + 1}"
           for d in rec["devices"] if d.get("clock_runs") != last_run.get(d["id"], 0) + 1]
    rep.check(not bad, "the runs of every device are counted as the rows show (S2, F10)", "; ".join(bad))
    rep.check(not time_faults, "message time and sequence number follow the row (F8)",
              some(time_faults))
    if s.contents:
        bad = [fault for cid in s.contents
               for fault in content_faults(s, cid, by_name.get(s.topics[cid][1:-5]))]
        strange = sorted(f"{st['name']} ({st.get('encoding')})" for st in rec["streams"]
                         if f"/{st['name']}/data" in s.topics.values() and st.get("encoding") not in payload.SCHEMAS)
        rep.check(not bad, "every /data channel belongs to a stream and has one message for each row, in the "
                  "same order, with the same sequence number and time, in a schema that fits the encoding, "
                  "and none is empty (F8)" + (". Not read, because this program does not know the encoding: "
                                              + ", ".join(strange) if strange else ""), some(bad))
    rep.check(not place_faults,
              "leader time, gap and mark of every row are the same when computed again from the logs "
              "(S3, S6, S15 to S18, S21, T7)", some(place_faults))

    # Calibration, lists of files, completeness.
    bad, unread = [], []
    for d in rec["devices"]:
        mine = [st for st in rec["streams"] if st["device"] == d["id"]]
        a = f["attachments"].get(f"calibration/{d['id']}.json")
        if a is None:
            bad += [f"{d['id']}: no calibration"] * calibration.needed(mine)
            continue
        sizes = {}
        for cid, messages in s.contents.items():
            stream = next((st for st in mine if st["name"] == s.topics[cid][1:-5]), None)
            if stream and stream.get("encoding") in ("jpeg", "png"):
                seen = {calibration.image_size(stream["encoding"], image_in(stream, data)) for data, *_ in messages}
                sizes[stream["name"]] = seen - {None}
            elif stream and stream["kind"] in calibration.CAMERAS and messages:
                unread.append(stream["name"])
        try:
            part = any(m["device"] == d["id"] for m in rec["missing"])
            bad += [f"{d['id']}: {fault}" for fault in calibration.faults(json.loads(a["data"]), d, mine, sizes, part)]
        except ValueError:
            bad.append(f"{d['id']}: the calibration is not JSON")
    rep.check(not bad, "a calibration for every device that needs one, made for this unit, with all its values (F6)"
              + (". Not compared, because this program reads the size of an image from JPEG and PNG only: " + ", ".join(unread) if unread else ""),
              some(bad))
    bad = [d for d in sorted(ids) if f"files/{d}.json" not in f["attachments"]]
    rep.check(not bad, "a list of files for every device (D1)", ", ".join(bad))
    named = {r.get("follower") for r in s.sync_log(rec["leader"]) if r.get("follower")}
    gone = {m.get("device") for m in rec["missing"]}
    rep.check(rec["complete"] == (not rec["missing"]) and named <= ids | gone,
              "the session is complete, or marked as not complete with what is missing (D5)",
              f"complete: {rec['complete']}, missing: {rec['missing']}, "
              f"named in the leader's log: {sorted(named)}")

    rep.lines.append("")
    rep.lines.append(f"session {rec['session']}, leader {rec['leader']}, bar {bar} ns, "
                     f"complete: {'yes' if rec['complete'] else 'NO'}")
    for name, n, lost, marks, largest in table:
        rep.lines.append(f"  {name}: {n} rows, {lost} lost, inside {marks['inside']}, "
                         f"outside {marks['outside']}, unknown {marks['unknown']}, "
                         f"largest gap {largest} ns")

    if truth_path:
        with open(truth_path) as fh:
            truth = json.load(fh)["rows"]
        broken, tested, closest, order = [], 0, None, []
        for st in rec["streams"]:
            if st["kind"] == "sync":
                continue
            real = {(run, seq): v for run, seq, v in truth.get(st["name"], [])}
            last: Dict[int, tuple] = {}
            for r, _q, _t, _p in s.rows[st["name"]]:
                if r["mark"] == "unknown":
                    continue
                run = r.get("clock_run", 0)
                error = abs(real[(run, r["seq"])] - r["leader_ns"])
                tested += 1
                room = r["gap_ns"] - error
                closest = room if closest is None else min(closest, room)
                if error > r["gap_ns"]:
                    broken.append(f"{st['name']} seq {r['seq']}")
                if run in last and last[run][0] <= r["device_ns"] and last[run][1] > r["leader_ns"]:
                    order.append(f"{st['name']} seq {r['seq']}")
                last[run] = (r["device_ns"], r["leader_ns"])
        rep.lines.append("")
        rep.check(not broken and tested > 0,
                  f"the promise P1 holds for all {tested} placed rows of the sample: the leader's "
                  f"clock at the true instant is within the gap (smallest margin: {closest} ns)",
                  some(broken))
        rep.check(not order, "rows of one stream keep their order on the leader's timeline (P5)",
                  some(order))
    return rep


def timing(path: str) -> int:
    """T12: how good the timing of a session was, from the session record and
    the logs of exchanges alone."""
    s = Session(path)
    rec = s.record
    bar = rec["bar_ns"]
    print(f"session {rec['session']}: timing from the logs of exchanges alone")
    print("the gap that a row with own figure 0 would get, once every 100 ms of the follower's clock")
    for d in rec["devices"]:
        if d["role"] != "follower":
            continue
        log = s.sync_log(d["id"])
        ex = s.exchanges(d["id"])
        runs = sorted({r.get("clock_run", 0) for r in log})
        for run in runs:
            stamps = [v for r in log if r.get("clock_run", 0) == run
                      for v in (r.get("f_send"), r.get("f_recv")) if whole(v)]
            if not stamps:
                continue
            gaps, marks = [], {"inside": 0, "outside": 0, "unknown": 0}
            x = min(stamps)
            placer = Run(d["allowance_ppm"], bar, ex.get(run, []))
            sign = contradiction(d["allowance_ppm"], ex.get(run, []))
            while x <= max(stamps):
                got = dict(UNKNOWN) if sign else placer.row(x, 0)
                marks[got["mark"]] += 1
                if got["gap_ns"] is not None:
                    gaps.append(got["gap_ns"])
                x += 100_000_000
            gaps.sort()
            span = (max(stamps) - min(stamps)) / 1e9
            line = (f"  {d['id']}, run {run}: {span:.1f} s of log, {len(ex.get(run, []))} confirmed "
                    f"exchanges, inside {marks['inside']}, outside {marks['outside']}, "
                    f"unknown {marks['unknown']}")
            if gaps:
                line += (f"; gap smallest {gaps[0]} ns, median {gaps[len(gaps) // 2]} ns, "
                         f"largest {gaps[-1]} ns")
            if sign:
                line += (f"; NOT TRUSTED (S21): two exchanges contradict each other, by {sign[1]} ns "
                         f"at device time {sign[0]}")
            print(line)
    return 0


def main(argv) -> int:
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0 if len(argv) > 1 else 2
    if not os.path.isfile(argv[1]):
        print(f"There is no file {argv[1]}.")
        return 2
    if len(argv) == 3 and argv[2] == "timing":
        return timing(argv[1])
    if len(argv) == 2 or (len(argv) == 4 and argv[2] == "truth"):
        rep = check(argv[1], argv[3] if len(argv) == 4 else None)
        for line in rep.lines:
            print(line)
        print()
        print("RESULT: the file passes" if not rep.failed else f"RESULT: {rep.failed} checks failed")
        return 1 if rep.failed else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
