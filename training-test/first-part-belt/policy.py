"""The model: two small neural networks, written out in numpy.

  move net     sees the numbers of sim.features().  Says how far the hand
               should move along the belt and in height during the next step.
  gripper net  sees the same numbers except one, the state of the gripper
               itself.  Says whether the gripper should be shut.

Why the gripper net does not see the gripper: if it did, it would learn the
empty rule "the gripper is shut because it is already shutting".  Without that
input it has to learn the rule from where the hand and the block are.

Each net has two hidden layers.  Training is ordinary "behaviour cloning":
the nets are fitted to do what the demonstrator did.  The error of the move
is squared.  The gripper command is fitted as a yes/no question.
"""
import numpy as np

HIDDEN = 64
STEPS = 4000
BATCH = 128
LR0 = 3e-3
LR1 = 1e-4
G_INDEX = 6          # position of the gripper state in sim.features()


def _fit(Xn, T, kind, rng, steps, hidden):
    """Fit one net with two hidden layers.  kind: "mse" or "bce"."""
    n, d = Xn.shape
    k = T.shape[1]

    def init(a, b):
        return (rng.standard_normal((a, b)) * np.sqrt(1.0 / a)).astype(np.float32)

    p = [init(d, hidden), np.zeros(hidden, np.float32),
         init(hidden, hidden), np.zeros(hidden, np.float32),
         init(hidden, k), np.zeros(k, np.float32)]
    m = [np.zeros_like(a) for a in p]
    s = [np.zeros_like(a) for a in p]
    b1, b2, eps = 0.9, 0.999, 1e-8
    for it in range(1, steps + 1):
        idx = rng.integers(0, n, BATCH)
        x, t = Xn[idx], T[idx]
        h1 = np.tanh(x @ p[0] + p[1])
        h2 = np.tanh(h1 @ p[2] + p[3])
        o = h2 @ p[4] + p[5]
        if kind == "mse":
            g_o = (o - t) / BATCH
        else:
            g_o = (1.0 / (1.0 + np.exp(-o)) - t) / BATCH
        g = [None] * 6
        g[4] = h2.T @ g_o
        g[5] = g_o.sum(0)
        g_h2 = (g_o @ p[4].T) * (1 - h2 * h2)
        g[2] = h1.T @ g_h2
        g[3] = g_h2.sum(0)
        g_h1 = (g_h2 @ p[2].T) * (1 - h1 * h1)
        g[0] = x.T @ g_h1
        g[1] = g_h1.sum(0)
        lr = LR1 + 0.5 * (LR0 - LR1) * (1 + np.cos(np.pi * it / steps))
        for j in range(6):
            m[j] = b1 * m[j] + (1 - b1) * g[j]
            s[j] = b2 * s[j] + (1 - b2) * g[j] * g[j]
            p[j] -= lr * (m[j] / (1 - b1 ** it)) / (np.sqrt(s[j] / (1 - b2 ** it)) + eps)
    return p


def _run(p, x):
    h = np.tanh(x @ p[0] + p[1])
    h = np.tanh(h @ p[2] + p[3])
    return h @ p[4] + p[5]


class Policy:
    def __init__(self, move, grip, x_mean, x_std, y_mean, y_std, grip_cols):
        self.move, self.grip = move, grip
        self.x_mean, self.x_std = x_mean, x_std
        self.y_mean, self.y_std = y_mean, y_std
        self.grip_cols = grip_cols

    def __call__(self, X):
        xn = ((X - self.x_mean) / self.x_std).astype(np.float32)
        d = _run(self.move, xn).astype(np.float64) * self.y_std + self.y_mean
        o = _run(self.grip, xn[:, self.grip_cols]).astype(np.float64)[:, 0]
        return d[:, 0], d[:, 1], 1.0 / (1.0 + np.exp(-o))

    def score(self, X, Y, C):
        """How far the predicted move is from the recorded one, and how often
        the gripper command is wrong."""
        dx, dz, p = self(X)
        err2 = (dx - Y[:, 0]) ** 2 + (dz - Y[:, 1]) ** 2
        return {
            "rmse_mm": float(np.sqrt(np.mean(err2)) * 1000.0),
            "cmd_err_pct": float(np.mean((p >= 0.5) != (C >= 0.5)) * 100.0),
        }


def train(X, Y, C, seed, steps=STEPS, hidden=HIDDEN):
    """Fit both nets to one training set.  The seed fixes the starting weights
    and the order in which the training steps are shown."""
    rng = np.random.default_rng(seed)
    x_mean, x_std = X.mean(0), X.std(0) + 1e-6
    y_mean, y_std = Y.mean(0), Y.std(0) + 1e-9
    Xn = ((X - x_mean) / x_std).astype(np.float32)
    Yn = ((Y - y_mean) / y_std).astype(np.float32)
    Cn = C.astype(np.float32)[:, None]
    grip_cols = np.array([j for j in range(X.shape[1]) if j != G_INDEX])
    move = _fit(Xn, Yn, "mse", rng, steps, hidden)
    grip = _fit(np.ascontiguousarray(Xn[:, grip_cols]), Cn, "bce", rng, steps, hidden)
    return Policy(move, grip, x_mean, x_std, y_mean, y_std, grip_cols)
