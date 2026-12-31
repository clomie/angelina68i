"""左右のケース。"""
from build123d import chamfer

from dims import *  # noqa: F403
from keys import FILLS, LEFT_KEYS, RIGHT_KEYS, U
from outlines import LEFT, RIGHT
from shapes import *  # noqa: F403


def edge_posts(s):
    """縁のねじ穴の柱。底板まで届き、縁の壁につながる。"""
    if s > 0:
        ends = [((x, -1.8), (x, 2.2)) for x in (43.2, 64.4, 115.4)] + [((192.8, y), (196.8, y)) for y in (-31, -72)]
        ends += [((97.9, -107.2), (99.384, -110.912)), ((74.4, -116.7), (75.884, -120.412))]
    else:
        ends = [((-x, -1.8), (-x, 2.2)) for x in (43.2, 64.2, 116.7)] + [((-185.4, y), (-189.4, y)) for y in (-31, -73.5)]
        ends += [((-98.2, -107.2), (-99.684, -110.912)), ((-73.2, -117.2), (-74.684, -120.912))]
    return union(slot(a, b, 4.8) for a, b in ends)


def wells(s, keys):
    """キーを囲う部分。上から天板まで掘り下げる。"""
    room = key_gap + 1.525  # キーの区画の外へ広げる幅。戻す 2 mm を含む
    shape = union(rect(w * U + 2 * room, U + 2 * room, (x, y), corner=room, turn=t) for x, y, w, t in keys)
    shape += [circle(d + 2 * room, (s * x, y)) for x, y, d in FILLS]
    return grow(shape, -2)  # 2 mm 余計に広げてから戻し、細い隙間に残る島を消す


def side_case(s):
    """s は右手が 1、左手が -1。"""
    outline, keys, inner = (RIGHT, RIGHT_KEYS, right_inner) if s > 0 else (LEFT, LEFT_KEYS, left_inner)
    part = cut(between(outline.face(), 0, body_h), sockets(s))
    part = chamfer(mouths(part, s), 0.8)  # 溝の口を広げ、突起の根元の丸みを逃がす

    # 内側の空間。連結の突起を受けるかたまりは、天板から底板まで残す
    blocks = rect(17, 13.2, (s * 34.5, -2.6)) + rect(3.2, 8.2, (s * 41.6, -0.1)) + rect(11.3, 9.7, (s * 31.65, -89.15))
    posts = edge_posts(s)
    inner_posts = copies(circle(4.8), inner)  # 基板を上から押さえる柱
    room = outline.inset(wall).face()
    part = cut(part, between(room - blocks - posts, 0, pcb_top))
    part = cut(part, between(room - blocks - posts - inner_posts, pcb_top, plate_top - plate_t))

    well = wells(s, keys)
    part = cut(part, between(well, plate_top, body_h))

    # 縁の中は空洞にして、重さと造形費を抑える。下が開いているので、造形の粉も抜ける
    solid = grow(well, well_wall) + blocks + grow(posts, 0.4) + inner_posts
    if s > 0:  # 接点基板の押さえを後ろから支えるリブ
        solid += rect(5, 3, (38.2, -15.8)) + rect(6.4, 3, (38.9, -30.5))
    hollow = grow(grow(room - solid, -0.7), 0.7)  # 1.4 mm より細い所は埋める
    part = cut(part, between(hollow, plate_top - plate_t, deck_z))

    # 底板は壁の内側に落とし込み、横から継ぎ目を見せない
    part = cut(part, between(outline.inset(rebate).face(), 0, floor_t))

    # スイッチの穴。位置と角度は angelina68i と同じ
    part = cut(part, between(union(rect(14, 14, (x, y), turn=t) for x, y, _, t in keys), plate_top - plate_t - 0.2, plate_top))

    part = cut(part, magnets(s), ports(s))

    # 電池は基板の表に貼る。基板をずらして入れるときに電池の上の角が当たらないように、天板の下面を 0.8 mm 削る
    part = cut(part, between(rect(22.4, 31.6, (s * 41.1, -68.1)), pcb_top + 3.4, pcb_top + 4.3))

    # 電源スイッチのつまみの穴と、指先が入る浅いくぼみ。
    # つまみは基板の縁から約 1 mm しか出ないため、くぼみの底の壁を 0.8 mm まで薄くする
    part = cut(part, between_y(rect(6.8, 2.2, (s * 52.5, pcb_z - 0.6), corner=0.8), 0, 4))
    part = cut(part, between_y(rect(12, 3.6, (s * 52.5, pcb_z - 0.1), corner=1.7), 1.8, 3.8))

    # 柱の下面から上へ開ける、ねじの下穴
    part = cut(part, between(copies(circle(1.6), inner), pcb_top, plate_top - 1))
    part = cut(part, between(copies(circle(1.6), right_edge if s > 0 else left_edge), floor_t, plate_top - 1))

    # 縁の丸み。中央と合わさる辺は小さくする
    part = cut(part, outline.rim(fillet_profile(soft_edge, body_h), (0, 1, 2, 3), (1, 2, 3, 4)))
    part = cut(part, outline.rim(fillet_profile(0.4, body_h), (4, 5), (5,)))
    return finish(cut(part, outline.rim(chamfer_profile(0.3), range(6), range(1, 6))))


