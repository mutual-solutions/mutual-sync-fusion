"""What the calibration of a device has to contain (rule F6).

The kit and the checker of session files both use this module. It finds values
that are missing, or that cannot fit the recording. It cannot determine whether
a value is correct, which requires test T13.
"""

import math
import re
import struct
from datetime import date
from typing import Dict, List, Optional, Set, Tuple

CAMERAS = ("image", "depth")                          # these kinds need intrinsics
PLACED = ("image", "depth", "motion", "force")        # these need extrinsics, if a device has several of them
INTRINSICS = ("image_size", "focal_length", "principal_point", "distortion_model", "distortion")
FITTED = ("focal_length", "principal_point", "distortion")   # these result from a calibration with images
QUALITY = "reprojection_error"                        # one number in px, for a camera and for a pair of cameras
SOURCES = ("measured", "design", "unknown")
# How many numbers a value has, and its unit.
SHAPE = {"image_size": (2, "px"), "focal_length": (2, "px"), "principal_point": (2, "px"),
         "translation": (3, "m"), "rotation": (3, "rad")}
# How many parameters `distortion` has. Names and order are those of foxglove.CameraCalibration.
MODELS = {"plumb_bob": 5, "rational_polynomial": 8, "kannala_brandt": 4}


def _number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _numbers(x, n: int) -> bool:
    return isinstance(x, list) and len(x) == n and all(map(_number, x))


def needed(streams: List[dict]) -> bool:
    """A device needs a calibration if it has a camera, or several sensors whose position matters."""
    kinds = [s.get("kind") for s in streams]
    return any(k in CAMERAS for k in kinds) or sum(k in PLACED for k in kinds) > 1


def image_size(encoding: Optional[str], data) -> Optional[Tuple[int, int]]:
    """Width and height of a stored JPEG or PNG image. None for anything else, video included."""
    data = memoryview(data)
    if encoding == "png" and len(data) >= 24 and data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        return struct.unpack(">II", data[16:24])
    if encoding == "jpeg" and data[:2] == b"\xff\xd8":
        at = 2
        while at + 9 <= len(data) and data[at] == 0xFF:
            marker = data[at + 1]
            if marker == 0xFF:                        # a fill byte
                at += 1
            elif 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack(">HH", data[at + 5:at + 9])
                return width, height
            else:
                at += 2 + struct.unpack(">H", data[at + 2:at + 4])[0]
    return None


def _day(x) -> bool:
    try:
        return re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(x)) is not None and date.fromisoformat(x) is not None
    except ValueError:
        return False


def measured(cal) -> bool:
    """Whether a value is marked `measured`. Test T13 then shows whether the values are correct."""
    values = cal.get("values") if isinstance(cal, dict) else None
    return isinstance(values, list) and any(isinstance(v, dict) and v.get("source") == "measured" for v in values)


