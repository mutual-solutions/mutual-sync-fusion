"""The simulated task: pick a block from a moving belt and lift it.

Everything here runs on one clock, the simulator's. That clock is the truth.
Positions are in metres, times in seconds, speeds in metres per second.

The world is a vertical plane.  x runs along the belt, z points up.
  - A block rides the belt at a constant speed v.  Its centre is at z = 0.
  - A hand with a two-finger gripper starts above the belt, at rest.
  - The hand has to come down on the block while it follows it, close the
    gripper, and lift the block to z >= 0.10 m.

The gripper needs T_CLOSE to shut.  At the instant the fingers meet, the block
is held if its centre is within TOL_X along the belt and TOL_Z in height of
the centre of the hand.  Otherwise the fingers close on nothing.

Two things are simulated here:
  1. the demonstrator (simulate_expert): a scripted "person" whose hand has
     mass, limited acceleration and a little wobble, stepped 3000 times a
     second;
  2. the robot that runs a trained model (rollout): it looks at the world 30
     times a second, and its hand goes in a straight line to where the model
     sends it.  It has no delays of its own.
"""
import numpy as np

# ---- the clock ---------------------------------------------------------------
DT = 1.0 / 3000.0        # one step of the simulator: a third of a millisecond
CAM_STEPS = 100          # the camera takes a picture every 100 steps: 30 a second
HAND_STEPS = 15          # the hand device takes a reading every 15 steps: 200 a second
T_C = CAM_STEPS * DT     # 33.33 ms
T_H = HAND_STEPS * DT    # 5 ms
T_PRE = 0.30             # the recording starts this long before the demonstrator moves
T_POST = 0.30            # and the simulation runs this long after the time limit

# ---- the task ----------------------------------------------------------------
TOL_X = 0.010            # grasp tolerance along the belt, m
TOL_Z = 0.010            # grasp tolerance in height, m
T_CLOSE = 0.060          # time the fingers need to shut, s
Z_SUCCESS = 0.10         # the block counts as lifted at this height, m
Z_LIFT = 0.15            # the demonstrator lifts to this height, m
T_MAX = 3.0              # time limit of one try, s
Z_FLOOR = -0.004         # the hand cannot go lower than this (the belt), m
Z_PRESS = -0.003         # once lined up, the demonstrator pushes this far below its aim, m
AIM_X = 0.004            # the demonstrator's aim differs from episode to episode: +-4 mm along the belt,
AIM_Z_LO, AIM_Z_HI = -0.001, 0.005   # and from 1 mm below to 5 mm above the block's centre
A_MAX = 15.0             # largest acceleration of the demonstrator's hand, m/s^2
V_MAX = 2.5              # largest speed of the demonstrator's hand, m/s
ROBOT_V_MAX = 3.0        # largest speed of the robot's hand, m/s
ROBOT_NOISE = 0.0003     # how exactly the robot's hand lands after one step, m (one standard deviation)
SPEED_SPREAD = 0.2       # belt speed differs from episode to episode by +-20 %

N_FEAT = 11
NEAR = 0.010             # scale of the two close-up inputs, m


def features(xo, zo, xo_p, zo_p, xh, zh, xh_p, zh_p, g):
    """What the model is shown at one step.

    (xo, zo): the block now.            (xo_p, zo_p): the block one picture earlier.
    (xh, zh): the hand now.             (xh_p, zh_p): the hand one picture earlier.
    g: how far the gripper is shut, 0 (open) to 1 (shut).

    The model never gets the position along the belt itself, only the place of
    the block relative to the hand.  The task is the same everywhere on the belt.
    """
    return np.stack([
        xo - xh,                 # block relative to hand, along the belt
        zo - zh,                 # block relative to hand, in height
        (xo - xo_p) / T_C,       # speed of the block, from two pictures
        (zo - zo_p) / T_C,
        (xh - xh_p) / T_C,       # speed of the hand, from two readings
        (zh - zh_p) / T_C,
        g,
        zh,
        zo,
        np.tanh((xo - xh) / NEAR),   # the same two distances once more, magnified near zero,
        np.tanh((zo - zh) / NEAR),   # so that the model can tell 2 mm from 4 mm
    ], axis=-1)


