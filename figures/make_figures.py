#!/usr/bin/env python3
"""Draws the figures of the standard.

    python3 make_figures.py            writes the .svg files into this folder
    python3 make_figures.py --check    compares them with the files that are here

The two charts take their numbers from the result files in ../training-test, and the figure of the gap takes them from
the reference program in ../reference. The numbers in the other figures are examples. The letters are the outlines in
glyphs.json, from the typeface Pretendard (glyphs-license.txt). Standard library only."""

import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "training-test"), os.path.join(HERE, "..", "reference")]
import check_numbers as results  # noqa: E402
import mutual_sync  # noqa: E402

# The colours. White is what matters, grey is the rest, cyan is only for what is measured, amber only for what goes wrong.
PANEL, WHITE, BODY, GREY = "#050505", "#ffffff", "#d8dde3", "#8b95a1"
EDGE, RULE, FIELD = "#232323", "#1d1d1d", "#0f0f0f"
CYAN, AMBER = "#5ec4d2", "#ebae39"
WIDTH, PAD = 830, 36                             # as wide as a page of the repository, and the edge that stays empty
TITLE, HEAD, SMALL = 34, 24, 22                  # the sizes of the words. Nothing is smaller than SMALL, so that a phone can show it

with open(os.path.join(HERE, "glyphs.json"), encoding="utf-8") as fh:
    GLYPHS = json.load(fh)


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def tracking(size: float, bold: bool) -> float:
    """The space between letters, as a part of the size: tight for large words, normal for small ones."""
    if bold:
        return -0.045 if size >= 40 else -0.025 if size >= 30 else -0.018 if size >= 24 else -0.01
    return -0.012 if size >= 24 else 0.0


def places(s: str, size: float, bold: bool = False) -> tuple:
    """Where each letter begins, in the units of the font, and where the text ends."""
    font, x, out = GLYPHS["Bold" if bold else "Regular"], 0, []
    extra = round(tracking(size, bold) * GLYPHS["units"])
    for i, c in enumerate(s):
        out.append(x)
        x += font["glyphs"][c][0] + font["pairs"].get(s[i:i + 2], 0) + extra
    return out, x - extra


def width_of(s: str, size: float, bold: bool = False) -> float:
    """The exact width of a text."""
    return places(s, size, bold)[1] * size / GLYPHS["units"]


