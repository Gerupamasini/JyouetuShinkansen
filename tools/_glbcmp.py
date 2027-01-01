import json, struct, subprocess, sys
def info(b):
    n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20 + n])
    tri = sum(j["accessors"][p["indices"]]["count"] // 3 for m in j.get("meshes", []) for p in m["primitives"] if "indices" in p)
    return dict(nodes=len(j.get("nodes", [])), meshes=len(j.get("meshes", [])), images=len(j.get("images", [])), tri=tri, mb=round(len(b) / 1e6, 2))
bad = 0
for f in subprocess.check_output(["git", "diff", "--name-only"], text=True, encoding="utf-8").split("\n"):
    if f.endswith(".glb"):
        a, b = info(subprocess.check_output(["git", "show", "HEAD:" + f])), info(open(f, "rb").read())
        ok = all(a[k] == b[k] for k in ("nodes", "meshes", "images")) and abs(a["tri"] - b["tri"]) <= .002 * a["tri"]
        bad += not ok
        print("OK" if ok else "DIFF", f, a, b)
sys.exit(bool(bad))
