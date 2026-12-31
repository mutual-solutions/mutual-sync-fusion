"""How fast do the hand and the object move in the demonstrations?
Read from the replay, which has every stream every 2 ms.

    python -I -B speeds.py lift
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import sim_env as S, sets as T

task = sys.argv[1]
fine = T.Fine(task)
obj_cols = {"lift": (0, 3)}[task]                                     # where the object's place stands in "object"
hand, obj, per_row, close_speed, obj_late, first_drop = [], [], [], [], [], []
rel_cols = {"lift": (7, 10)}[task]                                    # where the object's place as seen from the gripper stands
still = []
for d in range(len(fine.names)):
    a, b = fine.fine_off[d], fine.fine_off[d + 1]
    p = fine.fine["robot0_eef_pos"][a:b]
    o = fine.fine["object"][a:b, obj_cols[0]:obj_cols[1]]
    v = np.linalg.norm(np.diff(p, axis=0), axis=1) / (fine.dt / 1000.0)
    N = fine.lengths[d]
    orow = o[::fine.n_sub][:N]                                        # the object at the rows of the file (the replayed end of the last step is left out)
    w = np.linalg.norm(np.diff(orow, axis=0), axis=1) / (fine.dt * fine.n_sub / 1000.0)
    hand.append(v); obj.append(w); obj_late.append(w[5:]); first_drop.append(1e3 * (orow[0, 2] - orow[1, 2]))
    rows = p[::fine.n_sub][:N]
    per_row.append(np.linalg.norm(np.diff(rows, axis=0), axis=1))
    act = fine.actions[fine.act_off[d]:fine.act_off[d + 1]]
    k = int(np.argmax(act[:, -1] > 0))                                # first row in which the gripper is told to close
    close_speed.append(v[max(0, (k - 4) * fine.n_sub):k * fine.n_sub + 1].mean())
    early = np.nonzero(w[:10] > 1e-2)[0]
    s = int(early.max()) + 1 if len(early) else 0                     # the row from which the object is slower than 1 cm/s
    later = np.nonzero(w[s:] > 1e-2)[0]
    m = s + int(later[0]) if len(later) else N - 1                    # the row at which it next begins to move faster
    gap = fine.fine["object"][a:b, rel_cols[0]:rel_cols[1]][::fine.n_sub][:N]
    still.append((s, 1e3 * np.linalg.norm(orow[m] - orow[s]), 1e3 * np.linalg.norm(gap[m])))
hand, obj, per_row, close_speed = np.concatenate(hand), np.concatenate(obj), np.concatenate(per_row), np.array(close_speed)
obj_late, first_drop = np.concatenate(obj_late), np.array(first_drop)
q = lambda x, p: float(np.quantile(x, p))
L = [f"task {task}: {len(fine.names)} demonstrations, {int(fine.lengths.sum())} rows of 50 ms, {len(hand)} instants of {fine.dt:.0f} ms",
     f"hand speed, m/s: half of the time below {q(hand, .5):.3f}; 90 % of the time below {q(hand, .9):.3f}; 99 % below {q(hand, .99):.3f}; fastest {hand.max():.3f}",
     f"hand travel from one row of the file to the next (50 ms), mm: half below {1e3 * q(per_row, .5):.1f}; 90 % below {1e3 * q(per_row, .9):.1f}; largest {1e3 * per_row.max():.1f}",
     f"hand speed in the 200 ms before the gripper is told to close, m/s: half of the demonstrations below {q(close_speed, .5):.3f}; 90 % below {q(close_speed, .9):.3f}",
     f"object speed from row to row, m/s: half of the rows below {q(obj, .5):.4f}; 90 % below {q(obj, .9):.3f}; 99 % below {q(obj, .99):.3f}; fastest {obj.max():.3f}",
     f"steps between two rows of the file in which the object moves faster than 1 cm/s: {int((obj > 1e-2).sum())} of {len(obj)} = {100 * float((obj > 1e-2).mean()):.1f} %",
     f"the same without the first five steps of each demonstration: {int((obj_late > 1e-2).sum())} of {len(obj_late)} = {100 * float((obj_late > 1e-2).mean()):.1f} %",
     f"the object's height falls in the first step of a demonstration by, mm: least {first_drop.min():.2f}, most {first_drop.max():.2f}"]
for ms in (5, 10, 20, 50, 100):
    L.append(f"a timing error of {ms:3d} ms is a hand travel of {q(hand, .5) * ms:.1f} mm at the usual speed, {q(hand, .9) * ms:.1f} mm at the 90 % speed, {hand.max() * ms:.1f} mm at the fastest")
still = np.array(still)
row = fine.dt * fine.n_sub                                            # ms between two rows of the file
L += [f"the object at the start: in every demonstration it is slower than 1 cm/s from row {int(still[:, 0].max())} on ({row * still[:, 0].max():.0f} ms)",
      f"from that row until it next moves faster than 1 cm/s it moves by, mm: half of the demonstrations below {q(still[:, 1], .5):.1f}; most {still[:, 1].max():.1f}",
      f"when it next moves faster, the gripper is this far from it, mm: half of the demonstrations below {q(still[:, 2], .5):.1f}; 90 % below {q(still[:, 2], .9):.1f}; most {still[:, 2].max():.1f}"]
open(os.path.join(S.RESULTS, f"speeds_{task}.txt"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
