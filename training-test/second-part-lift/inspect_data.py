"""Looks into a data file of the public benchmark (robomimic) and prints what it holds.

    python -I -B inspect_data.py <file.hdf5> [...]

Reads only.  The file is data from outside: it lives in a folder of its own, and is passed by path.
"""
import json, sys
import h5py, numpy as np

for path in sys.argv[1:]:
    print("=" * 100); print(path)
    with h5py.File(path, "r") as f:
        print("top level:", list(f.keys()))
        d = f["data"]
        print("attributes of 'data':", {k: (str(v)[:80] if k != "env_args" else "...") for k, v in d.attrs.items()})
        env_args = json.loads(d.attrs["env_args"])
        print("env_args keys:", list(env_args.keys()))
        print("  env_name:", env_args.get("env_name"), "| type:", env_args.get("type"), "| env_version:", env_args.get("env_version"))
        kw = env_args["env_kwargs"]
        for k, v in kw.items():
            s = json.dumps(v)
            print("    ", k, ":", s if len(s) < 300 else s[:300] + " ...")
        demos = sorted(d.keys(), key=lambda s: int(s.split("_")[1]))
        n = np.array([d[k].attrs["num_samples"] for k in demos])
        print("demonstrations:", len(demos), "| rows:", int(n.sum()), "| rows per demonstration: min", n.min(), "median", int(np.median(n)), "max", n.max())
        g = d[demos[0]]
        print("first demonstration:", demos[0], "| attributes:", {k: (str(v)[:60] + ("..." if len(str(v)) > 60 else "")) for k, v in g.attrs.items()})
        def walk(grp, ind=2):
            for k, v in grp.items():
                if isinstance(v, h5py.Group):
                    print(" " * ind + k + "/"); walk(v, ind + 2)
                else:
                    print(" " * ind + f"{k}: shape {v.shape}, {v.dtype}")
        walk(g)
        if "mask" in f:
            print("mask:", {k: len(f["mask"][k]) for k in f["mask"].keys()})
        a = np.concatenate([d[k]["actions"][:] for k in demos])
        print("actions: min", np.round(a.min(0), 3), "max", np.round(a.max(0), 3))
        print("gripper command values:", np.unique(np.round(a[:, -1], 3))[:10])
        done = np.array([d[k]["dones"][:].sum() for k in demos]); rew = np.array([d[k]["rewards"][:].sum() for k in demos])
        print("dones per demonstration: min", done.min(), "max", done.max(), "| rewards summed: min", rew.min(), "max", rew.max())
        xml = g.attrs.get("model_file", "")
        print("model_file: length", len(xml), "| has <plugin>:", "<plugin" in xml, "| has <extension>:", "<extension" in xml, "| file= references:", xml.count('file="'))
        import re
        files = sorted(set(re.findall(r'file="([^"]+)"', xml)))
        print("  first referenced files:", [x[-70:] for x in files[:4]])
        print("  mujoco version stated in the model:", re.findall(r"<mujoco[^>]*>", xml)[:1], re.findall(r"<compiler[^>]*>", xml)[:1])
        print("  <option>:", re.findall(r"<option[^>]*>", xml)[:2])
