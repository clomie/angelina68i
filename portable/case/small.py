"""小さい部品: 接点基板の押さえと足。"""
from build123d import chamfer

from dims import *  # noqa: F403
from shapes import *  # noqa: F403


def contact_clip():
    """右手の接点基板を溝で挟み、後ろのケースのリブに力を渡す。座標は右手ケースと同じ。

    本体の基板の切り欠きは、接点基板の裏から 0.4 mm しか広くなく、底板から柱を通せない。
    そこで、本体の基板の上に載る小さな部品で押さえる。
    """
    gap = 0.1  # 接点基板との片側のすき間
    back_x, front_x = 33.574 + gap, 32.374 - gap
    foot_z, top_z, hook_z = pcb_top + 0.05, contact_z - 1.2, contact_z - 6.6

    def block(x0, x1, y0, low, high):
        return between(polygon([(x0, y0), (x1, y0), (x1, -11.2), (x0, -11.2)]), low, high)

    part = block(back_x, 35.55, -33, foot_z, top_z)
    part += block(30.9, 35, -23.2, hook_z, hook_z + 1.5)
    part += block(30.9, front_x, -23.2, hook_z + 1.5, hook_z + 4.3)
    # 溝の口を広げ、接点基板が入りやすくする
    leads = [part.edges().sort_by_distance(p)[0] for p in ((front_x, -17.2, hook_z + 4.3), (back_x, -22.1, top_z))]
    return chamfer(leads, 0.4)


def foot(at_y, bottom_d):
    """後ろを持ち上げる足。上が底板の溝に掛かり、下は机と平行に傾く。"""
    top_d, height = 19.6, foot_height(at_y)
    part = turned(polygon([(0, 0), (top_d / 2, 0), (top_d / 2, -1), (bottom_d / 2, -height), (bottom_d / 2, -height - 3), (0, -height - 3)]))
    part -= between_x(polygon([(-20, -height + 20 * slope), (20, -height - 20 * slope), (20, -40), (-20, -40)]), -FAR, FAR)
    part += between(rect(4.2, 4.2, corner=0.4), 0, 2.2)  # 首。四角いので、足が回らない
    part += between(circle(7.4), 2.2, 3.7)
    return part
