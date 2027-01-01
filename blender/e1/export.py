"""E1 系「Max」12 両編成の書き出し。

  python3 blender/e1/export.py                       全部（下の 4 つを同時に実行する）
  python3 blender/e1/export.py toki | green          片方の塗装だけ
  python3 blender/e1/export.py toki lod0 | lod1      1 ファイルだけ（この Python の中で実行する）

出力（models/e1/）:
  game/e1_<塗装>.glb        LOD0: 12 両の外装・台車・室内
  game/e1_<塗装>_lod1.glb   LOD1: 外装だけの軽量版
  e1.blend                  編集用マスター（朱鷺色の 12 両、表示用の場面つき。git には入れない）

マテリアルはすべて Principled BSDF。汚れと影は 1 枚のグレースケール画像にベイクして、塗装色に掛ける。
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import common  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
VARIANTS, LODS = ("toki", "green"), ("lod0", "lod1")
MASTER = ("toki", "lod0")


def log(*a):
    print("[e1]", *a, flush=True)


def export_glb(path, objs):
    import bpy
    import build as B
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=False, export_yup=True,
                              export_texcoords=True, export_normals=True, export_materials="EXPORT", export_image_format="AUTO",
                              export_extras=False, export_animations=False)
    tri, draws = B.stats(objs)
    log("wrote", os.path.relpath(path, ROOT), f"{os.path.getsize(path) / 1e6:.2f} MB, {tri} triangles, {draws} draws")


def export_one(v, lod):
    import bpy
    import build as B
    t0 = time.time()
    t, _m, _sh = (B.build if lod == "lod0" else B.build_light)(v, True)
    log(f"{v} {lod}: built in {time.time() - t0:.0f} s")
    objs = [t.root] + list(t.root.children_recursive)
    export_glb(os.path.join(common.OUT, "game", f"e1_{v}{'_lod1' * (lod == 'lod1')}.glb"), objs)
    if (v, lod) == MASTER:
        import scene
        scene.setup()
        bpy.ops.file.pack_all()
        path = os.path.join(common.OUT, "e1.blend")
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
        log("wrote models/e1/e1.blend", f"{os.path.getsize(path) / 1e6:.2f} MB")


def make_textures(vs):
    import build as B
    import textures
    sh = B.shells()
    for i, v in enumerate(vs):
        textures.build(v, sh, common.TEX, reuse=False) if i == 0 else textures.mark_atlas(v).save(os.path.join(common.TEX, f"e1_{v}_mark.png"))
    log("wrote", os.path.relpath(common.TEX, ROOT))


if __name__ == "__main__":
    args = sys.argv[1:]
    vs, ls = ([a for a in kind if a in args] or list(kind) for kind in (VARIANTS, LODS))
    os.makedirs(os.path.join(common.OUT, "game"), exist_ok=True)
    if len(vs) == len(ls) == 1:
        export_one(vs[0], ls[0])
    else:
        make_textures(vs)
        jobs = [subprocess.Popen([sys.executable, __file__, v, x]) for x in ls for v in vs]
        sys.exit(1 if any([j.wait() for j in jobs]) else 0)
