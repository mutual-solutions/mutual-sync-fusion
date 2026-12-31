#!/usr/bin/env python3
"""Draws the figures of the standard.

    python3 make_figures.py            writes the .svg files into this folder
    python3 make_figures.py --check    compares them with the files that are here

The two charts take their numbers from the result files in ../training-test, and the figure of the gap takes them from
the reference program in ../reference. The numbers in the other figures are examples. Standard library only."""

import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "training-test"), os.path.join(HERE, "..", "reference")]
import check_numbers as results  # noqa: E402
import mutual_sync  # noqa: E402

INK, GREY, LINE, PALE, WHITE = "#191919", "#5f5f5f", "#d9d9d9", "#f5f6f7", "#ffffff"
BLUE, ORANGE, AQUA, GOOD, BAD = "#257de0", "#f47230", "#00a884", "#0a8f1f", "#c93233"
BLUE_PALE, ORANGE_PALE, AQUA_PALE = "#e9f2fd", "#fdeee6", "#e2f6f1"
FONT = "-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
NARROW, WIDE = set("fijlrtI.,:;'|()[]! "), set("mwMW%@")


def width_of(s: str, size: float) -> float:
    """The approximate width of a text. Fonts differ, so every place leaves some room."""
    return sum(0.31 if c in NARROW else 0.87 if c in WIDE else 0.68 if c.isupper() else 0.56 for c in s) * size


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Figure:
    def __init__(self, width: int, height: int, says: str) -> None:
        self.w, self.h, self.says, self.parts = width, height, says, []

    def add(self, s: str) -> None:
        self.parts.append(s)

    def rect(self, x, y, w, h, fill=WHITE, stroke="none", r=8, width=1.5, extra="") -> None:
        self.add(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}" fill="{fill}" stroke="{stroke}" stroke-width="{width:g}"{extra}/>')

    def line(self, x1, y1, x2, y2, color=LINE, width=1.0, arrow=False, both=False, dash="") -> None:
        ends = (' marker-end="url(#head)"' if arrow or both else "") + (' marker-start="url(#tail)"' if both else "")
        self.add(f'<path d="M{x1:g} {y1:g}L{x2:g} {y2:g}" fill="none" stroke="{color}" stroke-width="{width:g}" stroke-linecap="round"'
                 + (f' stroke-dasharray="{dash}"' if dash else "") + ends + "/>")

    def path(self, d, color=INK, width=2.0, fill="none", arrow=False) -> None:
        self.add(f'<path d="{d}" fill="{fill}" stroke="{color}" stroke-width="{width:g}" stroke-linejoin="round" stroke-linecap="round"'
                 + (' marker-end="url(#head)"' if arrow else "") + "/>")

    def dot(self, x, y, r, fill, ring=2.0) -> None:
        self.add(f'<circle cx="{x:g}" cy="{y:g}" r="{r:g}" fill="{fill}" stroke="{WHITE}" stroke-width="{ring:g}"/>')

    def text(self, x, y, s, size=14, color=INK, anchor="start", bold=False, mono=False, italic=False) -> None:
        style = (' font-weight="600"' if bold else "") + (' font-style="italic"' if italic else "") \
            + (' font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"' if mono else "")
        self.add(f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" fill="{color}" text-anchor="{anchor}"{style}>{esc(s)}</text>')

    def lines(self, x, y, s, wide, size=14, color=INK, anchor="start", bold=False, step=1.35) -> float:
        """A text over several lines, no line wider than `wide`. Returns the y of the last line."""
        row, rows = "", []
        for word in s.split():
            if row and width_of(row + " " + word, size) > wide:
                rows.append(row)
                row = word
            else:
                row = (row + " " + word).strip()
        rows.append(row)
        for i, part in enumerate(rows):
            self.text(x, y + i * size * step, part, size, color, anchor, bold)
        return y + (len(rows) - 1) * size * step

    def svg(self) -> str:
        heads = "".join(
            f'<marker id="{name}" viewBox="0 0 10 10" refX="{at}" refY="5" markerWidth="8" markerHeight="8" markerUnits="userSpaceOnUse" orient="auto">'
            f'<path d="{d}" fill="context-stroke"/></marker>' for name, at, d in (("head", 9, "M0 0L10 5L0 10z"), ("tail", 1, "M10 0L0 5L10 10z")))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" role="img" '
                f'aria-label="{esc(self.says)}" font-family="{FONT}">\n<title>{esc(self.says)}</title>\n<defs>{heads}</defs>\n'
                f'<rect width="{self.w}" height="{self.h}" fill="{WHITE}"/>\n' + "\n".join(self.parts) + "\n</svg>\n")


