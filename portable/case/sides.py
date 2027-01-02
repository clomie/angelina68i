"""左右のケース。"""
from build123d import chamfer

from base import drill, stand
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
    part = cut(between(outline.face(), deep, body_h), sockets(s))
    part = chamfer(mouths(part, s), 0.4)  # 溝の口を広げ、突起の根元の丸みを逃がす。大きくすると、後ろの薄い壁に力が集まる

    # 内側の空間。連結の突起を受けるかたまりは、天板から溝の下まで残す
    blocks = rect(17, 13.2, (s * 34.5, -2.6)) + rect(3.2, 8.2, (s * 41.6, -0.1)) + rect(11.3, 9.7, (s * 31.65, -89.15))
    # 基板より上では、後ろの溝の手前の壁を厚くし、溝の奥の磁石も囲う。基板の高さでは切り欠きに当たるため広げない
    end = joint_x + rear_len + 0.4 + magnet_t + 1.6
    high_blocks = blocks + rect(end - 26, 16.1, (s * (end + 26) / 2, -4.55))
    posts = edge_posts(s)
    inner_posts = copies(circle(4.8), inner)  # 基板を上から押さえる柱
    room = outline.inset(wall).face()
    part = cut(part, between(room - posts, deep, block_low), between(room - blocks - posts, block_low, pcb_top))
    well = wells(s, keys)
    # 天板は、スイッチのつめが掛かる所だけ薄くし、ほかは下へ厚くする
    clips = union(rect(clip_room, clip_room, (x, y), turn=t) for x, y, _, t in keys)
    ribs = grow(grow(grow(well, well_wall) - clips, -0.6), 0.6)  # 1.2 mm より細い所は足さない
    rib_z = plate_top - plate_t - plate_rib
    part = cut(part, between(room - high_blocks - posts - inner_posts - ribs, rib_z, plate_top - plate_t))
    part = cut(part, between(room - high_blocks - posts - inner_posts, pcb_top + 0.2, rib_z))
    part = cut(part, between(room - blocks - posts - inner_posts, pcb_top, pcb_top + 0.2))

    part = cut(part, between(well, plate_top, body_h))

    # 縁の中は空洞にして、重さと造形費を抑える。下が開いているので、造形の粉も抜ける
    solid = grow(well, well_wall) + high_blocks + grow(posts, 0.4) + inner_posts
    hollow = grow(grow(room - solid, -0.7), 0.7)  # 1.4 mm より細い所は埋める
    part = cut(part, between(hollow, plate_top - plate_t, deck_z))

    # スイッチの穴。位置と角度は angelina68i と同じ
    part = cut(part, between(union(rect(14, 14, (x, y), turn=t) for x, y, _, t in keys), plate_top - plate_t - 0.2, plate_top))

    part = cut(part, magnets(s), ports(s))

    # 柱の下面から上へ開ける、ねじの下穴
    part = cut(part, between(copies(circle(1.6), inner), pcb_top, plate_top - 1))
    part = cut(part, drill(circle(1.6), leaning(right_edge if s > 0 else left_edge), floor_t - 0.5, lid_screw + 0.6))

    # 縁の丸み。中央と合わさる辺は小さくする
    part = cut(part, outline.rim(fillet_profile(soft_edge, body_h), (0, 1, 2, 3), (1, 2, 3, 4)))
    part = cut(part, outline.rim(fillet_profile(0.4, body_h), (4, 5), (5,)))
    # 底板は壁の内側に落とし込み、横から継ぎ目を見せない
    return finish(stand(part, outline))


def sockets(s):
    """中央の突起を受ける溝。"""
    inside = s * (joint_x - 1)  # 面の 1 mm 手前から切り始める
    rear = rect(rear_width + 2 * slide, key_high - rear_low + 2 * slide, (rear_y, (rear_low + key_high) / 2), corner=rear_corner + 0.2)
    front = rect(7 + 2 * slide, 6.6 + 2 * slide, (front_y, front_low + 3.3), corner=0.3)  # 角の丸みを大きくすると、突起の角に当たる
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
        near = any(abs(edge.center().Y - y) < half + slide + 0.01 for y, half in ((rear_y, rear_width / 2), (front_y, 3.5)))
        return flat and near and 1 < box.min.Z and box.max.Z < body_h - 1
    return part.edges().filter_by(on_mouth)


def magnets(s):
    """溝の奥に入れる磁石の穴。"""
    cuts = [between_x(circle(magnet_hole, (y, z)), s * (joint_x + n), s * (joint_x + n + 0.4 + magnet_t))
            for y, z, n in ((rear_y, rear_magnet_z, rear_len), (front_y, front_magnet_z, front_len))]
    return cuts[0] + cuts[1]


def ports(s):
    """内側の面に開ける、中央とつなぐ接点の窓。つばより先が入る。"""
    return between_x(rect(contact_nose_w + 0.5, contact_h + 0.5, (port_y, port_z), corner=0.3), s * (joint_x - 1), s * (joint_x + wall + 1))
