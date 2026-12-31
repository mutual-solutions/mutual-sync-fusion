#!/usr/bin/env python3
"""A small MCAP writer and reader. Standard library only.

MCAP is an open container for time-stamped streams (https://mcap.dev/spec).
This file covers only what a mutual Fusion session file needs: schemas, channels,
messages, attachments, one metadata record, and a summary section so that other
programs find them quickly.

The writer puts messages into chunks of about 1 MiB, does not compress them, and
writes the indexes that let a reader jump to a time. The reader reads messages
inside and outside chunks, as long as the chunks are not compressed. For
compressed chunks (lz4, zstd) use a full MCAP library.

All numbers in an MCAP file are little-endian.
"""

import mmap
import os
import struct
import zlib
from typing import BinaryIO, Dict, List, Optional, Tuple

MAGIC = b"\x89MCAP0\r\n"

OP_HEADER = 0x01
OP_FOOTER = 0x02
OP_SCHEMA = 0x03
OP_CHANNEL = 0x04
OP_MESSAGE = 0x05
OP_CHUNK = 0x06
OP_MESSAGE_INDEX = 0x07
OP_CHUNK_INDEX = 0x08
OP_ATTACHMENT = 0x09
OP_ATTACHMENT_INDEX = 0x0A
OP_STATISTICS = 0x0B
OP_METADATA = 0x0C
OP_METADATA_INDEX = 0x0D
OP_SUMMARY_OFFSET = 0x0E
OP_DATA_END = 0x0F

CHUNK_BYTES = 1 << 20


def _string(text: str) -> bytes:
    raw = text.encode("utf-8")
    return struct.pack("<I", len(raw)) + raw


def _string_map(mapping: Dict[str, str]) -> bytes:
    body = b"".join(_string(k) + _string(v) for k, v in mapping.items())
    return struct.pack("<I", len(body)) + body


def _record(op: int, body: bytes) -> bytes:
    return struct.pack("<BQ", op, len(body)) + body


