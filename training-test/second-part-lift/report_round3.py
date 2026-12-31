"""Tables and the chart of this round, from the result lines of the runs.

    python -B report_round3.py      (plain Python with numpy; no simulator needed)

Reads   results/runs_lift.jsonl     one line per model: the main run ("world" 0) and the repeat ("world" 1)
Writes  results/tables_lift.md, tables_lift_repeat.md, tables_lift_repeat_compare.md,
        results/summary.json and results/chart-benchmark.svg (and .png where the tool `sips` exists).

How a number is made.  One model = one training set and one seed.  Its success is the share of its
50 tries that the simulator counts as solved.  A cell of a table is the mean over the seeds.
"Loss" compares each model with the model of the same seed that was trained on perfect timing:
perfect minus this one, in points; then the mean over the seeds, with its standard error
(spread of the seeds' differences divided by the root of their number).
Only seeds that have every set of the run are used, so every cell of a table rests on the same seeds.

"Shown" (see `shown`): at least 5 models, at least 3 points, and at least as many standard errors as the
two-sided 1 % point of Student's t asks for with that number of models.

"Steadier loss": all sets of one seed are compared with one and the same perfect model, so its luck moves
them all together.  As a check each model is also compared with the mean of the seed's models whose timing
is perfect or corrected to 1 ms (leaving out the model itself).
"""
import json
import os
import shutil
import subprocess

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.environ.get("TRAINING_TEST_RESULTS", os.path.join(HERE, "results"))      # as in sim_env.py
SIZES = (5, 10, 20, 50, 100)
KINDS = [("fixed", "fixed, readings older"), ("fixed_neg", "fixed, readings from after the command"),
         ("random", "unknown, differs per demonstration"), ("corrected", "known and corrected to 1 ms")]
WAYS = {1: "way 1: the object's readings against the robot's", 2: "way 2: all readings against the command"}
TASKS = {"lift": "Lift (lift a cube)"}
COL = {"fixed": "#257de0", "fixed_neg": "#f47230", "random": "#00b894", "corrected": "#f2a600"}
INK, INK2, GRID, AXIS, SURF = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"


def load(task, world=0):
    """The result lines of one run.  Seeds that do not have every set of the run are left out."""
    p = os.path.join(RES, f"runs_{task}.jsonl")
    if not os.path.exists(p):
        return []
    rows = [json.loads(l) for l in open(p) if l.strip()]
    rows = [r for r in rows if r["world"] == world]
    assert len({(r["way"], r["kind"], r["size"], r["seed"]) for r in rows}) == len(rows), "a model is in the file twice"
    keys = {(r["way"], r["kind"], r["size"]) for r in rows}
    have = {}
    for r in rows:
        have.setdefault(r["seed"], set()).add((r["way"], r["kind"], r["size"]))
    whole = {seed for seed, k in have.items() if k == keys}
    return [r for r in rows if r["seed"] in whole]


T01 = {4: 4.604, 5: 4.032, 6: 3.707, 7: 3.499, 8: 3.355, 9: 3.250, 10: 3.169, 11: 3.106}   # Student's t, two-sided 1 %, by degrees of freedom


def cell_rows(rows, way, kind, size):
    return sorted([r for r in rows if r["way"] == way and r["kind"] == kind and r["size"] == size], key=lambda r: r["seed"])


