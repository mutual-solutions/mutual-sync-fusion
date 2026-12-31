"""What do the models of the worst sets do in a try?

    python -I -B diagnose.py lift 0 30

For a few training sets one model is trained (the given seed) and tried 30 times from the same starts.
Printed per set: tries solved; how strongly the model moves the hand in the first second (mean size of the
three move commands, 1 = full); how close the hand comes to the cube; whether and when the gripper is told to
close; how far the hand is from the cube at that moment.  The demonstrations' own values are printed first.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import json
import numpy as np
import sim_env as S, sets as T, policy_np as P

task, seed, n_try = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
SETS = [(0, "aligned", 0), (1, "fixed", 100), (1, "fixed_neg", 50), (1, "fixed_neg", 100), (2, "fixed", 100), (2, "fixed_neg", 50), (2, "fixed_neg", 100), (1, "random", 100), (2, "random", 100)]
c = json.load(open(os.path.join(S.HERE, "model_config.json")))[task]
fine = T.Fine(task)
train, _ = T.split(task)
rel = {"lift": (7, 10)}[task]                                 # where "object as seen from the gripper" stands in the object numbers
L = []
# the demonstrations themselves
mv, dist_close, t_close = [], [], []
for n in train:
    d = fine.index[n]; a = fine.actions[fine.act_off[d]:fine.act_off[d + 1]]
    mv.append(np.abs(a[:20, :3]).mean())
    k = int(np.argmax(a[:, -1] > 0)); t_close.append(k)
    o = fine.fine["object"][fine.fine_off[d] + k * fine.n_sub]
    dist_close.append(np.linalg.norm(o[rel[0]:rel[1]]))
L.append(f"the {len(train)} training demonstrations: mean move command in the first second {np.mean(mv):.2f}; gripper told to close at row {np.median(t_close):.0f} (half of them), "
         f"with the hand {1e3 * np.median(dist_close):.0f} mm from the object (half), {1e3 * np.quantile(dist_close, .9):.0f} mm (90 %)")
env = S.make_env(task)
for way, kind, size in SETS:
    X, Y, _ = T.build(fine, train, way or 1, T.deltas(fine, kind, size))
    pol = P.train_ensemble(X, Y, seed, c["nets"], steps=c["steps"], hidden=c["hidden"], batch=c["batch"], lr0=c["lr0"], lr1=c["lr1"], wd=c["wd"],
                           groups=S.GROUPS[task] if c["scaling"] == "group" else None)
    ok, mvs, closest, tcl, dcl, never = 0, [], [], [], [], 0
    for i in range(n_try):
        S.set_start(env, 1_000_000 + i); env.reset()
        env.sim.forward()
        obs = S.read_obs(env)
        acts, cl, best, done = [], None, 9.0, False
        for t in range(S.HORIZON):
            a = np.clip(pol(S.flat(obs)[None, :])[0], -1, 1); acts.append(a)
            dnow = float(np.linalg.norm(obs["object"][rel[0]:rel[1]]))
            if cl is None and a[-1] > 0: cl = (t, dnow)
            best = min(best, dnow)
            env.step(a)
            env.sim.forward()                           # as sim_env.rollout does it
            obs = S.read_obs(env)
            if env._check_success(): done = True; break
        ok += done; mvs.append(np.abs(np.array(acts)[:20, :3]).mean()); closest.append(best)
        if cl is None: never += 1
        else: tcl.append(cl[0]); dcl.append(cl[1])
    name = "perfect timing" if kind == "aligned" else f"way {way}, {kind}, {size} ms"
    L.append(f"{name:28s}: solved {ok:2d} of {n_try}; mean move command in the first second {np.mean(mvs):.2f}; closest the hand came to the object, mm: half of the tries {1e3 * np.median(closest):.0f}, worst {1e3 * max(closest):.0f}; "
             f"gripper never told to close in {never} tries" + (f"; told to close at step {np.median(tcl):.0f} (half), with the hand {1e3 * np.median(dcl):.0f} mm from the object (half), {1e3 * np.quantile(dcl, .9):.0f} mm (90 %)" if tcl else ""))
    print(L[-1], flush=True)
open(os.path.join(S.RESULTS, f"diagnose_{task}.txt"), "w").write("\n".join(L) + "\n")
print(L[0])