class Writer:
    """Writes one MCAP file. Call the methods in any order, then finish()."""

    def __init__(self, fh: BinaryIO, profile: str, library: str) -> None:
        self._fh = fh
        self._pos = 0
        self._crc = 0
        self._schemas: List[bytes] = []
        self._channels: List[bytes] = []
        self._counts: Dict[int, int] = {}
        self._attachments: List[bytes] = []   # Attachment Index records
        self._metadata: List[bytes] = []      # Metadata Index records
        self._chunks: List[bytes] = []        # Chunk Index records
        self._chunk = bytearray()             # the message records of the open chunk
        self._chunk_index: Dict[int, List[Tuple[int, int]]] = {}
        self._chunk_first = 0
        self._chunk_last = 0
        self._messages = 0
        self._first: Optional[int] = None
        self._last: Optional[int] = None
        self._put(MAGIC)
        self._put(_record(OP_HEADER, _string(profile) + _string(library)))

    def _put(self, raw: bytes) -> int:
        at = self._pos
        self._fh.write(raw)
        self._pos += len(raw)
        self._crc = zlib.crc32(raw, self._crc)
        return at

    def schema(self, name: str, encoding: str, data: bytes) -> int:
        sid = len(self._schemas) + 1
        rec = _record(OP_SCHEMA, struct.pack("<H", sid) + _string(name) + _string(encoding)
                      + struct.pack("<I", len(data)) + data)
        self._schemas.append(rec)
        self._put(rec)
        return sid

    def channel(self, schema_id: int, topic: str, message_encoding: str,
                metadata: Optional[Dict[str, str]] = None) -> int:
        cid = len(self._channels) + 1
        rec = _record(OP_CHANNEL, struct.pack("<HH", cid, schema_id) + _string(topic)
                      + _string(message_encoding) + _string_map(metadata or {}))
        self._channels.append(rec)
        self._counts[cid] = 0
        self._put(rec)
        return cid

    def message(self, channel_id: int, sequence: int, log_time: int, data: bytes) -> None:
        """publish_time is written equal to log_time."""
        rec = _record(OP_MESSAGE, struct.pack("<HIQQ", channel_id, sequence & 0xFFFFFFFF,
                                              log_time, log_time) + data)
        if self._chunk and len(self._chunk) + len(rec) > CHUNK_BYTES:
            self._close_chunk()
        if not self._chunk:
            self._chunk_first = self._chunk_last = log_time
        self._chunk_first = min(self._chunk_first, log_time)
        self._chunk_last = max(self._chunk_last, log_time)
        self._chunk_index.setdefault(channel_id, []).append((log_time, len(self._chunk)))
        self._chunk += rec
        self._counts[channel_id] += 1
        self._messages += 1
        if self._first is None or log_time < self._first:
            self._first = log_time
        if self._last is None or log_time > self._last:
            self._last = log_time

    def _close_chunk(self) -> None:
        """Write the open chunk, then one Message Index record for each channel
        that has a message in it."""
        if not self._chunk:
            return
        inner = bytes(self._chunk)
        chunk = _record(OP_CHUNK,
                        struct.pack("<QQQI", self._chunk_first, self._chunk_last, len(inner),
                                    zlib.crc32(inner))
                        + _string("") + struct.pack("<Q", len(inner)) + inner)
        at = self._put(chunk)
        index_start = self._pos
        offsets = b""
        for cid in sorted(self._chunk_index):
            entries = b"".join(struct.pack("<QQ", t, off) for t, off in self._chunk_index[cid])
            where = self._put(_record(OP_MESSAGE_INDEX,
                                      struct.pack("<HI", cid, len(entries)) + entries))
            offsets += struct.pack("<HQ", cid, where)
        self._chunks.append(_record(
            OP_CHUNK_INDEX,
            struct.pack("<QQQQ", self._chunk_first, self._chunk_last, at, len(chunk))
            + struct.pack("<I", len(offsets)) + offsets
            + struct.pack("<Q", self._pos - index_start) + _string("")
            + struct.pack("<QQ", len(inner), len(inner))))
        self._chunk = bytearray()
        self._chunk_index = {}

    def attachment(self, name: str, media_type: str, data: bytes, log_time: int = 0) -> None:
        self._close_chunk()
        fields = (struct.pack("<QQ", log_time, 0) + _string(name) + _string(media_type)
                  + struct.pack("<Q", len(data)) + data)
        rec = _record(OP_ATTACHMENT, fields + struct.pack("<I", zlib.crc32(fields)))
        at = self._put(rec)
        self._attachments.append(_record(
            OP_ATTACHMENT_INDEX,
            struct.pack("<QQQQQ", at, len(rec), log_time, 0, len(data))
            + _string(name) + _string(media_type)))

    def metadata(self, name: str, mapping: Dict[str, str]) -> None:
        self._close_chunk()
        rec = _record(OP_METADATA, _string(name) + _string_map(mapping))
        at = self._put(rec)
        self._metadata.append(_record(OP_METADATA_INDEX,
                                      struct.pack("<QQ", at, len(rec)) + _string(name)))

    def finish(self) -> None:
        self._close_chunk()
        # The data section ends with Data End. Its CRC covers every byte before it.
        self._put(_record(OP_DATA_END, struct.pack("<I", self._crc)))

        # The summary: copies of schemas and channels, the indexes, the statistics.
        summary_start = self._pos
        crc = 0
        groups: List[Tuple[int, int, int]] = []

        def put(raw: bytes) -> None:
            nonlocal crc
            self._fh.write(raw)
            self._pos += len(raw)
            crc = zlib.crc32(raw, crc)

        def group(op: int, recs: List[bytes]) -> None:
            if not recs:
                return
            start = self._pos
            for rec in recs:
                put(rec)
            groups.append((op, start, self._pos - start))

        counts = b"".join(struct.pack("<HQ", cid, n) for cid, n in sorted(self._counts.items()))
        statistics = _record(
            OP_STATISTICS,
            struct.pack("<QHIIIIQQ", self._messages, len(self._schemas), len(self._channels),
                        len(self._attachments), len(self._metadata), len(self._chunks),
                        self._first or 0, self._last or 0)
            + struct.pack("<I", len(counts)) + counts)

        group(OP_SCHEMA, self._schemas)
        group(OP_CHANNEL, self._channels)
        group(OP_CHUNK_INDEX, self._chunks)
        group(OP_ATTACHMENT_INDEX, self._attachments)
        group(OP_METADATA_INDEX, self._metadata)
        group(OP_STATISTICS, [statistics])

        summary_offset_start = self._pos
        for op, start, length in groups:
            put(_record(OP_SUMMARY_OFFSET, struct.pack("<BQQ", op, start, length)))

        # The footer. Its CRC covers the summary and the footer up to the CRC itself.
        head = struct.pack("<BQQQ", OP_FOOTER, 20, summary_start, summary_offset_start)
        crc = zlib.crc32(head, crc)
        self._fh.write(head + struct.pack("<I", crc) + MAGIC)
        self._pos += len(head) + 4 + len(MAGIC)


