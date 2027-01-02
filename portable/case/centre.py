"""中央のケース。"""
from build123d import Axis, Plane, chamfer, fillet, mirror

from base import drill, stand
from dims import *  # noqa: F403
from magnets import magnet_blocks, magnet_holes
from outlines import CENTRE
from rear import rear_openings
from shapes import *  # noqa: F403

CLICK_KEYS = [(14.29, -115), (-14.29, -115)]
KEY_POSTS = [(34, -118), (-34, -118), (-1.75, -100.4)]  # クリック基板を留める柱
MAIN_POSTS = [(-22.2, -18.4), (22.2, -18.4), (21.4, -27.2)]  # 主基板を留める柱
MAIN_STOPS = [(-13.5, -13.3), (13.5, -10.5), (-22, -28)]  # 主基板を上から押さえる柱。ねじは通らない。基板を手前へ 3 mm ずらして入れるときに、リセットボタンとスイッチが当たらない所に置く


def both(shape):
    """左右に同じ形を置く。"""
    return shape + mirror(shape, Plane.YZ)


def tenons(part):
    """左右へ差し込む突起。位置はこの突起で決まり、合わさる面に埋めた磁石が引き寄せる。"""
    root = 25.224
    for s in (1, -1):
        for y, width, low, length, corner in ((rear_y, rear_width, rear_low, rear_len, rear_corner), (front_y, 7, front_low, front_len, 1)):
            end = root + length + 2.65
            tenon = between_x(rect(width, key_high - low, (y, (low + key_high) / 2), corner=corner), s * root, s * end)
            tip = tenon.faces().sort_by(Axis.X)[-1 if s > 0 else 0]
            part = add(part, chamfer(tip.edges(), 0.3))
    # 突起の根元は力が集まるので丸める
    part = finish(part)

    def at_root(edge):
        box = edge.bounding_box()
        flat = any(abs(box.min.X - x) < 1e-4 and abs(box.max.X - x) < 1e-4 for x in (centre_x, -centre_x))
        return flat and 1 < box.min.Z and box.max.Z < body_h - 1
    part = fillet(part.edges().filter_by(at_root), 0.7)

    # 手前の突起の上の角を斜めに落とす。左右の溝の奥の角に合わせる
    end = joint_x + front_len
    relief = both(polygon([(end - 2.5, -93.2), (end + 1, -93.2), (end + 1, -89.7)]))
    return cut(part, between(relief, front_low + 6.5, key_high + 1))


