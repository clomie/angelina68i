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
        for y in (port_y - 10.2, port_y + 10.2):
            # 接点の本体を後ろから支える柱。左右を付けるときに押す力と、接点のばねの力を受けるので、下は横に長い壁にする。
            # 壁は、電池とその横を通る線から離すために x 17.5 より外に置き、FFC のコネクターの下で止める
            back = centre_x - contact_body - 0.1
            part += props(rect(back - 17.5, 3.8, (s * (back + 17.5) / 2, y)), link_z - 2.6)
            part += props(rect(1.9, 3.8, (s * (back - 0.95), y)), link_z - contact_play)  # 基板も下から支える
    # 主基板を下から支える。後ろの 2 つは、ケーブルを差した口が上下に押されたときに基板がしなるのを防ぐ
    rests = [(-22, -28), (9.6, -8.6), (-9.6, -8.6)]
    for (x, y), high in zip(rests, (port_z - contact_h / 2 - 1, 2, 2)):  # 左の手前の柱は、接点の本体の高さから上を細くする
        part += props(circle(6, (x, y)), high) + props(circle(4, (x, y)), main_top - small_t - 0.1)
    return part - screw_holes(centre_screws)