def sockets(s):
    """中央の突起を受ける溝。"""
    inside = s * (joint_x - 1)  # 面の 1 mm 手前から切り始める
    rear = rect(8 + 2 * slide, key_high - rear_low + 2 * slide, (rear_y, (rear_low + key_high) / 2), corner=1.6)
    front = rect(7 + 2 * slide, 6.6 + 2 * slide, (front_y, front_low + 3.3), corner=1)
    end = joint_x + front_len + 0.3
    # 手前の溝の上半分は奥の角を斜めに落とし、親指キーを囲う壁を約 2 mm 残す
    top = polygon([(inside, front_y - 3.5 - slide), (s * (end - 2.1), front_y - 3.5 - slide), (s * end, front_y - 1.4 - slide),
                   (s * end, front_y + 3.5 + slide), (inside, front_y + 3.5 + slide)])
    hole = between_x(rear, inside, s * (joint_x + rear_len + 0.3))
    return hole + between_x(front, inside, s * end) + between(top, front_low + slide, key_high + slide)


def mouths(part, s):
    """溝の口の縁。"""
    def on_mouth(edge):
        box = edge.bounding_box()
        flat = abs(box.min.X - s * joint_x) < 1e-4 and abs(box.max.X - s * joint_x) < 1e-4
        near = any(abs(edge.center().Y - y) < half + slide + 0.01 for y, half in ((rear_y, 4), (front_y, 3.5)))
        return flat and near and 1 < box.min.Z and box.max.Z < body_h - 1
    return part.edges().filter_by(on_mouth)


def magnets(s):
    """溝の奥に入れる磁石の穴。"""
    cuts = [between_x(circle(magnet_hole, (y, z)), s * (joint_x + n), s * (joint_x + n + 0.4 + magnet_t))
            for y, z, n in ((rear_y, rear_magnet_z, rear_len), (front_y, front_magnet_z, front_len))]
    return cuts[0] + cuts[1]


def ports(s):
    """内側の面に開ける、無線モジュールの USB-C の口と接点の窓。"""
    x = [s * (joint_x + d) for d in (-1, 1.35, 3)]
    hole = between_x(rect(9.8, 4, (-43, port_z), corner=1.9), x[0], x[2])
    hole += between_x(rect(18.8, 5.4, (-43, port_z - 0.4)), x[1], x[2])  # モジュールの基板が当たらないための逃げ
    # 接点は面から 0.5 mm 引っ込め、単体で使うときに金属が触れて短絡しないようにする
    if s < 0:
        return hole + between_x(rect(17.4, 4.5, (left_contact_y, left_contact_z)), x[0], x[2])
    hole += between_x(rect(30.3, 4.5, (-25.4, contact_z)), x[0], x[2])
    # 接点基板は下から入れ、窓の側へ 1.6 mm 滑らせる。その間に当たらないように空けてある
    return hole + between(rect(5.9, 31, (32.75, -25.4)), 9.8, deck_z)
