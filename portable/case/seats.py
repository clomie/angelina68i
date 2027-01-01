"""部品の取り付け位置。STEP には入らないので、3D Builds へ別に渡す。"""
from dims import *  # noqa: F403

UP, DOWN, RIGHT, LEFT = (0, 0, 1), (0, 0, -1), (1, 0, 0), (-1, 0, 0)
ACROSS = (0, 1, 0)


def place(origin, z=UP, x=RIGHT):
    return 'place(origin: %s, z: %s, x: %s)' % (point(origin), vector(z), vector(x))


def on_bottom(points, near=None):
    """下を向く面の上の、点の列。面の上では y の符号が逆になる。"""
    face = 'body.near(%s)' % point(near) if near else 'body.bottom'
    return 'place(%s, at: [%s])' % (face, ', '.join(point((x, -y)) for x, y in points))


def on_sole(points):
    """傾いた底の面の上の、点の列。面の上の原点は、部品の原点から面へ下ろした垂線の足になる。"""
    lean = sqrt(1 + slope * slope)
    origin_y = bottom(0) * slope / lean ** 2
    x, y = points[0]
    at = ', '.join(point((x, (origin_y - y) * lean)) for x, y in points)
    inside = (0.9 * x, y - 6, bottom(y - 6))  # 穴をよけて、面を選ぶための点
    return 'place(body.near(%s), at: [%s])' % (point(inside), at)


def number(v):
    return '%.12g' % (round(v, 6) + 0.0)  # -0 を 0 にそろえる


def point(p):
    return '[' + ', '.join(number(v) + ' mm' for v in p) + ']'


def vector(p):
    return '[' + ', '.join(number(v) for v in p) + ']'


BASE = {'base': place((0, 0, 0))}


def side_case(s):
    """左右のケース。s は右手が 1、左手が -1。"""
    out = (s, 0, 0)
    return {
        **BASE,
        'dock': place((0, 0, 0), out, ACROSS),
        'rear_magnet_seat': place((s * (joint_x + rear_len + 0.4), rear_y, rear_magnet_z), out, ACROSS),
        'front_magnet_seat': place((s * (joint_x + front_len + 0.4), front_y, front_magnet_z), out, ACROSS),
    }


def side_lid(inner, edge, pads):
    """左右の底板。内側のねじの頭は、穴の奥の z = 0 に来る。"""
    x, y = inner[0]
    return {
        **BASE,
        'screw_seats': on_bottom(inner, near=(x + 2.2, y, 0)),
        'edge_seats': on_sole(leaning(edge)),
        'pad_places': on_sole(pads),
    }


centre_lid = {
    **BASE,
    'screw_seats': on_sole(leaning(centre_screws)),
    'pad_places': on_sole(centre_pads),
    # 電池は、主基板の下で、長い辺を前後に向けて底板に貼る
    'battery_seat': place((0, battery_y, bottom(battery_y) + floor_t + 0.1), (0, slope, 1), (0, 1, -slope)),
}


centre_case = {
    **BASE,
    'dock_right': place((0, 0, 0), RIGHT, ACROSS),
    'dock_left': place((0, 0, 0), LEFT, ACROSS),
    'ball_axis': place((0, ball_y, 0)),
    # プラグ基板の部品面。下を向く。プラグの中心は、左右の口と同じ高さになる
    'plug_right': place((20, port_y, plug_z), DOWN),
    'plug_left': place((-20, port_y, plug_z), DOWN, LEFT),
    # 磁石の N 極は z の向き。中央の磁石は左右の磁石と同じ向きにそろえる。逆に入れると左右と反発する
    'magnet_a': place((joint_x + rear_len - magnet_t, rear_y, rear_magnet_z), RIGHT, ACROSS),
    'magnet_b': place((joint_x + front_len - magnet_t, front_y, front_magnet_z), RIGHT, ACROSS),
    'magnet_c': place((-joint_x - rear_len + magnet_t, rear_y, rear_magnet_z), LEFT, ACROSS),
    'magnet_d_seat': place((-joint_x - front_len + magnet_t, front_y, front_magnet_z), LEFT, ACROSS),
}


def along_sensor(r):
    return tuple(c * r + o for c, o in zip(sensor_dir, (0, 0, ball_z)))


bearing_r = (ball_d + bearing_d) / 2
ball_cup = {
    **BASE,
    'sensor_face': place(along_sensor(mount), sensor_dir),
    'lens_seat': place(along_sensor(lens_seat_r), sensor_dir),
    'ring_base': place((0, 0, 0), UP, (sqrt(0.5), -sqrt(0.5), 0)),
    'ball_seat': place((0, 0, ball_z)),
    'bearing_axes': 'spin(%s, count: 3, about: z)' % place((0, bearing_r * 0.788011, ball_z - bearing_r * 0.615661), (0, -0.788011, 0.615661)),
    'screw_seats': on_bottom(cup_screws, near=(21.8, 9.2, 3.8)),
}
