"""Builds the training sets of this round from the replayed demonstrations.

The benchmark's rows are 50 ms apart: row k is taken at time t_k, and the action of row k is the
command that the operator gave at t_k.  `replay.py` has made every stream known every 2 ms.
A training set pairs, for each row, the streams read at chosen instants.

Two ways of feeding the model:

  way 1  "camera against robot".  The robot's own readings (where the hand is, how far the gripper
         is open) and the action are taken at t_k.  What a camera would give (where the object is,
         and where it is relative to the gripper) is taken at t_k - delta.
  way 2  "observation against action".  All that the model sees is taken at t_k - delta: the
         picture gives hand and object.  The robot's log gives only the action, at t_k.

The sign: a picture taken at time t is paired with what the hand did at
t + delta.  Positive: the hand reading is newer than the picture.  Negative: it is older, so the
picture already shows a part of what the action did.

Kinds of sets:
  aligned     delta = 0 in every demonstration
  fixed       delta = +size in every demonstration
  fixed_neg   delta = -size in every demonstration
  random      delta differs from demonstration to demonstration, anywhere in [-size, +size], and
              nobody tells the trainer
  corrected   what is left of such an error once it is known and taken out: anywhere in [-1 ms, +1 ms],
              drawn by itself for every demonstration.  Nothing is corrected here: the size only picks the draw

Every set has the same rows: all rows of a demonstration except its last one (the last row has no
later instant to read from).  So nothing but the timing differs between two sets.
Before the first row the scene stands still, so an instant before the start reads the first state.
"""
import os

import numpy as np

import sim_env as S

SIZES = (5, 10, 20, 50, 100)                      # ms
KINDS = ("aligned", "fixed", "fixed_neg", "random", "corrected")
WAYS = (1, 2)
RESIDUAL_MS = 1.0
QUAT = {"robot0_eef_quat": [(0, 4)], "robot0_eef_pos": [], "robot0_gripper_qpos": [],
        "object": [(3, 7)]}                       # where a rotation (four numbers) stands in each stream
TASK_NUMBER = {"lift": 1}                         # a number per task; it goes into the random draws


class Fine:
    """The replayed demonstrations of one task: every stream every 2 ms."""

    def __init__(self, task, bridge=True):
        z = np.load(S.cache_file(task), allow_pickle=False)
        self.task = task
        self.names = [str(x) for x in z["names"]]
        self.lengths = z["lengths"].astype(int)
        self.n_sub = int(z["n_sub"])
        self.dt = float(z["dt_ms"])
        self.actions = z["actions"]
        self.act_off = np.concatenate([[0], np.cumsum(self.lengths)])
        self.fine = {k: z["fine_" + k].copy() for k in S.OBS_KEYS}
        self.fine_off = np.concatenate([[0], np.cumsum(self.lengths * self.n_sub + 1)])
        self.index = {n: i for i, n in enumerate(self.names)}
        self.bend = {}
        if bridge:
            for k in S.OBS_KEYS:
                self.bend[k] = self._bridge(k, z["end_" + k])

    def _bridge(self, key, ends):
        """Bend the 2 ms values of every replayed step so that the step lands on the file's next row.
        The value after inner step j of 25 is moved by j/25 of the gap between the replay's end and
        the file's next row.  Returns the gaps (one per row that has a next row)."""
        F, n = self.fine[key], self.n_sub
        ramp = (np.arange(1, n) / n)[:, None]
        gaps, row = [], 0
        for d, N in enumerate(self.lengths):
            off = self.fine_off[d]
            for k in range(N - 1):
                target = F[off + (k + 1) * n]
                end = ends[row + k].copy()
                for a, b in self.quat_slices(key):          # the same rotation may be written with the other sign
                    if np.dot(end[a:b], target[a:b]) < 0:
                        end[a:b] = -end[a:b]
                        seg = F[off + k * n + 1: off + (k + 1) * n, a:b]
                        seg[np.sum(seg * target[a:b], axis=1) < 0] *= -1
                gap = target - end
                F[off + k * n + 1: off + (k + 1) * n] += ramp * gap
                for a, b in self.quat_slices(key):
                    seg = F[off + k * n + 1: off + (k + 1) * n, a:b]
                    seg /= np.linalg.norm(seg, axis=1, keepdims=True)
                gaps.append(np.abs(gap).max())
            row += N
        return np.array(gaps)

    def quat_slices(self, key):
        return QUAT[key]

    def read(self, d, key, rows, tau_ms):
        """Stream `key` of demonstration number d at the instants t_k + tau_ms, for the rows k."""
        N = self.lengths[d]
        last = N * self.n_sub
        s = np.clip(rows * self.n_sub + tau_ms / self.dt, 0.0, float(last))
        i0 = np.floor(s).astype(int)
        frac = s - i0
        i1 = np.minimum(i0 + 1, last)
        A = self.fine[key][self.fine_off[d] + i0]
        B = self.fine[key][self.fine_off[d] + i1]
        out = A + (B - A) * frac[:, None]
        for a, b in self.quat_slices(key):          # a rotation is stored as four numbers of length one
            flip = np.sum(A[:, a:b] * B[:, a:b], axis=1) < 0
            if flip.any():                          # the same rotation written with the other sign: do not blend
                out[flip, a:b] = np.where(frac[flip, None] < 0.5, A[flip, a:b], B[flip, a:b])
            n = np.linalg.norm(out[:, a:b], axis=1, keepdims=True)
            out[:, a:b] /= n
        return out