# ---- the two charts ----------------------------------------------------------------------------------------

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
    groups = [("mutual Sync: incorrect times", (0, 1, 4)), ("mutual Fusion: undetected missing readings, incorrect calibration", (2, 3, 5)), ("Training: incorrect use of the recordings", (6, 7))]
    left, x0, x1, row = 24, 474, 826, 54
    f = Figure(900, 648, "Eight faults, and the success rate of the simulated robot hand with each of them. Without the rule of the "
                         "standard it is between 14 and 96 percent. With the rule it is 99 or 100 percent.")

    def at(v):
        return x0 + (x1 - x0) * v / 100

    f.text(left, 32, "Success rate of the robot hand, with one fault at a time", 17, bold=True)
    f.text(left, 53, "Our simulation: a robot hand picks a block from a moving belt. Mean over three belt speeds", 13, GREY)
    f.dot(left + 7, 79, 7, ORANGE)
    f.text(left + 20, 84, "without the rule of the standard", 14, GREY)
    f.dot(left + 252, 79, 7, BLUE)
    f.text(left + 265, 84, "with the rule", 14, GREY)
    y = 122
    top = y - 10
    grid = len(f.parts)
    for name, members in groups:
        f.text(left, y + 6, name, 14, bold=True)
        y += 34
        for i in members:
            start, without, kept = results.SHORT_ROWS[i]
            fault, does = say[start]
            low, high = sorted(round(results.average(s), 1) for s in without)[0], round(results.average(kept), 1)
            f.text(left, y, fault, 14)
            f.text(left, y + 19, does, 13, GREY)
            f.line(at(low), y + 4, at(high), y + 4, "#bdbdbd", 2)
            for s in without:
                f.dot(at(results.average(s)), y + 4, 7, ORANGE)
            f.dot(at(high), y + 4, 7, BLUE)
            f.text(at(low) - 14, y + 9, " or ".join(results.whole(results.average(s)) + "%" for s in without), 14, INK, "end")
            f.text(at(high) + 13, y + 9, results.whole(results.average(kept)) + "%", 14, INK)
            y += row
        y += 4
    bottom = y - 26
    ticks = []
    for v in (0, 25, 50, 75, 100):
        ticks.append(f'<path d="M{at(v):g} {top:g}L{at(v):g} {bottom:g}" stroke="#e9e9e9" stroke-width="1"/>')
        f.text(at(v), bottom + 20, f"{v}%", 12, GREY, "middle")
    f.parts[grid:grid] = ticks
    f.h = int(bottom + 34)
    return f


def success_by_number() -> Figure:
    """More recordings, with and without the rule."""
    x0, x1, y0, y1 = 64, 548, 388, 82
    f = Figure(900, 436, "The success rate against the number of recordings, from 10 to 2,000. With the rule it is above 90 percent from 20 recordings on. "
                         "With clocks that are 20 milliseconds apart it is still only about 47 percent with 2,000 recordings.")

    def x(n):
        return x0 + (x1 - x0) * (math.log10(n) - 1) / (math.log10(2000) - 1)

    def y(v):
        return y0 + (y1 - y0) * v / 100

    f.text(24, 30, "In our first setup, more recordings did not compensate for clocks 20 ms apart", 17, bold=True)
    f.text(24, 51, "The same simulation. Success rate of the robot hand, mean over three belt speeds and two runs", 13, GREY)
    for v in (0, 25, 50, 75, 100):
        f.line(x0, y(v), x1, y(v), "#e9e9e9")
        f.text(x0 - 10, y(v) + 4, f"{v}%", 12, GREY, "end")
    for n in results.NUMBERS:
        f.text(x(n), y0 + 20, f"{n:,}", 12, GREY, "middle")
    f.text((x0 + x1) / 2, y0 + 42, "recordings used for training", 13, GREY, "middle")
    for kinds, color, name, more in (
            (("corrected",), BLUE, "With the rule: the error is removed", ""),
            (("random",), ORANGE, "Clocks up to 20 ms apart", "by a different amount in each recording"),
            (("fixed", "fixed_neg"), ORANGE, "Clocks 20 ms apart", "by the same amount in each recording")):
        values = [statistics.fmean(results.how_many(run, "1", k, n) for run in (1, 2) for k in kinds) for n in results.NUMBERS]
        f.path("M" + "L".join(f"{x(n):.1f} {y(v):.1f}" for n, v in zip(results.NUMBERS, values)), color, 2)
        for n, v in zip(results.NUMBERS, values):
            f.dot(x(n), y(v), 5, color)
        end = y(values[-1])
        f.text(x1 + 16, end + 1, f"{results.whole(values[-1])}%", 15, bold=True)
        f.text(x1 + 62, end + 1, name, 14)
        f.lines(x1 + 62, end + 19, more, 280, 13, GREY)
    return f


