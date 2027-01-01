"""画像に描く文字の書体。どの OS でも同じ画像になるように、blender/fonts/ に入れたものを使う。

  LATIN % "Regular" | "Bold" | "BoldItalic"    Liberation Sans
  SERIF                                        Liberation Serif
  KANJI                                        IPA ゴシック
"""
import os

_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts")
LATIN = os.path.join(_DIR.replace("%", "%%"), "LiberationSans-%s.ttf")
SERIF = os.path.join(_DIR, "LiberationSerif-Regular.ttf")
KANJI = os.path.join(_DIR, "ipag.ttf")