def deltas(fine, kind, size, world=0):
    """The timing error of each demonstration, in ms.  The draw depends on the size and on the run,
    not on the way of feeding and not on the seed of a training."""
    n = len(fine.names)
    if kind == "aligned":
        return np.zeros(n)
    if kind == "fixed":
        return np.full(n, float(size))
    if kind == "fixed_neg":
        return np.full(n, -float(size))
    rng = np.random.default_rng([20261229, world, TASK_NUMBER[fine.task], int(size), {"random": 1, "corrected": 2}[kind]])
    if kind == "random":
        return rng.uniform(-size, size, n)
    if kind == "corrected":
        return rng.uniform(-RESIDUAL_MS, RESIDUAL_MS, n)
    raise ValueError(kind)


def build(fine, demos, way, delta_ms):
    """X (what the model sees) and Y (the action) for the given demonstrations.
    delta_ms: one timing error per demonstration of the task (indexed like fine.names)."""
    X, Y, D = [], [], []
    for name in demos:
        d = fine.index[name]
        N = fine.lengths[d]
        rows = np.arange(N - 1)
        dl = float(delta_ms[d])
        robot = [fine.read(d, k, rows, -dl if way == 2 else 0.0) for k in S.ROBOT_KEYS]
        obj = fine.read(d, S.OBJECT_KEY, rows, -dl)
        X.append(np.concatenate(robot + [obj], axis=1))
        Y.append(fine.actions[fine.act_off[d] + rows])
        D.append(np.full(len(rows), d))
    return np.concatenate(X), np.concatenate(Y), np.concatenate(D)


def split(task, world=0):
    """Training and kept-out demonstrations.  Run 0 uses the file's own lists (180 and 20).
    Any other run draws its own 180 and 20."""
    if world == 0:
        return S.demo_names(task, "train"), S.demo_names(task, "valid")
    names = S.demo_names(task)
    rng = np.random.default_rng([20261229, world, TASK_NUMBER[task], 77])
    perm = rng.permutation(len(names))
    return [names[i] for i in sorted(perm[:180])], [names[i] for i in sorted(perm[180:])]


def all_sets():
    """(way, kind, size) of every set of the round.  The aligned set is the same for both ways."""
    out = [(0, "aligned", 0)]
    for way in WAYS:
        for kind in ("fixed", "fixed_neg", "random", "corrected"):
            for size in SIZES:
                out.append((way, kind, size))
    return out