# ---- the diagrams ---------------------------------------------------------------------------------------------

def tag(f: Figure, x, y, s, color, pale) -> None:
    w = width_of(s, 12) + 18
    f.rect(x, y - 15, w, 21, pale, r=10.5)
    f.text(x + w / 2, y, s, 12, color, "middle", bold=True)


def overview() -> Figure:
    f = Figure(900, 520, "Three devices with three clocks exchange messages and record. A program computes one time for all rows and writes one session "
                         "file. From that file a model learns. On the way the recordings can be encrypted.")
    f.text(24, 32, "1  Every device records", 15, bold=True)
    f.text(376, 32, "2  A program makes one file", 15, bold=True)
    f.text(728, 32, "3  A model learns", 15, bold=True)
    devices = [("Left hand", "motion, touch", "318.402 s", 52), ("Head camera", "images, sound", "7 204.118 s", 186), ("Right hand", "motion, touch", "52.977 s", 320)]
    for name, what, clock, y in devices:
        f.rect(24, y, 246, 78, PALE, LINE)
        f.text(40, y + 26, name, 15, bold=True)
        f.text(40, y + 46, what, 13, GREY)
        f.text(40, y + 66, "its own clock", 13, GREY)
        f.rect(152, y + 48, 104, 23, WHITE, LINE, 5)
        f.text(204, y + 64, clock, 13, INK, "middle", mono=True)
        f.line(274, y + 39, 368, 116 + (y - 52) * 0.46, GREY, 1.8, arrow=True)
    for y in (130, 264):
        f.line(62, y + 5, 62, y + 51, BLUE, 2, both=True)
        f.text(78, y + 25, "messages,", 13)
        f.text(78, y + 42, "every 2 seconds", 13)
    # the session file
    f.rect(376, 52, 314, 346, WHITE, INK, 8, 1.6)
    f.text(392, 78, "The session file", 15, bold=True)
    f.text(392, 98, "all rows on one timeline, and every calibration", 13, GREY)
    lanes = [("Head camera", [36, 96, 156, 216], 5), ("Left hand", list(range(6, 278, 14)), 2), ("Right hand", [t for t in range(12, 278, 14) if not 120 < t < 170], 2)]
    x0 = 394
    for i, (name, ticks, w) in enumerate(lanes):
        y = 142 + i * 62
        f.text(x0, y - 12, name, 12, GREY)
        f.line(x0, y + 20, x0 + 278, y + 20, LINE)
        for t in ticks:
            f.rect(x0 + t - w / 2, y - 1 + (0 if w > 2 else 5), w, 21 if w > 2 else 16, BLUE if w > 2 else "#7db1ec", r=1)
    f.text(x0 + 104, 262, "lost rows can be detected", 12, GREY)
    f.line(x0 + 96, 122, x0 + 96, 312, ORANGE, 1.6)
    f.text(x0 + 96, 328, "the same moment", 13, INK, "middle")
    f.lines(x0, 356, "Every time has a guaranteed bound on its error, the gap.", 280, 13)
    # training
    f.line(694, 225, 722, 225, GREY, 1.8, arrow=True)
    f.rect(728, 126, 148, 198, PALE, LINE)
    f.path("M764 232h34M772 232v-10h18v10", INK, 2.4)                    # the arm of a robot, and what it lifts
    f.path("M781 220L789 182L826 168", INK, 5)
    f.path("M826 168v12M816 192v-12h20v12", INK, 3)
    for px, py in ((781, 220), (789, 182), (826, 168)):
        f.dot(px, py, 5, WHITE, 0)
        f.add(f'<circle cx="{px}" cy="{py}" r="4.5" fill="{WHITE}" stroke="{INK}" stroke-width="2"/>')
    f.rect(819, 187, 14, 14, ORANGE, r=2)
    f.line(808, 232, 860, 232, INK, 2.4)
    f.lines(744, 264, "Image and movement are from the same moment", 122, 13.5)
    # the lock
    y = 438
    f.rect(24, y, 508, 58, AQUA_PALE, "none", 8)
    f.path(f"M46 {y + 28}v-6a8 8 0 0 1 16 0v6", AQUA, 2.4)
    f.rect(41, y + 27, 26, 18, AQUA, r=3)
    f.text(82, y + 25, "The lock: encryption, from the device to the owner of the recordings", 13.5, bold=True)
    f.text(82, y + 44, "A lost or copied card cannot be read without the owner's private key", 13, GREY)
    tag(f, 548, y + 24, "mutual Sync", BLUE, BLUE_PALE)
    f.text(638, y + 24, "the messages and the timeline", 13)
    tag(f, 548, y + 50, "mutual Fusion", AQUA, AQUA_PALE)
    f.text(650, y + 50, "the file, and the lock", 13)
    return f


