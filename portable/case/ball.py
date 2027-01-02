"""ボール受けと、ボール押さえ輪。原点は、ボールの真下のケースの底にある。"""
from build123d import Plane, Rot, Vector, extrude

from dims import *  # noqa: F403
from shapes import *  # noqa: F403

SEAT_Z = 14.6  # 押さえ輪が載る面の高さ


def sector(a):
    """押さえ輪の爪と溝の、中心から ±a 度の範囲。"""
    x, y = 27 * cos(radians(a)), 27 * sin(radians(a))
    return polygon([(0, 0), (x, -y), (29, 0), (x, y)])


def ball_ring():
    """ボール押さえ輪。ボール受けに上から入れ、30 度回して留める。"""
    deck = 17.8  # ボール受けの上端から 0.2 mm 上
    top_z = body_h + ring_h  # 球の中心はケースの上面より約 1 mm 上にある。球を留めるには、上面より 6 mm 以上高くする
    lip_r = ball_d / 2 + 0.35
    mouth = sqrt(lip_r**2 - (top_z - ball_z) ** 2)  # 上の口はボールより約 1.2 mm 小さい。逆さにしてもボールが落ちない
    # 外側はケースの面から斜めに立ち上がり、指が球の横へ届きやすい
    part = turned(rounded_polygon([(0, deck), (20.9, deck), (20.9, body_h + 0.5), (mouth + 1.6, top_z), (0, top_z)], [0, 0, 1.5, 0.7, 0]))
    part += between(circle(37.1), 14.9, deck)
    lug = sector(13) & (circle(39.6) - circle(36.4))
    part += between(spun(Rot(0, 0, 30) * lug, 3), 14.9, 16)
    # 内側の球面と、下の円筒
    inside = circle(2 * lip_r, (0, ball_z)) + polygon([(0, 14), (lip_r, 14), (lip_r, ball_z), (0, ball_z)])
    inside &= polygon([(0, 14), (30, 14), (30, top_z), (0, top_z)])
    inside += polygon([(0, top_z - 1), (mouth, top_z), (mouth, top_z + 2), (0, top_z + 2)])
    return part - turned(inside)


def along(origin, direction, shape, start, end):
    """direction の向きに、origin から start – end の範囲の立体を作る。図形の x は、部品の x と同じ向きである。"""
    plane = Plane(origin, x_dir=(1, 0, 0), z_dir=direction)
    return extrude(plane.offset(start) * shape, end - start, dir=plane.z_dir)


def ball_cup():
    """ボール受け。ボールとセンサーの距離は試作で直すことが多いため、この部品だけ刷り直せるように分けてある。"""
    check_board_height()
    # 外側は、下が球に沿った殻、上が円筒。下を細くして、右の接点の基板を避ける
    shell = 19.4
    side = sqrt(shell**2 - (10.2 - ball_z) ** 2)
    profile = circle(2 * shell, (0, ball_z)) & polygon([(0, 2.4), (30, 2.4), (30, 10.2), (0, 10.2)])
    part = turned(profile + polygon([(0, 10.2), (side, 10.2), (20, 13.1), (20, 17.6), (0, 17.6)]))

    # ケースにねじで留める耳
    roots = [(13.516, 4.03), (-13.516, 4.03), (13.33, -6.82), (-13.33, -6.82)]
    part = add(part, between(union(slot(a, b, 6.2) for a, b in zip(roots, cup_screws)), 3.8, 6.4))

    # センサー基板を留める所。後ろには接点の基板があるので、手前に付ける。左の柱は、FFC のコネクターの場所を空けるために上へ寄せてある
    def on_sensor(shape, start, end):
        return along((0, 0, ball_z), sensor_dir, shape, start, end)

    posts = [(-9.6, 3.25), (15.1, 0.6)]
    part = add(part, on_sensor(rect(15.4, 10, (1.2, 0), corner=1), 13, lens_seat_r))  # レンズの底が当たる平らな台
    part = add(part, on_sensor(copies(circle(5.6), posts), 10, mount))  # 基板を留める柱
    part = add(part, on_sensor(slot((6, 0.2), posts[1], 5.4) + slot((-3, 0), posts[0], 5.4), 10, lens_seat_r))  # 柱を受けに結ぶ腕

    # 支えの小さな球を入れるふくらみ。中心から見て、水平より 38 度下に 3 か所ある
    centre = Vector(0, 0, ball_z)
    outward = [Vector(x, y, -0.615661) for x, y in ((0, 0.788011), (-0.682437, -0.394005), (0.682437, -0.394005))]

    def on_bearing(d, shape, start, end):
        plane = Plane(centre, z_dir=d)
        return extrude(plane.offset(start) * shape, end - start, dir=plane.z_dir)

    part = add(part, *(on_bearing(d, circle(6), 15, ball_d / 2 + bearing_d + 1.6) for d in outward))

    # 柱の根元が押さえ輪の溝にかかると薄い破片が残るので、円筒の外側は溝より低くそろえる
    part = cut(part, between(circle(70) - circle(40), 14.2, 20))

    # ボールが入るくぼみ
    bowl = ball_d / 2 + 0.8
    half = circle(2 * bowl, (0, ball_z)) & polygon([(0, 0), (30, 0), (30, ball_z), (0, ball_z)])
    part = cut(part, turned(half + polygon([(0, ball_z), (bowl, ball_z), (bowl, 30), (0, 30)])))
    part = cut(part, between(circle(37.5), SEAT_Z, 20))

    # 押さえ輪の爪が入る溝。上から入れて 30 度回すと抜けなくなる。
    # 溝を 45 度回し、手前のレンズの真上を避ける。重なると、間の壁が 0.4 mm より薄くなる
    band = circle(48) - circle(36)
    part = cut(part, between(spun(Rot(0, 0, -45) * (sector(15) & band), 3), SEAT_Z, 20))
    part = cut(part, between(spun(Rot(0, 0, -30) * (sector(30) & band), 3), SEAT_Z, SEAT_Z + 1.6))

    part = cut(part, *(on_bearing(d, circle(bearing_d + 0.15), 9, ball_d / 2 + bearing_d) for d in outward))  # 小さな球を押し込む穴

    # センサーがボールを見る窓。レンズの底の縁だけを台で受けるため、光の通る範囲 (約 8.7 x 5.9 mm) より少しだけ大きくする
    part = cut(part, on_sensor(rect(9, 6, (0.2, 0), corner=1), mount - 13, mount + 1))
    part = cut(part, on_sensor(rect(13.7, 8.8, (1.2, 0), corner=0.5), lens_seat_r, mount + 3))  # レンズが入る場所
    part = cut(part, between(rect(13.7, 5, (1.2, -21.65)), 12.6, 14.2))  # レンズの上の天井を平らにし、薄い縁を残さない

    part = cut(part, between(circle(16), 2.4, 6.4))  # 底は開けて、ほこりを落とす
    # クリック基板への FFC が、底の穴の真下を通る。浮き上がってもボールに触れないように、穴の下に棒を 1 本渡す
    part = add(part, between(rect(18, 2.4), 0.4, 1.7), between(rect(18, 2.4) - rect(15.4, 2.4), 0.4, 3))
    part = cut(part, on_sensor(copies(circle(1.6), posts), mount - 4.4, mount + 1))  # センサー基板のねじの下穴
    return finish(cut(part, between(copies(circle(2.4), cup_screws), 3.8, 20)))
