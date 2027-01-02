"""KiCad の置き場所と起動の違いを、macOS と Linux (KiCad の公式コンテナー) で吸収する。"""
import os
import sys

SHARE = next(p for p in ('/Applications/KiCad/KiCad.app/Contents/SharedSupport', '/usr/share/kicad') if os.path.isdir(p))
FOOTPRINTS = os.path.join(SHARE, 'footprints')
SYMBOLS = os.path.join(SHARE, 'symbols')


def start():
    """pcbnew を読み込む前に呼び、戻り値を残しておく。macOS の pcbnew は、保存するときに wx を使う。"""
    if sys.platform != 'darwin':
        return None  # 画面の無い環境では wx を起動できない。Linux の pcbnew は wx が無くても動く。
    import wx
    return wx.App(False)