def exchange() -> Figure:
    f = Figure(900, 470, "One exchange. The hand sends a question at 10 000.0 of its clock, it arrives at 25 000.3 of the head camera's clock. The answer "
                         "leaves at 25 000.5 and arrives at 10 000.6. The head camera's clock is therefore 15 000.1 milliseconds ahead, to within 0.2.")
    a, b = 250, 650
    for x, name, role in ((a, "Left hand", "the follower: it asks"), (b, "Head camera", "the leader: its clock is the timeline")):
        f.rect(x - 105, 18, 210, 52, PALE, LINE)
        f.text(x, 40, name, 15, INK, "middle", bold=True)
        f.text(x, 59, role, 13, GREY, "middle")
        f.line(x, 74, x, 348, "#9a9a9a", 2)
    f.line(a, 122, b - 15, 176, BLUE, 2.4, arrow=True)
    f.line(b, 238, a + 15, 292, BLUE, 2.4, arrow=True)
    for y, text in ((132, "question: number 7f3a, stamp 1"), (249, "answer: numbers 7f3a and c041, stamps 2 and 3")):
        w = width_of(text, 13) + 22
        f.rect((a + b) / 2 - w / 2, y - 1, w, 25, WHITE, BLUE, 5, 1)
        f.text((a + b) / 2, y + 16, text, 13, INK, "middle")
    for x, y, n, time, what, side in ((a, 122, 1, "10 000.0 ms", "reads its clock, then sends", -1), (b, 178, 2, "25 000.3 ms", "it has arrived: reads its clock", 1),
                                      (b, 238, 3, "25 000.5 ms", "reads its clock, then answers", 1), (a, 294, 4, "10 000.6 ms", "it has arrived: reads its clock", -1)):
        f.dot(x, y, 12, BLUE)
        f.text(x, y + 5, str(n), 13, WHITE, "middle", bold=True)
        anchor = "start" if side > 0 else "end"
        f.text(x + side * 22, y - 1, time, 15, INK, anchor, bold=True)
        f.text(x + side * 22, y + 18, what, 13, GREY, anchor)
    y = 364
    f.rect(24, y, 852, 88, BLUE_PALE, "none", 8)
    f.text(44, y + 27, "The question cannot arrive before it was sent (1 and 2). The head camera's clock is therefore at most 15 000.3 ms ahead.", 14)
    f.text(44, y + 49, "The answer cannot arrive before it was sent (3 and 4). It is therefore at least 14 999.9 ms ahead.", 14)
    f.text(44, y + 73, "Together: it is 15 000.1 ms ahead, to within 0.2 ms. These 0.2 ms are the first part of the gap.", 14, bold=True)
    return f


