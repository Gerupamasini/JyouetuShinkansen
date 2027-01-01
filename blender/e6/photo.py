"""E6 系（Z 編成 7 両）の写真計測。処理は E5 系と共通で、blender/e5/photo.py にある。

  python3 blender/e6/photo.py [--solve]
"""
import sys

if __name__ == "__main__":                                 # Windows では並列計算の子もこのファイルを読むので、子では何もしない
    import common
    common.module("photo").main(sys.argv[1:], common.HERE)