def draw_starts(n, v_nom, rng):
    """Random start conditions of n episodes."""
    return {
        "v": v_nom * rng.uniform(1 - SPEED_SPREAD, 1 + SPEED_SPREAD, n),
        "r0x": rng.uniform(-0.15, 0.15, n),   # hand relative to the block at t = 0
        "r0z": rng.uniform(0.10, 0.18, n),
    }


def simulate_expert(n, v_nom, rng):
    """Let the scripted demonstrator do the task n times.

    Returns the truth: for every simulator step and every episode the place of
    the block and of the hand, the state of the gripper and the command to the
    gripper.  Index i is the time  -T_PRE + i * DT.  The demonstrator starts
    to move at t = 0.
    """
    st = draw_starts(n, v_nom, rng)
    v = st["v"]
    # how this "person" moves; a little different in every episode
    om = rng.uniform(11.0, 16.0, n)        # stiffness of the reaching motion, rad/s
    zeta = rng.uniform(0.9, 1.1, n)        # damping
    z_hover = rng.uniform(0.05, 0.08, n)   # height above the block while lining up
    margin = rng.uniform(0.02, 0.06, n)    # pause after the fingers have shut
    om_l = rng.uniform(8.0, 12.0, n)       # stiffness of the lift
    k_dec = rng.uniform(4.0, 8.0, n)       # how fast the hand slows down along the belt
    d0, d1 = 0.030, 0.006                  # the hand comes down while it lines up
    # A person does not grasp at exactly the same spot every time.  In each
    # episode the demonstrator aims at a point a few millimetres off the
    # block's centre, and closes once the hand is near enough to that point.
    aim_x = rng.uniform(-AIM_X, AIM_X, n)
    aim_z = rng.uniform(AIM_Z_LO, AIM_Z_HI, n)
    z_trig = rng.uniform(0.0015, 0.0045, n)   # closes when the hand is this close above its aim ...
    x_trig = rng.uniform(0.0020, 0.0035, n)   # ... and this well lined up
    tau_n, sig_n = 0.15, 0.4               # wobble of the hand: time constant, size (m/s^2)

    n_pre = int(round(T_PRE / DT))
    n_steps = n_pre + int(round((T_MAX + T_POST) / DT))

    xo = -v * T_PRE
    zo = np.zeros(n)
    xh = st["r0x"].copy()
    zh = st["r0z"].copy()
    vxh = np.zeros(n)
    vzh = np.zeros(n)
    g = np.zeros(n)
    cmd = np.zeros(n, dtype=bool)
    attached = np.zeros(n, dtype=bool)
    offx = np.zeros(n)
    offz = np.zeros(n)
    phase = np.zeros(n, dtype=np.int8)     # 0 line up and come down, 1 close and hold, 2 lift
    timer = np.zeros(n)
    nx = np.zeros(n)
    nz = np.zeros(n)
    success = np.zeros(n, dtype=bool)
    t_succ = np.full(n, np.nan)
    t_cmd = np.full(n, np.nan)
    grasp_rx = np.full(n, np.nan)
    grasp_rz = np.full(n, np.nan)

    rec = np.zeros((6, n, n_steps), dtype=np.float32)   # xo zo xh zh g cmd
    k_ou = np.sqrt(2.0 * DT / tau_n) * sig_n

    for i in range(n_steps):
        t = -T_PRE + i * DT
        rec[0, :, i] = xo
        rec[1, :, i] = zo
        rec[2, :, i] = xh
        rec[3, :, i] = zh
        rec[4, :, i] = g
        rec[5, :, i] = cmd
        if t >= 0.0:
            nx += -nx / tau_n * DT + k_ou * rng.standard_normal(n)
            nz += -nz / tau_n * DT + k_ou * rng.standard_normal(n)
            rx = xh - xo
            rz = zh - zo
            vrx = vxh - v
            vrz = vzh
            # phase 0: line up with the block, and come down while lining up
            e = np.abs(rx - aim_x) + 0.05 * np.abs(vrx)
            s_far = np.clip((e - d1) / (d0 - d1), 0.0, 1.0)
            tz = z_hover * s_far + (aim_z + Z_PRESS) * (1.0 - s_far)
            trig = (phase == 0) & (rz < aim_z + z_trig) & (np.abs(rx - aim_x) < x_trig) & (np.abs(vrx) < 0.03)
            phase[trig] = 1
            cmd[trig] = True
            timer[trig] = T_CLOSE + margin[trig]
            t_cmd[trig] = t
            tz = np.where(phase == 0, tz, aim_z)
            ax = om * om * (aim_x - rx) - 2 * zeta * om * vrx
            az = om * om * (tz - rz) - 2 * zeta * om * vrz
            # phase 1, once the block is held: keep going with the belt
            held = attached & (phase == 1)
            ax = np.where(held, -2 * zeta * om * (vxh - v), ax)
            az = np.where(held, -2 * zeta * om * vzh, az)
            timer -= DT
            lift_now = (phase == 1) & (timer <= 0.0)
            phase[lift_now] = 2
            # phase 2: lift, and slow down along the belt
            lift = phase == 2
            ax = np.where(lift, -k_dec * vxh, ax)
            az = np.where(lift, om_l * om_l * (Z_LIFT - zh) - 2 * om_l * vzh, az)
            ax = ax + nx
            az = az + nz
            an = np.sqrt(ax * ax + az * az)
            sc = np.minimum(1.0, A_MAX / np.maximum(an, 1e-9))
            vxh += ax * sc * DT
            vzh += az * sc * DT
            vn = np.sqrt(vxh * vxh + vzh * vzh)
            sc = np.minimum(1.0, V_MAX / np.maximum(vn, 1e-9))
            vxh *= sc
            vzh *= sc
            xh = xh + vxh * DT
            zh = zh + vzh * DT
            low = zh < Z_FLOOR
            zh = np.where(low, Z_FLOOR, zh)
            vzh = np.where(low, np.maximum(vzh, 0.0), vzh)
        # the gripper
        g_prev = g
        g = np.clip(g + np.where(cmd, DT, -DT) / T_CLOSE, 0.0, 1.0)
        shut_now = (g >= 1.0) & (g_prev < 1.0)
        # the block
        xo_free = xo + v * DT
        rx_now = xh - xo_free
        rz_now = zh - 0.0
        first = shut_now & np.isnan(grasp_rx)
        grasp_rx[first] = rx_now[first]
        grasp_rz[first] = rz_now[first]
        newly = shut_now & ~attached & (np.abs(rx_now) <= TOL_X) & (np.abs(rz_now) <= TOL_Z)
        offx[newly] = rx_now[newly]
        offz[newly] = rz_now[newly]
        attached |= newly
        xo = np.where(attached, xh - offx, xo_free)
        zo = np.where(attached, zh - offz, 0.0)
        s_now = attached & (zo >= Z_SUCCESS) & ~success
        t_succ[s_now] = t + DT
        success |= s_now

    return {
        "rec": rec, "v": v, "success": success, "t_succ": t_succ, "t_cmd": t_cmd,
        "grasp_rx": grasp_rx, "grasp_rz": grasp_rz, "n_pre": n_pre,
        "r0x": st["r0x"], "r0z": st["r0z"],
    }


