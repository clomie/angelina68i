"""底板。下の面は机に平らに当たり、キーの面に対して傾いている。"""
from build123d import Cone

from base import NORMAL, below, drill
from dims import *  # noqa: F403
from outlines import CENTRE, LEFT, RIGHT
from shapes import *  # noqa: F403

LID_GAP = 0.15  # ケースとのすき間
HEAD_R, SHANK_R = 2.1, 1.15  # 皿ねじの頭と軸を通す穴の半径
COUNTERSINK = Cone(HEAD_R, SHANK_R, HEAD_R - SHANK_R)


def plate(outline):
    return cut(below(outline.inset(rebate + LID_GAP).face(), floor_t), below(outline.inset(-2).face()))


def props(shape, high):
    """底板の上に、high まで立てる柱。"""
    return cut(between(shape, 1.5 * deep, high), below(rect(FAR, FAR), floor_t / 2))


def screw_holes(points):
    """底の面に垂直なねじの穴 (皿もみ付き)。"""
    at = leaning(points)
    seats = [Plane((x, y, bottom(y)), x_dir=(1, 0, 0), z_dir=NORMAL) * Pos(0, 0, (HEAD_R - SHANK_R) / 2) * COUNTERSINK for x, y in at]
    return drill(circle(2 * SHANK_R), at, -1, floor_t + 1) + seats


def side_lid(s):
    """左右の底板。s は右手が 1、左手が -1。"""
    inner, edge = (right_inner, right_edge) if s > 0 else (left_inner, left_edge)
    part = plate(RIGHT if s > 0 else LEFT)
    # 手前の親指キーの下では、基板の裏のソケットから離すため、底板を薄くする。ねじのまわりは、ケースの柱に当たる厚みを残す
    thumb = rect(FAR, 11.5, (0, -118.75)) - copies(circle(9), leaning(edge))
    part = cut(part, cut(below(thumb, 2 * floor_t), below(thumb, thin_floor)))
    # 基板を下から支える柱。中をねじが通る。基板の近くでは、裏の部品をよけて細くする
    part += props(copies(circle(7), inner), 1.2) + props(copies(circle(4.8), inner), pcb_z)
    part += [Pos(x, y, 1.8) * Cone(3.5, 2.4, 1.2) for x, y in inner]
    # ねじの頭は z = 0 で止まる。そこまでは、頭とドライバーが通る太い穴にする
    part -= between(copies(circle(4.6), inner), 1.5 * deep, 0) + between(copies(circle(2 * SHANK_R), inner), -1, 20)
    part -= [Pos(x, y, (HEAD_R - SHANK_R) / 2) * COUNTERSINK for x, y in inner]
    return part - screw_holes(edge)


def centre_lid():
    part = plate(CENTRE)
    for s in (1, -1):
        # プラグ基板を後ろから支える柱。左右の手を押し付ける力を受けるので、下は横に長い壁にする。
        # 間に幅 34 mm の電池が入るように、壁と台は x 17.5 より外に置く
        part += props(rect(8.2, 2.4, (s * 21.6, port_y - 8.2)) + rect(8.2, 2.4, (s * 21.6, port_y + 8.2)), 4)
        part += props(rect(3.2, 2.4, (s * 21, port_y - 8.2)) + rect(3.2, 2.4, (s * 21, port_y + 8.2)), port_z - 0.7)
        # プラグ基板を下から支える台。基板から 0.4 mm 離し、基板ごと少し動けるようにする。
        # 基板の裏には x 23.8 と 26.05 にはんだ付けの穴があるため、盛り上がったはんだに当たらないように x 22 で終える
        part += props(rect(4.5, 5, (s * 19.75, port_y)), port_z - 2.95)
    # 主基板を下から支える。後ろの 2 つは、ケーブルを差した口が上下に押されたときに基板がしなるのを防ぐ
    rests = [(-22.3, -31), (8.5, -8.6), (-8.5, -8.6)]
    part += props(copies(circle(6), rests), 2) + props(copies(circle(4), rests), main_top - small_t - 0.1)
    return part - screw_holes(centre_screws)