def gap() -> Figure:
    x0, x1, y0, y1, last, top = 70, 868, 306, 66, 84, 1.4
    f = Figure(900, 410, "The gap over 84 seconds. With an exchange every 2 seconds it stays below 0.3 milliseconds. In a pause of 44 seconds it grows "
                         "above 1 millisecond, and it falls again towards the next exchange.")
    times = [*range(0, 21, 2), *range(64, 85, 2)]
    run = mutual_sync.Run(42, 1_000_000, [mutual_sync.Exchange(t * 10**9, t * 10**9 + 150_000, t * 10**9 + 250_000, t * 10**9 + 400_000) for t in times])

    def x(t):
        return x0 + (x1 - x0) * t / last

    def y(v):
        return y0 + (y1 - y0) * v / top

    values = [(t / 10, run.row(t * 10**8 + 200_000, 30_000)) for t in range(0, last * 10 + 1)]
    bar = [t for t, r in values if r["mark"] == "outside"]
    assert max(r["gap_ns"] for t, r in values if not 20 < t < 64) < 300_000
    f.text(24, 32, "The gap: the bound on the error of a time", 17, bold=True)
    f.rect(x(bar[0]), y1, x(bar[-1]) - x(bar[0]), y0 - y1, ORANGE_PALE, r=0)
    for v in (0, 0.5, 1.0):
        f.line(x0, y(v), x1, y(v), "#e9e9e9" if v != 1.0 else ORANGE, 1 if v != 1.0 else 1.6)
        f.text(x0 - 10, y(v) + 4, f"{v:.1f} ms", 12, GREY, "end")
    f.text(x0 + 8, y(1.0) - 8, "the bar, 1 ms", 13)
    f.path("M" + "L".join(f"{x(t):.1f} {y(r['gap_ns'] / 1e6):.1f}" for t, r in values), BLUE, 2.4)
    for t in times:
        f.path(f"M{x(t):.1f} {y0 + 6}l6 11h-12z", BLUE, 1, BLUE)
    for t in range(0, last, 20):
        f.text(x(t), y0 + 34, f"{t} s", 12, GREY, "middle")
    f.path(f"M{x0 - 4} {y0 + 53}l5 9h-10z", BLUE, 1, BLUE)
    f.text(x0 + 10, y0 + 62, "an exchange of messages", 13, GREY)
    for a, b, word in ((0, bar[0], "inside"), (bar[0], bar[-1], "outside"), (bar[-1], last, "inside")):
        f.text(x((a + b) / 2), y1 + 18, word, 14, INK, "middle", bold=True)
    f.text(x(42), y(0.42), "44 seconds without an exchange:", 13, INK, "middle")
    f.text(x(42), y(0.42) + 18, "the gap grows, and it is stored with every row", 13, INK, "middle")
    f.text(x(42), y0 - 24, "It falls again before the next exchange, because", 13, GREY, "middle")
    f.text(x(42), y0 - 8, "the converter runs afterwards and uses that one too", 13, GREY, "middle")
    f.text(x1, y0 + 62, "Two clocks, each correct to 20 parts per million. One exchange takes 0.4 ms.", 13, GREY, "end")
    f.h = y0 + 80
    return f


def limits() -> Figure:
    """The two limits of the offset around one exchange, and a row far from it. The slope is deliberately drawn much too steep."""
    x0, x1, y0, y1, slope = 64, 858, 392, 74, 0.27
    send, recv, row = 300, 372, 700                              # where f_send, f_recv and the device time of the row lie
    top, low = 196, 262                                          # the two numbers of the exchange
    f = Figure(900, 470, "The limits of one exchange. The upper limit is lowest at the send stamp and rises to both sides. The lower limit is highest at the "
                         "receive stamp and falls to both sides. The true offset lies between them. At a row the two limits are HI and LO, the time takes the "
                         "midpoint E, and the gap reaches from the midpoint to both.")

    def up(x):
        return top - slope * abs(x - send)

    def down(x):
        return low + slope * abs(x - recv)

    f.text(24, 30, "What is proved: the true offset lies between the two lines", 17, bold=True)
    f.text(24, 51, "Upwards: how far the leader's clock is ahead of the follower's clock (the offset)", 13, GREY)
    f.path(f"M{x0} {up(x0):.1f}L{send} {top}L{x1} {up(x1):.1f}V{down(x1):.1f}L{recv} {low}L{x0} {down(x0):.1f}z", BLUE_PALE, 1, BLUE_PALE)
    f.path(f"M{x0} {up(x0):.1f}L{send} {top}L{x1} {up(x1):.1f}", BLUE, 2.4)
    f.path(f"M{x0} {down(x0):.1f}L{recv} {low}L{x1} {down(x1):.1f}", BLUE, 2.4)
    wave = "".join(f"{'L' if i else 'M'}{x0 + i * 6:.1f} {237 + 5 * math.sin(i / 17) - 9 * math.sin(i / 43):.1f}" for i in range(int((x1 - x0) / 6) + 1))
    f.path(wave, INK, 1.8)
    f.text(x0 + 8, 262, "the true offset (unknown)", 13)
    f.line(send, top, send, y0, "#bdbdbd", 1, dash="3 4")
    f.line(recv, low, recv, y0, "#bdbdbd", 1, dash="3 4")
    f.dot(send, top, 5.5, BLUE)
    f.dot(recv, low, 5.5, BLUE)
    f.text(send, top - 34, "at most l_recv − f_send", 13, INK, "middle")
    f.text(recv + 12, low + 64, "at least l_send − f_recv", 13)
    f.line(x0, y0, x1, y0, "#9a9a9a", 1.4, arrow=True)
    f.text(send, y0 + 20, "f_send", 12.5, GREY, "middle", mono=True)
    f.text(recv, y0 + 20, "f_recv", 12.5, GREY, "middle", mono=True)
    f.text(row, y0 + 20, "the row", 13, INK, "middle", bold=True)
    f.text(x1, y0 + 20, "the follower's clock", 13, GREY, "end")
    # the row
    high, bottom = up(row), down(row)
    middle = (high + bottom) / 2
    f.line(row, high, row, y0, INK, 1.4, dash="3 4")
    f.line(row, high + 8, row, middle - 8, ORANGE, 2.2, both=True)
    f.line(row, middle + 8, row, bottom - 8, ORANGE, 2.2, both=True)
    for y, name, shift in ((high, "HI", 18), (middle, "E, the midpoint", -14), (bottom, "LO", -8)):
        f.dot(row, y, 5.5, INK)
        f.text(row + 14, y + shift, name, 13.5, INK, bold=True)
    f.text(row + 14, middle + 3, "written to the file", 13)
    for y in ((high + middle) / 2, (middle + bottom) / 2):
        f.text(row - 12, y + 5, "gap", 13.5, INK, "end")
    f.text(24, 448, "The slopes are exaggerated. With an allowance of 42, each line changes by 0.042 ms per second.", 13, GREY)
    return f


