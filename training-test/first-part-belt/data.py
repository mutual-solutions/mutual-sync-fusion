"""From the truth to device recordings, and from device recordings to training sets.

Two devices record every episode.

  camera       30 pictures a second.  A row is what one picture shows:
               where the block is.  (For the second way of feeding the model
               it also shows where the hand is and how far the gripper is shut.)
  hand device  200 readings a second.  A row is the place of the hand, how far
               the gripper is shut, and the command to the gripper.

Each device samples at its own instants.  Their true times are known exactly,
because they are steps of the simulator.

A training step is built the way rule U4 of the standard says: the camera is
the base stream.  For each picture the hand reading "at the same time" is
worked out from the two hand rows on either side.  "At the same time" is where
a timing error comes in: with an error of `delta` seconds, a picture taken at
time t is paired with what the hand did at t + delta.
"""
import numpy as np

import sim
from sim import DT, CAM_STEPS, HAND_STEPS, T_C, T_H, T_PRE

END_AFTER_SUCCESS = 0.10    # an episode ends this long after the block is lifted, s


def record(demo, rng):
    """What the two devices write down.  Each starts at its own instant."""
    rec = demo["rec"]
    n, n_steps = rec.shape[1], rec.shape[2]
    ph_c = rng.integers(0, CAM_STEPS, n)
    ph_h = rng.integers(0, HAND_STEPS, n)
    kc = (n_steps - CAM_STEPS) // CAM_STEPS
    kh = (n_steps - HAND_STEPS) // HAND_STEPS
    ic = ph_c[:, None] + CAM_STEPS * np.arange(kc)[None, :]
    ih = ph_h[:, None] + HAND_STEPS * np.arange(kh)[None, :]
    rows = np.arange(n)[:, None]
    cam = {name: rec[j][rows, ic].astype(np.float64)
           for j, name in enumerate(["xo", "zo", "xh", "zh", "g"])}
    hand = {name: rec[j][rows, ih].astype(np.float64)
            for j, name in [(2, "xh"), (3, "zh"), (4, "g"), (5, "cmd")]}
    return {
        "cam": cam, "t_cam": -T_PRE + ic * DT,
        "hand": hand, "t_hand0": -T_PRE + ph_h * DT,
        "t_end": demo["t_succ"] + END_AFTER_SUCCESS,
        "ok": demo["success"].copy(),
        "v": demo["v"],
    }


def _hand_at(recd, name, q):
    """Value of a hand stream at the true times q, from the two rows on either side."""
    u = (q - recd["t_hand0"][:, None]) / T_H
    j = np.floor(u).astype(np.int64)
    w = u - j
    arr = recd["hand"][name]
    kh = arr.shape[1]
    ok = (j >= 0) & (j < kh - 1)
    j = np.clip(j, 0, kh - 2)
    rows = np.arange(arr.shape[0])[:, None]
    a = arr[rows, j]
    b = arr[rows, j + 1]
    return (1 - w) * a + w * b, a, ok


def build(recd, episodes, wiring, delta, window="picture"):
    """Build training steps from the recordings of the given episodes.

    wiring  1: the picture gives the block, the hand device gives the hand.
            2: the picture gives the block and the hand.  The hand device gives
               only what the hand did next (the action).
    delta   timing error in seconds, one value per episode (or one for all).
            A picture taken at t is paired with hand readings taken at t + delta.
    window  which times decide whether a step belongs to the session.
            "picture" (the default, used by the timing experiment): the picture
            was taken between the start and the end of the session.
            "action": the hand reading, and with it the action, lies between
            the start and the end.  With a delta above zero the first way leaves
            out the first `delta` seconds of what the demonstrator did.

    Returns X (what the model sees), Y (the hand's move during the next step,
    in metres), C (gripper command one step later, 0 or 1), and the episode
    number of every step.
    """
    episodes = np.asarray(episodes)
    delta = np.broadcast_to(np.asarray(delta, dtype=np.float64), episodes.shape)
    sub = {
        "cam": {k: a[episodes] for k, a in recd["cam"].items()},
        "hand": {k: a[episodes] for k, a in recd["hand"].items()},
        "t_cam": recd["t_cam"][episodes],
        "t_hand0": recd["t_hand0"][episodes],
    }
    t = sub["t_cam"][:, 1:]                       # every picture that has one before it
    q = t + delta[:, None]
    xh, _, ok0 = _hand_at(sub, "xh", q)
    zh, _, _ = _hand_at(sub, "zh", q)
    xh_p, _, ok1 = _hand_at(sub, "xh", q - T_C)
    zh_p, _, _ = _hand_at(sub, "zh", q - T_C)
    g, _, _ = _hand_at(sub, "g", q)
    xh_n, _, ok2 = _hand_at(sub, "xh", q + T_C)
    zh_n, _, _ = _hand_at(sub, "zh", q + T_C)
    _, cmd_n, _ = _hand_at(sub, "cmd", q + T_C)   # the latest row, never a blend
    c = sub["cam"]
    xo, zo = c["xo"][:, 1:], c["zo"][:, 1:]
    xo_p, zo_p = c["xo"][:, :-1], c["zo"][:, :-1]
    if wiring == 1:
        f = sim.features(xo, zo, xo_p, zo_p, xh, zh, xh_p, zh_p, g)
    elif wiring == 2:
        f = sim.features(xo, zo, xo_p, zo_p, c["xh"][:, 1:], c["zh"][:, 1:],
                         c["xh"][:, :-1], c["zh"][:, :-1], c["g"][:, 1:])
    else:
        raise ValueError(wiring)
    t_end = recd["t_end"][episodes][:, None]
    if window == "picture":
        inside = (t >= 0.0) & (t <= t_end)
    elif window == "action":
        inside = (q >= 0.0) & (q <= t_end)
    else:
        raise ValueError(window)
    keep = inside & ok0 & ok1 & ok2 & recd["ok"][episodes][:, None]
    ep = np.broadcast_to(episodes[:, None], t.shape)
    X = f[keep]
    Y = np.stack([xh_n - xh, zh_n - zh], axis=-1)[keep]
    C = cmd_n[keep]
    return X, Y, C, ep[keep]
