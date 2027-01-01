"""200 系の編成の書き出し。

  python3 blender/s200/export.py                     全部（下の 4 つを同時に実行する）
  python3 blender/s200/export.py f3 | k43            片方の編成だけ
  python3 blender/s200/export.py f3 lod0 | lod1      1 ファイルだけ（この Python の中で実行する）

出力（models/s200/）:
  game/s200_<編成>.glb        LOD0: 外装・台車・室内
  game/s200_<編成>_lod1.glb   LOD1: 外装だけの軽量版
  s200.blend                  編集用マスター（登場時の 12 両、表示用の場面つき。git には入れない）

マテリアルはすべて Principled BSDF。汚れと影は 1 枚の画像にベイクして、塗装色に掛ける。
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import common  # noqa: E402

VARIANTS, LODS = ("f3", "k43"), ("lod0", "lod1")
MASTER = ("f3", "lod0")


def log(*a):
    print("[s200]", *a, flush=True)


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
    log("wrote", os.path.relpath(path, common.ROOT), f"{os.path.getsize(path) / 1e6:.2f} MB, {tri} triangles, {draws} draws")


def export_one(v, lod):
    import bpy
    import build as B
    t0 = time.time()
    t, _m, _sh = (B.build if lod == "lod0" else B.build_light)(v, True)
    log(f"{v} {lod}: built in {time.time() - t0:.0f} s")
    objs = [t.root] + list(t.root.children_recursive)
    export_glb(os.path.join(common.OUT, "game", f"s200_{v}{'_lod1' * (lod == 'lod1')}.glb"), objs)
    if (v, lod) == MASTER and "--master" in sys.argv:
        import scene
        scene.setup(v)
        bpy.ops.file.pack_all()
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(common.OUT, "s200.blend"), compress=True)
        log("wrote models/s200/s200.blend")


def make_textures(vs):
    import build as B
    import textures
    for v in vs:
        textures.build(v, B.shells(v), common.TEX, reuse=False)
    log("wrote", os.path.relpath(common.TEX, common.ROOT))


if __name__ == "__main__":
    args = sys.argv[1:]
    vs, ls = ([a for a in kind if a in args] or list(kind) for kind in (VARIANTS, LODS))
    os.makedirs(os.path.join(common.OUT, "game"), exist_ok=True)
    if len(vs) == len(ls) == 1:
        export_one(vs[0], ls[0])
    else:
        make_textures(vs)
        jobs = [subprocess.Popen([sys.executable, __file__, v, x, *[a for a in args if a == "--master"]]) for x in ls for v in vs]
        sys.exit(1 if any([j.wait() for j in jobs]) else 0)
