"""足。"""
from dims import *  # noqa: F403
from shapes import *  # noqa: F403


def foot(at_y, bottom_d):
    """後ろを持ち上げる足。上が底板の溝に掛かり、下は机と平行に傾く。"""
    top_d, height = 19.6, foot_height(at_y)
    part = turned(polygon([(0, 0), (top_d / 2, 0), (top_d / 2, -1), (bottom_d / 2, -height), (bottom_d / 2, -height - 3), (0, -height - 3)]))
    part -= between_x(polygon([(-20, -height + 20 * slope), (20, -height - 20 * slope), (20, -40), (-20, -40)]), -FAR, FAR)
    part += between(rect(4.2, 4.2, corner=0.4), 0, 2.2)  # 首。四角いので、足が回らない
    part += between(circle(7.4), 2.2, 3.7)
    return part
