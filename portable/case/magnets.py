"""左右と中央を引き寄せる磁石の穴。合わさる面に開け、中央と左右で同じ前後の位置と高さにそろえる。

s は右側が 1、左側が -1。face_x は合わさる面の位置である。way は、穴を掘る向きが外側なら 1、中央側なら -1 である。
"""
from dims import *  # noqa: F403
from shapes import *  # noqa: F403


def magnet_holes(s, face_x, way):
    """磁石を入れる穴。"""
    return union(between_x(circle(magnet_hole, (y, magnet_z)), s * (face_x + way * magnet_depth), s * (face_x - way * 1)) for y in magnet_ys)


def magnet_blocks(s, face_x, way):
    """穴のまわりに残す部分を、上から見た図形。"""
    depth = magnet_depth + magnet_wall
    return union(rect(depth, magnet_hole + 2 * magnet_wall, (s * (face_x + way * depth / 2), y)) for y in magnet_ys)


__all__ = ['magnet_blocks', 'magnet_holes']