# --- reading ------------------------------------------------------------------

def _check_summary(buf, out, summary, chunks, indexed, places, footer, problems) -> None:
    """Checks whether the summary section agrees with the content of the data section."""
    listed = 0
    for chunk in chunks.values():
        per_channel = {}
        for cid, _seq, _t in chunk["messages"].values():
            per_channel[cid] = per_channel.get(cid, 0) + 1
        chunk["per_channel"] = per_channel
        if chunk["size"] != len(chunk["inner"]):
            problems.append("a chunk is not as long as it states")
    spans = {}
    for op, body, at in summary:
        spans.setdefault(op, [at, at])[1] = at + 9 + len(body)
        if op == OP_CHUNK_INDEX:
            listed += 1
            t0, t1, start, length = struct.unpack_from("<QQQQ", body, 0)
            (n,) = struct.unpack_from("<I", body, 32)
            offsets = [struct.unpack_from("<HQ", body, 36 + k) for k in range(0, n, 10)]
            p = 36 + n
            (index_bytes,) = struct.unpack_from("<Q", body, p)
            compression, p = _get_string(body, p + 8)
            compressed, uncompressed = struct.unpack_from("<QQ", body, p)
            chunk = chunks.get(start)
            if (chunk is None or chunk["length"] != length or chunk["times"] != (t0, t1)
                    or compression or compressed != len(chunk["inner"])
                    or uncompressed != chunk["size"] or index_bytes != chunk["index_bytes"]):
                problems.append("a chunk index does not match its chunk")
                continue
            counted = {}
            for cid, where in offsets:
                entry = indexed.get(where)
                if entry is None or entry[0] != cid or entry[2] is not chunk:
                    problems.append("a chunk index points to the wrong message index")
                    break
                counted[cid] = len(entry[1])
            else:
                if offsets and counted != chunk["per_channel"]:
                    problems.append("a chunk has messages that its index does not list")
        elif op == OP_ATTACHMENT_INDEX:
            start, length = struct.unpack_from("<QQ", body, 0)
            name, _p = _get_string(body, 40)
            if places.get(start) != (OP_ATTACHMENT, length, name):
                problems.append(f"the index entry of attachment {name} points to the wrong place")
        elif op == OP_METADATA_INDEX:
            start, length = struct.unpack_from("<QQ", body, 0)
            name, _p = _get_string(body, 16)
            if places.get(start) != (OP_METADATA, length, name):
                problems.append(f"the index entry of metadata {name} points to the wrong place")
        elif op == OP_SUMMARY_OFFSET:
            group_op, start, length = struct.unpack_from("<BQQ", body, 0)
            if spans.get(group_op) != [start, start + length]:
                problems.append("a summary offset points to the wrong place")
    if listed and listed != len(chunks):
        problems.append("the summary does not list every chunk")
    if footer is not None:
        summary_start, offsets_start, _crc, _at = footer
        if summary and summary_start != summary[0][2]:
            problems.append("the footer points to the wrong start of the summary")
        first = next((at for op, _b, at in summary if op == OP_SUMMARY_OFFSET), 0)
        if offsets_start != first:
            problems.append("the footer points to the wrong start of the summary offsets")
    stats = out["statistics"]
    if stats is not None:
        times = [m[2] for m in out["messages"]]
        have = {"messages": len(out["messages"]), "schemas": len(out["schemas"]),
                "channels": len(out["channels"]), "attachments": len(out["attachments"]),
                "metadata": len(out["metadata"]), "chunks": len(chunks),
                "first": min(times) if times else 0, "last": max(times) if times else 0}
        if {k: stats[k] for k in have} != have:
            problems.append("the statistics record does not match the file")
        counts = {}
        for m in out["messages"]:
            counts[m[0]] = counts.get(m[0], 0) + 1
        if stats.get("per_channel") is not None and {
                k: v for k, v in stats["per_channel"].items() if v} != counts:
            problems.append("the message counts in the statistics record do not match the file")