def summarise(rows):
    """Per set: mean success, loss against perfect timing paired by seed, and the two errors on kept-out rows."""
    base = {r["seed"]: r for r in cell_rows(rows, 0, "aligned", 0)}
    out = {}
    keys = sorted({(r["way"], r["kind"], r["size"]) for r in rows})
    for way, kind, size in keys:
        rs = [r for r in cell_rows(rows, way, kind, size) if r["seed"] in base]
        if not rs:
            continue
        s = np.array([100.0 * r["success"] / r["tries"] for r in rs])
        b = np.array([100.0 * base[r["seed"]]["success"] / base[r["seed"]]["tries"] for r in rs])
        d = b - s
        n = len(rs)
        # the steadier yardstick: the seed's models with perfect or corrected timing, without this model itself
        d2 = []
        for r in rs:
            near = [q for q in rows if q["seed"] == r["seed"] and q["kind"] in ("aligned", "corrected") and q is not r]
            d2.append(float(np.mean([100.0 * q["success"] / q["tries"] for q in near])) - 100.0 * r["success"] / r["tries"])
        d2 = np.array(d2)
        out[(way, kind, size)] = {
            "n": n, "tries": int(sum(r["tries"] for r in rs)), "solved": int(sum(r["success"] for r in rs)),
            "success": float(s.mean()), "success_se": float(s.std(ddof=1) / np.sqrt(n)) if n > 1 else 0.0,
            "lowest": float(s.min()), "highest": float(s.max()),
            "loss": float(d.mean()), "loss_se": float(d.std(ddof=1) / np.sqrt(n)) if n > 1 else 0.0,
            "worse": int((d > 0).sum()), "better": int((d < 0).sum()), "tie": int((d == 0).sum()),
            "loss2": float(d2.mean()), "loss2_se": float(d2.std(ddof=1) / np.sqrt(n)) if n > 1 else 0.0,
            "val_true": float(np.mean([r["val_true"] for r in rs])), "val_own": float(np.mean([r["val_own"] for r in rs])),
            "val_true_loss": float(np.mean([r["val_true"] - base[r["seed"]]["val_true"] for r in rs])),
            "val_true_worse": int(sum(r["val_true"] > base[r["seed"]]["val_true"] for r in rs)),
            "steps": float(np.mean([r["steps_ok_mean"] for r in rs if r["steps_ok_mean"] is not None])) if any(r["steps_ok_mean"] is not None for r in rs) else float("nan"),
        }
    for c in out.values():
        c["shown"] = shown(c)
        c["shown2"] = shown(c, "loss2")
    return out


def sg(x):
    """A signed number with one decimal; one that rounds to zero is printed as +0.0, never as -0.0."""
    return f"{(0.0 if abs(x) < 0.05 else x):+.1f}"


def shown(c, field="loss"):
    """A loss is called "shown" when the set has at least 5 models, the loss is at least 3 points, and it is at
    least t standard errors, t being the two-sided 1 % point of Student's t for that number of models
    (3.25 with ten models, 4.6 with five).  With fewer than 5 models nothing is marked."""
    if c["n"] < 5:
        return False
    return c[field] >= 3.0 and c[field] >= T01[min(c["n"] - 1, 11)] * c[field + "_se"]


def table(L, S, task, label):
    a = S[(0, "aligned", 0)]
    L.append(f"**{TASKS[task]}, {label}.**")
    L.append("")
    L.append(f"Perfect timing: **{a['success']:.1f} %** of the tries solved ({a['solved']} of {a['tries']}; {a['n']} models, the weakest {a['lowest']:.0f} %, the best {a['highest']:.0f} %). "
             f"Error on kept-out rows {a['val_true']:.4f}.")
    L.append("")
    for way in (1, 2):
        L.append(f"**{WAYS[way]}**")
        L.append("")
        L.append("| Timing of the training set | Error | Solved | Loss against perfect, points | Models worse / better / equal | Loss against the steadier yardstick | Error on kept-out rows, perfect timing | The same, rows timed like the training set |")
        L.append("|---|---|---|---|---|---|---|---|")
        for kind, name in KINDS:
            for size in SIZES:
                c = S.get((way, kind, size))
                if c is None:
                    continue
                mark = " **shown**" if c["shown"] else ""
                mark2 = " **shown**" if c["shown2"] else ""
                L.append(f"| {name} | {size} ms | {c['success']:.1f} % | {sg(c['loss'])} ± {c['loss_se']:.1f}{mark} | {c['worse']} / {c['better']} / {c['tie']} | {sg(c['loss2'])} ± {c['loss2_se']:.1f}{mark2} | {c['val_true']:.4f} | {c['val_own']:.4f} |")
        L.append("")


