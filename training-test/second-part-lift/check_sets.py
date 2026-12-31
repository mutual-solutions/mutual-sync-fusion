"""Checks of the training sets against the data file and against the 2 ms streams.

    python -I -B check_sets.py lift

Every line says what is compared and ends with "pass" or "FAIL".
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, h5py
import sim_env as S, sets as T

task = sys.argv[1]
fine = T.Fine(task)
raw = T.Fine(task, bridge=False)
L, bad = [], 0
def say(text, ok):
    global bad
    bad += (not ok); L.append(f"{text}: {'pass' if ok else 'FAIL'}")

names = fine.names
nr = 9                                                      # the robot's own readings: the first nine inputs
with h5py.File(S.DATA[task], "r") as f:
    FILE = {n: {k: f["data"][n]["obs"][k][:] for k in S.OBS_KEYS} for n in names}
    ACT = {n: f["data"][n]["actions"][:] for n in names}
def file_rows(n, shift_rows, part):
    N = len(ACT[n]); k = np.clip(np.arange(N - 1) - shift_rows, 0, N - 1)
    if part == "robot": return np.concatenate([FILE[n][key][k] for key in S.ROBOT_KEYS], axis=1)
    return FILE[n]["object"][k]

# 1. the 2 ms streams hold the file's rows at the row instants, bent or not
w = 0.0
for d, n in enumerate(names):
    idx = fine.fine_off[d] + np.arange(fine.lengths[d]) * fine.n_sub
    for key in S.OBS_KEYS:
        w = max(w, float(np.abs(fine.fine[key][idx] - FILE[n][key]).max()), float(np.abs(raw.fine[key][idx] - FILE[n][key]).max()))
say(f"1. at the row instants the 2 ms streams equal the file's rows (largest difference {w:.1e})", w < 1e-12)

# 2. bending: how much, and is the stream without jumps afterwards
for key in S.OBS_KEYS:
    g = fine.bend[key]
    L.append(f"   bend of {key}: half of the rows below {np.median(g):.1e}, 99 % below {np.quantile(g, .99):.1e}, largest {g.max():.1e}")
jr, jb, inner = [], [], []
for d in range(len(names)):
    a = fine.fine_off[d]; N = fine.lengths[d]
    for F, out in ((raw.fine["robot0_eef_pos"], jr), (fine.fine["robot0_eef_pos"], jb)):
        seg = F[a:a + N * fine.n_sub + 1]; st = np.linalg.norm(np.diff(seg, axis=0), axis=1)
        out.append(st[fine.n_sub - 1::fine.n_sub][:N - 1])                  # the step that crosses into the next row
        if out is jb: inner.append(np.delete(st, np.arange(fine.n_sub - 1, len(st), fine.n_sub)))
jr, jb, inner = np.concatenate(jr), np.concatenate(jb), np.concatenate(inner)
L.append(f"   hand's move in the 2 ms that cross into the next row, mm: not bent, largest {1e3 * jr.max():.3f}; bent, largest {1e3 * jb.max():.3f}; any other 2 ms, largest {1e3 * inner.max():.3f}")
say("2. after bending no 2 ms move of the hand at a row border is larger than the largest elsewhere", jb.max() <= inner.max() * 1.05)

# 3. the sets
sets_ = {}
for way, kind, size in T.all_sets():
    dl = T.deltas(fine, kind, size)
    sets_[(way, kind, size)] = T.build(fine, names, way or 1, dl) + (dl,)
X0, Y0, D0, _ = sets_[(0, "aligned", 0)]
say(f"3. all {len(sets_)} sets have the same rows ({len(X0)}) and the same actions", all(len(v[0]) == len(X0) and np.array_equal(v[1], Y0) and np.array_equal(v[2], D0) for v in sets_.values()))
ref = np.concatenate([np.concatenate([file_rows(n, 0, "robot"), file_rows(n, 0, "object")], axis=1) for n in names])
say(f"4. the aligned set equals the file's rows (largest difference {np.abs(X0 - ref).max():.1e})", np.abs(X0 - ref).max() < 1e-12)
say("5. the actions equal the file's actions, last row of each demonstration left out", np.array_equal(Y0, np.concatenate([ACT[n][:-1] for n in names])))
for size, rows in ((50, 1), (100, 2)):
    for sign, kind in ((1, "fixed"), (-1, "fixed_neg")):
        for way in (1, 2):
            X = sets_[(way, kind, size)][0]
            if sign > 0:
                rob = np.concatenate([file_rows(n, rows if way == 2 else 0, "robot") for n in names]); obj = np.concatenate([file_rows(n, rows, "object") for n in names])
                w = max(np.abs(X[:, :nr] - rob).max(), np.abs(X[:, nr:] - obj).max())
                say(f"6. way {way}, {'+' if sign > 0 else '-'}{size} ms: the shifted readings are the file's rows {rows} earlier (largest difference {w:.1e})", w < 1e-12)
            else:                                           # later rows: the last rows of a demonstration read past the file's last row
                ok, w = True, 0.0
                off = 0
                for n in names:
                    N = len(ACT[n]); m = N - 1 - rows       # rows whose later row is still a row of the file
                    Xi = X[off:off + N - 1]
                    w = max(w, np.abs(Xi[:m, nr:] - FILE[n]["object"][rows:rows + m]).max())
                    if way == 2: w = max(w, np.abs(Xi[:m, :nr] - np.concatenate([FILE[n][key][rows:rows + m] for key in S.ROBOT_KEYS], axis=1)).max())
                    else: w = max(w, np.abs(Xi[:, :nr] - np.concatenate([FILE[n][key][:N - 1] for key in S.ROBOT_KEYS], axis=1)).max())
                    off += N - 1
                say(f"6. way {way}, -{size} ms: the shifted readings are the file's rows {rows} later (largest difference {w:.1e})", w < 1e-12)
# 7. small shifts against the 2 ms streams, read directly by index
for size in (5, 10, 20):
    for way in (1, 2):
        X = sets_[(way, "fixed", size)][0]; w = 0.0; off = 0
        for d, n in enumerate(names):
            N = fine.lengths[d]; s_ = np.clip(np.arange(N - 1) * fine.n_sub - size / fine.dt, 0, None)
            lo, hi = np.floor(s_).astype(int), np.ceil(s_).astype(int)
            o = 0.5 * (fine.fine["object"][fine.fine_off[d] + lo] + fine.fine["object"][fine.fine_off[d] + hi])
            q = [c for a, b in fine.quat_slices("object") for c in range(a, b)]
            plain = np.array([c for c in range(o.shape[1]) if c not in q])
            w = max(w, np.abs(X[off:off + N - 1, nr:][:, plain] - o[:, plain]).max()); off += N - 1
        say(f"7. way {way}, +{size} ms: the object's readings are the 2 ms stream {size / fine.dt:g} places earlier (largest difference {w:.1e}; rotations left out)", w < 1e-12)
# 8. way 1 leaves the robot's own readings alone; way 2 shifts them
for kind in ("fixed", "fixed_neg", "random", "corrected"):
    w1 = max(np.abs(sets_[(1, kind, s)][0][:, :nr] - X0[:, :nr]).max() for s in T.SIZES)
    w2 = min(np.abs(sets_[(2, kind, s)][0][:, :nr] - X0[:, :nr]).max() for s in T.SIZES)
    say(f"8. {kind}: way 1 leaves the robot's own readings as they are (largest difference {w1:.1e}); way 2 moves them (smallest largest difference {w2:.1e})", w1 == 0 and w2 > 0)
# 9. the unknown and the corrected errors
for size in T.SIZES:
    dr, dc = sets_[(1, "random", size)][3], sets_[(1, "corrected", size)][3]
    say(f"9. {size} ms: unknown errors lie within +-{size} ms (from {dr.min():.1f} to {dr.max():.1f}, mean {dr.mean():+.1f}, {len(set(np.round(dr, 6)))} different values); what is left after correction lies within +-1 ms (from {dc.min():.2f} to {dc.max():.2f})",
        abs(dr).max() <= size and len(set(np.round(dr, 6))) == len(names) and abs(dc).max() <= 1.0)
    say(f"   the same errors are used in both ways", np.array_equal(dr, sets_[(2, "random", size)][3]))
# 10. a set with errors per demonstration is the same as building each demonstration alone with its error
dr = sets_[(2, "random", 50)][3]; off = 0; w = 0.0
for d, n in enumerate(names[:25]):
    Xi = T.build(fine, [n], 2, dr)[0]; N = fine.lengths[d]
    w = max(w, np.abs(sets_[(2, "random", 50)][0][off:off + N - 1] - Xi).max()); off += N - 1
say(f"10. unknown 50 ms, way 2: each demonstration carries its own error (largest difference {w:.1e})", w == 0)
tr, va = T.split(task)
say(f"11. training and kept-out demonstrations: {len(tr)} and {len(va)}, none in both, the file's own lists", len(set(tr) & set(va)) == 0 and len(tr) == 180 and len(va) == 20)
L.append(f"{'ALL PASS' if bad == 0 else str(bad) + ' FAILED'}")
open(os.path.join(S.RESULTS, f"check_sets_{task}.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
