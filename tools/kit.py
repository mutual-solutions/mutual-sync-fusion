#!/usr/bin/env python3
"""The kit for makers: does a recording meet mutual Sync and mutual Fusion?

    python3 kit.py try                     two devices on this computer, for ten seconds, and their report card
    python3 kit.py try --fault set-back    the same, with the clock of one of them set back during the recording
    python3 kit.py check RECORDINGS        the report card of a recording: rule by rule, and what to do
    python3 kit.py lead OUT                act as the leader on this computer, for a device of yours that follows
    python3 kit.py receive STORE DELIVERY  take delivery of recordings: confirm every file, and count it once
    python3 kit.py light SESSION TABLE     test T2: the lamp board against the times in the file
    python3 kit.py tap SESSION TABLE       test T3: one tap, registered by several sensors
    python3 kit.py statement RECORDINGS    a draft of the statement that a claim needs

RECORDINGS is the folder of one device, or a folder that contains one folder for every device of a session, in the
starter layout of details/layouts.md. It can also be a session file (.mcap) or one encrypted file (.age). The kit
holds no key. If the lock was on, it reports what can be seen without the key, or reads the files that you decrypted.

Add -h to a command for its options. The kit uses the standard library only: nothing has to be installed. It sends
nothing anywhere, apart from the messages of `lead` and `try` to the device that asks.
"""

import argparse
import csv
import hashlib
import json
import os
import re
import secrets
import select
import shutil
import signal
import socket
import statistics
import struct
import sys
import tempfile
import textwrap
import threading
import time
from collections import Counter
from typing import Dict, List, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "reference"))
import calibration  # noqa: E402
import check_session  # noqa: E402
import fuse  # noqa: E402
from mutual_sync import MAX_OWN_NS, MAX_TIME_NS, NO_LIMIT_INSTANTS, PPM, Run, contradiction, fall_back  # noqa: E402

LAYOUT = fuse.LAYOUT
LEVELS = {1: "mutual Sync Device", 2: "mutual Sync Session", 3: "mutual Fusion Record", 4: "mutual Fusion Locked"}
VERSION = "0.1"


def ms(ns: float) -> str:
    return f"{ns / 1e6:.3f} ms"