def chart(summ, path_svg):
    tasks = [t for t in ("lift",) if t in summ]
    W, PH, PW, LM, TM, GAPX, GAPY = 1180, 250, 420, 70, 146, 150, 112
    H = TM + len(tasks) * PH + (len(tasks) - 1) * GAPY + 92
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif">',
         f'<rect width="{W}" height="{H}" fill="{SURF}"/>',
         f'<text x="{LM}" y="30" font-size="19" font-weight="bold" fill="{INK}">Public benchmark: tries solved after training on data with a timing error</text>',
         f'<text x="{LM}" y="52" font-size="13" fill="{INK2}">Each point: the mean over the models of a set, 50 tries per model.  Grey band: the models trained on perfect timing, mean ± 1 standard error.</text>']
    lx = LM
    for kind, name in KINDS:
        s.append(f'<line x1="{lx}" y1="82" x2="{lx + 26}" y2="82" stroke="{COL[kind]}" stroke-width="2"/>{marker(kind, lx + 13, 82)}')
        s.append(f'<text x="{lx + 33}" y="86" font-size="13" fill="{INK}">{name}</text>')
        lx += 52 + 6.6 * len(name)
    for ti, task in enumerate(tasks):
        S = summ[task]
        a = S[(0, "aligned", 0)]
        lo = min([c["success"] for c in S.values()] + [a["success"] - a["success_se"]])
        ymin = max(0.0, 10.0 * np.floor((lo - 3.0) / 10.0))
        for wi, way in enumerate((1, 2)):
            x0, y0 = LM + wi * (PW + GAPX), TM + ti * (PH + GAPY)
            ypos = lambda v: y0 + PH - (v - ymin) / (100.0 - ymin) * PH
            xpos = lambda i: x0 + 28 + i * (PW - 56) / (len(SIZES) - 1)
            s.append(f'<text x="{x0}" y="{y0 - 28}" font-size="14" font-weight="bold" fill="{INK}">{TASKS[task].split(" (")[0]}, {WAYS[way]}</text>')
            s.append(f'<text x="{x0}" y="{y0 - 11}" font-size="12" fill="{INK2}">{a["n"]} models per point</text>')
            step = 10 if 100 - ymin > 40 else 5
            for v in np.arange(ymin, 100.01, step):
                s.append(f'<line x1="{x0}" y1="{ypos(v):.1f}" x2="{x0 + PW}" y2="{ypos(v):.1f}" stroke="{GRID}" stroke-width="1"/>')
                s.append(f'<text x="{x0 - 8}" y="{ypos(v) + 4:.1f}" font-size="12" fill="{INK2}" text-anchor="end">{v:.0f} %</text>')
            s.append(f'<rect x="{x0}" y="{ypos(min(100.0, a["success"] + a["success_se"])):.1f}" width="{PW}" height="{max(1.5, ypos(a["success"] - a["success_se"]) - ypos(min(100.0, a["success"] + a["success_se"]))):.1f}" fill="#9a9a9a" opacity="0.30"/>')
            s.append(f'<line x1="{x0}" y1="{ypos(a["success"]):.1f}" x2="{x0 + PW}" y2="{ypos(a["success"]):.1f}" stroke="#7a7a7a" stroke-width="1.5" stroke-dasharray="5 4"/>')
            s.append(f'<line x1="{x0}" y1="{y0 + PH}" x2="{x0 + PW}" y2="{y0 + PH}" stroke="{AXIS}" stroke-width="1"/>')
            for i, size in enumerate(SIZES):
                if any((way, k, size) in S for k, _ in KINDS):
                    s.append(f'<text x="{xpos(i):.1f}" y="{y0 + PH + 18}" font-size="12" fill="{INK2}" text-anchor="middle">{size} ms</text>')
            s.append(f'<text x="{x0 + PW / 2}" y="{y0 + PH + 38}" font-size="12" fill="{INK2}" text-anchor="middle">size of the timing error in the training set</text>')
            ends = []
            for kind, name in KINDS:
                pts = [(xpos(i), ypos(S[(way, kind, size)]["success"]), S[(way, kind, size)]) for i, size in enumerate(SIZES) if (way, kind, size) in S]
                if not pts:
                    continue
                s.append(f'<polyline fill="none" stroke="{COL[kind]}" stroke-width="2" stroke-linejoin="round" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y, _ in pts)}"/>')
                for x, y, c in pts:
                    s.append(marker(kind, x, y))
                ends.append([pts[-1][1], kind, pts[-1][2]["success"]])
            ends.sort()
            for i in range(1, len(ends)):                      # keep the numbers at the right end apart
                if ends[i][0] - ends[i - 1][0] < 14:
                    ends[i][0] = ends[i - 1][0] + 14
            for y, kind, v in ends:
                s.append(f'<rect x="{x0 + PW + 6}" y="{y - 5:.1f}" width="9" height="9" rx="2" fill="{COL[kind]}"/>')
                s.append(f'<text x="{x0 + PW + 20}" y="{y + 4:.1f}" font-size="12" fill="{INK}">{v:.0f} %</text>')
            s.append(f'<text x="{x0 + 6}" y="{y0 + PH - 8}" font-size="12" fill="{INK2}">dashed line: perfect timing, {a["success"]:.0f} %</text>')
    s.append(f'<text x="{LM}" y="{H - 16}" font-size="12" fill="{INK2}">A simulation on public demonstrations (robomimic, robosuite), not recordings of any device.  "Readings older": older than the command.  Way 1 shifts the object\'s readings, way 2 all readings.</text>')
    s.append("</svg>")
    open(path_svg, "w").write("\n".join(s))