def key(f: Figure, x, y, color) -> None:
    f.add(f'<circle cx="{x}" cy="{y}" r="6.5" fill="none" stroke="{color}" stroke-width="3"/>')
    f.path(f"M{x + 6.5} {y}h17v6M{x + 17} {y}v5", color, 3)


def lock() -> Figure:
    f = Figure(900, 336, "The path of a locked recording. The device encrypts and cannot decrypt. The card and the cloud hold files that cannot be read there. "
                         "The owner decrypts them with the private key, and encrypts them again for a buyer.")
    f.text(24, 32, "Where a locked recording can be read, and where not", 17, bold=True)
    stations = [("The device", "It has the public key of the owner. It can encrypt with it, and it cannot decrypt.", False),
                ("Card, network, cloud", "They see the names, sizes and times of the files, but not the recorded data.", False),
                ("The owner", "Has the private key. Decrypts, makes the session file, and encrypts it again.", True),
                ("A buyer", "Gets a copy that is encrypted for the buyer's own key. The owner's key stays with the owner.", True)]
    w, step = 186, 222
    for i, (name, text, reads) in enumerate(stations):
        x = 24 + i * step
        f.rect(x, 58, w, 166, AQUA_PALE if reads else PALE, "none", 8)
        f.text(x + 16, 86, name, 15, bold=True)
        f.lines(x + 16, 110, text, w - 24, 13.5, step=1.4)
        if i < 3:
            f.line(x + w + 5, 140, x + step - 5, 140, INK, 1.8, arrow=True)
        if reads:
            key(f, x + 24, 252, BLUE)
        else:
            f.path(f"M{x + 20} 250v-4a6 6 0 0 1 12 0v4", AQUA, 2.2)
            f.rect(x + 16, 249, 20, 14, AQUA, r=2.5)
        f.text(x + 52, 258, "can be read" if reads else "cannot be read", 14, bold=True)
    f.text(24, 296, "The owner generates the pair of keys and gives the device only the public one. A stolen device holds no key that decrypts a recording.", 13, GREY)
    f.text(24, 316, "Files are encrypted one by one, in the open format age.", 13, GREY)
    return f


