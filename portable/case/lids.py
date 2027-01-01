"""底板。"""
from build123d import Cone

from dims import *  # noqa: F403
from outlines import CENTRE, LEFT, RIGHT
from rear import groove_sill
from shapes import *  # noqa: F403

LID_GAP = 0.15  # ケースとのすき間


def keyhole():
    """足の取り付け穴。丸い穴に足の頭を入れ、溝へ 7 mm ずらす。細い板ばねが足を引き止める。"""
    shape = circle(8, (7, 0)) + rect(9.3, 4.6, (2.35, 0))
    shape -= circle(1.2, (2.8, 2.35))  # 足を引き止める突起
    return shape + rect(9.7, 0.8, (2.15, 3.9)) + rect(1.8, 3.2, (5.1, 2.7))


def plate(outline):
    return between(outline.inset(rebate + LID_GAP).face(), 0, floor_t)


def front_rests(points):
    """手前の低い台。下の面は足と同じ平面にそろい、ゴム足を貼る。"""
    below = polygon([(-200, -ground(-200)), (0, -ground(0)), (0, -40), (-200, -40)])
    return between(copies(circle(rest_d), points), -8, 0.5) - between_x(below, -FAR, FAR)


def openings(screws, feet):
    """ねじ穴 (皿もみ付き) と、足の取り付け穴。"""
    top_r, r = 2.1, 1.15
    screw = between(circle(2 * r), 0, FAR) + Pos(0, 0, (top_r - r) / 2) * Cone(top_r, r, top_r - r)
    cut = union(Pos(x, y, 0) * screw for x, y in screws)
    return cut + between(union(Pos(*at) * Rot(0, 0, turn) * keyhole() for at, turn in feet.values()), 0, FAR)


def side_lid(s):
    """左右の底板。s は右手が 1、左手が -1。"""
    inner, edge, rests, feet = (right_inner, right_edge, right_rests, right_feet) if s > 0 else (left_inner, left_edge, left_rests, left_feet)
    part = plate(RIGHT if s > 0 else LEFT)
    part += between(copies(circle(4.8), inner), floor_t, pcb_z)  # 基板を下から支える柱
    # 足の頭は基板の下を通る。通り道は、基板の裏の部品 (高さ 1.8 mm まで) に当たらない所を選んである
    part -= between(groove_sill(s, LID_GAP), 0, floor_t)
    return part - openings(inner + edge, feet) + front_rests(rests)


def centre_lid():
    part = plate(CENTRE)
    # プラグ基板を後ろから支える柱。左右の手を押し付ける力を受ける
    # プラグ基板を下から支える台。基板から 0.4 mm 離し、基板ごと少し動けるようにする。
    # 基板の裏には x 23.8 と 26.05 にはんだ付けの穴があるため、盛り上がったはんだに当たらないように x 22 で終える
    for s in (1, -1):
        part += between(copies(rect(3.2, 2.4), [(s * 21, port_y - 8.2), (s * 21, port_y + 8.2)]), floor_t, port_z - 0.7)
        part += between(rect(8, 5, (s * 18, port_y)), floor_t, port_z - 2.95)
    # 主基板を下から支える。後ろの 2 つは、ケーブルを差した口が上下に押されたときに基板がしなるのを防ぐ
    part += between(copies(circle(4), [(-22.3, -31), (8.5, -8.6), (-8.5, -8.6)]), floor_t, main_top - small_t - 0.1)
    part -= between(rect(37.8, 3, (-0.55, -82.9), corner=0.5), floor_t - 0.9, floor_t)  # 傾けたセンサー基板の下の縁を逃がすくぼみ
    part -= between(circle(15, (0, ball_y)), floor_t - 0.7, floor_t)  # ボールの下の端を逃がすくぼみ
    return part - openings(centre_screws, centre_feet) + front_rests(centre_rests)
