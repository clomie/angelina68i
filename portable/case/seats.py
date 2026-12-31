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
    seats = {
        **BASE,
        'dock': place((0, 0, 0), out, ACROSS),
        'rear_magnet_seat': place((s * (joint_x + rear_len + 0.4), rear_y, rear_magnet_z), out, ACROSS),
        'front_magnet_seat': place((s * (joint_x + front_len + 0.4), front_y, front_magnet_z), out, ACROSS),
    }
    if s > 0:  # 接点基板の部品面。接点の本体 4 mm の前の面が、壁の面から 0.5 mm 引っ込む
        seats['contact_seat'] = place((joint_x + 0.5 + 4, -25.4, contact_z), LEFT, (0, -1, 0))
    else:  # 接点の面。壁の面から 0.5 mm 引っ込む
        seats['contact_seat'] = place((-joint_x - 0.5, left_contact_y, left_contact_z), RIGHT, ACROSS)
    return seats


def lid(screws, pads, feet):
    return {
        **BASE,
        'screw_seats': on_bottom(screws),
        'pad_places': on_bottom(pads),
        **{name: place((*at, 0)) for name, (at, _) in feet.items()},
    }


centre_case = {
    **BASE,
    'dock_right': place((0, 0, 0), RIGHT, ACROSS),
    'dock_left': place((0, 0, 0), LEFT, ACROSS),
    'ball_axis': place((0, ball_y, 0)),
    # 接点基板の部品面。接点の本体 4 mm の前の面が、壁の面とそろう
    'contact_seat': place((centre_x - 4, -25.4, contact_z), RIGHT, ACROSS),
    # プラグ基板の上面。プラグの中心は、右手の口と同じ高さになる
    'plug_seat': place((20, -43, port_z - 1.35)),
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


def foot(at_y):
    return {**BASE, 'sole': place((0, 0, -foot_height(at_y)), (0, -slope, -1))}