def faults(cal, device: dict, streams: List[dict], sizes: Dict[str, Set[tuple]], part: bool = False) -> List[str]:
    """What is missing or cannot fit, one sentence each. `sizes` contains the sizes of the
    stored images, for every stream where they are known. `part`: files of this device are
    missing, so the calibration may name streams that are not in `streams`."""
    if not isinstance(cal, dict):
        return ["the calibration is not a JSON object"]
    out = []
    if not _day(cal.get("date")):
        out.append("the calibration has no date, such as 2026-11-30")
    if cal.get("device") != device.get("id"):
        out.append(f"the calibration names the device {cal.get('device')}, and this one is {device.get('id')}")
    if not isinstance(cal.get("method"), str) or not cal["method"].strip():
        out.append("the calibration does not state how it was made, under `method`")
    if not isinstance(cal.get("serial"), str) or not cal["serial"]:
        out.append("the calibration names no serial number")
    elif cal["serial"] != device.get("serial"):
        out.append(f"the calibration was made for the unit {cal['serial']}, and this device is {device.get('serial')}")
    if not isinstance(cal.get("values"), list) or not cal["values"]:
        return out + ["the calibration contains no values"]

    kinds, known = {s["name"]: s.get("kind") for s in streams}, {}
    for v in cal["values"]:
        if not isinstance(v, dict) or not isinstance(v.get("stream"), str) or not isinstance(v.get("what"), str) \
                or not isinstance(v.get("relative_to"), (str, type(None))):
            out.append("a value does not state what it is, or to which stream it belongs")
            continue
        what, value, name = v["what"], v.get("value"), f"{v['stream']}, {v['what']}"
        absent = [n for n in (v["stream"], v.get("relative_to")) if n is not None and n not in kinds]
        if absent and not part:
            out.append(f"{name}: the device has no stream {absent[0]}")
        elif "value" not in v or "unit" not in v or v.get("source") not in SOURCES:
            out.append(f"{name}: no value, no unit, or its source is not one of {', '.join(SOURCES)}")
        elif (value is None) != (v["source"] == "unknown"):
            out.append(f"{name}: a value is null if its source is unknown, and only then")
        elif value is not None and what in SHAPE and not (_numbers(value, SHAPE[what][0]) and v["unit"] == SHAPE[what][1]):
            out.append(f"{name}: it needs {SHAPE[what][0]} numbers in {SHAPE[what][1]}")
        elif value is not None and what in ("image_size", "focal_length") and min(value) <= 0:
            out.append(f"{name}: both numbers have to be above 0")
        elif what in ("distortion_model", "distortion") and v["unit"] is not None:
            out.append(f"{name}: it has no unit, so `unit` has to be null")
        elif what == QUALITY and (v["source"] == "design" or v["unit"] != "px" or value is not None and not (_number(value) and value >= 0)):
            out.append(f"{name}: it needs one number in px that was measured, or null and unknown")
        elif (v["stream"], what, v.get("relative_to")) in known:
            out.append(f"{name}: it is stated twice")
        else:
            known[v["stream"], what, v.get("relative_to")] = v
    if out:
        return out                                    # what follows needs values that can be read

    for s in streams:
        if s.get("kind") not in CAMERAS:
            continue
        name = s["name"]
        missing = [what for what in INTRINSICS if (name, what, None) not in known]
        if missing:
            out.append(f"{name}: {', '.join(missing)} missing")
            continue
        model, distortion, size = (known[name, what, None]["value"] for what in ("distortion_model", "distortion", "image_size"))
        if model in MODELS and distortion is not None and not _numbers(distortion, MODELS[model]):
            out.append(f"{name}: {model} has {MODELS[model]} parameters, in `distortion`")
        other = sorted(sizes.get(name, set()) - {tuple(size)}) if size is not None else []
        if other:
            out.append(f"{name}: the values are for images of {size[0]} x {size[1]} pixels, and stored images have {other[0][0]} x {other[0][1]}")

    # The positions, all of them relative to one and the same sensor: a camera, if the device has one.
    pairs: Dict[tuple, dict] = {}
    for (stream, what, other), v in known.items():
        if what in ("translation", "rotation"):
            pairs.setdefault((stream, other), {})[what] = v
    for (stream, other), has in pairs.items():
        if other is None or other == stream:
            out.append(f"{stream}: `relative_to` has to name another sensor")
        elif len(has) < 2:
            out.append(f"{stream} relative to {other}: translation and rotation belong together, and one is missing")
    references = sorted({other for _, other in pairs if other is not None})
    placed = [n for n, kind in kinds.items() if kind in PLACED]
    if len(references) > 1:
        out.append(f"positions are stated relative to {' and '.join(references)}, and all of them need the same reference")
    elif references and any(k in CAMERAS for k in kinds.values()) and kinds.get(references[0], CAMERAS[0]) not in CAMERAS:
        out.append(f"positions are stated relative to {references[0]}, and the reference has to be a camera")
    elif len(placed) > 1:
        reference = references[0] if references else next((n for n in placed if kinds[n] in CAMERAS), placed[0])
        apart = [n for n in placed if n != reference and (n, reference) not in pairs]
        if apart:
            out.append(f"{', '.join(apart)}: no position relative to {reference} is stated")

    # How well the measured values fit: for every camera, and for every pair of cameras.
    measured = {(stream, other) for (stream, what, other), v in known.items() if v["source"] == "measured" and what != QUALITY
                and (what in FITTED or {kinds.get(stream), kinds.get(other)} <= set(CAMERAS))}
    for stream, other in sorted(measured, key=str):
        if (stream, QUALITY, other) not in known:
            out.append(f"{stream}{f' relative to {other}' if other else ''}: values are measured, and no {QUALITY} states how well they fit")
    return out


def summary(cal: dict) -> str:
    """One line about a calibration without faults."""
    count = {source: sum(v["source"] == source for v in cal["values"]) for source in SOURCES}
    said = [f"{count[source]} {word}" for source, word in zip(SOURCES, ("measured", "from the design", "unknown")) if count[source]]
    errors = [v["value"] for v in cal["values"] if v["what"] == QUALITY and v["value"] is not None]
    return (f"made on {cal['date']} for the unit {cal['serial']}. Values: {', '.join(said)}"
            + (f". Largest reprojection error: {max(errors)} px" if errors else ""))