class Malformed(Exception):
    pass


def _get_string(buf: bytes, pos: int) -> Tuple[str, int]:
    (n,) = struct.unpack_from("<I", buf, pos)
    end = pos + 4 + n
    if end > len(buf):
        raise Malformed("a string runs past the end of its record")
    return bytes(buf[pos + 4:end]).decode("utf-8"), end


def _get_string_map(buf: bytes, pos: int) -> Tuple[Dict[str, str], int]:
    (n,) = struct.unpack_from("<I", buf, pos)
    pos += 4
    end = pos + n
    out: Dict[str, str] = {}
    while pos < end:
        key, pos = _get_string(buf, pos)
        value, pos = _get_string(buf, pos)
        out[key] = value
    if pos != end:
        raise Malformed("the end of a map does not match its stated length")
    return out, pos


def _records(buf: bytes, pos: int, end: int):
    while pos < end:
        if pos + 9 > end:
            raise Malformed("a record header is cut short")
        op, length = struct.unpack_from("<BQ", buf, pos)
        body_at = pos + 9
        if body_at + length > end:
            raise Malformed("a record runs past the end of the file")
        yield op, buf[body_at:body_at + length], pos
        pos = body_at + length


def read(path: str) -> dict:
    """Read a whole MCAP file. The file is mapped and not copied, and the data of
    a message is a view into the file, so an hour of video needs no memory.

    Returns a dict with: profile, library, schemas {id: (name, encoding, data)},
    channels {id: {schema_id, topic, message_encoding, metadata}}, messages
    [(channel_id, sequence, log_time, publish_time, data)] in file order,
    attachments {name: {media_type, data, log_time}}, metadata {name: {...}},
    statistics (a dict, or None), and problems: a list of the faults of the file,
    such as a checksum that does not match or an index that points to the wrong
    place.
    """
    with open(path, "rb") as fh:
        if os.fstat(fh.fileno()).st_size < 2 * len(MAGIC):
            raise Malformed("not an MCAP file: it is too short")
        buf = memoryview(mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ))
    if buf[:8] != MAGIC or buf[-8:] != MAGIC:
        raise Malformed("not an MCAP file: the magic bytes are missing")
    out = {"profile": None, "library": None, "schemas": {}, "channels": {}, "messages": [],
           "attachments": {}, "metadata": {}, "statistics": None, "problems": []}
    problems: List[str] = out["problems"]
    data_end_at = None
    footer = None
    chunks: Dict[int, dict] = {}        # by offset in the file
    indexed: Dict[int, tuple] = {}      # Message Index records, by offset
    places: Dict[int, tuple] = {}       # attachments and metadata, by offset
    summary: List[tuple] = []           # (op, body, offset) of the summary section
    last_chunk = None

    def data_record(op: int, body: bytes) -> None:
        if op == OP_SCHEMA:
            (sid,) = struct.unpack_from("<H", body, 0)
            name, p = _get_string(body, 2)
            encoding, p = _get_string(body, p)
            (n,) = struct.unpack_from("<I", body, p)
            out["schemas"][sid] = (name, encoding, bytes(body[p + 4:p + 4 + n]))
        elif op == OP_CHANNEL:
            cid, sid = struct.unpack_from("<HH", body, 0)
            topic, p = _get_string(body, 4)
            encoding, p = _get_string(body, p)
            meta, p = _get_string_map(body, p)
            out["channels"][cid] = {"schema_id": sid, "topic": topic,
                                    "message_encoding": encoding, "metadata": meta}
        elif op == OP_MESSAGE:
            cid, seq, log_time, publish_time = struct.unpack_from("<HIQQ", body, 0)
            out["messages"].append((cid, seq, log_time, publish_time, body[22:]))
        elif op == OP_ATTACHMENT:
            log_time, _create = struct.unpack_from("<QQ", body, 0)
            name, p = _get_string(body, 16)
            media_type, p = _get_string(body, p)
            (n,) = struct.unpack_from("<Q", body, p)
            data = bytes(body[p + 8:p + 8 + n])
            (crc,) = struct.unpack_from("<I", body, p + 8 + n)
            if crc and crc != zlib.crc32(body[:p + 8 + n]):
                problems.append(f"attachment {name}: the checksum does not match")
            places[data_record.at] = (op, 9 + len(body), name)
            if name in out["attachments"]:
                problems.append(f"attachment {name}: the name is used twice")
            out["attachments"][name] = {"media_type": media_type, "data": data,
                                        "log_time": log_time}
        elif op == OP_METADATA:
            name, p = _get_string(body, 0)
            mapping, p = _get_string_map(body, p)
            out["metadata"][name] = mapping
            places[data_record.at] = (op, 9 + len(body), name)

    data_record.at = 0
    seen_header = False
    for op, body, at in _records(buf, 8, len(buf) - 8):
        if footer is not None:
            problems.append("there are records after the footer")
            break
        if op == OP_HEADER:
            seen_header = True
            out["profile"], p = _get_string(body, 0)
            out["library"], p = _get_string(body, p)
        elif op == OP_FOOTER:
            footer = struct.unpack_from("<QQI", body, 0) + (at,)
        elif data_end_at is None:
            if op == OP_DATA_END:
                data_end_at = at
                (crc,) = struct.unpack_from("<I", body, 0)
                if crc and crc != zlib.crc32(buf[:at]):
                    problems.append("the checksum of the data section does not match")
            elif op == OP_CHUNK:
                _t0, _t1, size, crc = struct.unpack_from("<QQQI", body, 0)
                compression, p = _get_string(body, 28)
                (n,) = struct.unpack_from("<Q", body, p)
                inner = body[p + 8:p + 8 + n]
                if compression:
                    raise Malformed(f"chunks compressed with {compression}: "
                                    "use a full MCAP library to read this file")
                if crc and crc != zlib.crc32(inner):
                    problems.append("the checksum of a chunk does not match")
                last_chunk = chunks[at] = {"length": 9 + len(body), "size": size, "inner": inner,
                                           "times": (_t0, _t1), "messages": {}, "index_bytes": 0}
                for iop, ibody, iat in _records(inner, 0, len(inner)):
                    if iop == OP_MESSAGE:
                        last_chunk["messages"][iat] = struct.unpack_from("<HIQ", ibody, 0)
                    data_record(iop, ibody)
            elif op == OP_MESSAGE_INDEX:
                (cid, n) = struct.unpack_from("<HI", body, 0)
                entries = [struct.unpack_from("<QQ", body, 6 + k) for k in range(0, n, 16)]
                indexed[at] = (cid, entries, last_chunk)
                if last_chunk is None:
                    problems.append("a message index comes before any chunk")
                else:
                    last_chunk["index_bytes"] += 9 + len(body)
                    for log_time, offset in entries:
                        found = last_chunk["messages"].get(offset)
                        if found is None or found[0] != cid or found[2] != log_time:
                            problems.append("a message index points to the wrong place")
                            break
            else:
                data_record.at = at
                data_record(op, body)
        else:
            summary.append((op, body, at))
        if data_end_at is not None and op == OP_STATISTICS:
            (messages, schemas, channels, attachments, metadata, chunk_count,
             first, last) = struct.unpack_from("<QHIIIIQQ", body, 0)
            (n,) = struct.unpack_from("<I", body, 42)
            out["statistics"] = {"messages": messages, "schemas": schemas, "channels": channels,
                                 "attachments": attachments, "metadata": metadata,
                                 "chunks": chunk_count, "first": first, "last": last,
                                 "per_channel": dict(struct.unpack_from("<HQ", body, 46 + k)
                                                     for k in range(0, n, 10))}
    _check_summary(buf, out, summary, chunks, indexed, places, footer, problems)
    if not seen_header:
        problems.append("there is no header record")
    if data_end_at is None:
        problems.append("there is no Data End record")
    if footer is None:
        problems.append("there is no footer record")
    else:
        summary_start, _offsets, crc, at = footer
        if summary_start and crc and crc != zlib.crc32(buf[summary_start:at + 25]):
            problems.append("the checksum of the summary does not match")
    return out
