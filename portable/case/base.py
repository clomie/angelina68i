"""机に当たる、傾いた底の面に合わせた形。"""
from build123d import Plane, chamfer, extrude

from dims import *  # noqa: F403
from shapes import *  # noqa: F403

NORMAL = (0, slope, 1)  # 底の面に垂直で、ケースの中を向く


def below(shape, rise=0):
    """xy の図形を、底の面から rise だけ上の面より下の立体にする。"""
    low, high = -200, 20
    wedge = polygon([(low, bottom(low) + rise), (high, bottom(high) + rise), (high, 2 * deep), (low, 2 * deep)])
    return between(shape, 1.5 * deep, 20) & between_x(wedge, -FAR, FAR)


def drill(shape, points, start, end):
    """底の面に垂直な穴。start と end は、底の面からの距離である。"""
    holes = []
    for x, y in points:
        plane = Plane((x, y, bottom(y)), x_dir=(1, 0, 0), z_dir=NORMAL)
        holes.append(extrude(plane.offset(start) * shape, end - start, dir=plane.z_dir))
    return union(holes)


def stand(part, outline):
    """本体の下を底の面で切り落とし、底板を落とし込む段を作る。"""
    part = cut(part, below(outline.inset(-2).face()), below(outline.inset(rebate).face(), floor_t))
    # 外側の下の縁を少し落とす
    rim = [e for e in part.edges() if abs(e.center().Z - bottom(e.center().Y)) < 0.01 and outer(e, outline)]
    return chamfer(rim, 0.3)


def outer(edge, outline):
    """外形の上にある辺か。"""
    around = outline.face().edges()
    return all(min(near.distance_to(edge.position_at(t).project_to_plane(Plane.XY)) for near in around) < 0.02 for t in (0.1, 0.5, 0.9))