def what_a_device_does() -> Figure:
    rows = [("Once", "Writes its name, its sensors, and how much too fast or slow its clock can run (from the data sheet)", ["recording.json"]),
            ("For every measurement", "Writes one row: the time on its clock, and what the sensor measured", ["motion.jsonl", "image.jsonl"]),
            ("Every 2 seconds", "Exchanges two messages with the leading device, whose clock is the timeline. Records their times", ["sync.jsonl"]),
            ("When a file is closed", "Adds it to a list, with its size and SHA-256, so that loss and damage are detected", ["files.json"])]
    f = Figure(900, 462, "What a device does, and what it writes: a description, one row for every measurement, one row for every exchange of messages, and "
                         "a list of its files. Two programs come with the standard. The kit checks these files and names the broken rules that it finds. The "
                         "converter puts the rows of all devices on one timeline, in one file.")
    f.text(24, 32, "What your device does", 15, bold=True)
    f.text(402, 32, "What it writes", 15, bold=True)
    f.text(640, 32, "What comes with the standard", 15, bold=True)
    y, h = 52, 82
    f.rect(402, y, 176, 4 * h + 36, WHITE, INK, 8, 1.6)
    f.text(416, y + 25, "hand_left/", 14, bold=True, mono=True)
    f.text(416, y + 43, "the folder of a left glove", 12.5, GREY)
    for i, (when, what, files) in enumerate(rows):
        top = y + 36 + i * h
        f.rect(24, top + 2, 330, h - 10, PALE, LINE)
        f.text(38, top + 24, when, 14, bold=True)
        f.lines(38, top + 43, what, 308, 12.5, GREY, step=1.25)
        f.line(358, top + h / 2 - 3, 396, top + h / 2 - 3, GREY, 1.8, arrow=True)
        for k, name in enumerate(files):
            f.text(426, top + h / 2 + 2 + (k - (len(files) - 1) / 2) * 22, name, 13.5, mono=True)
    f.line(582, 176, 634, 176, GREY, 1.8, arrow=True)
    f.rect(640, 88, 236, 180, BLUE_PALE, "none")
    f.text(656, 113, "The kit", 14, bold=True)
    f.text(862, 113, "kit.py", 13, GREY, "end", mono=True)
    f.lines(656, 134, "A program that checks these files before you deliver them. For every rule that it can check, it reports:", 208, 13)
    for k, (word, color, meaning) in enumerate((("ok", GOOD, "no mistake found"), ("FAIL", BAD, "a mistake, and what to do"), ("look", "#9a6400", "check this yourself"))):
        f.text(656, 212 + 20 * k, word, 13, color, bold=True, mono=True)
        f.text(696, 212 + 20 * k, meaning, 13)
    f.line(758, 272, 758, 290, GREY, 1.8, arrow=True)
    f.rect(640, 296, 236, 120, WHITE, INK, 8, 1.6)
    f.text(656, 321, "The converter", 14, bold=True)
    f.text(862, 321, "fuse.py", 13, GREY, "end", mono=True)
    f.lines(656, 343, "A program that puts the rows of all devices on one timeline, in one file. It states a bound on the error of each time", 208, 13)
    f.text(24, 444, "The other devices write such a folder too.", 13, GREY)
    return f


def camera(f: Figure, x, y) -> None:
    f.rect(x, y, 44, 30, INK, r=5)
    f.add(f'<circle cx="{x + 22}" cy="{y + 15}" r="9" fill="{WHITE}"/><circle cx="{x + 22}" cy="{y + 15}" r="5" fill="{INK}"/>')


def where_to_read() -> Figure:
    edge, h = 486, 40                                                    # where the interrupt comes, and how high a lane is
    f = Figure(900, 398, "The path of an image and of a motion reading into the file. The clock is read at the trigger, at the exposure, or in the "
                         "interrupt of the sensor, where the delays are known. After that comes a queue. A time that is read in the program states only when "
                         "the data arrived.")
    f.text(24, 32, "Where to read the clock", 17, bold=True)
    f.rect(156, 50, edge - 156, 268, BLUE_PALE, r=0)
    f.rect(edge, 50, 876 - edge, 268, ORANGE_PALE, r=0)
    f.text(172, 75, "Read it here: the delays are known", 14, bold=True)
    f.text(edge + 14, 75, "Not here: the delay is not known", 14, bold=True)

    def box(x, y, w, s, waits=False) -> None:
        f.rect(x, y, w, h, WHITE, GREY if waits else INK, 4, 1.4, ' stroke-dasharray="5 4"' if waits else "")
        f.text(x + w / 2, y + 25, s, 13, GREY if waits else INK, "middle")

    def place(x, y, name, good=True, anchor="middle") -> None:
        f.line(x, y - 8, x, y + h, BLUE if good else ORANGE, 2)
        f.dot(x, y - 8, 5.5, BLUE if good else ORANGE)
        f.text(x + (0 if anchor == "middle" else -4), y - 20, name, 13, INK, anchor, mono=True)

    one, two = 134, 232
    f.text(24, one + 25, "An image", 14, bold=True)
    f.text(24, two + 25, "A motion reading", 14, bold=True)
    for y in (one, two):
        box(edge + 14, y, 186, "waits in a queue", True)
        box(edge + 214, y, 160, "your program")
        place(edge + 214, y, "arrival", False)
    box(240, one, 126, "exposure")
    box(366, one, edge - 366, "read-out")
    place(198, one, "trigger")
    place(240, one, "exposure_start", anchor="start")
    f.text(edge, one - 20, "interrupt", 13, INK, "middle")
    box(240, two, edge - 240, "filter inside the sensor")
    place(240, two, "sample")
    for y in (one, two):
        f.line(edge, y - 12, edge, y + h, BLUE, 2)
    f.line(edge - 4, two + h + 14, 246, two + h + 14, BLUE, 1.8, arrow=True)
    f.text(363, two + h + 34, "subtract the filter's delay", 13, INK, "middle")
    f.text(24, 346, "The time in the queue differs from row to row. It can be several milliseconds, and the file does not show it.", 13.5)
    f.text(24, 370, "A stream that can only be stamped in the program carries the label “arrival”. Its rows are not placed on the timeline.", 13.5)
    return f