STALL_RANGE = 0.002      # a hand that moves less than this against the block for half a second stands still, m


def rollout(policy, starts, rng=None, noise=ROBOT_NOISE, cam_delay=0.0, hand_from_picture=False, hand_delay=0.0):
    """Let a trained model do the task, once for every row of `starts`.

    policy(features) -> (dx, dz, p_close): where the hand should be one step
    later, relative to now, and whether the gripper should be shut.

    The robot has no delays.  It sees the true state at the instant it
    decides, 30 times a second.  Its hand moves in a straight line towards the
    place the model asks for and is there one step later.

    Without `rng` the hand lands exactly where the model asks.  That is the
    robot of the main score.  With `rng` given, each step ends `noise` metres
    (one standard deviation) off in each direction: a robot that does not
    land exactly.  That is the robot of the second score.

    Between two decisions everything moves at constant speed, so the instant
    at which the fingers meet is worked out exactly.

    `cam_delay` gives the robot a delay of its own (rule U8): the picture it
    decides on is that many seconds old.  The block is then seen where it was
    `cam_delay` ago.  The hand is still read without delay, unless
    `hand_from_picture` is set: then the place of the hand and the state of
    the gripper also come from the old picture (the second way of feeding).
    With `cam_delay` 0, the default, nothing of this is used.

    `hand_delay` gives the robot late readings of its own hand: the place of
    the hand, its place one picture earlier and the state of the gripper are
    those of `hand_delay` seconds ago.  The picture is not late.  Between two
    decisions the hand moves in a straight line and the fingers at constant
    speed, so the late readings are worked out exactly.  It cannot be combined
    with `cam_delay`.  With `hand_delay` 0, the default, nothing of this is used.

    Also returned: `stalled`, true for a try in which the gripper never shut
    and the hand stood still against the block during the last half second.
    """
    v = starts["v"]
    n = v.shape[0]
    xo = np.zeros(n)
    zo = np.zeros(n)
    xh = starts["r0x"].astype(float).copy()
    zh = starts["r0z"].astype(float).copy()
    xo_p = xo - v * T_C
    zo_p = zo.copy()
    xh_p = xh.copy()
    zh_p = zh.copy()
    g = np.zeros(n)
    attached = np.zeros(n, dtype=bool)
    offx = np.zeros(n)
    offz = np.zeros(n)
    success = np.zeros(n, dtype=bool)
    t_succ = np.full(n, np.nan)
    grasp_rx = np.full(n, np.nan)     # hand minus block when the fingers first met
    grasp_rz = np.full(n, np.nan)
    ever_held = np.zeros(n, dtype=bool)
    n_ctrl = int(round(T_MAX / T_C))
    dmax = ROBOT_V_MAX * T_C
    n_tail = int(round(0.5 / T_C))    # the steps of the last half second
    lo_x = np.full(n, np.inf)         # range of "hand minus block" during the last half second
    hi_x = np.full(n, -np.inf)
    lo_z = np.full(n, np.inf)
    hi_z = np.full(n, -np.inf)

    # A robot with a picture delay remembers the last few states.  At every
    # decision the present state is put in front, so that hist[j] is the state
    # j decisions ago.  Before the first decision the list holds the states of
    # 1, 2, 3 ... periods before the start: the block rode the belt and the
    # hand was at rest.
    if cam_delay > 0.0:
        n_d = int(np.floor(cam_delay / T_C + 1e-9))
        fr = cam_delay / T_C - n_d
        hist = [(xo - v * (j + 1) * T_C, zo.copy(), xh.copy(), zh.copy(), g.copy()) for j in range(n_d + 3)]

    # A robot with late hand readings remembers its last decisions: hh[j] holds
    # the hand, the gripper and the gripper command of j decisions ago.  Before
    # the first decision the hand was at rest and the gripper open.
    if hand_delay > 0.0:
        if cam_delay > 0.0:
            raise ValueError("hand_delay and cam_delay cannot be combined")
        m_d = int(np.floor(hand_delay / T_C + 1e-9))
        fh = hand_delay / T_C - m_d
        if fh < 1e-9:
            fh = 0.0
        hh = [[xh.copy(), zh.copy(), g.copy(), np.zeros(n, dtype=bool)] for j in range(m_d + 3)]

        def hand_ago(j):
            """Hand and gripper (j + fh) decisions ago."""
            a, b = hh[j], hh[j + 1]
            if fh == 0.0:
                return a[0], a[1], a[2]
            u = (1.0 - fh) * T_C                     # time since the decision before
            gg = np.clip(b[2] + np.where(b[3], u, -u) / T_CLOSE, 0.0, 1.0)
            return (1.0 - fh) * a[0] + fh * b[0], (1.0 - fh) * a[1] + fh * b[1], gg

    for k in range(n_ctrl):
        if k >= n_ctrl - n_tail:
            lo_x = np.minimum(lo_x, xh - xo)
            hi_x = np.maximum(hi_x, xh - xo)
            lo_z = np.minimum(lo_z, zh - zo)
            hi_z = np.maximum(hi_z, zh - zo)
        if cam_delay > 0.0:
            hist = [(xo, zo, xh, zh, g)] + hist[:-1]
            a, b, c = hist[n_d], hist[n_d + 1], hist[n_d + 2]
            old = [(1.0 - fr) * a[i] + fr * b[i] for i in range(5)]        # the state cam_delay ago
            older = [(1.0 - fr) * b[i] + fr * c[i] for i in range(5)]      # and one picture before that
            if hand_from_picture:
                f = features(old[0], old[1], older[0], older[1], old[2], old[3], older[2], older[3], old[4])
            else:
                f = features(old[0], old[1], older[0], older[1], xh, zh, xh_p, zh_p, g)
        elif hand_delay > 0.0:
            hh = [[xh, zh, g, None]] + hh[:-1]
            xa, za, ga = hand_ago(m_d)
            xb, zb, _ = hand_ago(m_d + 1)
            f = features(xo, zo, xo_p, zo_p, xa, za, xb, zb, ga)
        else:
            f = features(xo, zo, xo_p, zo_p, xh, zh, xh_p, zh_p, g)
        dx, dz, p = policy(f)
        cmd = p >= 0.5
        if hand_delay > 0.0:
            hh[0][3] = cmd
        dn = np.sqrt(dx * dx + dz * dz)
        sc = np.minimum(1.0, dmax / np.maximum(dn, 1e-12))
        dx = dx * sc
        dz = dz * sc
        if rng is not None:
            dx = dx + noise * rng.standard_normal(n)
            dz = dz + noise * rng.standard_normal(n)
        dz = np.maximum(dz, Z_FLOOR - zh)
        # the gripper during this step
        tau = (1.0 - g) * T_CLOSE                      # time until the fingers meet
        shuts = cmd & (g < 1.0) & (tau <= T_C)
        frac = np.where(shuts, tau / T_C, 0.0)
        xh_s = xh + dx * frac
        zh_s = zh + dz * frac
        xo_s = np.where(attached, xh_s - offx, xo + v * tau)
        zo_s = np.where(attached, zh_s - offz, 0.0)
        first = shuts & np.isnan(grasp_rx)
        grasp_rx[first] = (xh_s - xo_s)[first]
        grasp_rz[first] = (zh_s - zo_s)[first]
        newly = shuts & ~attached & (np.abs(xh_s - xo_s) <= TOL_X) & (np.abs(zh_s - zo_s) <= TOL_Z)
        offx[newly] = (xh_s - xo_s)[newly]
        offz[newly] = (zh_s - zo_s)[newly]
        # a block that is let go falls back onto the belt
        dropped = attached & ~cmd
        xo_free = np.where(dropped, xh - offx, xo)
        attached = (attached & cmd) | newly
        ever_held |= newly
        # end of the step
        xo_p, zo_p, xh_p, zh_p = xo, zo, xh, zh
        xh = xh + dx
        zh = zh + dz
        xo = np.where(attached, xh - offx, xo_free + v * T_C)
        zo = np.where(attached, zh - offz, 0.0)
        g = np.clip(g + np.where(cmd, T_C, -T_C) / T_CLOSE, 0.0, 1.0)
        s_now = attached & (zo >= Z_SUCCESS) & ~success
        t_succ[s_now] = (k + 1) * T_C
        success |= s_now

    lo_x = np.minimum(lo_x, xh - xo)
    hi_x = np.maximum(hi_x, xh - xo)
    lo_z = np.minimum(lo_z, zh - zo)
    hi_z = np.maximum(hi_z, zh - zo)
    stalled = np.isnan(grasp_rx) & (hi_x - lo_x < STALL_RANGE) & (hi_z - lo_z < STALL_RANGE)

    return {"success": success, "t_succ": t_succ, "grasp_rx": grasp_rx,
            "grasp_rz": grasp_rz, "ever_held": ever_held, "stalled": stalled}
