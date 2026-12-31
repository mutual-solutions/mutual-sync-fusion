"""The model of this round: one small neural network, written out in numpy.

It sees the benchmark's own list of inputs (where the hand is and how it is turned, how far the
gripper is open, where the object is) and says the next action: seven numbers between -1 and 1.
Training is ordinary "behaviour cloning": the net is fitted to the recorded actions, and the error
is squared.  That is the benchmark's own plain model ("BC"), only smaller.
"""
import numpy as np

HIDDEN = 256
STEPS = 20000
BATCH = 256
LR0 = 1e-3
LR1 = 1e-5


def scales(X, groups=None):
    """Offset and scale of each input.  With groups (lists of columns of the same kind, for example the
    three numbers of a position), all numbers of a group share one scale.  A number that hardly varies
    in the training rows, such as one part of a rotation, is then not blown up."""
    x_mean, x_std = X.mean(0), X.std(0) + 1e-6
    if groups is not None:
        x_std = x_std.copy()
        for a, b in groups:
            x_std[a:b] = np.sqrt(np.mean(X[:, a:b].var(0))) + 1e-6
    return x_mean, x_std


def train(X, Y, seed, steps=STEPS, hidden=HIDDEN, batch=BATCH, lr0=LR0, lr1=LR1, wd=0.0, groups=None):
    """Fit the net.  The seed fixes the starting weights and the order of the training rows."""
    rng = np.random.default_rng(seed)
    x_mean, x_std = scales(X, groups)
    Xn = ((X - x_mean) / x_std).astype(np.float32)
    T = Y.astype(np.float32)
    n, d = Xn.shape
    k = T.shape[1]

    def init(a, b):
        return (rng.standard_normal((a, b)) * np.sqrt(2.0 / a)).astype(np.float32)

    p = [init(d, hidden), np.zeros(hidden, np.float32),
         init(hidden, hidden), np.zeros(hidden, np.float32),
         (rng.standard_normal((hidden, k)) * np.sqrt(1.0 / hidden)).astype(np.float32), np.zeros(k, np.float32)]
    m = [np.zeros_like(a) for a in p]
    s = [np.zeros_like(a) for a in p]
    b1, b2, eps = 0.9, 0.999, 1e-8
    for it in range(1, steps + 1):
        idx = rng.integers(0, n, batch)
        x, t = Xn[idx], T[idx]
        z1 = x @ p[0] + p[1]; h1 = np.maximum(z1, 0)
        z2 = h1 @ p[2] + p[3]; h2 = np.maximum(z2, 0)
        o = h2 @ p[4] + p[5]
        g_o = (o - t) * (2.0 / (batch * k))
        g = [None] * 6
        g[4] = h2.T @ g_o
        g[5] = g_o.sum(0)
        g_h2 = (g_o @ p[4].T) * (z2 > 0)
        g[2] = h1.T @ g_h2
        g[3] = g_h2.sum(0)
        g_h1 = (g_h2 @ p[2].T) * (z1 > 0)
        g[0] = x.T @ g_h1
        g[1] = g_h1.sum(0)
        lr = lr1 + 0.5 * (lr0 - lr1) * (1 + np.cos(np.pi * it / steps))
        for j in range(6):
            if wd and j % 2 == 0:
                p[j] *= (1.0 - lr * wd)             # weight decay on the weights, not on the offsets
            m[j] = b1 * m[j] + (1 - b1) * g[j]
            s[j] = b2 * s[j] + (1 - b2) * g[j] * g[j]
            p[j] -= lr * (m[j] / (1 - b1 ** it)) / (np.sqrt(s[j] / (1 - b2 ** it)) + eps)
    return Policy(p, x_mean, x_std)


class Policy:
    def __init__(self, p, x_mean, x_std):
        self.p, self.x_mean, self.x_std = p, x_mean, x_std

    def __call__(self, X):
        p = self.p
        x = ((X - self.x_mean) / self.x_std).astype(np.float32)
        h = np.maximum(x @ p[0] + p[1], 0)
        h = np.maximum(h @ p[2] + p[3], 0)
        return (h @ p[4] + p[5]).astype(np.float64)

    def rmse(self, X, Y):
        """How far the predicted action is from the recorded one, over all seven numbers."""
        return float(np.sqrt(np.mean((self(X) - Y) ** 2)))

    def gripper_wrong_pct(self, X, Y):
        """How often the sign of the gripper command is wrong."""
        return float(np.mean((self(X)[:, -1] >= 0) != (Y[:, -1] >= 0)) * 100.0)


class Ensemble(Policy):
    """Several nets trained on the same rows from different starting weights; their answers are averaged."""

    def __init__(self, members):
        self.members = members

    def __call__(self, X):
        return np.mean([m(X) for m in self.members], axis=0)


def train_ensemble(X, Y, seed, n, **kw):
    if n <= 1:
        return train(X, Y, seed, **kw)
    return Ensemble([train(X, Y, [seed, j], **kw) for j in range(n)])