class Figure:
    """A black panel. Words are drawn as outlines, because a page of the repository cannot load a font for a picture."""

    def __init__(self, title: str, says: str, height: float = 0) -> None:
        self.title, self.says, self.h, self.parts, self.used, self.words = title, says, height, [], {}, []

    def add(self, s: str) -> None:
        self.parts.append(s)

    def rect(self, x, y, w, h, fill="none", stroke="none", r=14, width=1.0, dash="") -> None:
        self.add(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}" fill="{fill}" stroke="{stroke}" stroke-width="{width:g}"'
                 + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def line(self, x1, y1, x2, y2, color=RULE, width=1.0, arrow=False, both=False, dash="") -> None:
        self.path(f"M{x1:g} {y1:g}L{x2:g} {y2:g}", color, width, dash=dash)
        for on, ax, ay, bx, by in ((arrow or both, x1, y1, x2, y2), (both, x2, y2, x1, y1)):
            if on:
                a = math.atan2(by - ay, bx - ax)
                p = [(bx - 9 * math.cos(a + t), by - 9 * math.sin(a + t)) for t in (0.6, -0.6)]
                self.path(f"M{p[0][0]:.1f} {p[0][1]:.1f}L{bx:g} {by:g}L{p[1][0]:.1f} {p[1][1]:.1f}", color, width)

    def path(self, d, color=WHITE, width=1.5, fill="none", dash="") -> None:
        self.add(f'<path d="{d}" fill="{fill}" stroke="{color}" stroke-width="{width:g}" stroke-linejoin="round" stroke-linecap="round"'
                 + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def dot(self, x, y, r, fill=WHITE, stroke="none", width=0.0) -> None:
        self.add(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{fill}" stroke="{stroke}" stroke-width="{width:g}"/>')

    def text(self, x, y, s, size=SMALL, color=BODY, anchor="start", bold=False) -> float:
        """One line of words, with its baseline at y. Returns the x where it ends."""
        assert size >= SMALL, f"too small for a phone: {s}"
        weight, (at, end), scale = "Bold" if bold else "Regular", places(s, size, bold), size / GLYPHS["units"]
        x -= {"start": 0, "middle": 0.5, "end": 1}[anchor] * end * scale
        assert x >= PAD - 1 and x + end * scale <= WIDTH - PAD + 1, f"outside the panel: {s}"
        self.words.append(s)
        uses = []
        for c, p in zip(s, at):
            if GLYPHS[weight]["glyphs"][c][1]:
                name = self.used.setdefault((weight, c), f"g{len(self.used)}")
                uses.append(f'<use href="#{name}"' + (f' x="{p}"' if p else "") + "/>")
        self.add(f'<g fill="{color}" transform="translate({x:.2f} {y:.2f}) scale({scale:.6f})">{"".join(uses)}</g>')
        return x + end * scale

    def lines(self, x, y, s, wide, size=SMALL, color=BODY, anchor="start", bold=False, step=1.32) -> float:
        """A text over several lines, no line wider than `wide`. Returns the y of the last baseline."""
        row, rows = "", []
        for word in s.split():
            if row and width_of(row + " " + word, size, bold) > wide:
                rows.append(row)
                row = word
            else:
                row = (row + " " + word).strip()
        rows.append(row)
        for i, part in enumerate(rows):
            self.text(x, y + i * size * step, part, size, color, anchor, bold)
        return y + (len(rows) - 1) * size * step

    def svg(self) -> str:
        shapes = "".join(f'<path id="{name}" d="{GLYPHS[weight]["glyphs"][c][1]}"/>' for (weight, c), name in self.used.items())
        h = math.ceil(self.h)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {h}" width="{WIDTH}" height="{h}" role="img" aria-labelledby="title desc">\n'
                f'<title id="title">{esc(self.title)}</title>\n<desc id="desc">{esc(self.says)} The words in the figure: {esc(" / ".join(self.words))}</desc>\n'
                f'<defs>{shapes}</defs>\n<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{h - 1}" rx="14" fill="{PANEL}" stroke="{EDGE}"/>\n'
                + "\n".join(self.parts) + "\n</svg>\n")


DISPLAY, NUMBER = 40, 72
STEM, INSET, RIGHT = PAD + 10, PAD + 44, WIDTH - PAD
COLUMN = INSET + 192


def heading(f: Figure, top, words, size=TITLE, x=PAD) -> float:
    """Align the cap height with top. Break at newlines. Return the last baseline."""
    y = top + round(0.72 * size)
    for i, row in enumerate(words.split("\n")):
        if i:
            y += round(1.08 * size)
        f.text(x, y, row, size, WHITE, bold=True)
    return y


def label(f: Figure, x, y, name, detail="", anchor="start") -> float:
    """A direct label at baseline y, optionally followed by a quieter line."""
    f.text(x, y, name, HEAD, WHITE, anchor, bold=True)
    if detail:
        y += 28
        f.text(x, y, detail, SMALL, GREY, anchor)
    return y


def section(f: Figure, top, number, words) -> float:
    """The step number sits over the stem of the tree."""
    f.text(STEM, top + round(0.72 * TITLE), str(number), TITLE, GREY, "middle", True)
    return heading(f, top, words, x=INSET)


def tree(f: Figure, x, top, rows, reach=20) -> None:
    """Hang the rows from a stem at x. The rows give the heights of the branches."""
    for y in rows[:-1]:
        f.line(x, y, x + reach, y, EDGE, 1.5)
    f.path(f"M{x} {top}V{rows[-1] - 8}q0 8 8 8h{reach - 8}", EDGE, 1.5)


def divider(f: Figure, y) -> None:
    f.line(PAD, y, RIGHT, y, EDGE)


# ---- the two charts ----------------------------------------------------------------------------------------

def rule_measure(f: Figure, y, without, kept, at) -> None:
    """Label the two alternatives together only when their rings are too close."""
    values = sorted(results.average(s) for s in without)
    result = results.average(kept)
    low, high = round(values[0], 1), round(result, 1)
    labels = [results.whole(v) + "%" for v in values]
    if len(values) == 2:
        if at(values[1]) - at(values[0]) < width_of("or " + labels[1], HEAD) + 32:
            labels = [" or ".join(labels)]
        else:
            labels[1] = "or " + labels[1]

    # Leave the scale and the connecting line open under the labels.
    end = at(low) - 16
    stop = end - width_of(labels[0], HEAD) - 10
    if stop - at(0) >= HEAD:  # A short dash would look like a minus sign.
        f.line(at(0), y, stop, y, EDGE)
    f.text(end, y + 8, labels[0], HEAD, BODY, "end")
    start = at(low)
    if len(labels) == 2:
        end = at(values[1]) - 16
        f.line(start, y, end - width_of(labels[1], HEAD) - 10, y, GREY, 1.5)
        f.text(end, y + 8, labels[1], HEAD, BODY, "end")
        start = at(values[1])
    f.line(start, y, at(high), y, GREY, 1.5)
    for v in values:
        f.dot(at(v), y, 6, PANEL, AMBER, 2)
    f.dot(at(high), y, 7)
    f.text(at(100) + 16, y + 14, results.whole(result) + "%", DISPLAY, WHITE, bold=True)


def success_by_rule() -> Figure:
    """The eight faults of the training test: success without and with the rule."""
    say = {
        "The clocks of the two devices were 20 ms apart": ("One clock was 20 ms ahead of the other, or behind it", "The rule: all devices are placed on one timeline"),
        "The clocks were up to 20 ms apart, by a different amount in each recording": ("Up to 20 ms apart, by a different amount in each recording", "The rule: all devices are placed on one timeline"),
        "Half of the recordings were mistimed": ("Half of the recordings were mistimed", "The rule: every time has an error bound, so these can be excluded"),
        "1 row in 100 was lost": ("1 row in 100 was lost", "The rule: every row has a counter, so a loss can be detected"),
        "One device was silent for 0.3 s in 1 of 5 recordings": ("0.3 s missing in 1 of 5 recordings, filled in one of two ways", "The rule: the missing interval is marked and left out"),
        "The camera reported every position 1 cm beside the true one": ("The camera reported every position 1 cm to one side, or the other", "The rule: each unit has its own calibration, and a test for it"),
        "The model was trained on readings from after its action had begun": ("The model was trained on readings from after its action had begun", "The rule: use only readings from before the action"),
        "The robot received its images 50 ms late": ("The robot received its images 50 ms late", "The rule: add this delay in training"),
    }
    groups = [("mutual Sync:", "incorrect times", (0, 1, 4)),
              ("mutual Fusion:", "undetected missing readings, incorrect calibration", (2, 3, 5)),
              ("Training:", "incorrect use of the recordings", (6, 7))]
    f = Figure("Success by rule",
               "Eight faults, and the success rate of the simulated robot hand with each of them. Without the rule of the "
               "standard it is between 14 and 96 percent. With the rule it is 99 or 100 percent.")

    base = heading(f, PAD, "Success rate of the robot hand,\nwith one fault at a time", DISPLAY)
    end = f.text(PAD, base + 40, "Our simulation:", HEAD, BODY, bold=True)
    f.text(end + 6, base + 40, "a robot hand picks a block from a moving belt.", HEAD, BODY)
    f.text(PAD, base + 70, "Mean over three belt speeds", HEAD, GREY)
    y = base + 108
    f.dot(STEM, y, 6, PANEL, AMBER, 2)
    end = f.text(STEM + 18, y + 8, "without the rule of the standard", HEAD, BODY)
    f.dot(end + 44, y, 7)
    f.text(end + 62, y + 8, "with the rule", HEAD, WHITE, bold=True)

    x0, x1 = INSET, RIGHT - width_of("100%", DISPLAY, True) - 16

    def at(v):
        return x0 + (x1 - x0) * v / 100

    for name, detail, members in groups:
        divider(f, y + 36)
        y += 88
        end = f.text(PAD, y, name, TITLE, WHITE, bold=True)
        f.text(end + 12, y, detail, HEAD, BODY)
        rows = [y + 36 + i * 116 for i in range(len(members))]
        tree(f, STEM, y + 16, rows)
        for i, center in zip(members, rows):
            start, without, kept = results.SHORT_ROWS[i]
            fault, does = say[start]
            f.text(INSET, center + 8, fault, HEAD, WHITE)
            f.text(INSET, center + 36, does, SMALL, GREY)
            y = center + 70
            rule_measure(f, y, without, kept, at)

    y += 36
    f.line(x0, y, x1, y, EDGE)
    for v in (0, 25, 50, 75, 100):
        f.line(at(v), y, at(v), y + 8, EDGE)
        f.text(at(v), y + 40, f"{v}%", SMALL, GREY, "middle")
    f.h = y + 40 + PAD
    return f


def success_by_number() -> Figure:
    """More recordings, with and without the rule."""
    f = Figure("Success by number of recordings",
               "The success rate against the number of recordings, from 10 to 2,000. With the rule it is above 90 percent from 20 recordings on. "
               "With clocks that are 20 milliseconds apart it is still only about 47 percent with 2,000 recordings.")

    base = heading(f, PAD, "In our first setup, more recordings\ndid not compensate for clocks 20 ms apart", DISPLAY)
    end = f.text(PAD, base + 40, "The same simulation.", HEAD, BODY, bold=True)
    f.text(end + 6, base + 40, "Success rate of the robot hand,", HEAD, BODY)
    f.text(PAD, base + 70, "mean over three belt speeds and two runs", HEAD, GREY)

    x0, x1 = PAD + 76, RIGHT - 174
    y1 = base + 158
    y0 = y1 + 420

    def x(n):
        return x0 + (x1 - x0) * (math.log10(n) - 1) / (math.log10(2000) - 1)

    def y(v):
        return y0 + (y1 - y0) * v / 100

    varying = "Clocks up to 20 ms apart"
    label_end = x1 - 16
    for v in (0, 25, 50, 75, 100):
        stop = label_end - width_of(varying, HEAD, True) - 16 if v == 75 else x1
        f.line(x0, y(v), stop, y(v), EDGE)
        f.text(x0 - 16, y(v) + 8, f"{v}%", SMALL, GREY, "end")

    # The last tick shares a guide and a left edge with the three results.
    column = x1 + 18
    for n in results.NUMBERS[:-1]:
        f.line(x(n), y0, x(n), y0 + 8, EDGE)
        f.text(x(n), y0 + 40, f"{n:,}", SMALL, GREY, "middle")
    f.path(f"M{x1} {y1}V{y0 + 32}h6", EDGE, 1.5)
    f.text(column, y0 + 46, f"{results.NUMBERS[-1]:,}", 56, WHITE, bold=True)
    bottom = y0 + 84
    f.text((x0 + x1) / 2, bottom, "recordings used for training", HEAD, BODY, "middle")

    def series(kinds, color, marker, name, more, baseline, size, shift):
        values = [statistics.fmean(results.how_many(run, "1", k, n) for run in (1, 2) for k in kinds) for n in results.NUMBERS]
        points = [(x(n), y(v)) for n, v in zip(results.NUMBERS, values)]
        dash = "7 7" if marker == "ring" else ""
        f.path("M" + "L".join(f"{px:.1f} {py:.1f}" for px, py in points), color, 2, dash=dash)
        for px, py in points:
            if marker == "ring":
                f.dot(px, py, 5, PANEL, color, 2)
            elif marker == "square":
                f.rect(px - 5, py - 5, 10, 10, color, r=1)
            else:
                f.dot(px, py, 5, color)
        label(f, label_end, baseline, name, more, "end")
        f.text(column, y(values[-1]) + shift, f"{results.whole(values[-1])}%", size, WHITE if size == NUMBER else BODY, bold=True)

    series(("corrected",), WHITE, "dot", "With the rule: the error is removed", "", y1 - 24, NUMBER, 4)
    series(("random",), GREY, "ring", varying, "by a different amount in each recording", y(75) - 6, DISPLAY, 18)
    series(("fixed", "fixed_neg"), BODY, "square", "Clocks 20 ms apart", "by the same amount in each recording", y(25) - 50, NUMBER, 26)

    f.h = bottom + PAD + 5
    return f


# ---- the diagrams ---------------------------------------------------------------------------------------------

def devices(f: Figure, base) -> float:
    rows = [("Left hand", "motion, touch", "318.402 s"),
            ("Head camera", "images, sound", "7 204.118 s"),
            ("Right hand", "motion, touch", "52.977 s")]
    step = 80
    centers = [base + 44 + i * step for i in range(len(rows))]
    tree(f, STEM, base + 16, centers)
    for i, (name, what, clock) in enumerate(rows):
        if i:
            middle = centers[i] - step / 2
            f.line(INSET + 10, middle - 16, INSET + 10, middle + 16, GREY, 1.5, both=True)
            f.text(INSET + 34, middle + 8, "messages, every 2 seconds", SMALL, GREY)
        y = centers[i] + 8
        label(f, INSET, y, name)
        f.text(COLUMN, y, what, SMALL, BODY)
        f.text(RIGHT - 168, y, "its own clock", SMALL, GREY, "end")
        f.text(RIGHT, y, clock, HEAD, BODY, "end")
    return y


def timeline(f: Figure, base) -> float:
    y = base + 48
    tree(f, STEM, base + 16, [y - 8])
    label(f, INSET, y, "The session file")
    f.text(COLUMN, y, "all rows on one timeline, and every calibration", SMALL, GREY)

    # The shared instant falls between samples of the left hand.
    moment, lost_from, lost_to = 96, 120, 170
    lanes = [("Left hand", list(range(6, 278, 14)), 2),
             ("Head camera", [36, 96, 156, 216], 5),
             ("Right hand", [t for t in range(12, 278, 14) if not lost_from < t < lost_to], 2)]

    def x(t):
        return COLUMN + (RIGHT - COLUMN) * t / 278

    cursor = x(moment)
    f.text(cursor, y + 68, "the same moment", TITLE, WHITE, "middle", True)
    first = y + 132
    for i, (name, ticks, w) in enumerate(lanes):
        center = first + i * 64
        f.text(INSET, center + 8, name, HEAD, BODY)
        f.line(COLUMN, center, RIGHT, center, EDGE, 1.5)
        for t in ticks:
            h = 36 if w > 2 else 24
            width = 2 * w if t == moment else w
            f.rect(x(t) - width / 2, center - h / 2, width, h, WHITE if t == moment else GREY, r=1)

    f.line(cursor, first - 44, cursor, center + 36, WHITE, 2)
    f.rect(cursor - 7, first - 48, 14, 8, WHITE, r=2)
    f.path(f"M{x(lost_from):g} {center + 8}v10H{x(lost_to):g}v-10", AMBER, 1.5)
    f.text(x(lost_from), center + 50, "lost rows can be detected", SMALL, BODY)
    y = center + 102
    f.text(INSET, y, "Every time has a guaranteed bound on its error, the gap.", HEAD, BODY)
    return y


def robot_arm(f: Figure, x, y) -> None:
    """Side view of the arm, with a parallel gripper lifting a block."""
    f.add(f'<g transform="translate({x} {y})">')
    f.path("M0 112h62m34 0h70", GREY)
    f.path("M8 112v-5l4-3h38l4 3v5M15 104v-9l4-6h24l4 6v9M15 96h32", BODY)
    f.path("M19 79L41 20L63 28L43 87ZM55 14L130 37L126 53L49 34Z", BODY, fill=PANEL)
    f.path("M28 72l13-36M69 23l47 14", GREY)
    f.path("M117 45v18h22V45M117 57h22M121 63v6h14v-6", BODY)
    for cx, cy, r in ((31, 83, 14), (52, 24, 13), (128, 45, 11)):
        f.dot(cx, cy, r, PANEL, WHITE, 1.5)
        f.dot(cx, cy, r - 5, PANEL, GREY, 1.5)
    f.rect(109, 69, 38, 8, PANEL, BODY, 1, 1.5)
    f.path("M111 77v15h5V77M140 77v15h5V77", BODY)
    f.rect(116, 82, 24, 19, BODY, r=1)
    f.add("</g>")


def overview() -> Figure:
    f = Figure("From devices to a session file",
               "Three devices with three clocks exchange messages and record. A program computes one time for all rows and writes one session "
               "file. From that file a model learns. On the way the recordings can be encrypted.")
    y = section(f, PAD, 1, "Every device records")
    y = devices(f, y) + PAD
    divider(f, y)
    y = section(f, y + PAD, 2, "A program makes one file")
    y = timeline(f, y) + PAD
    divider(f, y)
    top = y
    y = section(f, top + 48, 3, "A model learns")
    tree(f, STEM, y + 16, [y + 36])
    f.text(INSET, y + 44, "Image and movement are from the same moment", HEAD, BODY)
    robot_arm(f, RIGHT - 168, top + 20)
    y = top + 160
    divider(f, y)

    y += 52
    f.path(f"M{STEM - 7} {y - 10}v-6a7 7 0 0 1 14 0v6", BODY)
    f.rect(STEM - 9, y - 11, 18, 16, PANEL, BODY, 3, 1.5)
    end = f.text(INSET, y, "The lock:", HEAD, WHITE, bold=True)
    f.text(end + 6, y, "encryption, from the device to the owner of the recordings", HEAD, BODY)
    f.text(INSET, y + 32, "A lost or copied card cannot be read without the owner's private key", SMALL, GREY)
    divider(f, y + 68)

    parts = [("mutual Sync", "the messages and the timeline"), ("mutual Fusion", "the file, and the lock")]
    detail = max(COLUMN, INSET + max(width_of(name, HEAD, True) for name, _ in parts) + 36)
    y += 80
    for name, what in parts:
        y += 40
        label(f, INSET, y, name)
        f.text(detail, y, what, HEAD, BODY)
    f.h = y + PAD + 5
    return f


def exchange() -> Figure:
    f = Figure("One exchange between two clocks",
               "One exchange. The hand sends a question at 10 000.0 of its clock, it arrives at 25 000.3 of the head camera's clock. The answer "
               "leaves at 25 000.5 and arrives at 10 000.6. The head camera's clock is therefore 15 000.1 milliseconds ahead, to within 0.2.")
    base = heading(f, PAD, "Left hand")
    heading(f, PAD, "Head camera", x=RIGHT - width_of("Head camera", TITLE, True))
    f.text(PAD, base + 32, "the follower: it asks", SMALL, GREY)
    f.text(RIGHT, base + 32, "the leader: its clock is the timeline", SMALL, GREY, "end")

    left, right, middle = PAD + 186, RIGHT - 186, WIDTH / 2
    first, step = base + 92, 108
    last = first + 3 * step
    for x in (left, right):
        f.line(x, first - 36, x, last + 60, EDGE, 1.5)

    # The arrows stop just short of the numbered readings.
    slope = step / (right - left)
    f.line(left, first, right - 24, first + step - 24 * slope, BODY, 1.5, arrow=True)
    f.line(right, last - step, left + 24, last - 24 * slope, BODY, 1.5, arrow=True)
    label(f, middle, first + step - 10, "question:", "number 7f3a, stamp 1", "middle")
    y = label(f, middle, last - step - 42, "answer:", "numbers 7f3a and c041,", "middle")
    f.text(middle, y + 28, "stamps 2 and 3", SMALL, GREY, "middle")

    stamps = [(left, "10 000.0 ms", "reads its clock,", "then sends"),
              (right, "25 000.3 ms", "it has arrived:", "reads its clock"),
              (right, "25 000.5 ms", "reads its clock,", "then answers"),
              (left, "10 000.6 ms", "it has arrived:", "reads its clock")]
    for i, (x, time, action, more) in enumerate(stamps):
        y = first + i * step
        f.dot(x, y, 17, PANEL, CYAN, 1.5)
        f.text(x, y + 8, str(i + 1), SMALL, WHITE, "middle", True)
        at, anchor = (PAD, "start") if x == left else (RIGHT, "end")
        label(f, at, y + 8, time, action, anchor)
        f.text(at, y + 64, more, SMALL, GREY, anchor)

    y = last + 100
    divider(f, y)
    bounds = [("The question cannot arrive before it was sent (1 and 2).",
               "The head camera's clock is therefore", "at most 15 000.3 ms ahead."),
              ("The answer cannot arrive before it was sent (3 and 4).",
               "It is therefore", "at least 14 999.9 ms ahead.")]
    y += 52
    for reason, subject, bound in bounds:
        f.text(PAD, y, reason, SMALL, GREY)
        end = f.text(PAD, y + 30, subject, HEAD, BODY)
        f.text(end + 6, y + 30, bound, HEAD, BODY, bold=True)
        y += 80

    x = f.text(PAD, y + 12, "Together: it is", HEAD, BODY)
    x = f.text(x + 8, y + 12, "15 000.1 ms", DISPLAY, WHITE, bold=True)
    x = f.text(x + 8, y + 12, "ahead, to within", HEAD, BODY)
    f.text(x + 8, y + 12, "0.2 ms.", DISPLAY, WHITE, bold=True)
    y += 52
    label(f, PAD, y, "These 0.2 ms are the first part of the gap.")
    f.h = y + PAD + 5
    return f


def gap() -> Figure:
    f = Figure("The gap between exchanges",
               "The gap over 84 seconds. With an exchange every 2 seconds it stays below 0.3 milliseconds. In a pause of 44 seconds it grows "
               "above 1 millisecond, and it falls again towards the next exchange.")
    base = heading(f, PAD, "The gap: the bound on the error of a time", DISPLAY)
    f.text(PAD, base + 40, "44 seconds without an exchange:", HEAD, BODY, bold=True)
    f.text(PAD, base + 70, "the gap grows, and it is stored with every row", HEAD, BODY)

    x0, x1, last, top = PAD + 84, RIGHT - 6, 84, 1.4
    y1 = base + 64
    y0 = y1 + 420
    times = [*range(0, 21, 2), *range(64, 85, 2)]
    run = mutual_sync.Run(42, 1_000_000, [mutual_sync.Exchange(t * 10**9, t * 10**9 + 150_000, t * 10**9 + 250_000, t * 10**9 + 400_000) for t in times])

    def x(t):
        return x0 + (x1 - x0) * t / last

    def y(v):
        return y0 + (y1 - y0) * v / top

    values = [(t / 10, run.row(t * 10**8 + 200_000, 30_000)) for t in range(0, last * 10 + 1)]
    bar = [t for t, r in values if r["mark"] == "outside"]
    assert max(r["gap_ns"] for t, r in values if not 20 < t < 64) < 300_000
    for v in (0, 0.5, 1.0):
        f.line(x0, y(v), x1, y(v), GREY if v == 1 else EDGE, 1.5 if v == 1 else 1)
        f.text(x0 - 16, y(v) + 8, f"{v:.1f} ms", SMALL, GREY, "end")
    end = f.text(x0, y(1) - 18, "the bar,", HEAD, BODY)
    f.text(end + 8, y(1) - 18, "1 ms", DISPLAY, WHITE, bold=True)

    # Split at the two crossings so only the part above the bar is dashed.
    points = [(x(t), y(r["gap_ns"] / 1e6)) for t, r in values]
    first, last_out = round(bar[0] * 10), round(bar[-1] * 10)

    def crossing(i):
        a, b = points[i - 1], points[i]
        return a[0] + (b[0] - a[0]) * (y(1) - a[1]) / (b[1] - a[1]), y(1)

    left, right = crossing(first), crossing(last_out + 1)
    for part, color, dash in ((points[:first] + [left], CYAN, ""),
                              ([left] + points[first:last_out + 1] + [right], AMBER, "10 6"),
                              ([right] + points[last_out + 1:], CYAN, "")):
        f.path("M" + "L".join(f"{px:.1f} {py:.1f}" for px, py in part), color, 2, dash=dash)
    for a, b, word in ((0, bar[0], "inside"), (bar[0], bar[-1], "outside"), (bar[-1], last, "inside")):
        label(f, x((a + b) / 2), y(1.18 if word == "outside" else 0.72) + 8, word, anchor="middle")

    for t in times:
        f.path(f"M{x(t):.1f} {y0 + 8}l5 9h-10z", BODY, 1, BODY)
    for t in range(0, last, 20):
        f.text(x(t), y0 + 48, f"{t} s", SMALL, GREY, "middle")
    tree(f, x(6), y0 + 22, [y0 + 80])
    f.text(x(6) + 32, y0 + 88, "an exchange of messages", SMALL, BODY)

    divider(f, y0 + 120)
    f.text(PAD, y0 + 168, "It falls again before the next exchange, because", HEAD, BODY)
    f.text(PAD, y0 + 198, "the converter runs afterwards and uses that one too", HEAD, BODY)
    bottom = y0 + 242
    f.text(PAD, bottom, "Two clocks, each correct to 20 parts per million. One exchange takes 0.4 ms.", SMALL, GREY)
    f.h = bottom + PAD + 5
    return f


def limits() -> Figure:
    """The two limits of the offset around one exchange, and a row far from it. The slope is deliberately drawn much too steep."""
    f = Figure("The limits of the offset",
               "The limits of one exchange. The upper limit is lowest at the send stamp and rises to both sides. The lower limit is highest at the "
               "receive stamp and falls to both sides. The true offset lies between them. At a row the two limits are HI and LO, the time takes the "
               "midpoint E, and the gap reaches from the midpoint to both.")
    base = heading(f, PAD, "What is proved: the true offset\nlies between the two lines", DISPLAY)
    end = f.text(PAD, base + 40, "Upwards:", HEAD, BODY, bold=True)
    f.text(end + 6, base + 40, "how far the leader's clock is ahead", HEAD, BODY)
    f.text(PAD, base + 70, "of the follower's clock (the offset)", HEAD, BODY)

    x0, x1, y0 = PAD + 1, RIGHT - 1, base + 580
    send, recv, row = x0 + 216, x0 + 324, RIGHT - 208
    top, low, slope = 196, 262, 0.27

    def y(v):
        return base + 284 + 1.3 * (v - top)

    def up(x):
        return y(top - slope * abs(x - send))

    def down(x):
        return y(low + slope * abs(x - recv))

    upper = f"{x0} {up(x0):g}L{send} {up(send):g}L{x1} {up(x1):g}"
    lower = f"{x1} {down(x1):g}L{recv} {down(recv):g}L{x0} {down(x0):g}"
    f.path(f"M{upper}L{lower}Z", "none", fill=FIELD)
    f.path("M" + upper, CYAN, 2)
    f.path("M" + lower, CYAN, 2)

    # Keep the stamp guides clear of the lower formula.
    below = down(recv) + 80
    for stamp, bound, name in ((send, up(send), "f_send"), (recv, down(recv), "f_recv")):
        f.line(stamp, bound, stamp, below - 34, GREY, 1, dash="4 6")
        f.line(stamp, below + 16, stamp, y0, GREY, 1, dash="4 6")
        f.dot(stamp, bound, 5, CYAN)
        f.text(stamp, y0 + 36, name, HEAD, BODY, "middle")
    f.text(send, up(send) - 64, "at most l_recv − f_send", HEAD, BODY, "middle")
    f.text(recv, below, "at least l_send − f_recv", HEAD, BODY, "middle")

    # Leave space between the example curve and the midpoint of the row.
    wave = [(x0 + i * 6, y(237 + 5 * math.sin(i / 17) - 9 * math.sin(i / 43)) + 18)
            for i in range(int((x1 - x0) / 6) + 1)]
    assert all(up(px) < py < down(px) for px, py in wave)
    f.path("M" + "L".join(f"{px:.1f} {py:.1f}" for px, py in wave), WHITE, 2)
    label(f, x0 + 16, wave[0][1] + 36, "the true offset", "(unknown)")

    high, bottom = up(row), down(row)
    middle = (high + bottom) / 2
    for a, b in ((high, middle), (middle, bottom)):
        f.line(row, a + 12, row, b - 12, BODY, 1.5, both=True)
        f.text(row - 18, (a + b) / 2 + 8, "gap", HEAD, BODY, "end")
    for bound in (high, bottom):
        f.dot(row, bound, 5, PANEL, WHITE, 2)
    f.dot(row, middle, 6)
    label(f, row + 18, high + 24, "HI")
    label(f, row + 18, middle - 12, "E, the midpoint", "written to the file")
    label(f, row + 18, bottom - 8, "LO")
    f.line(row, bottom + 12, row, y0, BODY, 1.5, dash="4 6")
    f.line(x0, y0, x1, y0, GREY, 1.5, arrow=True)
    label(f, row, y0 + 36, "the row", anchor="middle")
    f.text(RIGHT, y0 - 18, "the follower's clock", SMALL, GREY, "end")

    divider(f, y0 + 72)
    f.text(PAD, y0 + 120, "The slopes are exaggerated.", HEAD, BODY, bold=True)
    base = y0 + 150
    f.text(PAD, base, "With an allowance of 42, each line changes by 0.042 ms per second.", HEAD, GREY)
    f.h = base + PAD + 5
    return f


def key(f: Figure, x, y, color) -> None:
    f.add(f'<circle cx="{x}" cy="{y}" r="6.5" fill="none" stroke="{color}" stroke-width="3"/>')
    f.path(f"M{x + 6.5} {y}h17v6M{x + 17} {y}v5", color, 3)


def lock() -> Figure:
    f = Figure("Who can read a locked recording",
               "The path of a locked recording. The device encrypts and cannot decrypt. The card and the cloud hold files that cannot be read there. "
               "The owner decrypts them with the private key, and encrypts them again for a buyer.")
    base = heading(f, PAD, "Where a locked recording\ncan be read, and where not", DISPLAY)
    stations = [("The device", False,
                 ("It has the public key of the owner.",
                  "It can encrypt with it, and it cannot decrypt.")),
                ("Card, network, cloud", False,
                 ("They see the names, sizes and times",
                  "of the files, but not the recorded data.")),
                ("The owner", True,
                 ("Has the private key. Decrypts, makes",
                  "the session file, and encrypts it again.")),
                ("A buyer", True,
                 ("Gets a copy that is encrypted",
                  "for the buyer's own key.",
                  "The owner's key stays with the owner."))]

    column = INSET + width_of("cannot be read", TITLE, True) + PAD
    y, previous = base, None
    for name, reads, lines in stations:
        y += 64
        center = y - 8
        if previous is not None:
            f.line(STEM, previous + 24, STEM, center - 24, EDGE, 1.5)
        if reads:
            f.dot(STEM + 6, center - 6, 7, PANEL, BODY, 1.5)
            f.path(f"M{STEM + 1} {center - 1}l-10 10 4 4m1-9 3 3", BODY)
        else:
            f.path(f"M{STEM - 7} {center - 2}v-6a7 7 0 0 1 14 0v6", BODY)
            f.rect(STEM - 9, center - 3, 18, 16, PANEL, BODY, 3, 1.5)
        previous = center
        heading(f, center - 12, "can be read" if reads else "cannot be read", x=INSET)
        label(f, column, y, name)
        for line in lines:
            y += 28
            f.text(column, y, line, SMALL, GREY)

    y += PAD
    divider(f, y)
    y += 52
    f.text(PAD, y, "The owner generates the pair of keys", HEAD, BODY)
    f.text(PAD, y + 30, "and gives the device only the public one.", HEAD, BODY)
    f.text(PAD, y + 60, "A stolen device holds no key that decrypts a recording.", HEAD, BODY)
    y += 104
    f.text(PAD, y, "Files are encrypted one by one, in the open format age.", SMALL, GREY)
    f.h = y + PAD + 5
    return f


def lamp_board(f: Figure, lamp, y) -> None:
    """The lit lamp sits directly above its time on the axis."""
    pitch, lit = 22, 27
    left = lamp - (lit % 10 + 1) * pitch
    right = left + 11 * pitch
    f.rect(left, y - 64, right - left, 128, PANEL, BODY, 6, 1.5)
    for n in range(50):
        x = left + (n % 10 + 1) * pitch
        cy = y + (n // 10 - 2) * pitch
        if n == lit:
            f.dot(x, cy, 7, WHITE)
        else:
            f.dot(x, cy, 5, PANEL, GREY, 1.5)

    # Side view of the camera, looking across the board.
    lens = RIGHT - 124
    for side in (-1, 1):
        f.line(right + 8, y + side * 60, lens - 6, y + side * 10, GREY, 1.5)
    f.add(f'<g transform="translate({lens} {y})">')
    f.path("M8 -22H0v44h8M8 -24h18v48H8zM26 -18h14v36H26M40 -22h10v44H40Z", BODY)
    f.path("M14 -24v48M20 -24v48M34 -18v36", GREY)
    f.rect(50, -34, 72, 68, PANEL, WHITE, 5, 1.5)
    f.path("M108 -34v68M66 -34v-5h21v5M74 34v6h24v-6", BODY)
    for x in (65, 71, 77, 83):
        f.line(x, -20, x, -8, GREY, 1.5)
    f.add("</g>")
    f.text(lens + 70, y + 74, "a camera", SMALL, BODY, "middle")


def tap_hammer(f: Figure, tap, y) -> None:
    """The striker meets the contact just above the shared instant."""
    f.add(f'<g transform="translate({tap:g} {y})">')
    # Handle, head and replaceable tip.
    f.add('<g transform="rotate(-10 0 -42)">')
    f.path("M16 -52H38l8 3h82v14H46l-8 3H16Z", BODY)
    f.path("M128 -54h104l6 4v16l-6 4H128l-6 -4v-16Z", BODY)
    f.path("M32 -52v20M134 -54v24M226 -54v24M144 -48h72", GREY)
    f.add("</g>")
    f.path("M-16 -62v-10h32v10M-16 -22v8h32v-8", BODY)
    f.rect(-20, -62, 40, 40, PANEL, WHITE, 3, 1.5)
    f.dot(0, -42, 10, PANEL, GREY, 1.5)
    f.dot(0, -42, 5, PANEL, BODY, 1.5)
    f.path("M-10 -14v6l-4 3v5h28v-5l-4 -3v-6M-10 -8h20", BODY)

    # A wire runs from the contact back into the device.
    f.rect(-18, 0, 36, 8, PANEL, WHITE, 1, 1.5)
    f.path("M18 4H139q13 0 13 13v12q0 13 -13 13h-18", GREY)
    f.rect(112, 36, 9, 12, PANEL, BODY, 1, 1.5)
    f.rect(-112, 8, 224, 58, PANEL, BODY, 6, 1.5)
    f.path("M-112 18h224M-94 66v5h26v-5M68 66v5h26v-5", GREY)
    for x in (-94, 94):
        f.dot(x, 42, 3, PANEL, GREY, 1.5)
    f.add("</g>")
    f.text(tap, y + 50, "the device", SMALL, BODY, "middle")


def test_conclusion(f: Figure, left, y, rule, limit, exception) -> float:
    f.line(left, y, RIGHT, y, GREY, 1.5, arrow=True)
    f.text(RIGHT, y + 28, "time", SMALL, GREY, "end")
    end = f.text(PAD, y + 60, rule, HEAD, WHITE, bold=True)
    f.text(end + 6, y + 60, limit, HEAD, BODY)
    f.text(PAD, y + 92, exception, HEAD, BODY)
    return y + 92


def light_clock_test(f: Figure, top, left) -> float:
    base = heading(f, top, "T2: the light clock, for cameras")
    f.text(PAD, base + 40, "Lamps light up one after another, each for 0.005 ms", HEAD, BODY)
    middle = base + 144
    f.lines(PAD, middle - 36, "The board is one more device of the session, so its lamps have a time on the timeline.",
            left - PAD - 24, HEAD, GREY, step=1.25)

    # The first interval is also the band against which the other two are read.
    intervals = [("the lamp in the image", 76, 16), ("the image, in the file", 84, 28), ("an image stamped late", 154, 28)]
    scale = (RIGHT - left) / 188
    lamp = left + intervals[0][1] * scale
    lamp_board(f, lamp, middle)
    first = middle + 128
    step = 56
    gap = intervals[0][2] * scale
    f.rect(lamp - gap, first - step / 2, 2 * gap, len(intervals) * step, EDGE, r=0)
    for i, (name, at, half) in enumerate(intervals):
        y = first + i * step
        late = name == "an image stamped late"
        color = AMBER if late else WHITE
        f.text(PAD, y + 8, name, HEAD, BODY)
        f.line(left, y, RIGHT, y, EDGE, 1.5)
        x, gap = left + at * scale, half * scale
        f.line(x - gap, y, x + gap, y, color, 2)
        for end in (x - gap, x + gap):
            f.line(end, y - 6, end, y + 6, color, 2)
        f.dot(x, y, 7, PANEL if late else WHITE, color, 2)
    return test_conclusion(f, left, y + 40, "The first two must agree,", "to within their gaps and one lamp step.",
                           "The third does not.")


def tap_traces(f: Figure, first, left, tap, scale) -> float:
    rows = ("the contact", "motion", "sound", "images", "stamped late")
    step = 56
    last = first + (len(rows) - 1) * step
    f.rect(tap - 12 * scale, first - 36, 24 * scale, last - first + 64, EDGE, r=0)
    for i, name in enumerate(rows):
        y = first + i * step
        f.text(PAD, y + 8, name, HEAD, BODY)
        if name == "the contact":
            low, high = y + 6 * scale, y - 7 * scale
            f.path(f"M{left} {low:g}H{tap:g}V{high:g}H{tap + 26 * scale:g}V{low:g}H{RIGHT}", BODY, 2)
        elif name == "images":
            for k in range(6):
                x, w = left + k * 43 * scale, 34 * scale
                color = WHITE if x < tap < x + w else GREY
                f.rect(x, y - 9 * scale, w, 18 * scale, PANEL, color, 3, 1.5)
                if x + w > tap:
                    f.dot(x + w / 2, y, 6, WHITE)
        else:
            late = name == "stamped late"
            at = tap + (62 * scale if late else 0)
            start, stop = at - 2 * scale, at + 12 * scale
            color, dash = (AMBER, "7 7") if late else (BODY, "")
            pulse = [(3, -11), (4, 19), (4, -13), (3, 5)]
            f.line(left, y, start, y, color, 2, dash=dash)
            f.path(f"M{start:g} {y}" + "".join(f"l{dx * scale:g} {dy * scale:g}" for dx, dy in pulse), color, 2)
            f.line(stop, y, RIGHT, y, color, 2, dash=dash)

    f.line(tap, first - 36, tap, last + 28, WHITE, 2)
    f.rect(tap - 7, first - 40, 14, 8, WHITE, r=2)
    return last


def tap_test(f: Figure, top, left) -> float:
    base = heading(f, top, "T3: the tap, for the other sensors")
    f.text(PAD, base + 40, "A hammer hits the device 20 times, at irregular intervals", HEAD, BODY)
    scale = (RIGHT - left) / 252
    tap = left + 96 * scale
    strike = base + 168
    tap_hammer(f, tap, strike)
    end = f.text(PAD, strike + 8, "a contact closes,", HEAD, BODY)
    f.line(end + 16, strike, tap - 26, strike, GREY, 1.5)
    f.text(PAD, strike + 38, "and the device", HEAD, GREY)
    f.text(PAD, strike + 68, "stamps that too", HEAD, GREY)

    y = tap_traces(f, strike + 140, left, tap, scale)
    return test_conclusion(f, left, y + 40, "All must show the tap at the same moment,", "to within their gaps.",
                           "A sensor that is stamped late does not.")


def kit_reports(f: Figure, y) -> float:
    """One mark for each result the kit can give."""
    x = INSET + 10
    for word, meaning in (("ok", "no mistake found"), ("FAIL", "a mistake, and what to do"), ("look", "check this yourself")):
        y += 40
        if word == "ok":
            f.path(f"M{x - 9} {y - 8}l6 6 12 -13", BODY)
        elif word == "FAIL":
            f.path(f"M{x - 7} {y - 15}l14 14m0 -14l-14 14", AMBER)
        else:
            f.path(f"M{x - 11} {y - 8}q11 -15 22 0q-11 15 -22 0Z", BODY)
            f.dot(x, y - 8, 3, BODY)
        label(f, INSET + 44, y, word)
        f.text(COLUMN, y, meaning, HEAD, BODY)
    return y


def what_a_device_does() -> Figure:
    f = Figure("What a device writes",
               "What a device does, and what it writes: a description, one row for every measurement, one row for every exchange of messages, and "
               "a list of its files. Two programs come with the standard. The kit checks these files and names the broken rules that it finds. The "
               "converter puts the rows of all devices on one timeline, in one file.")
    rows = [("Once", "Writes its name, its sensors, and how much too fast",
             "or slow its clock can run (from the data sheet)", ["recording.json"]),
            ("For every measurement", "Writes one row: the time on its clock,",
             "and what the sensor measured", ["motion.jsonl", "image.jsonl"]),
            ("Every 2 seconds", "Exchanges two messages with the leading device,",
             "whose clock is the timeline. Records their times", ["sync.jsonl"]),
            ("When a file is closed", "Adds it to a list, with its size and SHA-256,",
             "so that loss and damage are detected", ["files.json"])]

    folder = heading(f, PAD, "What your device does") + 52
    f.path(f"M{PAD} {folder - 2}v-14q0 -2 2 -2h6l4 4h7q2 0 2 2v10q0 2 -2 2H{PAD + 2}q-2 0 -2 -2Z", BODY)
    end = f.text(INSET, folder, "hand_left/", HEAD, WHITE, bold=True)
    f.text(end + 16, folder, "the folder of a left glove", SMALL, GREY)
    files = RIGHT - 160
    label(f, files, folder, "What it writes")

    centers = [folder + 44 + i * 108 for i in range(len(rows))]
    tree(f, STEM, folder + 16, centers)
    for center, (when, first, second, names) in zip(centers, rows):
        y = label(f, INSET, center + 8, when, first)
        f.text(INSET, y + 28, second, SMALL, GREY)
        for i, name in enumerate(names):
            f.text(files, center + 8 + i * 28, name, HEAD, BODY)
    y += 76
    f.text(INSET, y, "The other devices write such a folder too.", HEAD, BODY)
    divider(f, y + PAD)

    base = heading(f, y + 2 * PAD, "What comes with the standard")
    kit = base + 52
    label(f, INSET, kit, "The kit")
    f.text(files, kit, "kit.py", HEAD, BODY)
    f.text(INSET, kit + 28, "A program that checks these files before you deliver them.", SMALL, GREY)
    f.text(INSET, kit + 56, "For every rule that it can check, it reports:", SMALL, GREY)
    y = kit_reports(f, kit + 64) + 52
    tree(f, STEM, base + 16, [kit - 8, y - 8])
    label(f, INSET, y, "The converter")
    f.text(files, y, "fuse.py", HEAD, BODY)
    f.text(INSET, y + 28, "A program that puts the rows of all devices on one timeline, in one file.", SMALL, GREY)
    f.text(INSET, y + 56, "It states a bound on the error of each time", SMALL, GREY)
    f.h = y + 56 + PAD + 5
    return f


def where_to_read() -> Figure:
    f = Figure("Where to read the clock",
               "The path of an image and of a motion reading into the file. The clock is read at the trigger, at the exposure, or in the "
               "interrupt of the sensor, where the delays are known. After that comes a queue. A time that is read in the program states only when "
               "the data arrived.")
    trigger, start, edge, arrival = PAD + 34, PAD + 160, PAD + 412, RIGHT - 150
    top = heading(f, PAD, "Where to read the clock", DISPLAY) + 40
    for x, title, detail in ((PAD, "Read it here:", "the delays are known"),
                             (edge + 18, "Not here:", "the delay is not known")):
        base = heading(f, top, title, x=x)
        f.text(x, base + 32, detail, HEAD, GREY)

    def stamp(x, y, name, good=True):
        color = CYAN if good else AMBER
        f.text(x, y - 44, name, SMALL, WHITE, "middle")
        f.line(x, y - 24, x, y + 6, color, 1.5)
        f.dot(x, y - 24, 5, color if good else PANEL, color, 2)

    def queue(y):
        f.line(edge, y, arrival, y, GREY, 1.5, dash="7 7")
        f.line(arrival, y, RIGHT, y, BODY, 1.5)
        f.dot(edge, y - 24, 6, CYAN)
        f.text((edge + arrival) / 2, y + 36, "waits in a queue", SMALL, GREY, "middle")
        stamp(arrival, y, "arrival", False)
        f.text((arrival + RIGHT) / 2, y + 36, "your program", SMALL, BODY, "middle")

    image, motion = base + 168, base + 344
    label(f, PAD, image - 84, "An image")
    f.line(trigger, image, edge, image, BODY, 1.5)
    stamp(trigger, image, "trigger")
    stamp(start, image, "exposure_start")
    readout = (start + edge) / 2
    f.line(readout, image - 6, readout, image + 6, BODY, 1.5)
    f.text((start + readout) / 2, image + 36, "exposure", SMALL, BODY, "middle")
    f.text((readout + edge) / 2, image + 36, "read-out", SMALL, BODY, "middle")
    f.text(edge, image - 44, "interrupt", SMALL, WHITE, "middle")
    queue(image)

    label(f, PAD, motion - 84, "A motion reading")
    f.line(start, motion, edge, motion, BODY, 1.5)
    stamp(start, motion, "sample")
    f.text(readout, motion + 36, "filter inside the sensor", SMALL, BODY, "middle")
    f.line(edge - 6, motion + 68, start, motion + 68, BODY, 1.5, arrow=True)
    f.text(readout, motion + 100, "subtract the filter's delay", SMALL, BODY, "middle")
    queue(motion)

    # Both paths cross the same boundary at the interrupt.
    f.line(edge, top, edge, image - 76, EDGE, 1.5)
    f.line(edge, image - 24, edge, motion + 68, CYAN, 1.5)

    y = motion + 136
    divider(f, y)
    y += 52
    f.text(PAD, y, "The time in the queue differs from row to row.", HEAD, BODY)
    f.text(PAD, y + 30, "It can be several milliseconds, and the file does not show it.", HEAD, BODY)
    f.text(PAD, y + 80, "A stream that can only be stamped in the program carries", HEAD, BODY)
    y += 110
    end = f.text(PAD, y, "the label “arrival”.", HEAD, BODY)
    f.text(end + 6, y, "Its rows are not placed on the timeline.", HEAD, WHITE, bold=True)
    f.h = y + PAD + 5
    return f


def two_tests() -> Figure:
    f = Figure("The light clock above and the tap below",
               "Two tests. First: a board with running lamps is one more device of the session, and a camera looks at it. The lamp in the image shows when "
               "the image was taken, and the file must state the same. Second: a hammer closes a contact when it hits the device. The contact, the motion "
               "sensor, the microphone and the camera must all show the tap at the same moment.")
    left = COLUMN + 44
    y = light_clock_test(f, PAD, left) + PAD
    divider(f, y)
    y = tap_test(f, y + PAD, left)
    f.h = y + PAD + 5
    return f


FIGURES = {"success-by-rule.svg": success_by_rule, "success-by-number-of-recordings.svg": success_by_number, "overview.svg": overview,
           "one-exchange.svg": exchange, "gap-between-exchanges.svg": gap, "lock.svg": lock, "limits-of-the-offset.svg": limits, "what-a-device-does.svg": what_a_device_does,
           "where-to-read-the-clock.svg": where_to_read, "two-tests.svg": two_tests}


def main() -> int:
    wrong = 0
    for name, make in FIGURES.items():
        path, svg = os.path.join(HERE, name), make().svg()
        if "--check" in sys.argv[1:]:
            with open(path, encoding="utf-8") as fh:
                same = fh.read() == svg
            wrong += not same
            print(("the same   " if same else "DIFFERENT  ") + name)
        else:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(svg)
            print(f"written    {name}")
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