def centre_case():
    check_board_height()
    part = tenons(between(CENTRE.face(), deep, body_h))
    room = CENTRE.inset(wall).face()

    # ---- 内側に残す所。高さによって残す物が変わる
    # 突起の根元と、その間の後ろの壁を厚くする。片手で持ち上げると、薄い壁は下の縁から波打つように曲がる
    blocks = both(rect(9.224, 13.2, (25.112, -2.6)) + rect(9.224, 9.7, (25.112, -89.15)) + rect(10, 6, (15.5, 2.5)))
    # 手前の突起どうしを結ぶ仕切り。連結したまま持ち上げたときに中央が横へ曲がらないようにする。下の切れ目 (x 0 – 10) には、クリック基板への電線 4 本と電池の線を通す
    cross_low = rect(27, 1.8, (-13.5, -93.1)) + rect(17, 1.8, (18.5, -93.1))
    cross_wall = rect(54, 1.8, (0, -93.1))
    # 底板のねじの柱
    ends = [(26.9, -1.8), (-26.9, -1.8), (26.9, -89.2), (-26.9, -82), (26.9, -68), (-26.9, -68), (43.5, -128.9), (-43.5, -128.9)]
    lid_posts = union(slot(a, b, 4.8) for a, b in zip(centre_screws, ends))
    cup_at = [(x, ball_y + y) for x, y in cup_screws]
    cup_posts = copies(circle(4.6), cup_at)
    main_posts = copies(circle(5), MAIN_POSTS) + copies(circle(4), MAIN_STOPS)

    # クリックキーの囲いの壁。手前は、外側の壁との細いすき間を埋める
    click_block = rect(59.01 + 2 * well_wall, 20.9 + 2 * well_wall, (0, -115), corner=well_wall) + rect(62, 2.2, (0, -127.1))
    key_posts = copies(circle(4.8), KEY_POSTS) + both(rect(4, 3.2, (32, -118))) + rect(4.8, 3.2, (-1.75, -102))
    hold_ribs = both(rect(8, 1.6, (24.7, port_y + 9.2)) + rect(8, 1.6, (24.7, port_y - 9.2)))  # 接点の基板が浮かないように上から押さえる板。接点の足をよけて、前後の端に置く
    rear_beam = rect(40, 1.8, (0, -33.5))  # 左右の梁を結ぶ
    # 側面の壁の上に沿う梁。ボールの穴で天板が細くなる所を補い、片手で持ち上げたときの曲げを受ける
    side_beams = both(rect(11.124, 49, (23.162, -68.5)) + rect(9.724, 38, (23.862, -27))) - circle(41.2, (0, ball_y))

    low = room - blocks - cross_low - lid_posts
    part = cut(part, between(room - lid_posts, deep, block_low), between(room - blocks - lid_posts, block_low, 0), between(low, 0, main_top))
    part = cut(part, between(low - main_posts, main_top, pcb_top))
    hold_z = link_z + small_t + contact_play
    part = cut(part, between(low - main_posts - cup_posts, pcb_top, hold_z))
    part = cut(part, between(low - main_posts - cup_posts - hold_ribs, hold_z, 9.9))
    high = room - blocks - cross_wall - lid_posts - main_posts - cup_posts - hold_ribs - click_block - key_posts
    magnet_rooms = magnet_blocks(1, centre_x, -1) + magnet_blocks(-1, centre_x, -1)
    part = cut(part, between(high - rear_beam - magnet_rooms, 9.9, 11.7))
    part = cut(part, between(high - rear_beam - side_beams - magnet_rooms, 11.7, deck_z))
    part = cut(part, magnet_holes(1, centre_x, -1), magnet_holes(-1, centre_x, -1))

    # ---- 基板とケーブルの場所
    # 傾けたセンサー基板 (幅 36.5 mm) が、側面の梁の間を下から通る
    part = cut(part, between(rect(38, 7.2, (-0.6, -88.6)) + rect(6, 11, (15.4, -80)), 0.1, deck_z))
    # 基板の上の縁が入る、天井のくぼみ。縁との間を 0.5 mm 空ける
    part = cut(part, between(rect(38, 4, (-0.6, sensor_edge[0] - 0.3)), deck_z - 0.1, sensor_edge[1] + 0.5))

    part = cut(part, between(circle(ball_hole, (0, ball_y)), body_h - 3, body_h))  # 押さえ輪が通る穴

    # ---- クリック用のキー 2 個。左のキーは、親指が自然に落ちる所を覆う
    part = cut(part, between(rect(59.01, 20.9, (0, -115), corner=2.2), click_z, body_h))
    part = cut(part, between(copies(rect(switch_cutout, switch_cutout), CLICK_KEYS), click_z - 1.8, click_z))
    # 板は 1.6 mm の厚みで支え、スイッチのつめが掛かる辺の中央だけを下から削って 1.2 mm にする
    clip_z = click_z - switch_plate_t
    part = cut(part, between(copies(rect(15.8, 6) + rect(6, 15.8), CLICK_KEYS), clip_z - 1, clip_z))
    part = cut(part, between(click_block & room, 9.8, click_low))  # 板の下を空ける
    part = cut(part, between(grow(key_posts, 0.3) & room, 9.7, click_pcb))  # 柱を基板の上面の高さで切りそろえる

    # ---- 口と窓
    part = cut(part, between_y(rect(9.6, 3.9, (0, usb_z), corner=1.9), 0, 4))  # PC につなぐ、無線モジュールの USB-C の口
    part = cut(part, between(rect(18.6, 1.4, (0, 1.2)), main_top - 0.2, main_top + 1.3))  # モジュールの板の縁が入るくぼみ
    # 左右へつなぐ接点の窓。接点の先が通り、つばが壁の内側に当たって止まる
    for s in (1, -1):
        for width, end in ((contact_nose_w, centre_x + 1), (contact_w, centre_x - wall + contact_reach)):
            part = cut(part, between_x(rect(width + 2 * contact_play, contact_h + 2 * contact_play, (port_y, port_z), corner=0.3), s * 24.7, s * end))
    # 接点の基板を下から入れるときに、ピンの先が通る溝。壁の内側の面から掘り、窓まで続ける。先との間を 0.3 mm 空ける
    groove = centre_x - link_shift + contact_pin + 0.3
    part = cut(part, between(both(rect(groove - 24.7, 15, ((groove + 24.7) / 2, port_y))), deep, port_z))
    part = cut(part, *rear_openings(main_switch_x, main_reset_x, main_top))
    # 主基板を下から入れるときに、電源スイッチのつまみが通る溝。壁の内側の面 (y -0.5) から 0.8 mm 掘り、つまみの穴まで続ける
    part = cut(part, between(rect(5.2, 1.8, (main_switch_x, -0.6)), deep, main_top + knob_rise))

    # ---- ねじの下穴。柱の下面から上へ開ける
    part = cut(part, drill(circle(1.6), leaning(centre_screws), floor_t - 0.5, lid_screw + 0.6))
    part = cut(part, between(copies(circle(1.6), cup_at), pcb_top, pcb_top + 5.2))
    part = cut(part, between(copies(circle(1.6), MAIN_POSTS), main_top, main_top + 5.2))
    part = cut(part, between(copies(circle(1.6), KEY_POSTS), click_pcb, click_pcb + 4.4))

    # ---- 縁の丸み。左右と合わさる辺は小さくする
    part = cut(part, CENTRE.rim(fillet_profile(soft_edge, body_h), (0, 3), (3, 4)))
    part = cut(part, CENTRE.rim(fillet_profile(0.4, body_h), (1, 2, 4, 5), (2, 5)))
    return finish(stand(part, CENTRE))
