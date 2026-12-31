"""底板。"""
from build123d import Cone, chamfer

from dims import *  # noqa: F403
from outlines import CENTRE, LEFT, RIGHT
from shapes import *  # noqa: F403

LID_GAP = 0.15  # ケースとのすき間


def keyhole():
    """足の取り付け穴。丸い穴に足の頭を入れ、溝へ 7 mm ずらす。細い板ばねが足を引き止める。"""
    shape = circle(8, (7, 0)) + rect(9.3, 4.6, (2.35, 0))
    shape -= circle(1.2, (2.8, 2.35))  # 足を引き止める突起
    return shape + rect(9.7, 0.8, (2.15, 3.9)) + rect(1.8, 3.2, (5.1, 2.7))


def plate(outline):
    return between(outline.inset(rebate + LID_GAP).face(), 0, floor_t)


def openings(screws, pads, feet):
    """ねじ穴 (皿もみ付き)、足の取り付け穴、ゴム足のくぼみ。"""
    top_r, r = 2.1, 1.15
    screw = between(circle(2 * r), 0, FAR) + Pos(0, 0, (top_r - r) / 2) * Cone(top_r, r, top_r - r)
    cut = union(Pos(x, y, 0) * screw for x, y in screws)
    cut += between(union(Pos(*at) * Rot(0, 0, turn) * keyhole() for at, turn in feet.values()), 0, FAR)
    return cut + between(copies(circle(8.4), pads), 0, 0.5)


def side_lid(s):
    """左右の底板。s は右手が 1、左手が -1。"""
    inner, edge, pads, feet = (right_inner, right_edge, right_pads, right_feet) if s > 0 else (left_inner, left_edge, left_pads, left_feet)
    part = plate(RIGHT if s > 0 else LEFT)
    part += between(copies(circle(4.8), inner), floor_t, pcb_z)  # 基板を下から支える柱
    if s < 0:
        # 3 極接点の受け。ばねのピンが接点を内側へ押すので、後ろに止めを立てる。電線は 2 本の止めの間を通る
        seat_z = left_contact_z - 2.05
        part += between(rect(3.4, 16.4, (-31.75, left_contact_y)), floor_t, seat_z)
        part += between(copies(rect(0.95, 3.6), [(-32.95, left_contact_y - 6), (-32.95, left_contact_y + 6)]), seat_z, seat_z + 3.6)
    # 足の頭は基板の下を通る。通り道は、基板の裏の部品 (高さ 1.8 mm まで) に当たらない所を選んである
    part -= openings(inner + edge, pads, feet)
    # リセットボタンを下から押す長穴。穴に足を通すボタンの細長い先端が入る。先端の寸法は似た部品から取ったので、広めに空けてある
    part -= between(rect(2.6, 4, (s * 57, -8.7), corner=0.6), 0, floor_t)
    # ボタンの本体が入るくぼみ。穴に足を通すボタンは高さが約 3.5 mm あり、底板の上面より下まで来る
    return part - between(rect(4.5, 7, (s * 57, -8.7), corner=0.5), floor_t - 1, floor_t)


def centre_lid():
    part = plate(CENTRE)
    # プラグ基板を後ろから支える柱。右手を押し付ける力を受ける
    part += between(rect(3.2, 2.9, (21, -50.95)) + rect(3.2, 3.6, (21, -34.7)), floor_t, port_z - 0.7)
    # プラグ基板を下から支える台。基板から 0.4 mm 離し、基板ごと少し動けるようにする。
    # 基板の裏には x 23.8 と 26.05 にはんだ付けの穴があるため、盛り上がったはんだに当たらないように x 22 で終える
    part += between(rect(8, 5, (18, -43)), floor_t, port_z - 2.95)

    # 右の接点基板を溝で挟む柱。後ろの板が、ばねのピンに押される力を太い梁へ渡す
    gap = 0.15  # 接点基板との片側のすき間
    back = centre_x - 4 - small_t - gap
    front = centre_x - 4 + gap
    post_z = contact_z - 5.1
    part += between(rect(5.95, 5.6, (22.475, -30.1)) + rect(5.95, 6.2, (22.475, -13.9)), floor_t, post_z)
    leads = []
    for y0, y1 in ((-32.9, -27.3), (-17, -10.8)):
        part += between(polygon([(19.5, y0), (back, y0), (back, y1), (19.5, y1)]), post_z, post_z + 3.9)
        part += between(polygon([(front, y0), (25.45, y0), (25.45, y1), (front, y1)]), post_z, post_z + 2.8)
        leads += [(back, (y0 + y1) / 2, post_z + 3.9), (front, (y0 + y1) / 2, post_z + 2.8)]
    # 溝の口を広げ、底板を閉じるときに基板が入りやすくする
    part = chamfer([part.edges().sort_by_distance(p)[0] for p in leads], 0.5)

    part -= between(rect(37.8, 3, (-0.55, -82.9), corner=0.5), floor_t - 0.9, floor_t)  # 傾けたセンサー基板の下の縁を逃がすくぼみ
    part -= between(circle(15, (0, ball_y)), floor_t - 0.7, floor_t)  # ボールの下の端を逃がすくぼみ
    return part - openings(centre_screws, centre_pads, centre_feet)