def rounded_up(ns: float) -> int:
    """For a limit: rounds up to the next whole microsecond, the last digit that `ms` shows."""
    return -int(-ns // 1000) * 1000


def whole(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def names_in(folder: str) -> List[str]:
    """The names in a folder, except those that a computer leaves there while files are copied (.MUTUAL_SYNC_Store, ._motion.jsonl)."""
    return sorted(n for n in os.listdir(folder) if not n.startswith("."))


def files_in(folder: str) -> List[str]:
    """All files of a recording, including those in its subfolders, by their names inside the recording."""
    found = []
    for n in names_in(folder):
        path = os.path.join(folder, n)
        found += [f"{n}/{below}" for below in files_in(path)] if os.path.isdir(path) else [n]
    return found


def is_text(v) -> bool:
    return isinstance(v, str) and v.strip() != ""


def number(entry: dict, column: str) -> int:
    """A whole number from a table."""
    try:
        return int(entry[column])
    except (ValueError, TypeError):
        raise SystemExit(f"{column} is {entry[column]!r} in one line of the table. It has to be a whole number.")


# --- the report card ------------------------------------------------------------------------------

class Card:
    """The lines of a report card. A line has one of three results:

    ok     these files show no breach of the rule
    FAIL   they show one, and the line says what to do
    look   something is unusual or could not be checked: read the line

    What files cannot show is collected as tests, and listed once at the end."""

    TESTS = {                     # the level that asks for the test, and the question it answers
        "T2": (1, "light clock", "are the times and the own figures of the images correct?"),
        "T3": (1, "tap", "are the times of the other sensors correct, and do all sensors use one clock?"),
        "T4": (2, "long run", "do the two clocks stay within their allowance for the duration of the longest recording?"),
        "T5": (2, "break it on purpose", "does the promise hold with a blocked radio, heat, a restart, forged messages?"),
        "T8": (3, "missing device", "is a missing recording detected and named?"),
        "T9": (3, "changed byte", "is damage to a file detected?"),
        "T10": (4, "lock that cannot encrypt", "does the device then refuse to record?"),
        "T11": (3, "hole", "can lost rows be detected if a sensor is disturbed for a moment?"),
        "T12": (4, "timing without the key", "can the timing be assessed by somebody who cannot decrypt?"),
        "T13": (3, "calibration target", "are the values of the calibration correct for this unit?"),
    }

    def __init__(self) -> None:
        self.lines: List[tuple] = []
        self.tests = set()
        self.wrote = False                       # was a session file written?

    def add(self, level: int, who: str, label: str, name: str, result: str, text: str, todo: str = "") -> None:
        self.lines.append((level, who, label, name, result, text, todo))

    def rule(self, level: int, who: str, label: str, name: str, faults: List[str], good: str, todo: str) -> None:
        """One rule that either holds or does not. `faults` are sentences, of which the first two are shown."""
        if faults:
            more = f" (and {len(faults) - 2} more)" if len(faults) > 2 else ""
            self.add(level, who, label, name, "FAIL", "; ".join(faults[:2]) + more, todo)
        else:
            self.add(level, who, label, name, "ok", good)

    def print(self) -> int:
        levels = sorted({x[0] for x in self.lines})
        for level in levels:
            print(f"\nLEVEL {level}, {LEVELS[level]}")
            for who in dict.fromkeys(x[1] for x in self.lines if x[0] == level):
                if who:
                    print(f"  {who}")
                for _, _, label, name, result, text, todo in (x for x in self.lines if x[:2] == (level, who)):
                    body = textwrap.wrap(text, 60, break_on_hyphens=False) or [""]
                    print(f"    {result:<4}  {label:<4} {name:<20} {body[0]}")
                    for part in body[1:]:
                        print(" " * 36 + part)
                    for n, part in enumerate(textwrap.wrap(todo, 57, break_on_hyphens=False)):
                        print(" " * 36 + ("-> " if n == 0 else "   ") + part)
        print("\nSUMMARY")
        for level in levels:
            broken = list(dict.fromkeys(x[2] for x in self.lines if x[0] == level and x[4] == "FAIL"))
            look = sum(1 for x in self.lines if x[0] == level and x[4] == "look")
            print(f"  Level {level}, {LEVELS[level]:<18} " + (f"BROKEN: {', '.join(broken)}" if broken else "nothing broken in the files")
                  + (f", {look} to look at" if look else ""))
        if self.tests:
            print("  Files cannot show everything. These tests determine the rest (details/tests.md):")
            for name in (t for t in self.TESTS if t in self.tests):
                level, title, question = self.TESTS[name]
                print(f"    {name:<4} {title:<25} level {level}: {question}")
        return 1 if any(x[4] == "FAIL" for x in self.lines) else 0


# --- reading a recording --------------------------------------------------------------------------

class Device:
    """The recording of one device, in the starter layout."""

    def __init__(self, folder: str) -> None:
        self.folder, self.faults = folder, []
        self.name = os.path.basename(os.path.abspath(folder))
        self.listed, self.names, self.belongs = os.path.isfile(os.path.join(folder, "files.json")), [], {}
        try:
            self.loaded = fuse.load_device(folder)
            self.recording, self.files, self.bad, listing = self.loaded
            self.belongs = json.loads(listing) if listing else {}
            self.names = [f["name"] for f in self.belongs["files"]] if listing else []
        except (ValueError, KeyError, TypeError, AttributeError, OSError) as err:
            self.recording, self.files, self.bad = None, {}, {"files.json": f"cannot be read ({err})"}
            self.loaded = (None, {}, self.bad, b"")
        # With the lock on: the encrypted files on the list, and those of them that have not been decrypted yet.
        self.encrypted = [n for n in self.names if n.endswith(".age")]
        self.closed = [n for n in self.encrypted if n in self.bad and not os.path.isfile(os.path.join(folder, n[:-4]))]
        if not self.files:                       # no list yet: read what is there, so that the other rules can be checked
            for name in files_in(folder):
                if name != "files.json":
                    self.files[name] = fuse.read_file(os.path.join(folder, name))
            try:
                self.recording = json.loads(self.files["recording.json"])
            except (KeyError, ValueError):
                self.recording = None
        self.rows: Dict[str, list] = {}
        for stream in (self.recording or {}).get("streams", []):
            if stream.get("file") in self.bad or f"{stream.get('file')}.age" in self.bad:
                continue                         # changed in transit, which D1 reports, or not decrypted yet
            try:
                self.rows[stream["name"]] = [json.loads(x) for x in self.files[stream["file"]].decode().split("\n") if x]
            except (KeyError, ValueError) as err:
                self.faults.append(f"the rows of {stream.get('name')} cannot be read ({type(err).__name__}: {err})")

    @property
    def id(self) -> str:
        return self.recording["device"]["id"]

    def streams(self) -> List[tuple]:
        """(stream entry, rows) of every stream of a sensor."""
        return [(s, self.rows[s["name"]]) for s in self.recording["streams"] if s["kind"] != "sync" and s["name"] in self.rows]

    def log(self) -> Optional[list]:
        """The log of exchanges, or None."""
        return next((self.rows.get(s["name"]) for s in self.recording["streams"] if s["kind"] == "sync"), None)

    def for_the_converter(self) -> tuple:
        """What the converter needs, in the form in which the converter itself reads it. If the device wrote no list, one is made
        here."""
        if self.listed:
            return self.loaded
        return self.recording, self.files, {}, json.dumps(list_of(self.folder, self.recording["session"], self.id)).encode()

    def forget(self) -> None:
        """Releases the rows and the files. An hour of recording is large, and the session file contains all of it once more."""
        self.rows, self.files, self.loaded = {}, {}, None


def own_of(row: dict, stream: dict):
    return row.get("own_ns", stream.get("own_ns"))


# --- the rules that one device can keep or break ----------------------------------------------------

def check_device(card: Card, dev: Device) -> bool:
    """Checks everything that the recording of one device can show. Returns False if the session cannot be checked with it."""
    try:
        return rules_of_a_device(card, dev)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as err:
        card.add(1, dev.name, "F11", "Layout", "FAIL", f"a value in recording.json or in a file of rows is missing or of the wrong type ({type(err).__name__}: {err})",
                 "Compare the files with the starter layout in details/layouts.md.")
        return False


def rules_of_a_device(card: Card, dev: Device) -> bool:
    rec, who = dev.recording, dev.name
    check_list(card, dev)
    keys = ("layout", "session", "device", "streams")
    if rec is None or any(k not in rec for k in keys) or not isinstance(rec["streams"], list) or not isinstance(rec["device"], dict):
        damaged = dev.bad.get("recording.json")
        card.add(1, who, "D1" if damaged else "F11", "Layout", "FAIL",
                 f"recording.json {damaged}. Without it nothing else can be checked" if damaged else f"recording.json is missing or does not contain all of: {', '.join(keys)}",
                 "Deliver the file again." if damaged else "Write recording.json as shown in details/layouts.md.")
        return False
    if rec["layout"] != LAYOUT:
        card.add(1, who, "F11", "Layout", "FAIL", f"`layout` is {rec['layout']!r}", f"The kit reads the starter layout, {LAYOUT}. For a layout of your own you need a converter of your own.")
        return False
    if any(not is_text(s.get(k)) for s in rec["streams"] for k in ("name", "file", "kind")):
        card.add(1, who, "F11", "Layout", "FAIL", "a stream in recording.json has no `name`, no `file` or no `kind`", "Give every stream all three.")
        return False
    info = rec["device"]
    need = ["id", "role", "maker", "model", "serial", "software", "clock_ppm", "clock_step_ns"]
    lacks = [k for k in need if info.get(k) in (None, "")]
    if not is_text(info.get("id")) or info.get("role") not in ("leader", "follower"):
        card.add(1, who, "F10", "Who recorded", "FAIL", f"`id` is {info.get('id')!r}, and `role` is {info.get('role')!r}",
                 "Name the device, its role (leader or follower) and its maker in the entry `device`.")
        return False
    if dev.faults:
        card.add(1, who, "F11", "Layout", "FAIL", "; ".join(dev.faults), "Write one JSON object per line, and one file per stream.")
        return False
    if dev.encrypted or (rec.get("lock") or {}).get("state") == "on":
        check_lock(card, dev)
    if dev.closed:
        card.add(4, who, "L6", "", "look", f"{len(dev.closed)} files are encrypted, and no decrypted copy lies beside them, so their rows are not checked",
                 "Whoever has the private key decrypts each file and stores the result beside it: age -d -i owner.key -o motion.jsonl motion.jsonl.age")
        check_calibration(card, dev, who, dev.streams())
        return whole(info.get("clock_ppm")) and whole(info.get("clock_step_ns"))
    streams = dev.streams()
    n_rows = sum(len(rows) for _, rows in streams)

    # S1, S15: every row has a device time inside the limits.
    faults = [f"{s['name']}, row {i}: device_ns is {r.get('device_ns')!r}" for s, rows in streams for i, r in enumerate(rows)
              if not (whole(r.get("device_ns")) and 0 <= r["device_ns"] < MAX_TIME_NS and whole(r.get("seq")))]
    unusable = [s["name"] for s in rec["streams"] if s["kind"] != "sync" and s["name"] not in dev.rows]
    if unusable:
        card.add(1, who, "D1", "Rows", "FAIL", f"the rows of {', '.join(unusable)} cannot be used. The line D1 at level 3 states the reason", "Deliver the files again.")
        if not streams:
            return False
    if streams:
        card.rule(1, who, "S1", "One clock", faults, f"{n_rows} rows in {len(streams)} stream{'s' * (len(streams) != 1)}, each with a time of the device's clock",
                  "Give every row `seq` and `device_ns`: whole nanoseconds of one counter, from 0 to below 2^52 (52 days).")
    else:
        card.add(1, who, "S1", "One clock", "look", "it has no stream of a sensor", "This is correct for a device that only keeps the time of a session. In any other device, every sensor has a stream (F2).")
    if faults:
        return False
    # A counter that begins again looks like a clock that falls back, so it is checked first (F5).
    miscounted = {s["name"] for s, rows in streams if seq_falls(rows)}
    card.tests |= {"T2"} if any(s["kind"] == "image" for s, _ in streams) else set()
    card.tests |= {"T3"} if any(s["kind"] not in ("image", "health", "tag") for s, _ in streams) else set()

    # S2: the clock is never set back, and every start of the clock has its own number.
    faults, runs = [], {r.get("clock_run", 0) for r in dev.log() or []}
    for s, rows in streams:
        by_run: Dict[int, list] = {}
        for r in rows:
            by_run.setdefault(r.get("clock_run", 0), []).append(r)
        runs |= set(by_run)
        if s["name"] in miscounted:
            continue
        for run, part in by_run.items():
            hit = fall_back([(r["seq"], r["device_ns"], own_of(r, s)) for r in part if whole(own_of(r, s))]) \
                if s.get("instant") not in NO_LIMIT_INSTANTS else None      # rows without an own figure are not examined (S21)
            if hit:
                faults.append(f"{s['name']}: at seq {hit[0]} the device time falls back, by {ms(hit[1])} more than its "
                              "own figures allow")
    if any(not whole(run) or run < 0 for run in runs):
        faults.append(f"the runs are numbered {sorted(map(str, runs))}, not 0, 1, 2 ...")
        runs = {0}
    leads, again = info["role"] == "leader", max(runs or {0})
    if leads and again:
        faults.append(f"the clock of the leader began anew, and the session continued ({again + 1} runs)")
    if not faults and miscounted:
        card.add(1, who, "S2", "Never set", "look", f"cannot be assessed in {', '.join(sorted(miscounted))}, because `seq` begins again there", "Fix F5 first.")
    elif not faults and again:
        card.add(1, who, "S2", "Never set", "look", f"device times never fall back inside a run. The clock began anew {again} time{'s' * (again != 1)}",
                 "Check whether the device restarted. If it did not, something set its clock, and the guard detected it.")
    else:
        card.rule(1, who, "S2", "Never set", faults, "device times never fall back (1 run of the clock)",
                  "Use a counter that nothing sets and no time service steers (Linux: CLOCK_MONOTONIC_RAW). "
                  + ("The clock of the leader is the timeline of the session, and a device that records alone is its own leader. If a reading is ever "
                     "smaller than the one before, or the device restarts, end the session and begin a new one with a new name (S8)." if leads else
                     "If a reading is ever smaller than the one before, or the device restarts, raise `clock_run` by one."))

    # S3: every stream names its instant.
    faults = [f"{s['name']}: instant is {s.get('instant')!r}" for s, _ in streams if s.get("instant") not in check_session.INSTANTS]
    faults += [f"{s['name']}: `trigger` without trigger_to_exposure_ns" for s, _ in streams
               if s.get("instant") == "trigger" and "trigger_to_exposure_ns" not in s]
    card.rule(1, who, "S3", "Named instant", faults, ", ".join(f"{s['name']}: {s.get('instant')}" for s, _ in streams),
              "State which instant the time refers to: " + ", ".join(sorted(check_session.INSTANTS)) + ".")
    late = [s["name"] for s, _ in streams if s.get("instant") in NO_LIMIT_INSTANTS]
    if late:
        card.add(1, who, "S3", "", "look", f"{', '.join(late)}: with this instant every row stays `unknown`",
                 "Stamp at the sensor, or determine the largest delay, subtract the usual delay, and use `sample` with a larger own figure.")

    # S4: the own figure.
    step = info.get("clock_step_ns")
    faults = [f"{s['name']}: own_ns is {s.get('own_ns')!r}" for s, _ in streams
              if not (whole(s.get("own_ns")) and 0 <= s["own_ns"] < MAX_OWN_NS)]
    faults += [f"{s['name']}: the own figure ({s['own_ns']} ns) is smaller than one step of the clock ({step} ns)"
               for s, _ in streams if whole(s.get("own_ns")) and whole(step) and step > 1 and s["own_ns"] < step]
    card.rule(1, who, "S4", "Own figure", faults, ", ".join(f"{s['name']}: {ms(s['own_ns'])}" for s, _ in streams if whole(s.get("own_ns"))),
              "State for every stream how far, at most, a device time can be from its named instant: `own_ns`.")

    # Whether the rows come as often as the stream states. A time in the wrong unit is detected here.
    for s, rows in streams:
        rate, steps = s.get("rate_hz"), sorted(b["device_ns"] - a["device_ns"] for a, b in zip(rows, rows[1:])
                                               if b["seq"] == a["seq"] + 1 and a.get("clock_run", 0) == b.get("clock_run", 0))
        if not rows:
            card.add(3, who, "F5", "", "look", f"{s['name']} has no row", "Check whether the sensor was running.")
        if not isinstance(rate, (int, float)) or not rate or len(steps) < 10:
            continue
        usual = steps[len(steps) // 2]
        if not 0.1 < usual * rate / 1e9 < 10:
            card.add(1, who, "S1", "Nanoseconds", "FAIL", f"{s['name']}: a row comes every {usual} ns, and `rate_hz` states {rate} per second",
                     "Every time is in whole nanoseconds. If the times are correct, the rate is incorrect: it counts the rows per second, for sound the blocks.")
        elif not 0.9 < usual * rate / 1e9 < 1.1:
            card.add(1, who, "S1", "", "look", f"{s['name']}: a row comes every {ms(usual)}, and `rate_hz` states {rate} per second",
                     "`rate_hz` counts the rows per second, for sound the blocks.")
        if s.get("encoding") == "pcm-s16" and s.get("sample_rate_hz") and s.get("channels") and usual > 0:
            holds = statistics.median(r.get("data_bytes", 0) for r in rows) / (2 * s["channels"]) / s["sample_rate_hz"] * 1e9
            if not 0.9 < holds / usual < 1.1:
                card.add(1, who, "S1", "", "look", f"{s['name']}: a block holds {ms(holds)} of sound, and a block comes every {ms(usual)}", "Check whether `sample_rate_hz` is correct.")

    # How regular the rows are. A program that stamps rows when they arrive makes them irregular.
    gone: Dict[str, list] = {}
    for s, rows in streams:
        rate = s.get("rate_hz")
        if not rate or len(rows) < 10 or s.get("instant") in NO_LIMIT_INSTANTS or not whole(s.get("own_ns")):
            continue
        steps = [(b["device_ns"] - a["device_ns"], b["seq"]) for a, b in zip(rows, rows[1:])
                 if b["seq"] == a["seq"] + 1 and a.get("clock_run", 0) == b.get("clock_run", 0)
                 and own_of(a, s) == own_of(b, s) == s["own_ns"] and s["name"] not in miscounted]
        if len(steps) < 10:
            continue
        usual = statistics.median(d for d, _ in steps)
        gone[s["name"]] = silences(rows, usual) if 0.5 < usual * rate / 1e9 < 2 else []     # if several rows come at once, the median step is no basis for a count
        after = {seq + 1 for seq, *_ in gone[s["name"]]}
        steps = [x for x in steps if x[1] not in after]
        worst = max(steps, key=lambda d: abs(d[0] - usual))
        if abs(worst[0] - usual) > 4 * s["own_ns"] + usual / 100:
            card.add(1, who, "S4", "", "look", f"{s['name']}: rows come every {ms(usual)}, and once {ms(worst[0])} passed (seq {worst[1]}). "
                     f"The own figure is {ms(s['own_ns'])}",
                     "Either the sensor measured irregularly, or rows are stamped when they arrive and not when they were measured.")

    # S5: exposure.
    images = [(s, rows) for s, rows in streams if s["kind"] == "image"]
    if images:
        faults = [f"{s['name']}: at seq {r['seq']} exposure_ns is {r.get('exposure_ns')!r}" for s, rows in images for r in rows
                  if not whole(r.get("exposure_ns")) or r["exposure_ns"] < 0]
        faults += [f"{s['name']}: the stream has no {k}" for s, _ in images for k in ("exposure_exact", "line_ns") if k not in s]
        card.rule(1, who, "S5", "Exposure", faults, "every image carries its exposure",
                  "Give every image row `exposure_ns`, and the stream `exposure_exact` and `line_ns` (0 if all lines are exposed together).")

    # S6: filled-in times.
    faults = [f"{s['name']}: seq {r['seq']} has no own figure and is not marked `filled`"
              for s, rows in streams for r in rows if "own_ns" in r and r["own_ns"] is None and r.get("filled") is not True]
    filled = sum(1 for _, rows in streams for r in rows if r.get("filled") is True)
    card.rule(1, who, "S6", "Filled-in times", faults, f"rows marked as filled in: {filled}" if filled else "none",
              "Write `filled: true` into every row whose time was not measured.")

    # S7: the time of day.
    day = rec.get("time_of_day")
    right = {"device_ns": whole, "unc_ns": lambda v: whole(v) and v >= 0, "utc_ns": lambda v: is_text(v) and v.isdigit(), "source": is_text}
    faults = [f"{k} of time_of_day is {day.get(k)!r}" for k, good in right.items() if day and not good(day.get(k))]
    card.rule(1, who, "S7", "Time of day", faults, (f"from {day['source']}, plus or minus {ms(day['unc_ns'])}" if day and not faults else "not known (null)"),
              "Write null, or: device_ns, utc_ns (as text), unc_ns and source.")

    # S8, S13.
    good = re.fullmatch(r"[0-9a-f]{32}", str(rec["session"])) is not None
    card.rule(1, who, "S8", "Session name", [] if good else [f"{rec['session']!r}"], str(rec["session"]),
              "Use 128 random bits, written as 32 digits and letters from a to f. A device that records alone generates its own.")
    ppm = info.get("clock_ppm")
    card.rule(1, who, "S13", "Clock figure", [] if whole(ppm) and 0 <= ppm <= 998 else [f"clock_ppm is {ppm!r}"],
              f"{ppm} ppm", "Add the tolerance of the crystal, its change with temperature and its ageing, all from its data sheet. Round up.")
    if not whole(step) or step < 1:
        card.add(1, who, "S2", "Step of the clock", "FAIL", f"clock_step_ns is {step!r}", "State the step size of the counter in nanoseconds: 1000 for a counter of microseconds, 1 for one of nanoseconds.")

    # The rules of the record that can already be checked in the recording of one device.
    names = [s.get("name", "") for s in rec["streams"]]
    faults = [f"{s.get('name')!r}" for s in rec["streams"]
              if not check_session.NAME.match(str(s.get("name"))) or s["name"].split("/")[1] != s.get("kind")
              or s.get("kind") not in check_session.KINDS or s["name"].split("/")[0] != info["id"] or s["name"].endswith("/data")]
    faults += [f"{n} is listed twice" for n, times in Counter(names).items() if times > 1]
    card.rule(3, who, "F2", "Stream names", faults, ", ".join(names),
              "A name consists of place, kind and, if needed, a detail: hand_left/motion. The place is the `id` of the device. The words are listed in details/layouts.md. The detail `data` is reserved (F8).")
    faults = [f"{s['name']} has no `changes`" for s, _ in streams if not isinstance(s.get("changes"), list)]
    faults += [f"{s['name']}: a change without `what`" for s, _ in streams if isinstance(s.get("changes"), list)
               for c in s["changes"] if not isinstance(c, dict) or not is_text(c.get("what"))]
    declared = {s["name"]: [c.get("what") for c in s["changes"] if isinstance(c, dict)] if isinstance(s.get("changes"), list) else [] for s, _ in streams}
    listed = sorted({str(what) for whats in declared.values() for what in whats})
    silent = {s["name"]: s["encoding"] for s, _ in streams if s.get("encoding") in ("jpeg", "h264", "h265")
              and "lossy_compression" not in declared[s["name"]]}
    faults += [f"{n} is stored as {e}, and `changes` does not state that it was compressed" for n, e in silent.items() if e == "jpeg" and f"{n} has no `changes`" not in faults]
    card.rule(3, who, "F4", "Changes declared", faults, (", ".join(listed) if listed else "the maker states that nothing was changed"),
              "List under `changes` everything that is done to a measurement before it is stored: lossy_compression, face_blur, noise_filter. An empty list states that nothing is done.")
    video = [n for n, e in silent.items() if e != "jpeg"]
    if video and not faults:
        card.add(3, who, "F4", "", "look", f"{', '.join(video)} is video, and `changes` names no `lossy_compression`", "Check whether it is compressed without loss. If it is not, declare the compression.")
    faults, holes = [], []
    for s, rows in streams:
        if s["name"] in miscounted:
            a, b = seq_falls(rows)
            faults.append(f"{s['name']}: after seq {a} comes seq {b}")
        elif fuse.lost_rows(rows):
            first = next(a["seq"] for a, b in zip(rows, rows[1:]) if a.get("clock_run", 0) == b.get("clock_run", 0) and b["seq"] > a["seq"] + 1)
            holes.append(f"{s['name']} lost {fuse.lost_rows(rows)} (the first after seq {first})")
    for name, found in gone.items():
        if found and not faults:
            seq, passed, _ = max(found, key=lambda x: x[1])
            card.add(3, who, "F5", "Lost rows can be detected", "look", f"{name}: {ms(passed)} passed between seq {seq} and {seq + 1}. In all, about {sum(n for *_, n in found)} readings are missing, and nothing counts them",
                     "If a sensor falls silent, `seq` skips the readings that were due. Count every reading that was due, not only those that came. The sensor may also have measured more slowly for a while.")
    if holes and not faults:
        card.add(3, who, "F5", "Lost rows can be detected", "look", "seq rises in every stream, and shows what was lost: " + "; ".join(holes),
                 "A loss that shows is allowed. If you do not know the reason, look for a full queue, a slow card or a cable.")
    elif faults or not any(gone.values()):
        card.rule(3, who, "F5", "Lost rows can be detected", faults, "seq rises in every stream, and nothing was lost between its first and its last row",
                  "Use a counter that is wide enough (64 bits), raise `clock_run` if the device restarts, and write the rows in the order in which they were measured.")
    check_calibration(card, dev, who, streams)
    faults = [f"`device` has no {k}" for k in lacks if k in ("maker", "model", "serial", "software")]
    if faults:
        card.rule(3, who, "F10", "Who recorded", faults, "", "The session record names maker, model, serial number and software of every device.")
    return whole(ppm) and whole(step)                     # without these two, nothing can be computed between devices


def silences(rows: List[dict], usual: float) -> List[tuple]:
    """Where a sensor with a steady pace fell silent, and `seq` does not count the readings that were due (F5): (the seq before
    the silence, its length, about how many readings are missing). A program that stamps rows late catches up a few rows later,
    and then nothing is missing. The missing readings are therefore counted a few rows further on."""
    found = []
    for i, (a, b) in enumerate(zip(rows, rows[1:])):
        run, periods = a.get("clock_run", 0), (b["device_ns"] - a["device_ns"]) / usual
        if periods < 1.75 or b["seq"] != a["seq"] + 1 or b.get("clock_run", 0) != run:
            continue
        j = min(i + round(periods) + 2, len(rows) - 1)
        while rows[j].get("clock_run", 0) != run:
            j -= 1
        missing = round((rows[j]["device_ns"] - a["device_ns"]) / usual) - (rows[j]["seq"] - a["seq"])
        if missing > 0:
            found.append((a["seq"], b["device_ns"] - a["device_ns"], missing))
    return found


def check_calibration(card: Card, dev: "Device", who: str, streams: List[tuple]) -> None:
    """F6, as far as files can show it. `streams` are those whose rows can be read."""
    name = "calibration.json"
    sensors = [s for s in dev.recording["streams"] if s["kind"] != "sync"]     # including those whose rows were damaged in transit
    if name + ".age" in dev.closed or not (calibration.needed(sensors) or name in dev.files):
        return                                            # if it is encrypted, L6 says so
    cal = {}
    try:
        cal = json.loads(dev.files[name])
        faults = calibration.faults(cal, dev.recording["device"], sensors, {s["name"]: stored_sizes(dev, s, rows) for s, rows in streams})
    except (KeyError, ValueError, TypeError, AttributeError):
        faults = [f"{name} {dev.bad[name]}" if name in dev.bad else f"{name} is missing or cannot be read"]
    unread = [s["name"] for s, _ in streams if s["kind"] in calibration.CAMERAS and s.get("data") in dev.files and s.get("encoding") not in ("jpeg", "png")]
    if unread and not faults:
        card.add(3, who, "F6", "Calibration", "look", f"{calibration.summary(cal)}. Not compared: the size of the images of {', '.join(unread)}",
                 "The kit reads the size of an image from JPEG and PNG only. Compare it with `image_size` yourself.")
    else:
        card.rule(3, who, "F6", "Calibration", faults, calibration.summary(cal) if not faults else "",
                  "Write the intrinsic parameters of every camera, the position and rotation of every other sensor relative to one camera, and the reprojection errors into calibration.json "
                  "(details/layouts.md, A calibration).")
    card.tests |= {"T13"} if calibration.measured(cal) else set()


def stored_sizes(dev: "Device", stream: dict, rows: List[dict]) -> set:
    """Width and height of the images that a stream stored, as far as they can be read (JPEG and PNG)."""
    data = dev.files.get(stream.get("data"))
    if data is None or stream.get("encoding") not in ("jpeg", "png"):
        return set()
    places = [(r.get("data_at"), r.get("data_bytes")) for r in rows]
    return {calibration.image_size(stream["encoding"], data[at:at + n]) for at, n in places if whole(at) and whole(n)} - {None}


def seq_falls(rows: List[dict]) -> Optional[tuple]:
    """The first two neighbouring rows of one run whose `seq` does not rise (F5), or None."""
    last: Dict[int, int] = {}
    for r in rows:
        run = r.get("clock_run", 0)
        if run in last and r["seq"] <= last[run]:
            return last[run], r["seq"]
        last[run] = r["seq"]
    return None


def check_list(card: Card, dev: Device) -> None:
    """D1: every file is on the list, and matches its entry there. A decrypted copy beside its encrypted file is not a file of the
    device."""
    here = set(files_in(dev.folder)) - {"files.json"}
    faults = [f"{n} {why}" for n, why in dev.bad.items() if n not in dev.closed]
    if dev.listed:
        faults += [f"{n} is not on the list" for n in sorted(here - set(dev.names) - {n[:-4] for n in dev.encrypted} - set(dev.bad))]
        rec = dev.recording or {}
        is_for = {"session": rec.get("session"), "device": (rec.get("device") or {}).get("id")}
        faults += [f"`{k}` in files.json is {dev.belongs.get(k)!r}, and in recording.json it is {v!r}" for k, v in is_for.items() if is_text(v) and dev.belongs.get(k) != v]
    card.rule(3, dev.name, "D1", "List of files", faults, f"{len(dev.names)} files, all with the size and SHA-256 that the list states",
              "The device writes files.json: name, size and SHA-256 of every file that it has closed.")


# --- the lock ------------------------------------------------------------------------------------------

def check_heads(card: Card, who: str, heads: Dict[str, Optional[list]]) -> List[str]:
    """Checks the readable headers of files in the `age` format. This needs no key, and nothing is decrypted. Returns the kinds of
    recipients. An entry that ends in `grease` is there on purpose and decrypts nothing (L9)."""
    kinds = {n: [k for k in ks or [] if not k.endswith("grease")] for n, ks in heads.items()}
    faults = [f"{n} does not begin like a file in the age format, version 1" for n, ks in kinds.items() if not ks]
    good = next(iter(heads)) if len(heads) == 1 else f"{len(heads)} files"
    counts = sorted({len(ks) for ks in kinds.values()})
    card.rule(4, who, "L1", "Open format", faults, f"{good}: age, version 1, for {counts[-1]} recipient{'s' * (counts[-1] != 1)}",
              "Encrypt every file individually with a published implementation of the age format. Do not write one of your own. "
              "(If this file is not meant to be encrypted: the kit reads a session file, .mcap, or the folder of a device or of a session.)")
    found = sorted({k for ks in kinds.values() for k in ks})
    if not found:
        return []
    faults = ["it can be decrypted with a passphrase"] if "scrypt" in found else []
    card.rule(4, who, "L3", "Kinds of recipients", faults, ", ".join(found), "Encrypt for recipients (public keys), never for a passphrase.")
    if len({k in fuse.POST_QUANTUM for k in found}) > 1:
        card.add(4, who, "L4", "No mixing", "look", "one recipient is post-quantum and another is not, so the file is not protected against a quantum computer",
                 "If the session is called post-quantum, every recipient is of a post-quantum kind.")
    card.tests |= {"T9", "T10"}
    return found


def check_lock(card: Card, dev: Device) -> None:
    """The lock of one device's recording, as far as it can be checked without a key."""
    lock = dev.recording.get("lock") or {}
    secret = {n for s in dev.recording["streams"] if s["kind"] not in ("sync", "health") for n in (s.get("file"), s.get("data")) if n}
    faults = [f"{n} is not encrypted" for n in sorted(secret & set(dev.names))]
    card.rule(4, dev.name, "L6", "What is encrypted", faults, f"all that the sensors measured. Readable: {', '.join(n for n in dev.names if n not in dev.encrypted)}",
              "Encrypt what the sensors measure while you record. Never write an unencrypted copy.")
    if not dev.encrypted:
        return
    heads = {n: fuse.age_header(fuse.read_file(os.path.join(dev.folder, n)))[0] for n in dev.encrypted if os.path.isfile(os.path.join(dev.folder, n))}
    found, named = check_heads(card, dev.name, heads), lock.get("recipients") or []
    faults = [] if lock.get("state") == "on" else ["recording.json does not state that the lock was on"]
    faults += [] if named and all(str(n).startswith("age1") and len(n) > 60 for n in named) else ["recording.json does not name every recipient in full"]
    faults += [f"{n} is encrypted for {len(ks)}, and recording.json names {len(named)}" for n, ks in heads.items()
               if ks and named and len([k for k in ks if not k.endswith("grease")]) != len(named)]
    faults += [f"recording.json names the kinds {', '.join(lock.get('recipient_kinds') or ['(none)'])}, and the files have {', '.join(found)}"] \
        if found and sorted(set(lock.get("recipient_kinds") or [])) != found else []
    card.rule(4, dev.name, "L7", "Recipients named", faults, ", ".join(f"{n[:12]}…{n[-6:]}" for n in named),
              "Name every recipient in full under `lock` in the readable description, so that an owner can see for whom a recording was encrypted.")
    if any(s["kind"] == "sync" and s.get("file") in dev.names for s in dev.recording["streams"]):
        card.tests |= {"T12"}


# --- the rules of a session ---------------------------------------------------------------------------

def parts_of_the_gap(card: Card, dev: Device, runs: List[list], allowance: int) -> None:
    """S16 adds up three parts. This line states how large each of them usually is, so that a maker sees where to begin."""
    trips = [((e.f_recv - e.f_send) - (e.l_send - e.l_recv)) / 2 for run in runs for e in run]
    if not trips:
        return
    text = f"half a round trip {ms(statistics.median(trips))}"
    stamps = [sorted(e.f_send for e in run) for run in runs]
    waits = [b - a for run in stamps for a, b in zip(run, run[1:])]
    if waits:
        text += f", drift halfway between two exchanges {ms(statistics.median(waits) / 2 * allowance / PPM)}"
    own = sorted({s["own_ns"] for s in dev.recording["streams"] if s["kind"] != "sync" and whole(s.get("own_ns"))})
    if own:
        text += ", own figure " + (ms(own[0]) if len(own) == 1 else f"{ms(own[0])} to {ms(own[-1])}")
    card.add(2, dev.id, "S16", "Parts of the gap", "ok", text)


def timing_without_the_key(card: Card, dev: Device, by_run: Dict[int, list], allowance: int) -> None:
    """T12: the gap that a row would get, from the logs of exchanges and the figures alone, at every tenth of a second. Every run
    is examined from the first stamp of its log to the last. Questions without an answer count too, because the gaps are largest
    there."""
    faults, lines, log = [], [], dev.log()
    for run in sorted({r.get("clock_run", 0) for r in log}):
        stamps, exchanges = [r[k] for r in log if r.get("clock_run", 0) == run for k in ("f_send", "f_recv") if whole(r.get(k))], by_run.get(run, [])
        hit = contradiction(allowance, exchanges)
        if hit:
            faults.append(f"run {run}: exchanges contradict each other, by {ms(hit[1])}")
        elif stamps and exchanges:
            placer = Run(allowance, 1_000_000, exchanges)
            gaps = sorted(placer.row(x, 0)["gap_ns"] for x in range(min(stamps), max(stamps) + 1, 100_000_000))
            lines.append(f"assessed without the key, run {run}: over {(max(stamps) - min(stamps)) / 1e9:.1f} s a row would get a gap of {ms(gaps[len(gaps) // 2])} "
                         f"(the median of all moments), at most {ms(gaps[-1])}, plus its own figure (T12)")
        elif stamps:
            lines.append(f"assessed without the key, run {run}: it has no confirmed exchange, so all its rows are `unknown`")
    card.rule(2, dev.id, "S21", "Signs of a fault", faults, "none in the logs: no two exchanges contradict each other", "Every row of this run is `unknown`.")
    for n, text in enumerate(lines):
        card.add(2, dev.id, "S16", "" if n else "Gap", "ok", text)


def check_sessions(card: Card, devices: List[Device], out: Optional[str], part: bool) -> None:
    leaders = [d for d in devices if d.recording["device"]["role"] == "leader"]
    names = {d.recording["session"] for d in devices}
    if len(names) > 1:
        card.add(2, "the session", "S8", "One name", "FAIL", "these recordings do not belong together: " + ", ".join(f"{d.name} states {d.recording['session']}" for d in devices),
                 "A recording with another name is a session of its own (F1). Check it separately. If a follower did not take over the name of the leader, fix the device, not the recording.")
        return
    if not leaders:
        card.add(3, "the session", "D5", "Complete", "FAIL", "the leader's recording is missing. Without it no exchange can be confirmed, so there is no session file",
                 "Put the recordings of all devices into one folder. One of them has the role `leader` (S8).")
        return
    faults = [] if len(leaders) == 1 else [f"{len(leaders)} devices state that they lead: {', '.join(d.name for d in leaders)}"]
    ids = [d.id for d in devices]
    faults += [f"two recordings are of {x}. If the device restarted, both belong in one recording (S2)" for x in sorted({x for x in ids if ids.count(x) > 1})]
    level = 2 if len(devices) > 1 else 1
    card.rule(level, "the session", "S8", "One leader", faults, f"{leaders[0].id} leads" + (f". Followers: {len(devices) - 1}" if level == 2 else ". Only its own recording is here" if leaders[0].log() else ". It records alone"),
              "One device leads and gives the session its name. The others write the same name and the role `follower`. No two have the same place (F2).")
    if faults:
        return

    lead = leaders[0]
    if len(devices) > 1:
        card.tests |= {"T4", "T5"}
    for dev in (d for d in devices if d is not lead):
        log, info = dev.log(), dev.recording["device"]
        theirs = [r for r in (lead.log() or []) if r.get("follower") == dev.id]
        hidden = [d.id for d in (dev, lead) if d.log() is None and any(n[:-4] == s.get("file") for n in d.closed for s in d.recording["streams"] if s["kind"] == "sync")]
        if hidden:
            card.add(2, dev.id, "S11", "Both logs", "look", f"the log of {' and '.join(hidden)} is encrypted too, so the timing can be assessed only with the key", "This is allowed (L6). T12 then does not apply.")
            continue
        lost = [d.id for d in (dev, lead) if d.log() is None and any(s.get("file") in d.bad for s in d.recording["streams"] if s["kind"] == "sync")]
        if lost:
            card.add(2, dev.id, "D1", "Both logs", "FAIL", f"the log of exchanges of {' and '.join(lost)} cannot be used. The line D1 at level 3 states the reason", "Deliver the file again.")
            continue
        if log and not any(whole(r.get("f_recv")) for r in log):
            card.add(2, dev.id, "S11", "Both logs", "look", f"{dev.id} asked {len(log)} times and received no answer" + ("" if theirs else ", and the leader received none of its messages") + ". All its rows are therefore `unknown`",
                     "Check whether the radio was blocked, and whether the leader listens at the correct address. If the radio was blocked, the recording is as it should be (S14).")
            continue
        faults = ([f"{dev.id} has no log of exchanges"] if not log else []) + ([f"the leader's log does not name {dev.id}"] if not theirs else [])
        faults += [f"row {i} of the log has no {k}" for i, r in enumerate(log or []) for k in ("seq", "f_rand", "l_rand", "f_send", "f_recv") if k not in r][:3]
        card.rule(2, dev.id, "S11", "Both logs", faults, f"{len(log or [])} exchanges in its own log, {len(theirs)} in the leader's",
                  "Both sides write one row for every exchange into their stream `sync`: their two stamps and both random numbers. "
                  "An exchange without an answer is logged too, with null.")
        if faults:
            continue
        numbers = [r["f_rand"] for r in log if r.get("f_rand")]
        faults = [f"{n!r} is not a random number of 16 to 64 digits" for n in numbers + [r["l_rand"] for r in log if r.get("l_rand")] if not re.fullmatch(r"[0-9a-f]{16,64}", str(n))]
        faults += [f"{dev.id} used the number {n} twice" for n, times in Counter(numbers).items() if times > 1]
        by_run = fuse.confirm(log, lead.log(), dev.id)
        done = sum(len(v) for v in by_run.values())
        if not faults and done == 0:
            faults = [f"none of its {len(log)} exchanges is confirmed"]
        # A stamp that travels in a message is in both logs. It has to have the same value in both (S10, S12).
        mine = {r["f_rand"]: r for r in log if r.get("f_rand")}
        both_logs = [(mine[r["f_rand"]], r) for r in theirs if r.get("f_rand") in mine]
        apart = {k: [abs(a[k] - b[k]) for a, b in both_logs if whole(a.get(k)) and whole(b.get(k)) and a[k] != b[k]] for k in ("f_send", "l_recv", "l_send")}
        apart = {k: v for k, v in apart.items() if v}
        card.rule(2, dev.id, "S12", "Confirmed exchanges", faults, f"{done} of {len(log)}",
                  "The two logs hold different stamps for one exchange: see S10." if apart else
                  "Each message carries a fresh random number of its sender (at least 16 digits and lower-case letters from a to f). "
                  "The answer repeats the number of the question. Both logs hold both numbers, once.")
        if not faults and done < 0.7 * len(log):
            card.add(2, dev.id, "S12", "", "look", "many exchanges were not confirmed", "Check whether the radio is busy, or whether the answer takes longer than the follower waits.")
        carried = sum(1 for r in theirs if r.get("f_send") is not None)
        trips = [(e.f_recv - e.f_send) - (e.l_send - e.l_recv) for run in by_run.values() for e in run]
        if apart:
            card.add(2, dev.id, "S10", "Safe stamps", "FAIL", "; ".join(f"`{k}` differs between the two logs in {len(v)} exchanges, by up to {ms(max(v))}" for k, v in apart.items()),
                     "Read the clock once, just before the message leaves. Write this one number into the message and into the log.")
        elif any(t < 0 for t in trips):
            card.add(2, dev.id, "S10", "Safe stamps", "FAIL", f"in {sum(t < 0 for t in trips)} of {len(trips)} exchanges the two messages together have a negative duration",
                     "A send stamp was read after its message had left, or a receive stamp before the message had arrived. Read the clock first, then send. Receive first, then read the clock.")
        elif carried:
            card.add(2, dev.id, "S10", "Safe stamps", "ok", f"its messages carry their send stamp, and the leader logged the same one {carried} times, "
                     "so it was read before the message left")
        else:
            card.add(2, dev.id, "S10", "Safe stamps", "look", "its messages do not carry their send stamp",
                     "Put `f_send` into the message, and let the leader log it. The logs then show that it was read in time.")

        # S13: the allowance, and how fast the clocks really moved apart.
        both = info["clock_ppm"] + lead.recording["device"]["clock_ppm"]
        faults = [] if both + 2 <= 1000 else [f"the two clock figures add up to {both}, more than 998"]
        card.rule(2, dev.id, "S13", "Allowance", faults, f"{info['clock_ppm']} + {lead.recording['device']['clock_ppm']} + 2 = {both + 2}",
                  "Use a better crystal, or state a smaller range of temperature.")
        reasons = [why(both + 2, run) for run in by_run.values()]
        speed = speed_apart(by_run)
        if any(r and r[0] == "speed" for r in reasons):
            card.add(2, dev.id, "S13", "", "FAIL", next(r[1] for r in reasons if r and r[0] == "speed"),
                     "One of the two clocks does not keep its figure. State a larger figure.")
        elif speed and not any(reasons):
            low, high = speed
            least = 0 if low <= 0 <= high else min(abs(low), abs(high))
            text = f"the clocks moved apart by {low:+.1f} to {high:+.1f} ppm. The two figures allow {both}"
            if least > 0.8 * both:
                card.add(2, dev.id, "S13", "", "look", text, "This is close to the limit, and can exceed it in the cold or in the heat.")
            elif high - low < both / 4:                      # in a short recording the stamps do not bound the speed this closely
                card.add(2, dev.id, "S13", "", "ok", text)

        # S20: the pace. The time from the first row of a run to its first exchange counts, and so does the time from its last
        # exchange to its last row.
        runs: Dict[int, list] = {}
        for _, rows in dev.streams():
            for r in rows:
                runs.setdefault(r.get("clock_run", 0), []).append(r["device_ns"])
        for r in log:                                         # a question without an answer also shows that the clock was running
            if whole(r.get("f_send")):
                runs.setdefault(r.get("clock_run", 0), []).append(r["f_send"])
        pause, silent = 0, []
        for run, times in sorted(runs.items()):
            stamps = sorted(e.f_send for e in by_run.get(run, []))
            if not stamps:
                silent.append(run)
                continue
            points = [min(min(times), stamps[0])] + stamps + [max(max(times), stamps[-1])]
            pause = max([pause] + [b - a for a, b in zip(points, points[1:])])
        text = f"the longest time without a confirmed exchange was {pause / 1e9:.1f} s" if done else ""
        if silent:
            text += ". " * bool(text) + f"No exchange is confirmed in run {', '.join(map(str, silent))} of its clock, so the rows there are `unknown`"
        slow = silent or pause > 10_500_000_000
        card.add(2, dev.id, "S20", "Pace", "look" if slow else "ok", text,
                 "Exchange messages every 2 seconds, at least every 10, from before the first row until after the last." if slow else "")
        parts_of_the_gap(card, dev, [run for run in by_run.values() if run], both + 2)
        if any(d.closed for d in devices):
            timing_without_the_key(card, dev, by_run, both + 2)

    if any(d.closed for d in devices):
        card.add(3, "the session", "F8", "Session file", "look", "it cannot be made while files are encrypted", "Decrypt them, and run the kit again.")
        return

    # The session file, and what it states. It is written once, and what was read before is released first, because an hour of
    # recording is large.
    path = out or os.path.join(tempfile.mkdtemp(prefix="mutual-sync-check-"), "session.mcap")
    try:
        try:
            record, streams, attachments, _notes = fuse.fuse("", loaded={d.name: d.for_the_converter() for d in devices})
            start, locked = lead.recording["device"].get("raw_start_ns"), record["lock"]["state"] == "on"
            for dev in devices:
                dev.forget()
            fuse.write_session_file(path + ".part", record, streams, attachments)
            os.replace(path + ".part", path)                       # an incomplete file never gets this name
            card.wrote = True
            del record, streams, attachments
        except (fuse.CannotFuse, KeyError, TypeError, ValueError) as err:
            if os.path.isfile(path + ".part"):
                os.remove(path + ".part")
            broken = any(x[4] == "FAIL" for x in card.lines)
            card.add(3, "the session", "F8", "Session file", "look" if broken else "FAIL", f"the converter stopped: {err if isinstance(err, fuse.CannotFuse) else repr(err)}",
                     "Fix the lines marked FAIL first." if broken else "Fix this in the recording. If the standard allows it, you can instead write a converter that handles it (F11).")
            return
        session_lines(card, path, start, part)
        if out:
            print(f"The session file is {out}")
            if locked:
                card.add(4, "the session", "L11", "Session file", "look", f"{os.path.basename(out)} is not encrypted", "Encrypt it for the owner before it is stored.")
    finally:
        if not out:
            shutil.rmtree(os.path.dirname(path), ignore_errors=True)


def speed_apart(by_run) -> Optional[tuple]:
    """How fast the two clocks moved apart, in parts per million: (at least, at most). It follows from the four stamps of two
    exchanges that lie far apart, and from nothing else."""
    if not by_run:
        return None
    run = max(by_run.values(), key=len)
    run = sorted(run)
    a, b = run[0], run[-1]
    if b.f_send - a.f_recv < 5_000_000_000:
        return None
    least = (b.l_send - b.f_recv) - (a.l_recv - a.f_send)     # the lower bound of the offset at the end, minus the upper bound of the one at the start
    most = (b.l_recv - b.f_send) - (a.l_send - a.f_recv)
    return least * PPM / (b.f_send - a.f_recv), most * PPM / (b.f_send - a.f_recv)


def why(allowance: int, exchanges) -> Optional[tuple]:
    """If the exchanges of a run contradict each other: the likely cause, as one of three words, and a sentence about it.
    "stamp": a stamp is not on the safe side. "speed": the two clocks move apart all the time. "jump": they jumped apart
    once. None if nothing contradicts."""
    run = sorted(exchanges)
    if not run or contradiction(allowance, run) is None:
        return None
    against = sum((e.f_recv - e.f_send) < (e.l_send - e.l_recv) for e in run)
    if against:
        return "stamp", f"In {against} of {len(run)} exchanges a stamp is not on the safe side (S10)"
    points = [(e.f_send, e.l_send - e.f_recv, e.l_recv - e.f_send) for e in run]    # leader minus follower: at least, at most
    some = points[::max(1, len(points) // 200)]
    pairs = [(a, b) for i, b in enumerate(some) for a in some[:i] if b[0] > a[0]]
    low = max((b[1] - a[2]) * PPM / (b[0] - a[0]) for a, b in pairs)
    high = min((b[2] - a[1]) * PPM / (b[0] - a[0]) for a, b in pairs)
    if low <= high:                                                                 # one speed explains all exchanges
        least, most = sorted((abs(low), abs(high)))
        return "speed", (f"its clock runs {'slower' if low > 0 else 'faster'} than the leader's all the time, by {least:.0f} to {most:.0f} "
                         f"ppm. The two figures allow {allowance - 2}")
    _, a, b = max((max(b[1] - a[2], a[1] - b[2]) - allowance * (b[0] - a[0]) / PPM, a, b) for a, b in zip(points, points[1:]))
    moved = (b[1] + b[2] - a[1] - a[2]) / 2
    return "jump", (f"Between {a[0] / 1e9:.1f} s and {b[0] / 1e9:.1f} s of its own time its clock {'fell back' if moved > 0 else 'jumped ahead'} "
                    f"against the leader's, by about {ms(abs(moved))}. Something set or steered one of the two clocks, or a stamp of one "
                    "exchange is wrong")


def session_lines(card: Card, path: str, raw_start: Optional[int] = None, part: bool = False) -> None:
    """What a session file states about itself, and what the checker reports about it. `part`: only one device was given."""
    broken = any(x[4] == "FAIL" for x in card.lines)
    rep = check_session.check(path)
    s = check_session.Session(path)
    rec, level = s.record, 2 if len(s.record["devices"]) > 1 else 1
    lead = next(d for d in rec["devices"] if d["role"] == "leader")
    held = [st for st in rec["streams"] if st["name"] in s.rows]      # a stream without a channel is reported by the checker (F8)
    logs = {st["device"]: [r[0] for r in s.rows[st["name"]]] for st in held if st["kind"] == "sync"}
    for d in rec["devices"]:
        signs, reasons = [], []
        miscounted = [st["name"] for st in held if st["device"] == d["id"] and st["kind"] != "sync" and seq_falls([r[0] for r in s.rows[st["name"]]])]
        for x in d.get("doubtful", []):
            text = f"run {x['clock_run']}: {x['sign']}" + (f", by {ms(x['by_ns'])}" if "by_ns" in x else "")
            if "device_ns" in x:
                reason = why(d["clock_ppm"] + lead["clock_ppm"] + 2, fuse.confirm(logs[d["id"]], logs[lead["id"]], d["id"]).get(x["clock_run"], []))
                reasons += [reason[1]] if reason else []
            else:
                text += f" ({x['stream']}, seq {x['seq']})"
                reasons += [f"in {x['stream']} the counter `seq` begins again, so the cause need not be the clock: fix F5 first"] if x["stream"] in miscounted else []
            signs.append(text)
        card.rule(level, d["id"], "S21", "Signs of a fault", signs,
                  "none: no device time falls back" + (", and no two exchanges contradict each other" if d["role"] == "follower" else ""),
                  ("Every row of every device is `unknown` now, because the leader's clock is the timeline. " if d["role"] == "leader" else
                   "Every row of this run is `unknown` now. ") + "".join(r[0].upper() + r[1:] + ". " for r in dict.fromkeys(reasons))
                  + "The table \"When something is wrong\" in how-to-meet-the-standard.md says what to look for.")
    for st in held:
        if st["kind"] == "sync":
            continue
        rows = [r[0] for r in s.rows[st["name"]]]
        share = {m: sum(1 for r in rows if r["mark"] == m) for m in ("inside", "outside", "unknown")}
        gaps = sorted(r["gap_ns"] for r in rows if r["gap_ns"] is not None)
        text = f"{st['name'].partition('/')[2] or st['name']}: " + ", ".join(f"{100 * n / max(1, len(rows)):.1f} % {m}" for m, n in share.items())
        if gaps:
            text += f". Gap: median {ms(gaps[len(gaps) // 2])}, 99 of 100 below {ms(gaps[min(len(gaps) - 1, len(gaps) * 99 // 100)])}, largest {ms(gaps[-1])}"
        few = share["inside"] < 0.99 * len(rows)
        card.add(level, st["device"], "S19", "Result", "look" if few else "ok", text, "" if not few or share["unknown"] > share["outside"] else
                 "The table \"When something is wrong\" in how-to-meet-the-standard.md says what makes a gap large.")
    if raw_start is not None:
        truth(card, level, s, raw_start)
    faults = [x[6:] for x in rep.lines if x.startswith("FAIL")]
    good = sum(1 for x in rep.lines if x.startswith("PASS"))
    if faults and broken:
        card.add(3, "the session", "F8", "Session file", "look", f"it carries the faults named above ({len(faults)} of the checks find them)", "Fix the lines marked FAIL first.")
    else:
        card.rule(3, "the session", "F8", "Session file", faults, f"the checker of the reference package finds nothing wrong ({good} checks)",
                  "If you received this file from somebody else, check whether it was changed in transit: compare its SHA-256. If you created it from recordings, look at these first, then at the converter.")
    here, missing = {d["id"] for d in rec["devices"]}, [(m["device"], f"{m['device']}: {m['what']}" + (f" {m['why']}" if "why" in m else "")) for m in rec["missing"]]
    others = [words for device, words in missing if part and device not in here]
    faults = [words for device, words in missing if words not in others]
    if others:
        card.add(3, "the session", "D5", "Complete", "look", "; ".join(others), "Other devices took part. Check the folder that holds the recordings of all of them.")
    if faults or not others:
        card.rule(3, "the session", "D5", "Complete", faults, "every device that took part is there, with all its files",
                  "Deliver the missing files. Until then the session remains marked as not complete.")
    card.tests |= {"T9", "T11"} | ({"T8"} if len(rec["devices"]) > 1 else set())
    for name, a in s.file["attachments"].items():
        try:
            card.tests |= {"T13"} if name.startswith("calibration/") and calibration.measured(json.loads(bytes(a["data"]))) else set()
        except ValueError:
            pass                                          # the checker has already reported that it cannot be read


def truth(card: Card, level: int, s: "check_session.Session", start: int) -> None:
    """After a trial on one computer the correct answer is known, because both clocks are derived from one counter, and the rows
    of the simulated device carry what that counter showed (`raw_ns`)."""
    for d in s.record["devices"]:
        rows = [r[0] for st in s.record["streams"] if st["kind"] != "sync" and st["device"] == d["id"] and st["name"] in s.rows
                for r in s.rows[st["name"]] if "raw_ns" in r[0] and r[0]["mark"] != "unknown"]
        if rows:
            room = [r["gap_ns"] - abs(r["raw_ns"] - start - r["leader_ns"]) for r in rows]
            held = sum(1 for x in room if x >= 0)
            card.add(level, d["id"], "P1", "The promise", "ok" if held == len(rows) else "FAIL",
                     f"this was a trial on one computer, so the correct answer is known. For {held} of {len(rows)} rows it lies "
                     f"within the gap. The smallest margin is {ms(min(room))}")


# --- writing recordings: the leader and the follower of `try`, and `lead` ---------------------------------

STEP_NS = 1000        # the counter of an ordinary computer advances in smaller steps than this, so the kit states this as its step size (S2)


def counter() -> int:
    """A counter that no program sets and whose rate no time service changes."""
    if hasattr(time, "CLOCK_MONOTONIC_RAW"):
        return time.clock_gettime_ns(time.CLOCK_MONOTONIC_RAW)
    return time.perf_counter_ns()


def list_of(folder: str, session: str, device: str) -> dict:
    """The list of files that a device writes (D1)."""
    files = []
    for name in names_in(folder):
        if name != "files.json" and os.path.isfile(os.path.join(folder, name)):
            size, sha = size_and_sha(os.path.join(folder, name))
            files.append({"name": name, "bytes": size, "sha256": sha})
    return {"session": session, "device": device, "files": files}


def write_list(folder: str, session: str, device: str) -> None:
    with open(os.path.join(folder, "files.json"), "w") as fh:
        json.dump(list_of(folder, session, device), fh, indent=2)


def write_recording(folder: str, session: str, device: dict, streams: List[tuple]) -> None:
    os.makedirs(folder, exist_ok=False)
    for entry, rows in streams:
        with open(os.path.join(folder, entry["file"]), "w") as fh:
            fh.writelines(json.dumps(r, separators=(",", ":")) + "\n" for r in rows)
    with open(os.path.join(folder, "recording.json"), "w") as fh:
        json.dump({"layout": LAYOUT, "session": session, "device": device, "streams": [e for e, _ in streams], "time_of_day": None}, fh, indent=2)
    write_list(folder, session, device["id"])


def tick_stream(place: str) -> dict:
    return {"name": f"{place}/health/tick", "file": "tick.jsonl", "kind": "health", "instant": "sample", "own_ns": STEP_NS, "rate_hz": None, "changes": []}


class Leader:
    """Answers the messages of followers, and keeps the log. The messages are those of details/layouts.md."""

    def __init__(self, place: str, sock: socket.socket, loud: bool = False) -> None:
        self.place, self.sock, self.session = place, sock, secrets.token_hex(16)
        self.loud, self.told = loud, set()
        self.start = counter()
        self.log: List[dict] = []
        self.ticks: List[dict] = []
        self.seen, self.followers = set(), {}
        self.sock.settimeout(0.02)

    def clock(self) -> int:
        return counter() - self.start

    def refuse(self, sender: tuple, why: str) -> None:
        """A message that receives no answer. `lead` states the reason, once for each sender and reason."""
        if self.loud and (sender[0], why) not in self.told and len(self.told) < 50:
            self.told.add((sender[0], why))
            print(f"  no answer to {sender[0]}: {why}", flush=True)

    def run(self, stop: threading.Event) -> None:
        due = 0
        while not stop.is_set():
            now = self.clock()
            if now >= due:
                self.ticks.append({"seq": len(self.ticks), "device_ns": now})
                due = now + 100_000_000
            try:
                data, sender = self.sock.recvfrom(2048)
            except (socket.timeout, ConnectionError):
                continue
            received = self.clock() + STEP_NS                          # read after the message has arrived, plus one step to be on the safe side (S10)
            try:
                message = json.loads(data)
            except ValueError:
                message = None
            if not isinstance(message, dict):
                self.refuse(sender, "the message is not a JSON object")
                continue
            who = str(message.get("from", ""))[:40]
            if not re.fullmatch(r"[a-z0-9_]+", who):
                self.refuse(sender, f"`from` is {who!r}. A place has lower-case letters, digits and _ (F2)")
                continue
            if message.get("join"):
                self.followers[who] = sender[0]
                self.sock.sendto(json.dumps({"mutual_sync": VERSION, "session": self.session, "leader": self.place}).encode(), sender)
                continue
            number = message.get("f_rand")
            if message.get("session") != self.session:
                self.refuse(sender, f"{who} names another session. A follower joins anew for every recording (S8)")
                continue
            if not isinstance(number, str) or not re.fullmatch(r"[0-9a-f]{16,64}", number):
                self.refuse(sender, f"`f_rand` of {who} has to be a text of 16 to 64 digits and lower-case letters from a to f (S12)")
                continue
            if number in self.seen:
                self.refuse(sender, f"{who} used a random number again. Every message needs a new one (S12)")
                continue
            self.seen.add(number)
            mine = secrets.token_hex(8)
            sent = self.clock()                                         # read before the answer leaves (S10)
            self.sock.sendto(json.dumps({"mutual_sync": VERSION, "session": self.session, "from": self.place, "to": who, "f_rand": number,
                                         "l_rand": mine, "l_recv": received, "l_send": sent}).encode(), sender)
            self.log.append({"seq": len(self.log), "follower": who, "f_rand": number, "l_rand": mine,
                             "f_send": message.get("f_send") if whole(message.get("f_send")) else None, "l_recv": received, "l_send": sent})

    def write(self, folder: str) -> None:
        write_recording(folder, self.session, {"id": self.place, "role": "leader", "maker": "The kit for makers", "model": "A computer that leads",
                                               "serial": "none", "software": "kit " + VERSION, "clock_ppm": 200, "clock_step_ns": STEP_NS,
                                               "raw_start_ns": self.start},
                        [(tick_stream(self.place), self.ticks), ({"name": f"{self.place}/sync", "file": "sync.jsonl", "kind": "sync"}, self.log)])


FAULTS = {"set-back": "the clock is set back by 20 ms halfway through", "too-fast": "the clock runs 3000 ppm fast, and its maker states 20"}


def follow(address, place: str, seconds: float, every: float, folder: str, fault: Optional[str] = None) -> None:
    """A follower in a few lines: the exchange of messages, its log, and the recording. A device also needs the guard of rule S2,
    which follower.c contains. The clock of this follower simulates the clock of another device, which started 5 seconds
    earlier and runs 15 parts per million fast. The kit can therefore compare the result with the true times."""
    began = counter()
    zero, speed = began - 5_000_000_000, 3000 if fault == "too-fast" else 15

    def shows(raw: int) -> int:
        """What the simulated clock shows when the counter of this computer shows `raw`."""
        back = 20_000_000 if fault == "set-back" and raw - began > seconds * 5e8 else 0
        return (raw - zero) * (PPM + speed) // PPM - back

    def clock() -> int:
        return shows(counter())

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.connect(address)
    sock.settimeout(0.5)
    sock.send(json.dumps({"mutual_sync": VERSION, "join": True, "from": place}).encode())
    session = json.loads(sock.recv(2048))["session"]
    log, rows, waiting, answered, last = [], [], None, False, False
    begin, next_row, next_exchange = clock(), 0, 0
    end = begin + int(seconds * 1e9)
    while not last or (waiting and clock() < end + 1_000_000_000):      # one exchange before the first row, one after the last (S20)
        raw = counter()                                                 # one reading, for the row and for the true time
        now = shows(raw)
        over = now >= end
        if not over and now >= next_row and (answered or now >= begin + 1_000_000_000):       # it never waits long for the leader (S14)
            rows.append({"seq": len(rows), "device_ns": now, "raw_ns": raw})
            next_row = now + 10_000_000
        if now >= next_exchange or (over and not last):
            waiting = {"seq": len(log), "f_rand": secrets.token_hex(8), "l_rand": None, "f_send": clock(), "f_recv": None}
            log.append(waiting)                                         # logged even if no answer comes (S11)
            sock.send(json.dumps({"mutual_sync": VERSION, "session": session, "from": place, "f_rand": waiting["f_rand"], "f_send": waiting["f_send"]}).encode())
            next_exchange, last = now + int(every * 1e9), over
        if not select.select([sock], [], [], 0.001)[0]:
            continue
        data, received = sock.recv(2048), clock() + STEP_NS             # read after the message has arrived, plus one step (S10)
        answer = json.loads(data)
        if waiting and answer.get("session") == session and answer.get("f_rand") == waiting["f_rand"]:
            waiting.update(l_rand=answer["l_rand"], f_recv=received, l_recv=answer["l_recv"], l_send=answer["l_send"])
            waiting, answered = None, True                              # the first answer counts, later ones do not (S12)
    write_recording(folder, session, {"id": place, "role": "follower", "maker": "The kit for makers", "model": "A simulated device", "serial": "none",
                                      "software": "kit " + VERSION, "clock_ppm": 20, "clock_step_ns": STEP_NS},
                    [(tick_stream(place), rows), ({"name": f"{place}/sync", "file": "sync.jsonl", "kind": "sync"}, log)])


def cmd_try(args) -> int:
    out = args.out or os.path.join(tempfile.mkdtemp(prefix="mutual-sync-try-"), "recordings")
    os.makedirs(out)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", 0))
    leader, stop = Leader("kit", sock), threading.Event()
    thread = threading.Thread(target=leader.run, args=(stop,))
    thread.start()
    print(f"Two devices on this computer exchange messages for {args.seconds:g} seconds ..."
          + (f"\nA fault is introduced on purpose: {FAULTS[args.fault]}." if args.fault else ""))
    try:
        follow(sock.getsockname(), "hand_left", args.seconds, 0.5, os.path.join(out, "hand_left"), args.fault)
    finally:
        stop.set()
        thread.join()
        sock.close()
    leader.write(os.path.join(out, "kit"))
    print(f"Their recordings are in {out}. Delete the folder when you no longer need it.")
    return report(out, os.path.join(os.path.dirname(out), "session.mcap") if not args.out else None)


def cmd_lead(args) -> int:
    if os.path.exists(args.out):
        raise FileExistsError(17, "it exists already", args.out)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.bind((args.bind, args.port))
    except OSError as err:
        print(f"UDP port {args.port} cannot be used ({err.strerror}). Choose another one with --port.")
        return 2
    os.makedirs(args.out)
    for sign in (signal.SIGINT, signal.SIGTERM):                        # Ctrl-C, or `kill` if it runs in the background
        signal.signal(sign, signal.default_int_handler)
    leader, stop = Leader("kit", sock, loud=True), threading.Event()
    thread = threading.Thread(target=leader.run, args=(stop,))
    thread.start()
    where = "on every network of this computer (with --bind 127.0.0.1: for programs on this computer only)" if args.bind == "0.0.0.0" else f"at {args.bind}"
    print(f"This computer leads session {leader.session}.\nIt listens on UDP port {sock.getsockname()[1]}, {where}.\n"
          f"Start your device now. Press Ctrl-C when its recording is over." + (f" It stops by itself after {args.seconds:g} s." if args.seconds else ""), flush=True)
    try:
        end, before = time.monotonic() + args.seconds if args.seconds else None, 0
        while end is None or time.monotonic() < end:
            time.sleep(min(2, max(0.05, end - time.monotonic())) if end else 2)
            if len(leader.log) != before:
                before = len(leader.log)
                print(f"  {before} exchanges, with {', '.join(sorted({r['follower'] for r in leader.log}))}", flush=True)
    except KeyboardInterrupt:
        print()
    stop.set()
    thread.join()
    sock.close()
    leader.write(os.path.join(args.out, "kit"))
    print(f"The leader's recording is in {os.path.join(args.out, 'kit')}. Put the folder of your device beside it, then run:\n"
          f"  python3 {os.path.relpath(__file__)} check {args.out}")
    return 0


# --- check -----------------------------------------------------------------------------------------------

def report(path: str, out: Optional[str] = None) -> int:
    card = Card()
    print(f"\nREPORT CARD for {path}")
    if os.path.isfile(path):
        with open(path, "rb") as fh:
            first = fh.read(8)
        if first == b"\x89MCAP0\r\n":
            session_lines(card, path)
        else:
            check_heads(card, "", {os.path.basename(path): fuse.age_header(fuse.read_file(path))[0]})
        return card.print()
    if os.path.isfile(os.path.join(path, "recording.json")) or os.path.isfile(os.path.join(path, "files.json")):
        folders = [path]
    else:
        folders = [os.path.join(path, n) for n in names_in(path) if os.path.isdir(os.path.join(path, n))]
    if not folders:
        print("There is no recording in this folder.")
        return 2
    devices = [Device(f) for f in folders]
    usable = all([check_device(card, d) for d in devices])
    if usable and folders == [path] and devices[0].recording["device"]["role"] == "follower":
        card.add(2, "", "S11", "Both logs", "look", "this is the recording of a follower alone", "Check it together with the recording of its leader: "
                 "one folder that contains both. `kit.py lead` can act as the leader. If this device records alone, it is its own leader: the role is `leader` (S8).")
    elif usable:
        try:
            check_sessions(card, devices, out, part=folders == [path])
        except (KeyError, TypeError, ValueError, AttributeError) as err:
            card.add(2, "the session", "F11", "Layout", "FAIL", f"a value in a log of exchanges is missing or of the wrong type ({type(err).__name__}: {err})",
                     "Compare the logs with the example in details/layouts.md.")
    code = card.print()
    if not usable:
        print("The rest can be checked once these lines are fixed.")
    if out and not card.wrote:
        print("No session file was written." + (f" {out} is an older one, and not from this check." if os.path.isfile(out) else ""))
    return code if usable else code or 1


def cmd_check(args) -> int:
    return report(args.path, args.out)


# --- delivery -------------------------------------------------------------------------------------------------

SAFE_NAME = re.compile(r"(?!\.)[A-Za-z0-9._-]+(/(?!\.)[A-Za-z0-9._-]+)*")
NOT_A_VALUE = {"seq", "clock_run", "device_ns", "own_ns", "filled", "estimate_ns", "raw_ns"}


def size_and_sha(path: str) -> tuple:
    digest, size = hashlib.sha256(), 0
    with open(path, "rb") as fh:
        for piece in iter(lambda: fh.read(1 << 20), b""):
            digest.update(piece)
            size += len(piece)
    return size, digest.hexdigest()


def movement(folder: str) -> str:
    """The SHA-256 of what the motion sensors measured, without times and counters. It stays the same if somebody gives a
    recording a new session name and new images (D7). Empty if there is none, or if the files are encrypted."""
    values = []
    try:
        with open(os.path.join(folder, "recording.json"), "rb") as fh:
            streams = json.loads(fh.read())["streams"]
        for s in streams:
            if s["kind"] == "motion" and SAFE_NAME.fullmatch(s["file"]):
                with open(os.path.join(folder, s["file"]), "rb") as fh:
                    values += [{k: v for k, v in r.items() if k not in NOT_A_VALUE} for r in fuse.read_lines(fh.read())]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ""
    return hashlib.sha256(json.dumps(values, sort_keys=True).encode()).hexdigest() if any(values) else ""


def keep(source: str, target: str, listed: Optional[tuple] = None) -> Optional[str]:
    """Copies a file into the store and reads it back. The copy gets its name only if it matches the list (D2), so that an
    incomplete file never has that name. A file that is already there is never replaced: the new one is kept beside it (D4)."""
    os.makedirs(os.path.dirname(target), exist_ok=True)
    fresh = os.path.join(os.path.dirname(target), ".receiving")
    with open(source, "rb") as fh, open(fresh, "wb") as out:
        shutil.copyfileobj(fh, out, 1 << 20)
        out.flush()
        os.fsync(out.fileno())
    found = size_and_sha(fresh)
    if listed and found != listed:
        os.remove(fresh)
        return None
    place, n = target, 1
    while os.path.exists(place) and size_and_sha(place) != found:
        n += 1
        place = f"{target}.{n}"
    os.replace(fresh, place)                                   # the name is free, or the file of this name contains exactly the same bytes
    return place


def take(folder: str, store: str, known: List[dict]) -> tuple:
    """One device's recording. Returns (session, device, lines, refused, new), where each line is (result, file, words)."""
    with open(os.path.join(folder, "files.json"), "rb") as fh:
        doc = json.loads(fh.read())
    session, device = str(doc["session"]), str(doc["device"])
    if not re.fullmatch(r"[0-9a-f]{32}", session) or not re.fullmatch(r"[a-z][a-z0-9_]*", device):
        raise ValueError("its list names no session, or no device")
    if any(f["name"] == "recording.json" for f in doc["files"]) and os.path.isfile(os.path.join(folder, "recording.json")):
        with open(os.path.join(folder, "recording.json"), "rb") as fh:          # with the list of another session, the recording would be stored under an incorrect name
            try:
                inside = json.loads(fh.read())
                if (inside["session"], inside["device"]["id"]) != (session, device):
                    raise ValueError("files.json and recording.json name different sessions or devices")
            except (json.JSONDecodeError, KeyError, TypeError):
                pass                                                            # damaged: the comparison of its SHA-256 below reports this
    here = {k["name"]: k for k in known if (k["session"], k["device"]) == (session, device)}
    other = {k["sha256"]: k["session"] for k in known if k["session"] != session}
    place, lines, new = os.path.join(store, session, device), [], []
    for f in doc["files"]:
        name, listed = str(f["name"]), (f["bytes"], f["sha256"])
        source = os.path.join(folder, name)
        before = here.get(name)
        kept = os.path.join(place, before.get("stored_as", name)) if before and SAFE_NAME.fullmatch(name) else ""
        if not SAFE_NAME.fullmatch(name):
            lines.append(("refused", repr(name), "is not the name of a file inside a recording"))
        elif before and before["sha256"] == listed[1] and os.path.isfile(kept) and size_and_sha(kept) == listed:   # read back, every time (D2)
            lines.append(("repeat", name, "is here already"))
        elif before and before["sha256"] != listed[1]:
            lines.append(("refused", name, "another file of this name was confirmed before"))                     # D4
        elif not os.path.isfile(source) or not os.path.realpath(source).startswith(os.path.realpath(folder) + os.sep):
            lines.append(("refused", name, "is on the list, and it did not arrive" + (". The copy in the store is damaged or missing" if before else "")))
        else:
            if before:
                lines.append(("look", name, "the copy in the store was damaged or missing. It is stored again"))
            stored = keep(source, os.path.join(place, name), listed)
            if not stored:
                lines.append(("refused", name, f"has another {'size' if os.path.getsize(source) != listed[0] else 'SHA-256'} than its list says"))
                continue
            lines.append(("delivered", name, ""))
            new.append({"session": session, "device": device, "name": name, "bytes": listed[0], "sha256": listed[1]})
            if stored != os.path.join(place, name):
                new[-1]["stored_as"] = os.path.relpath(stored, place)
            if listed[1] in other:
                lines.append(("look", name, f"the same file arrived before, in session {other[listed[1]]}"))
    keep(os.path.join(folder, "files.json"), os.path.join(place, "files.json"))
    moved = movement(place) if new else ""
    if moved:
        before = [k["session"] for k in known if k.get("movement") == moved and k["session"] != session]
        if before:
            lines.append(("look", "the motion", f"the sensors measured exactly the same in session {before[0]}. This may be one recording under two names"))
        new[0]["movement"] = moved
    return session, device, lines, new


def cmd_receive(args) -> int:
    """What a receiver does (D2, D4, D5, D7, D8), with a folder as the store. An example to start from, which handles one delivery
    at a time."""
    os.stat(args.delivery)
    os.makedirs(args.store, exist_ok=True)
    register, known = os.path.join(args.store, "register.jsonl"), []
    if os.path.isfile(register):
        with open(register) as fh:
            known = [json.loads(line) for line in fh if line.strip()]
    folders = [args.delivery] if os.path.isfile(os.path.join(args.delivery, "files.json")) else [
        os.path.join(args.delivery, n) for n in names_in(args.delivery) if os.path.isfile(os.path.join(args.delivery, n, "files.json"))]
    if not folders:
        print("There is no list of files (files.json) in this delivery, so nothing can be confirmed (D1).")
        return 1
    bad, sessions = 0, {k["session"] for k in known}
    for n in names_in(args.delivery) if folders != [args.delivery] else []:
        if os.path.isdir(os.path.join(args.delivery, n)) and os.path.join(args.delivery, n) not in folders:
            print(f"\n{n} has no list of files (files.json), so none of its files can be confirmed (D1).")
            bad += 1
    counted, touched, twins = set(), set(), set()
    for folder in folders:
        try:
            session, device, lines, new = take(folder, args.store, known)
        except (ValueError, KeyError, TypeError) as err:
            print(f"\n{folder}\n    refused    everything: {err}")
            bad += 1
            continue
        with open(register, "a") as fh:                        # first the register, then the confirmation
            fh.writelines(json.dumps(k) + "\n" for k in new)
            fh.flush()
            os.fsync(fh.fileno())
        known += new
        touched.add(session)
        counted |= {session} if session not in sessions and new else set()
        print(f"\nsession {session}, {device}")
        for result in ("delivered", "repeat"):
            names = [name for r, name, _ in lines if r == result]
            if names:
                print(f"    {result:<10} {len(names)} file{'' if len(names) == 1 else 's'}: {', '.join(names)}")
        for result, name, words in lines:
            if result in ("refused", "look"):
                print(f"    {result:<10} {name}: {words}")
            twins |= {session} if result == "look" and "in session" in words else set()
        safe = [{"name": f, "sha256": next(k["sha256"] for k in known if (k["session"], k["device"], k["name"]) == (session, device, f))}
                for r, f, _ in lines if r in ("delivered", "repeat")]
        refused = [{"name": f, "why": why} for r, f, why in lines if r == "refused"]
        bad += len(refused)
        answer = os.path.join(args.store, session, device + ".confirmation.json")
        with open(answer, "w") as fh:
            json.dump({"session": session, "device": device, "confirmed": safe, "refused": refused}, fh, indent=2)
        print(f"    The confirmation is {answer}. The device may delete what it confirms, and nothing else (D3).")
    for session in sorted(touched):
        took_part, arrived, leads = set(), {k["device"] for k in known if k["session"] == session}, set()
        for device in arrived:                                 # the leader's log names every follower (D5)
            try:
                with open(os.path.join(args.store, session, device, "recording.json"), "rb") as fh:
                    leads |= {device} if json.loads(fh.read())["device"]["role"] == "leader" else set()
            except (OSError, ValueError, KeyError, TypeError):
                pass
            for k in known:
                if (k["session"], k["device"]) == (session, device) and k["name"].endswith("sync.jsonl"):
                    try:
                        with open(os.path.join(args.store, session, device, k["name"]), "rb") as fh:
                            took_part |= {r["follower"] for r in fuse.read_lines(fh.read()) if r.get("follower")}
                    except (OSError, ValueError):
                        pass
        if took_part - arrived:
            print(f"\nsession {session} is not complete: nothing has arrived from {', '.join(sorted(took_part - arrived))}, which took part (D5).")
        if arrived and not leads:
            print(f"\nsession {session} is not complete: the recording of its leader has not arrived (D5).")
    held = len({k["session"] for k in known})
    print(f"\nNew sessions: {len(counted)}" + (f" ({len(counted & twins)} of them may be a recording that arrived before under another name: see above)" if counted & twins else "")
          + f". In the register: {held} session{'' if held == 1 else 's'}, {len({(k['session'], k['device'], k['name']) for k in known})} files. A repeat is not counted (D7).")
    return 1 if bad else 0


# --- tests T2 and T3 -----------------------------------------------------------------------------------------

def read_table(path: str, need: List[str]) -> List[dict]:
    with open(path, newline="") as fh:
        rows = [{k.strip(): (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(fh)]
    if not rows or any(k not in rows[0] for k in need):
        raise SystemExit(f"The first line of {path} must name the columns: {', '.join(need)}")
    return rows


IMAGES, TAPS = 100, 20          # the minimum that T2 asks from every camera, and T3 from every sensor


def session_of(path: str, loaded: Optional[dict] = None) -> tuple:
    """(session record, rows of every stream) of a session file, of a folder of recordings, or of one device's folder."""
    if os.path.isdir(path):
        alone = os.path.isfile(os.path.join(path, "recording.json"))
        record, streams, _, _ = fuse.fuse(path, loaded=loaded or ({"device": fuse.load_device(path)} if alone else None))
        return record, {entry["name"]: rows for entry, rows, *_ in streams}
    s = check_session.Session(path)
    if s.record is None:
        raise SystemExit(f"{path} holds no session record (session.json).")
    return s.record, {name: [r[0] for r in rows] for name, rows in s.rows.items()}


class Placed:
    """The rows of a session, found by stream, run and seq. For T2 and T3."""

    def __init__(self, path: str) -> None:
        loaded, self.without_leader = None, ""
        if os.path.isfile(os.path.join(path, "recording.json")):
            recording, *rest = fuse.load_device(path)
            if recording and recording["device"]["role"] == "follower":         # read it as a device that records alone
                self.without_leader = recording["device"]["id"]
                recording = dict(recording, device=dict(recording["device"], role="leader"), streams=[s for s in recording["streams"] if s["kind"] != "sync"])
                print(f"This is the recording of {self.without_leader} without its leader, so the times of its own clock are compared.")
            loaded = {"device": (recording, *rest)}
        self.record, self.streams = session_of(path, loaded)
        if self.without_leader and any(r.get("clock_run") for rows in self.streams.values() for r in rows):
            raise SystemExit(f"The clock of {self.without_leader} began anew in this recording. Use a recording in which it did not, or one with its leader.")
        self.stream = {st["name"]: st for st in self.record["streams"]}
        self.rows = {(name, r.get("clock_run", 0), r["seq"]): r for name, rows in self.streams.items() for r in rows if "mark" in r}
        self.leader_ppm = next(d["clock_ppm"] for d in self.record["devices"] if d["role"] == "leader")
        self.first_line = set()

    def find(self, name: str, entry: dict, column: str) -> dict:
        try:
            key = (name, int(entry.get("clock_run") or 0), int(entry[column]))
        except ValueError:
            raise SystemExit(f"{column} of {name} is {entry[column]!r}. It has to be the seq of a row, a whole number.")
        if key not in self.rows:
            raise SystemExit(f"The session has no row with stream {key[0]}, run {key[1]}, seq {key[2]}.")
        return self.rows[key]

    def shift(self, name: str) -> Optional[int]:
        """What has to be added to the leader time of an image to get the moment of its exposure (S3)."""
        st = self.stream[name]
        return st.get("trigger_to_exposure_ns") if st["instant"] == "trigger" else 0

    def line(self, entry: dict) -> Optional[int]:
        """How much later than the first line of the image the line with the lamp began (S5). None if this is not known."""
        line_ns, line = self.stream[entry["stream"]].get("line_ns"), number(entry, "line") if entry.get("line") else None
        if line_ns and line is None and entry["stream"] not in self.first_line:
            self.first_line.add(entry["stream"])
            print(f"{entry['stream']} reads its images line by line, and the table does not state in which line the lamp was. "
                  "The first line is assumed. Add a column `line`.")
        return 0 if line == 0 else line_ns if line_ns is None else (line or 0) * line_ns

    def clock_of(self, board: str):
        """Returns three things: a function that gives the leader time and the gap of the moment when the clock of the board
        showed a certain time in a certain run, the device that this clock belongs to, and the own figure of the lamps. `board` is
        the stream whose own figure states how exactly the lamps follow that clock. The gap includes that figure (S16)."""
        mine = [st for st in self.record["streams"] if st["kind"] != "sync" and board in (st["name"], st["device"])]
        if not mine:
            raise SystemExit(f"The session has no stream {board}. Name the stream of the board, for example board/health/lamps. "
                             f"Streams: {', '.join(st['name'] for st in self.record['streams'] if st['kind'] != 'sync')}.")
        if len(mine) > 1:
            raise SystemExit(f"{board} has {len(mine)} streams. Name the one whose own figure states how exactly the lamps follow the clock: "
                             f"{', '.join(st['name'] for st in mine)}.")
        own, info = mine[0].get("own_ns"), next(d for d in self.record["devices"] if d["id"] == mine[0]["device"])
        if own is None or mine[0].get("instant") in NO_LIMIT_INSTANTS:
            raise SystemExit(f"{mine[0]['name']} has no bound on its error, so nothing can be compared with it. Stamp the pulse of the lamps when it arrives, "
                             "not when a program receives it (S3), and state the own figure of the stream (S4).")
        logs = {st["device"]: self.streams[st["name"]] for st in self.record["streams"] if st["kind"] == "sync"}
        exchanges = {} if info["role"] == "leader" else fuse.confirm(logs.get(info["id"], []), logs.get(self.record["leader"], []), info["id"])
        runs = {run: Run(info["allowance_ppm"], self.record["bar_ns"], part) for run, part in exchanges.items()}
        doubt = {x["clock_run"] for x in info.get("doubtful", [])}
        led = not any(d.get("doubtful") for d in self.record["devices"] if d["role"] == "leader")

        def at(shown: int, run: int) -> tuple:
            got = fuse.place(info["role"], "sample", shown, own, runs.get(run), self.record["bar_ns"], led and run not in doubt)
            return got["leader_ns"], got["gap_ns"]
        return at, info, own


def stated(st: dict, figure: int) -> str:
    """Whether a test confirms the own figure that a stream states."""
    own = st.get("own_ns")
    return "" if own is None else f". It states {ms(own)}" + (", and this test confirms that" if figure <= own else ": this test cannot confirm that")


def against_the_pace(rows: List[dict], st: dict):
    """How evenly the rows of one run of a sensor come. For stretches of ten seconds that overlap by half: every row, and how much
    later than an even pace it is (below zero: earlier). If the sensor measures evenly, a row that is stamped late is visible
    here. A delay that all rows share is not. `seq` counts the readings that were due, so a lost row does not affect the result.
    Rows with an own figure of their own are left out."""
    rows = [r for r in rows if own_of(r, st) == st.get("own_ns")]
    steps = sorted((b["device_ns"] - a["device_ns"]) / (b["seq"] - a["seq"]) for a, b in zip(rows, rows[1:]) if b["seq"] > a["seq"])
    many = max(20, int(10**10 / max(1, steps[len(steps) // 2]))) if steps else 20
    for first in range(0, max(1, len(rows) - many // 2), many // 2) if rows else ():
        part = rows[first:first + many]
        x = [r["seq"] - part[0]["seq"] for r in part]
        y = [r["device_ns"] - part[0]["device_ns"] for r in part]
        x_middle, y_middle = sum(x) / len(x), sum(y) / len(y)
        wide = sum((a - x_middle) ** 2 for a in x)
        pace = sum((a - x_middle) * (b - y_middle) for a, b in zip(x, y)) / wide if wide else 0
        yield [(b - y_middle - pace * (a - x_middle), r) for a, b, r in zip(x, y, part)]


def not_read(rows: List[dict], st: dict, read: set, step: int) -> List[dict]:
    """T2: the images in which the board was not read although they deviate further from an even pace than all those in which it
    was read, by more than two own figures and a lamp step. At most one that is late and one that is early."""
    found = []
    for sign in (1, -1):
        most = {True: (0, None), False: (0, None)}             # among the images that were read, and among the others
        for run in {r.get("clock_run", 0) for r in rows}:
            for stretch in against_the_pace([r for r in rows if r.get("clock_run", 0) == run and r["mark"] != "unknown"], st):
                for off, r in stretch:
                    known = (run, r["seq"]) in read
                    if sign * off > most[known][0]:
                        most[known] = (sign * off, r)
        if most[False][0] > most[True][0] + 2 * (st.get("own_ns") or 0) + step:
            found.append(most[False][1])
    return found


def outcome(failed: int, compared: bool, lacks: List[str], absent: List[str]) -> int:
    """The last line of T2 and T3. It says `pass` only if everything that the test asks for was there."""
    print("RESULT:", "FAIL" if failed else "nothing to compare" if not compared else
          "nothing failed, but " + ", and ".join(lacks) if lacks else
          "pass" + (f", for the streams in the table. Not in it: {', '.join(absent)}" if absent else ""))
    return 0 if compared and not failed else 1


def cmd_light(args) -> int:
    """T2. If the lamps are a stream of the session, every image is compared with them. In every case, every two images that were
    taken within a second are compared with each other."""
    s, seen, left_out, named = Placed(args.session), [], Counter(), set()
    at, place, its_own = s.clock_of(args.board) if args.board else (None, None, None)
    board_ppm = place["clock_ppm"] if place else args.board_ppm
    if board_ppm is None:
        raise SystemExit("Name the stream of the lamps in the session (--board), for example board/health/lamps. If they have none, give the clock figure of the board (--board-ppm).")
    for entry in read_table(args.table, ["stream", "seq", "board_ns"]):
        name = entry["stream"]
        row, shift = s.find(name, entry, "seq"), s.shift(name)
        later = s.line(entry)
        named.add(name)
        if row["mark"] == "unknown" or later is None:
            left_out["they are `unknown`" if later is not None else "their stream does not state the line-to-line delay (`line_ns`), and the lamp was not in line 0"] += 1
            continue
        seen.append((name, int(entry["seq"]), row["leader_ns"] + (shift or 0), row["gap_ns"], number(entry, "board_ns") - later, shift is None,
                     number(entry, "board_run") if entry.get("board_run") else row.get("clock_run", 0) if place and s.stream[name]["device"] == place["id"] else 0, row))
    failed, lacks, rooms = 0, [], {}

    def miss(words: str) -> None:
        nonlocal failed
        failed += 1
        if failed <= 5:
            print("FAIL  " + words)

    late: Dict[str, list] = {}
    sure: Dict[str, int] = {}
    if args.board:
        nowhere = 0
        for name, seq, time_in_file, gap, shown, no_delay, run, row in seen:
            if no_delay:
                continue
            own, one_clock = own_of(row, s.stream[name]), s.stream[name]["device"] == place["id"] and row.get("clock_run", 0) == run
            moment, its_gap = (shown, its_own) if one_clock and its_own is not None else at(shown, run)
            if moment is None:
                nowhere += 1
                continue
            if one_clock:                      # the device stamped the lamps itself, so no exchange is involved, only the two own figures
                time_in_file, gap = row["device_ns"] + s.shift(name), own
            allowed, off = gap + its_gap + args.step_ns, time_in_file - moment
            late.setdefault(name, []).append(off)
            sure[name] = max(sure.get(name, 0), abs(off) + allowed - own)       # what was seen, and what the comparison can hide
            rooms["against the board"] = min(allowed - abs(off), rooms.get("against the board", allowed))
            if abs(off) > allowed:
                miss(f"{name} seq {seq}: the file and the board differ by {ms(abs(off))}, more than the allowed {ms(allowed)}")
        for name, values in sorted(late.items()):
            middle = statistics.median(values)
            print(f"{name}, {len(values)} images against the board: stamped {ms(abs(middle))} too {'late' if middle > 0 else 'early'} (median), "
                  f"largest difference {ms(max(map(abs, values)))}")
        for name, values in sorted(late.items()):
            print(f"{name} against the board: its times can be off by up to {ms(rounded_up(sure[name]))}, as far as {len(values)} images can show"
                  + stated(s.stream[name], sure[name]))
        if late:
            print(f"This figure, multiplied by a safety factor, is an own figure that can be stated (S4), if the own figure of the lamps is correct: {ms(its_own)}."
                  + (" It becomes smaller if the device stamps the lamps itself, because no messages are then involved." if any(s.stream[x]["device"] != place["id"] for x in late) else ""))
        if nowhere:
            print(f"The board had no place on the timeline when {nowhere} of the images were taken. Look at its exchanges with `kit.py check`. "
                  "If its clock began anew in the session, the table needs a column `board_run`.")
            lacks.append(f"{nowhere} images could not be compared with the board")
    else:
        print("The lamps are not a stream of the session (--board), so a delay that all images share does not show here.")
        lacks.append("that is half of T2: let the board take part in the session, or let the device stamp the lamps itself")

    pairs, between = 0, {}
    seen.sort(key=lambda x: x[2])
    for i, a in enumerate(seen):
        for j in range(i + 1, len(seen)):
            b = seen[j]
            if b[2] - a[2] > 1_000_000_000:
                break
            if a[0] != b[0] and (a[5] or b[5]) or a[6] != b[6]:
                continue                       # an unknown delay from trigger to exposure, or two runs of the board
            apart = (b[2] - a[2]) - (b[4] - a[4])
            allowed = a[3] + b[3] + 2 * (args.step_ns + (its_own or 0)) + -(-(s.leader_ppm + board_ppm) * (b[2] - a[2]) // PPM)
            pairs += 1
            rooms["between two images"] = min(allowed - abs(apart), rooms.get("between two images", allowed))
            if a[0] != b[0]:
                key, value = ((a[0], b[0]), apart) if a[0] < b[0] else ((b[0], a[0]), -apart)
                between.setdefault(key, []).append(value)
            if abs(apart) > allowed:
                miss(f"{a[0]} seq {a[1]} and {b[0]} seq {b[1]}: board and file differ by {ms(abs(apart))}, more than the allowed {ms(allowed)}")
    for (a, b), values in sorted(between.items()):
        middle = statistics.median(values)
        first, second = (b, a) if middle > 0 else (a, b)
        print(f"{first} is stamped {ms(abs(middle))} later than {second} (median of {len(values)} pairs)")
    for why_not, n in left_out.items():
        print(f"Left out: {n} images, because {why_not}")
    print(f"T2: {len(seen)} images and {pairs} pairs of them, {failed} failed"
          + (". Smallest room: " + ", ".join(f"{ms(room)} {where}" for where, room in rooms.items()) if rooms else ""))
    lacks += [f"{name} does not state its delay from trigger to exposure, so its images were compared only with each other" for name in sorted({x[0] for x in seen if x[5]})]
    count = Counter(name for name, *_ in {(x[0], x[1], x[7].get("clock_run", 0)) for x in seen})      # an image that is in the table twice counts once
    few = sorted(name for name in named if count[name] < IMAGES)
    if few:
        lacks.insert(0, f"T2 asks for at least {IMAGES} images from every camera, and {few[0]} has {count[few[0]]}")
    for name in sorted(count):
        read = {(x[7].get("clock_run", 0), x[1]) for x in seen if x[0] == name}
        strays = [f"{r['seq']}" + (f" of run {r['clock_run']}" if r.get("clock_run") else "") for r in not_read(s.streams[name], s.stream[name], read, args.step_ns)]
        if strays:
            lacks.append(f"{name} seq {' and '.join(strays)} deviate{'s' if len(strays) == 1 else ''} further from an even pace than all its images in the table: read the board from {'it' if len(strays) == 1 else 'them'} too")
    return outcome(failed, bool(pairs or late), lacks, sorted(n for n, st in s.stream.items() if st["kind"] == "image" and n not in named))


def cmd_tap(args) -> int:
    """T3. One tap, registered by several sensors. Each gives an interval in which it happened, and these intervals must overlap.
    All taps together also show by how much, at most, one sensor can be stamped later than another."""
    s, taps, contacts, named = Placed(args.session), {}, {}, set()
    for entry in read_table(args.table, ["tap", "stream", "last_without", "first_with"]):
        name = entry["stream"]
        b, st, shift = s.find(name, entry, "first_with"), s.stream[name], s.shift(name)
        a = s.find(name, entry, "last_without") if entry["last_without"] else b     # empty: this row is the tap itself
        later, sound = s.line(entry) if st["kind"] == "image" else 0, st["instant"] == "block_start"
        named.add(name)
        why_not = ("a row is `unknown`" if "unknown" in (a["mark"], b["mark"]) else "its delay from trigger to exposure is not stated" if shift is None else
                   "its stream does not state the line-to-line delay (`line_ns`), and the lamp was not in line 0" if later is None else "")
        if why_not:
            print(f"left out: tap {entry['tap']} in {name}, {why_not}")
            continue
        start = end = shift + later            # what has to be added to the times of the two rows
        if st["kind"] == "image":
            if st["instant"] == "exposure_mid":
                start, end = start - (a["exposure_ns"] + 1) // 2, end - b["exposure_ns"] // 2
            end += b["exposure_ns"]            # the tap is visible if it happened before the exposure ended
        elif sound:                            # the click is somewhere in the block, or in one sample of it, plus or minus one
            travel, a = float(entry.get("metres") or 0) / 343 * 1e9, b
            if entry.get("sample") and st.get("sample_rate_hz"):
                first, last = ((number(entry, "sample") + k) * 1e9 / st["sample_rate_hz"] for k in (-1, 1))
            elif st.get("rate_hz"):
                first, last = 0, 1.02e9 / st["rate_hz"]
            else:
                raise SystemExit(f"{name} states neither how many samples nor how many blocks it has per second.")
            start, end = int((first - travel) // 1), -int((travel - last) // 1)
        usual = own_of(a, st) == own_of(b, st) == st.get("own_ns")              # not a row with an own figure of its own
        taps.setdefault(entry["tap"], []).append((name, a["leader_ns"] + start - a["gap_ns"], b["leader_ns"] + end + b["gap_ns"],
                                                  a["device_ns"] + start, b["device_ns"] + end, b.get("clock_run", 0) if usual else None))
        if not entry["last_without"] and not sound:
            contacts.setdefault(entry["tap"], []).append((name, b["device_ns"], own_of(b, st), b.get("clock_run", 0)))
    pairs = failed = 0
    limits: Dict[tuple, list] = {}
    failed_taps = set()
    for tap, seen in taps.items():
        for i, one in enumerate(seen):
            for other in seen[i + 1:]:
                (a, start1, end1), (b, start2, end2) = (x[:3] for x in sorted((one, other)))
                pairs += 1
                limits.setdefault((a, b), []).append((start1 - end2, end1 - start2))
                room = min(end1, end2) - max(start1, start2)
                if room < 0:
                    failed, failed_taps = failed + 1, failed_taps | {tap}
                    print(f"FAIL  tap {tap}: the intervals of {a} and {b} are {ms(-room)} apart")
    for (a, b), stretches in sorted(limits.items()):
        least, most = max(x for x, _ in stretches), min(x for _, x in stretches)
        if least > most:
            print(f"{a} and {b}: no single delay explains these {len(stretches)} taps")
            continue
        if most < 0:                           # say "later", whichever of the two it is
            a, b, least, most = b, a, -most, -least
        print(f"{a} is stamped {ms(least)} to {ms(most)} later than {b}, as far as {len(stretches)} taps can show" if least > 0 else
              f"{a} and {b} are stamped alike, as far as {len(stretches)} taps can show: {a} at most {ms(most)} later, and {b} at most {ms(-least)} later")
    off = how_far_off(s, taps, contacts)
    for line in off:
        print(line)
    if any(" can be off by up to " in line for line in off):
        print(f"This figure, multiplied by a safety factor, is an own figure that can be stated (S4), if the own figure of the contact is correct: {ms(max(own for seen in contacts.values() for _, _, own, _ in seen))}. "
              "More taps at irregular intervals make it smaller.")
    devices = {s.stream[name]["device"] for name in named}
    if len(devices) == 1 and (len(s.record["devices"]) > 1 or s.without_leader):
        print(f"All these sensors belong to {devices.pop()}, so this shows nothing about the time between two devices. For that, another device has to register the taps too.")
    print(f"T3: {len(taps)} taps, {len(failed_taps)} failed. {pairs} pairs of sensors compared, {failed} of them failed")
    count, lacks = Counter(name for seen in taps.values() for name in {x[0] for x in seen}), []
    few = sorted(name for name in named if count[name] < TAPS)
    if few:
        lacks.append(f"T3 asks for at least {TAPS} taps from every sensor, and {few[0]} has {count[few[0]]}")
    if set(taps) - set(contacts):
        lacks.append("T3 asks for a contact that stamps every tap: without it, a delay that all these sensors share does not show")
    return outcome(failed, bool(pairs), lacks, sorted(n for n, st in s.stream.items() if n not in named and st["device"] in {s.stream[x]["device"] for x in named}
                                                     and st["kind"] not in ("sync", "health", "tag", "pose")))


def how_far_off(s: Placed, taps: Dict[str, list], contacts: Dict[str, list]) -> List[str]:
    """For every sensor on the device of the contact: how far its times can be off. One clock stamps both, so no exchange and no
    gap is involved, only the own figure of the contact. The figure has two parts. The taps show how large a delay that all rows
    share can be. How far the rows deviate from an even pace shows how much the delay can change from row to row. For images, T2
    is the more precise test."""
    limits: Dict[str, list] = {}
    runs: Dict[str, set] = {}
    for tap, seen in taps.items():
        for contact, moment, own, run in contacts.get(tap, []):
            for name, _, _, start, end, its_run in seen:
                if name != contact and its_run == run and s.stream[name]["device"] == s.stream[contact]["device"] and s.stream[name]["kind"] != "image":
                    limits.setdefault(name, []).append((start - moment - own, end - moment + own))
                    runs.setdefault(name, set()).add(run)
    lines = []
    for name, stretches in sorted(limits.items()):
        # A delay that all rows share is at most `most`, because one row after a tap was no later than that. It is at least
        # `least`.
        # If the delay changes by up to `strays` from row to row, that of every row is between `least - strays` and `most +
        # strays`.
        least, most = max(x for x, _ in stretches), min(x for _, x in stretches)
        st, told, strays = s.stream[name], f"as far as {len(stretches)} taps can show", None
        if st.get("rate_hz"):
            strays = rounded_up(max(max(off for off, _ in stretch) - min(off for off, _ in stretch) for run in runs[name]
                                    for stretch in against_the_pace([r for r in s.streams[name] if r.get("clock_run", 0) == run], st)))
        if least - most > (strays or 0):
            lines.append(f"{name} against the contact: its times are off by {ms(max(abs(least), abs(most)))} or more, and by {ms(least - most)} more at some taps than at others")
        elif strays is None:
            lines.append(f"{name} against the contact: a delay that all its rows share is {ms(rounded_up(max(abs(least), abs(most))))} at most, {told}. "
                         "It has no fixed rate (`rate_hz`), so its rows do not show whether the delay changes from one to the next")
        else:
            figure = rounded_up(max(abs(least - strays), abs(most + strays)))
            lines.append(f"{name} against the contact: its times can be off by up to {ms(figure)}, {told}: {ms(figure - strays)} for a delay that all its rows share, "
                         f"and {ms(strays)} because its rows deviate that far from an even pace" + stated(st, figure))
    return lines


# --- the statement --------------------------------------------------------------------------------------------

def readable_files(path: str, device: str) -> List[str]:
    """The files of a device that are not encrypted, as its own list names them. A session file does not name them (L6)."""
    for folder in [path] + [os.path.join(path, n) for n in names_in(path)] if os.path.isdir(path) else []:
        try:
            with open(os.path.join(folder, "files.json"), "rb") as fh:
                doc = json.loads(fh.read())
            if doc["device"] == device:
                return [f["name"] for f in doc["files"] if not f["name"].endswith(".age")] + ["files.json"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return []


def calibration_of(path: str, device: str) -> Tuple[str, List[dict]]:
    """How the calibration of one device was made, and its values (F6). Both empty if there is none that can be read."""
    try:
        if os.path.isdir(path):
            here = [f for f in [path] + [os.path.join(path, n) for n in names_in(path)] if os.path.isfile(os.path.join(f, "calibration.json"))]
            read = [fuse.read_file(os.path.join(f, "calibration.json")) for f in here]
        else:
            read = [a["data"] for name, a in check_session.Session(path).file["attachments"].items() if name == f"calibration/{device}.json"]
        cal = next(c for c in (json.loads(bytes(data)) for data in read) if c["device"] == device)
        good = all(is_text(v["what"]) and is_text(v["stream"]) and v["source"] in calibration.SOURCES for v in cal["values"])
        return (str(cal.get("method") or ""), cal["values"]) if good else ("", [])
    except (OSError, ValueError, KeyError, TypeError, StopIteration):
        return "", []


def cmd_statement(args) -> int:
    """A draft of the statement (C2). What the recording states is filled in, and what only the maker knows is left blank."""
    record, rows = session_of(args.path)
    logs = {st["device"]: rows.get(st["name"], []) for st in record["streams"] if st["kind"] == "sync"}
    leader = next(d for d in record["devices"] if d["role"] == "leader")
    blank = "________"
    if args.device and args.device not in [d["id"] for d in record["devices"]]:
        print(f"This recording has no device {args.device}. Devices: {', '.join(d['id'] for d in record['devices'])}.")
        return 2
    wide = max(18, *(len(name) + 2 for name in rows))

    def line(name, text):
        parts = textwrap.wrap(text, 92 - wide, break_on_hyphens=False) or [""]
        print(f"{name:<{wide}}{parts[0]}")
        for p in parts[1:]:
            print(" " * wide + p)

    for dev in record["devices"]:
        if args.device and dev["id"] != args.device:
            continue
        mine = [st for st in record["streams"] if st["device"] == dev["id"] and st["kind"] != "sync"]
        print()
        line("Statement for", f"{dev['model']}, software {dev['software']}. Converter: {record['made_by']}.")
        line("Date", blank)
        line("Levels", f"{blank} (mutual Sync Device, mutual Sync Session, mutual Fusion Record, mutual Fusion Locked: only those whose tests you have passed)")
        line("Clock", f"{blank} (which counter). Whether a program or a time service can set it, or change its speed: {blank}. "
             f"What the device does if a reading is ever smaller than the last: {blank} (S2). Steps of {dev['clock_step_ns']} ns. "
             f"Clock figure {dev['clock_ppm']} ppm between {blank} and {blank} °C (data sheet or test: {blank}).")
        for st in mine:
            delay = "" if st.get("instant") != "trigger" else " Delay from trigger to exposure: " + (
                "unknown." if st.get("trigger_to_exposure_ns") is None else f"{st['trigger_to_exposure_ns']} ns.")
            line(st["name"], f"Instant: {st.get('instant')}.{delay} Own figure {st.get('own_ns')} ns. Behind it: test report {blank}, of {blank} (month), on {blank} units, "
                 f"at {blank} (temperature, load), with software {blank}. Largest error that the test cannot rule out: {blank} ns, times a safety factor of {blank} (S4).")
        line("Filled-in times", f"{blank} (when the device fills in a time, and how a tester can cause this, S6)")
        if len(record["devices"]) > 1:
            text = f"Exchanges over {blank} (radio, cable)"
            sent = sorted(r["f_send"] for r in logs.get(dev["id"], []) if whole(r.get("f_send")))
            if dev["role"] == "follower" and len(sent) > 2:
                text += f", every {statistics.median(b - a for a, b in zip(sent, sent[1:])) / 1e9:.1f} seconds"
            text += f". Stamps are read by {blank} (what reads them, and when, S10). "
            others = [r for r in logs.get(leader["id"], []) if r.get("follower") == dev["id"]]
            if dev["role"] == "follower" and others:
                text += "The messages carry their send stamps. " if any(r.get("f_send") is not None for r in others) else "The messages do not carry their send stamps. "
            text += f"How exchanges are confirmed: {blank} (S12). The random numbers come from {blank}."
            gaps = sorted(r["gap_ns"] for st in mine for r in rows[st["name"]] if r["gap_ns"] is not None)
            if gaps and dev["role"] == "follower":
                text += (f" This recording was led by {leader['model']}, software {leader['software']}. In it, 99 of 100 rows had a gap below "
                         f"{ms(gaps[min(len(gaps) - 1, len(gaps) * 99 // 100)])}. The largest gap was {ms(gaps[-1])}. Test report: {blank}.")
            line("Between devices", text)
        lock = record.get("lock") or {}
        if lock.get("state") == "on":
            line("Lock", f"Format: {lock.get('format')}. Recipients of the kinds {', '.join(lock.get('recipient_kinds') or [])}. If one of them is not post-quantum, "
                 f"what that means: {blank} (L3). How many recipients a device accepts, and where it stores them: {blank}. "
                 f"Who can switch the lock, and who can change the recipients: {blank} (L7). Where the private key can be kept: {blank} (L9). "
                 f"Files that stay readable: {', '.join(lock.get('readable') or readable_files(args.path, dev['id'])) or blank}, because {blank} (L6). "
                 f"Every other way out of the device: {blank} (L10). What the lock does not do: {blank} (L8).")
        else:
            line("Lock", f"Not claimed. (The lock was off in this recording. For the level mutual Fusion Locked, make the draft from a recording with the lock on.)")
        method, values = calibration_of(args.path, dev["id"])
        if values:
            by = {source: ", ".join(dict.fromkeys(f"{v['what']} of {v['stream']}" for v in values if v["source"] == source)) for source in calibration.SOURCES}
            errors = [v["value"] for v in values if v["what"] == calibration.QUALITY and v["value"] is not None]
            turned = any(v["what"] == "rotation" and v["source"] == "measured" and st["kind"] == "motion" for v in values for st in mine if st["name"] == v["stream"])
            line("Calibration", " ".join(f"{word}: {by[source]}." for source, word in zip(calibration.SOURCES, ("Measured on every unit", "From the design", "Unknown")) if by[source])
                 + f" Method: {method or blank}" + (f" Its largest reprojection error in this recording: {max(errors)} px. No unit has more than {blank} px (T13, test report {blank})." if errors else "")
                 + (f" No motion sensor is turned by more than {blank} degrees against what its calibration states (T13, test report {blank})." if turned else "")
                 + f" When a unit is calibrated again: {blank} (F6).")
        what = sorted({c["what"] for st in mine for c in st.get("changes") or []})
        line("Declared changes", (", ".join(what) + f": {blank} (where, with which settings, and for a change that is made for privacy the measured figures, F4)") if what else "None.")
        line("Not mixed", f"{blank} (your assurance that no row is joined, moved, dropped or repeated, F3)")
        coded = sorted({(st["encoding"], fuse.payload.SCHEMAS[st["encoding"]]) for st in mine if st.get("encoding") in fuse.payload.SCHEMAS})
        if coded:
            line("Contents", ", ".join(f"{encoding} as {schema}" for encoding, schema in coded) + " (F8).")
        line("Signatures", blank)
        line("Deleting", f"{blank} (when the device deletes a recording, and how it knows that a confirmation is genuine, D3)")
        line("Not claimed", f"That cameras on different devices expose at the same instant. Anything about the time of day. {blank}")
    print("\nThis is a draft. Fill in every blank, and compare the result with the table of rule C2 (details/claims.md), which\n"
          "is decisive. Every figure needs a test report (T6) before you say that a product meets the standard.")
    return 0


def main(argv: List[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True, metavar="COMMAND")
    c = sub.add_parser("try", help="two devices on this computer, then the report card")
    c.add_argument("--seconds", type=float, default=10)
    c.add_argument("--fault", choices=sorted(FAULTS), help="break the clock of the follower on purpose: " + "; ".join(f"{k}: {v}" for k, v in FAULTS.items()))
    c.add_argument("--out", help="a new folder for the recordings (otherwise a temporary one)")
    c.set_defaults(run=cmd_try)
    c = sub.add_parser("check", help="the report card of a recording")
    c.add_argument("path")
    c.add_argument("--out", help="also write the session file here (.mcap)")
    c.set_defaults(run=cmd_check)
    c = sub.add_parser("lead", help="act as the leader for a device of yours")
    c.add_argument("out", help="a new folder for the leader's recording")
    c.add_argument("--port", type=int, default=47123)
    c.add_argument("--bind", default="0.0.0.0", help="the address to listen on (127.0.0.1: this computer only)")
    c.add_argument("--seconds", type=float, default=0, help="stop after this many seconds")
    c.set_defaults(run=cmd_lead)
    c = sub.add_parser("receive", help="take delivery of recordings (D1 to D5, D7, D8), with a folder as the store")
    c.add_argument("store", help="the folder of the receiver: files, register and confirmations")
    c.add_argument("delivery", help="the folder of one device, or a folder with one folder for every device")
    c.set_defaults(run=cmd_receive)
    c = sub.add_parser("light", help="test T2 from a table: stream, seq, board_ns, and if needed line, clock_run and board_run")
    c.add_argument("session", help="a session file, or a folder of recordings")
    c.add_argument("table")
    c.add_argument("--step-ns", type=int, required=True, help="how long one lamp of the board is lit")
    c.add_argument("--board", metavar="STREAM", help="the stream of the lamps in the session, for example board/health/lamps")
    c.add_argument("--board-ppm", type=int, help="the clock figure of the board, if the lamps have no stream in the session")
    c.set_defaults(run=cmd_light)
    c = sub.add_parser("tap", help="test T3 from a table: tap, stream, last_without, first_with")
    c.add_argument("session", help="a session file, or a folder of recordings")
    c.add_argument("table")
    c.set_defaults(run=cmd_tap)
    c = sub.add_parser("statement", help="a draft of the statement")
    c.add_argument("path")
    c.add_argument("--device", help="only this device")
    c.set_defaults(run=cmd_statement)
    args = p.parse_args(argv)
    try:
        return args.run(args)
    except FileExistsError as err:
        print(f"{err.filename} exists already. Give the name of a new folder.")
    except FileNotFoundError as err:
        print(f"There is no {err.filename}.")
    except fuse.CannotFuse as err:
        print(f"This recording cannot be used: {err}.")
    except (check_session.mcap_min.Malformed, struct.error) as err:
        print(f"This session file cannot be read: {err}.")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
