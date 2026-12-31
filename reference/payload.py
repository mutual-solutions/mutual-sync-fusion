#!/usr/bin/env python3
"""The messages of a /data channel: images, video and sound in a session file.

Rule F8 allows large contents to be stored in a second channel beside the rows.
Their schemas are three public ones of Foxglove, written as protobuf. This file
contains the small part of protobuf that these three need. fuse.py writes with
it, and check_session.py reads with it. Standard library only.

The fields are those of the public files as of 30 December 2026: the folder
schemas/proto/foxglove in Foxglove's public repository foxglove-sdk.
The rules for the bytes: https://protobuf.dev/programming-guides/encoding/
"""

#: Types of fields, by the numbers that protobuf's descriptor.proto gives them.
INT64, INT32, FIXED32, STRING, MESSAGE, BYTES = 3, 5, 7, 9, 11, 12
#: How the bytes of each type are laid out. This number is written before a field.
LAYOUT = {INT64: 0, INT32: 0, FIXED32: 5, STRING: 2, MESSAGE: 2, BYTES: 2}

TIME = "google.protobuf.Timestamp"
TIME_FILE = "google/protobuf/timestamp.proto"

#: The fields as (number, name, type), in the order of the public files. The
#: numbers do not always follow that order. The only MESSAGE is the time. The
#: documentation calls the last two uint32, whereas in protobuf they are fixed32.
FIELDS = {
    TIME: [(1, "seconds", INT64), (2, "nanos", INT32)],
    "foxglove.CompressedImage": [(1, "timestamp", MESSAGE), (4, "frame_id", STRING),
                                 (2, "data", BYTES), (3, "format", STRING)],
    "foxglove.CompressedVideo": [(1, "timestamp", MESSAGE), (2, "frame_id", STRING),
                                 (3, "data", BYTES), (4, "format", STRING)],
    "foxglove.RawAudio": [(1, "timestamp", MESSAGE), (2, "data", BYTES), (3, "format", STRING),
                          (4, "sample_rate", FIXED32), (5, "number_of_channels", FIXED32)],
}

#: The schema for each encoding of a stream. The field `format` uses the same words.
SCHEMAS = {"jpeg": "foxglove.CompressedImage", "png": "foxglove.CompressedImage",
           "h264": "foxglove.CompressedVideo", "h265": "foxglove.CompressedVideo",
           "pcm-s16": "foxglove.RawAudio"}


# --- writing --------------------------------------------------------------------

def _varint(n: int) -> bytes:
    """A whole number, seven bits in each byte, the lowest first. The top bit
    of a byte indicates that another byte follows."""
    out = bytearray()
    while n > 0x7F:
        out.append(n & 0x7F | 0x80)
        n >>= 7
    out.append(n)
    return bytes(out)


def _number(field: int, n: int) -> bytes:
    """A field with a whole number. Protobuf omits a 0."""
    return _varint(field << 3) + _varint(n) if n else b""


def _block(field: int, data: bytes) -> bytes:
    """A field whose content is preceded by its length: a text, or a message
    inside another."""
    return _varint(field << 3 | 2) + _varint(len(data)) + data


def message(stream: dict, log_time: int, content) -> bytes:
    """One message of the /data channel of a stream: the content of one row."""
    seconds, nanos = divmod(log_time, 10**9)
    values = {"timestamp": _number(1, seconds) + _number(2, nanos), "data": content,
              "frame_id": stream["name"].encode(), "format": stream["encoding"].encode()}
    if stream["encoding"] == "pcm-s16":
        values["sample_rate"] = stream["sample_rate_hz"].to_bytes(4, "little")
        values["number_of_channels"] = stream["channels"].to_bytes(4, "little")
    parts = []
    for number, name, kind in sorted(FIELDS[SCHEMAS[stream["encoding"]]]):
        length = b"" if kind == FIXED32 else _varint(len(values[name]))
        parts += [_varint(number << 3 | LAYOUT[kind]), length, values[name]]
    return b"".join(parts)                       # the content is copied here, once


def description(schema: str) -> bytes:
    """The data of the schema record: a google.protobuf.FileDescriptorSet. It
    lets a program read the messages without knowing the schema beforehand. It
    must contain every .proto file that is needed, so the one for the time comes
    first."""
    out = b""
    for full_name, path in ((TIME, TIME_FILE), (schema, schema.replace(".", "/") + ".proto")):
        package, name = full_name.rsplit(".", 1)
        body = _block(1, name.encode())
        for number, field, kind in FIELDS[full_name]:
            # The 1 in the middle is the label, which stands for "at most once".
            body += _block(2, _block(1, field.encode()) + _number(3, number) + _number(4, 1) + _number(5, kind)
                           + (_block(6, b"." + TIME.encode()) if kind == MESSAGE else b""))
        needs = _block(3, TIME_FILE.encode()) if full_name != TIME else b""
        out += _block(1, _block(1, path.encode()) + _block(2, package.encode()) + needs
                      + _block(4, body) + _block(12, b"proto3"))
    return out


# --- reading ----------------------------------------------------------------------

def _fields(data):
    """Yields (number, layout, value) for every field of a message. A value with a
    length is a view, not a copy. Raises ValueError if the bytes are not a message."""
    data, at = memoryview(data), 0

    def varint() -> int:
        nonlocal at
        n = 0
        for shift in range(0, 70, 7):            # 64 bits need ten bytes at most
            if at < len(data):
                at += 1
                n |= (data[at - 1] & 0x7F) << shift
                if data[at - 1] < 0x80:
                    return n
        raise ValueError("it is not a complete protobuf message")

    while at < len(data):
        number, layout = divmod(varint(), 8)
        if layout == 0:
            yield number, layout, varint()
            continue
        # Any layout other than these four runs past the end and is rejected below.
        size = varint() if layout == 2 else {1: 8, 5: 4}.get(layout, len(data))
        at += size
        if at > len(data):
            raise ValueError("it is not a complete protobuf message")
        yield number, layout, data[at - size:at]


def read(schema: str, data) -> dict:
    """One message as {name of the field: value}. The time is (seconds, nanos). A
    field that is missing, or laid out for another type, counts as 0 or as empty."""
    given = {(number, layout): value for number, layout, value in _fields(data)}
    out = {}
    for number, name, kind in FIELDS[schema]:
        value = given.get((number, LAYOUT[kind]), b"" if LAYOUT[kind] else 0)
        if kind == FIXED32:
            value = int.from_bytes(value, "little")
        elif kind == STRING:
            value = str(value, "utf-8")
        elif kind == MESSAGE:
            value = tuple(read(TIME, value).values())
        out[name] = value
    return out


def describes(data, schema: str) -> bool:
    """Whether this FileDescriptorSet contains every field of the schema and of its time."""
    def parts(message, wanted):
        return [value for number, _layout, value in _fields(message) if number == wanted]

    try:
        found = {(number, str(name, "utf-8"), kind)
                 for file in parts(data, 1) for body in parts(file, 4) for field in parts(body, 2)
                 for name in parts(field, 1) for number in parts(field, 3) for kind in parts(field, 5)}
    except ValueError:
        return False
    return found >= set(FIELDS[schema] + FIELDS[TIME])
