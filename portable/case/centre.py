"""中央のケース。"""
from build123d import Axis, Plane, chamfer, fillet, mirror

from dims import *  # noqa: F403
from outlines import CENTRE
from shapes import *  # noqa: F403

CLICK_KEYS = [(14.29, -115), (-14.29, -115)]
KEY_POSTS = [(34, -118), (-34, -118), (0, -100.4)]  # クリック基板を留める柱
MAIN_POSTS = [(6.5, -8.9), (-6.5, -8.9), (-21.5, -30.6)]  # 主基板を留める柱


def both(shape):
    """左右に同じ形を置く。"""
    return shape + mirror(shape, Plane.YZ)


def tenons(part):
    """左右へ差し込む突起。位置はこの突起で決まり、先端の磁石が引き寄せる。"""
    root = 25.224
    for s in (1, -1):
        for y, width, low, length, corner, magnet_z in ((rear_y, 8, rear_low, rear_len, 1.4, rear_magnet_z), (front_y, 7, front_low, front_len, 1, front_magnet_z)):
            end = root + length + 2.65
            tenon = between_x(rect(width, key_high - low, (y, (low + key_high) / 2), corner=corner), s * root, s * end)
            tip = tenon.faces().sort_by(Axis.X)[-1 if s > 0 else 0]
            tenon = chamfer(tip.edges(), 0.3)
            part = add(part, cut(tenon, between_x(circle(magnet_hole, (y, magnet_z)), s * (end - magnet_t - 0.1), s * end)))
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
    part = tenons(between(CENTRE.face(), 0, body_h))
    room = CENTRE.inset(wall).face()

    # ---- 内側に残す所。高さによって残す物が変わる
    # 突起の根元と、その間の後ろの壁を厚くする。片手で持ち上げると、薄い壁は下の縁から波打つように曲がる
    blocks = both(rect(9.224, 13.2, (25.112, -2.6)) + rect(9.224, 9.7, (25.112, -89.15)) + rect(10, 6, (15.5, 2.5)))
    # 手前の突起どうしを結ぶ仕切り。連結したまま持ち上げたときに中央が横へ曲がらないようにする。下の切れ目には配線を通す
    cross_low = rect(8, 1.8, (-23, -93.1)) + rect(39, 1.8, (7.5, -93.1))
    cross_wall = rect(54, 1.8, (0, -93.1))
    # 底板のねじの柱。左手前だけ奥に置く。センサー基板のケーブルが、その手前を左へ出る
    ends = [(26.9, -1.8), (-26.9, -1.8), (26.9, -89.2), (-26.9, -82), (26.9, -68), (-26.9, -68), (43.5, -128.9), (-43.5, -128.9)]
    lid_posts = union(slot(a, b, 4.8) for a, b in zip(centre_screws, ends))
    cup_at = [(x, ball_y + y) for x, y in cup_screws]
    cup_posts = copies(circle(4.6), cup_at)
    main_posts = copies(circle(5), MAIN_POSTS)
    post_link = rect(4, 4, (-20.6, -28.6))  # 左の柱を梁につなぐ部分

    # クリックキーの囲いの壁。手前は、外側の壁との細いすき間を埋める
    click_block = rect(59.01 + 2 * well_wall, 20.9 + 2 * well_wall, (0, -115), corner=well_wall) + rect(62, 2.2, (0, -127.1))
    key_posts = copies(circle(4.8), KEY_POSTS) + both(rect(4, 3.2, (32, -118))) + rect(4.8, 3.2, (0, -102))
    hold_ribs = rect(14.524, 1.6, (21.462, -41.7)) + rect(14.524, 1.6, (21.462, -44.7))  # プラグ基板が浮かないように上から押さえる板

    # 右の接点が入る所には壁ぎわの梁を置けないので、内側に太い梁を通し、後ろの突起の根元から押さえ輪の手前まで力を渡す
    contact_beam = rect(6.3, 49, (17.35, -24.5)) + rect(6, 41.2, (11.6, -22.4))
    contact_keel = rect(3.7, 31.2, (10.45, -17.4))  # 接点基板を入れるために太い梁の縁を削った分を補う、縦の梁
    rear_beam = rect(37, 1.8, (-2.5, -27.3))
    rear_beam_low = rect(33.2, 1.8, (-4.4, -27.3))  # 接点基板が入る高さでは、梁を基板の手前で止める
    # 側面の壁の上に沿う梁。ボールの穴で天板が細くなる所を補い、片手で持ち上げたときの曲げを受ける
    side_beams = both(rect(11.124, 49, (23.162, -68.5))) + rect(9.724, 38, (-23.862, -27)) - circle(41.2, (0, ball_y))

    low = room - blocks - cross_low - lid_posts
    part = cut(part, between(low, 0, main_top))
    part = cut(part, between(low - main_posts, main_top, pcb_top))
    part = cut(part, between(low - main_posts - cup_posts, pcb_top, 9.9))
    high = room - blocks - cross_wall - lid_posts - main_posts - post_link - cup_posts - hold_ribs - click_block - key_posts
    part = cut(part, between(high - contact_keel - rear_beam_low, 9.9, 11.7))
    part = cut(part, between(high - contact_beam - rear_beam - side_beams, 11.7, deck_z))

    # ---- 基板とケーブルの場所
    # 接点基板は下から入れ、窓の側へ 2.6 mm 滑らせる。ばねのピンの出 (0.55 mm) も壁を越えるように空けてある
    part = cut(part, between(rect(6.424, 31, (22.512, -25.4)), 9.8, deck_z))
    # 押さえの板の下の縁。プラグの殻の真上に接点基板の下の縁 (z 10.4) があるため、上へ動ける幅は 0.2 mm にする
    part = cut(part, between(rect(7.1, 5.6, (22.174, -43.2)), port_z + 0.4, port_z + 1.4))
    part = cut(part, between(rect(5.6, 5.6, (15.85, -43.2)), port_z + 0.7, port_z + 2.1))
    # 傾けたセンサー基板 (幅 36.5 mm) が、側面の梁の間を下から通る
    part = cut(part, between(rect(38, 7.2, (-0.6, -88.6)) + rect(6, 11, (15.4, -80)), 0.1, deck_z))
    # センサーのケーブルが左へ出る場所と、クリック基板へ行くケーブルの通り道
    part = cut(part, between(rect(4.2, 5.2, (-22, -89.6)) + rect(2.6, 4, (-21.2, -85.5)), 0, 10.6))
    part = cut(part, between(CENTRE.inset(rebate).face(), 0, floor_t))  # 底板を落とし込む段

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
    part = cut(part, between_y(rect(9.6, 3.9, (0, usb_z), corner=1.9), 0, 4))  # PC につなぐ USB-C の口
    # 主基板は手前へ約 2 mm ずらして入れる。奥行きの長い USB-C コネクターが通るように、2 本の柱の内側の縁を削る
    part = cut(part, between(rect(9.6, 4.5, (0, -7)), main_top, main_top + 3.9))
    part = cut(part, between(rect(12, 1.6, (0, 0.95)), main_top - 1.5, main_top + 0.3))  # 主基板の後ろの張り出しが入るくぼみ
    # 右手の差し込み口へ入るプラグの窓。プラグ基板が左右と下へ約 0.4 mm、上へ 0.2 mm 動けるように広げてある
    part = cut(part, between_x(rect(13, 4.65, (-43, port_z - 0.7), corner=0.3), 24.7, 29))
    part = cut(part, between_x(rect(30.2, 4.3, (-25.4, contact_z)), 24.7, 29))  # 右の 8 極の接点の窓
    # 左の 3 極の接点の窓。手前へ 1.9 mm 長い。主基板を手前へずらして入れ、最後に奥へ動かして USB-C の口を後ろの壁へ通す
    part = cut(part, between_x(rect(19.3, 4.4, (left_contact_y - 0.95, left_contact_z)), -29, -24.7))

    # ---- ねじの下穴。柱の下面から上へ開ける
    part = cut(part, between(copies(circle(1.6), centre_screws), floor_t, plate_top - 1))
    part = cut(part, between(copies(circle(1.6), cup_at), pcb_top, pcb_top + 5.2))
    part = cut(part, between(copies(circle(1.6), MAIN_POSTS), main_top, main_top + 5.2))
    part = cut(part, between(copies(circle(1.6), KEY_POSTS), click_pcb, click_pcb + 4.4))

    # ---- 縁の丸み。左右と合わさる辺は小さくする
    part = cut(part, CENTRE.rim(fillet_profile(soft_edge, body_h), (0, 3), (3, 4)))
    part = cut(part, CENTRE.rim(fillet_profile(0.4, body_h), (1, 2, 4, 5), (2, 5)))
    return finish(cut(part, CENTRE.rim(chamfer_profile(0.3), range(6), range(2, 6))))