def two_tests() -> Figure:
    f = Figure(900, 420, "Two tests. Left: a board with running lamps is one more device of the session, and a camera looks at it. The lamp in the image shows when "
                         "the image was taken, and the file must state the same. Right: a hammer closes a contact when it hits the device. The contact, the motion "
                         "sensor, the microphone and the camera must all show the tap at the same moment.")
    for x, title, line in ((24, "T2: the light clock, for cameras", "Lamps light up one after another, each for 0.005 ms"),
                           (462, "T3: the tap, for the other sensors", "A hammer hits the device 20 times, at irregular intervals")):
        f.rect(x, 16, 414, 390, WHITE, LINE)
        f.text(x + 18, 44, title, 16, bold=True)
        f.text(x + 18, 66, line, 13, GREY)

    # T2: the board and a camera
    size, bx, by = 15, 42, 88
    f.path(f"M352 128L{bx + 10 * size + 12} {by + 2}M352 128L{bx + 10 * size + 12} {by + 5 * size + 6}", "#bdbdbd", 1.4)
    f.rect(bx, by, 10 * size + 8, 5 * size + 8, "#2b2b2b", r=4)
    for n in range(50):
        f.add(f'<circle cx="{bx + 4 + size * (n % 10 + 0.5):g}" cy="{by + 4 + size * (n // 10 + 0.5):g}" r="{size * 0.3:g}" fill="{"#ffb13d" if n == 27 else "#6b6b6b"}"/>')
    camera(f, 340, 113)
    f.text(362, 162, "a camera", 13, INK, "middle")
    f.text(bx, 192, "The board is one more device of the session,", 13, GREY)
    f.text(bx, 210, "so its lamps have a time on the timeline.", 13, GREY)
    left = 236
    f.rect(left + 60, 228, 32, 92, BLUE_PALE, r=0)
    for y, name, at, half, color in ((246, "the lamp in the image", left + 76, 16, BLUE), (274, "the image, in the file", left + 84, 28, BLUE),
                                     (302, "an image stamped late", left + 154, 28, ORANGE)):
        f.text(42, y + 5, name, 13)
        f.line(at - half, y, at + half, y, color, 5)
        f.dot(at, y, 5.5, color)
    f.line(left, 326, 424, 326, "#9a9a9a", 1.4, arrow=True)
    f.text(424, 344, "time", 13, GREY, "end")
    f.lines(42, 366, "The first two must agree, to within their gaps and one lamp step. The third does not.", 380, 13)

    # T3: a hammer with a contact, and what the sensors show
    f.rect(500, 128, 116, 30, PALE, INK, 5)
    f.text(558, 148, "the device", 13, INK, "middle")
    f.path("M558 88v26", ORANGE, 5)
    f.path("M546 110h24v10h-24z", ORANGE, 1, ORANGE)
    f.path("M570 115h60v28h-14", INK, 1.4)
    f.text(640, 112, "a contact closes, and the device", 13, GREY)
    f.text(640, 130, "stamps that too", 13, GREY)
    tap, x0 = 700, 604
    f.rect(tap - 12, 176, 24, 148, BLUE_PALE, r=0)
    rows = (("the contact", 194), ("motion", 222), ("sound", 250), ("images", 278), ("stamped late", 306))
    for name, y in rows:
        f.text(482, y + 5, name, 13)
        late = name == "stamped late"
        at, color = tap + (62 if late else 0), ORANGE if late else BLUE
        if name == "the contact":
            f.path(f"M{x0} {y + 6}H{at}V{y - 7}H{at + 26}V{y + 6}H856", color, 1.8)
        elif name == "images":
            for k in range(6):
                f.rect(x0 + k * 43, y - 9, 34, 18, WHITE, color, 2, 1.4)
                if x0 + k * 43 + 34 > tap:
                    f.add(f'<circle cx="{x0 + k * 43 + 17}" cy="{y}" r="4" fill="#ffb13d"/>')
        else:
            f.path(f"M{x0} {y}H{at - 2}l3 -11l4 19l4 -13l3 5H856", color, 1.8)
    f.line(x0, 326, 856, 326, "#9a9a9a", 1.4, arrow=True)
    f.text(856, 344, "time", 13, GREY, "end")
    f.lines(480, 366, "All must show the tap at the same moment, to within their gaps. A sensor that is stamped late does not.", 380, 13)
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