def marker(kind, x, y):
    c = COL[kind]
    if kind == "fixed":
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="{c}" stroke="{SURF}" stroke-width="2"/>'
    if kind == "fixed_neg":
        return f'<rect x="{x - 4.5:.1f}" y="{y - 4.5:.1f}" width="9" height="9" fill="{c}" stroke="{SURF}" stroke-width="2"/>'
    if kind == "random":
        return f'<path d="M {x:.1f} {y - 6:.1f} L {x + 5.5:.1f} {y + 4.5:.1f} L {x - 5.5:.1f} {y + 4.5:.1f} Z" fill="{c}" stroke="{SURF}" stroke-width="2"/>'
    return f'<path d="M {x:.1f} {y - 6:.1f} L {x + 6:.1f} {y:.1f} L {x:.1f} {y + 6:.1f} L {x - 6:.1f} {y:.1f} Z" fill="{c}" stroke="{SURF}" stroke-width="2"/>'


RUNS = [("lift", "lift", 0, "main run"),
        ("lift_repeat", "lift", 1, "repeat with everything drawn anew but the 200 demonstrations")]


def compare_repeat(L, A, B):
    """Lift: the repeat beside the main run, set by set, with the losses and the mark "shown" of each."""
    a, b = A[(0, "aligned", 0)], B[(0, "aligned", 0)]
    L.append("**Lift: the main run beside the repeat.** Tries solved in % of all tries of the set's models, and the loss against perfect timing in points.")
    L.append("")
    L.append(f"Perfect timing: main run {a['success']:.1f} % ({a['n']} models), repeat {b['success']:.1f} % ({b['n']} models).")
    L.append("")
    L.append("| Way | Timing of the training set | Error | Main run: solved | Main run: loss | Repeat: solved | Repeat: loss |")
    L.append("|---|---|---|---|---|---|---|")
    for way in (1, 2):
        for kind, name in KINDS:
            for size in SIZES:
                if (way, kind, size) in A and (way, kind, size) in B:
                    x, y = A[(way, kind, size)], B[(way, kind, size)]
                    L.append(f"| {way} | {name} | {size} ms | {x['success']:.1f} % | {sg(x['loss'])} ± {x['loss_se']:.1f}{' **shown**' if x['shown'] else ''} | "
                             f"{y['success']:.1f} % | {sg(y['loss'])} ± {y['loss_se']:.1f}{' **shown**' if y['shown'] else ''} |")
    L.append("")


def main():
    summ, dump, all_s = {}, {}, {}
    for tag, task, world, label in RUNS:
        rows = load(task, world)
        if not rows or not cell_rows(rows, 0, "aligned", 0):
            continue
        S = summarise(rows)
        all_s[tag] = S
        L = []
        table(L, S, task, label)
        open(os.path.join(RES, f"tables_{tag}.md"), "w").write("\n".join(L) + "\n")
        dump[tag] = {f"{w}|{k}|{z}": v for (w, k, z), v in S.items()}
        if tag == "lift":
            summ[task] = S
        n = sorted({r["seed"] for r in rows})
        print(f"{tag}: {len(rows)} models, seeds {n[0]} to {n[-1]}; perfect timing {S[(0, 'aligned', 0)]['success']:.1f} %; "
              f"losses shown: {[(w, k, z, round(c['loss'], 1)) for (w, k, z), c in S.items() if k != 'aligned' and c['shown']]}")
    if "lift" in all_s and "lift_repeat" in all_s:
        L = []
        compare_repeat(L, all_s["lift"], all_s["lift_repeat"])
        open(os.path.join(RES, "tables_lift_repeat_compare.md"), "w").write("\n".join(L) + "\n")
    json.dump(dump, open(os.path.join(RES, "summary.json"), "w"), indent=1)
    if summ:
        svg = os.path.join(RES, "chart-benchmark.svg")
        chart(summ, svg)
        if shutil.which("sips"):                                   # a tool of macOS; elsewhere the .svg is the chart
            subprocess.run(["sips", "-s", "format", "png", svg, "--out", svg[:-4] + ".png"], check=True, capture_output=True)


if __name__ == "__main__":
    main()
