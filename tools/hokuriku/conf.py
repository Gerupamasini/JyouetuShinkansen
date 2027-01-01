"""北陸新幹線 高崎〜敦賀の設定。座標の原点・駅・出力先。道具は tools/joetsu のものを、この設定に差し替えて使う。"""
import contextlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(ROOT, "tools", "joetsu")]        # 標準ライブラリの trace・profile より先に見つかるように、前に入れる
import geo          # noqa: E402

HOKURIKU = dict(origin=(36.8743, 137.4805), epsg=6675, cache=os.environ.get("HOKURIKU_CACHE") or os.path.expanduser("~/.cache/hokuriku"))
JOETSU = dict(origin=geo.ORIGIN, epsg=6676)


@contextlib.contextmanager
def joetsu():
    """この中だけ、上越新幹線の座標（第 VIII 系、原点 越後湯沢）で計算する。"""
    geo.use(**JOETSU)
    try:
        yield
    finally:
        geo.use(**HOKURIKU)


# 世界座標: 平面直角座標系 第 VII 系（中央子午線 137°10'。路線の東西のほぼ中央）、原点は黒部宇奈月温泉駅
geo.use(**HOKURIKU)
OUT = os.path.join(ROOT, "site", "sim", "routes", "hokuriku")
DATA = os.path.join(ROOT, "blender", "hokuriku", "data")
# 駅のおよその位置（駅のまわりのデータを取る範囲に使う）
STATION = dict(takasaki=(36.3222, 139.0125), annaka=(36.3626, 138.8489), karuizawa=(36.3430, 138.6353), sakudaira=(36.2777, 138.4640), ueda=(36.3963, 138.2495), nagano=(36.6430, 138.1888),
               iiyama=(36.8455, 138.3590), myoko=(37.0812, 138.2489), itoigawa=(37.0432, 137.8613), kurobe=(36.8743, 137.4805), toyama=(36.7013, 137.2133), shintakaoka=(36.7268, 137.0118),
               kanazawa=(36.5780, 136.6478), komatsu=(36.4027, 136.4531), kaga=(36.3200, 136.3500), awara=(36.2142, 136.2324), fukui=(36.0620, 136.2233), takefu=(35.8934, 136.1990), tsuruga=(35.6447, 136.0764))
