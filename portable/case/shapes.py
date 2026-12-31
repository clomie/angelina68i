"""図形の補助関数。平らな図形を作り、高さや奥行きの範囲を決めて立体にする。"""
from copy import deepcopy
from math import acos, atan2, cos, degrees, hypot, radians, sin, tan

from build123d import (Axis, Circle, Face, GeomType, Line, Plane, Polygon, Pos, RadiusArc, Rectangle, RectangleRounded,
                       Rot, Sketch, SkipClean, SlotCenterToCenter, ThreePointArc, Vector, Wire, extrude, fillet, revolve)

FAR = 400  # 部品より大きい長さ。端まで抜くときに使う


# ---- 平らな図形

def rect(width, height, at=(0, 0), corner=0, turn=0):
    shape = RectangleRounded(width, height, corner) if corner else Rectangle(width, height)
    return Pos(*at) * Rot(0, 0, turn) * shape


def circle(d, at=(0, 0)):
    return Pos(*at) * Circle(d / 2)


def slot(start, end, width):
    """両端が丸い溝。start と end は、丸の中心である。"""
    dx, dy = end[0] - start[0], end[1] - start[1]
    middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    return Pos(*middle) * Rot(0, 0, degrees(atan2(dy, dx))) * SlotCenterToCenter(hypot(dx, dy), width)


def polygon(points):
    return Polygon(*points, align=None)


def union(shapes):
    shapes = list(shapes)
    return shapes[0] + shapes[1:] if len(shapes) > 1 else shapes[0]


def copies(shape, points):
    return union(Pos(*p) * shape for p in points)


def spun(shape, count):
    return union(Rot(0, 0, 360 / count * i) * shape for i in range(count))


def strip(edge, r):
    """線から r 以内の帯を作る図形の列。両端は丸い。"""
    start, end = edge @ 0, edge @ 1
    if edge.geom_type == GeomType.LINE:
        return [slot((start.X, start.Y), (end.X, end.Y), 2 * r)]
    centre, big = edge.arc_center, edge.radius + r
    small = max(edge.radius - r, 0)
    ring = Pos(centre.X, centre.Y) * (Circle(big) - Circle(small) if small else Circle(big))
    if edge.is_closed:
        return [ring]
    # 弧の真ん中の方向を挟む扇形で切り取る
    middle = edge @ 0.5 - centre
    half = degrees(edge.length / edge.radius / 2)
    facing = degrees(atan2(middle.Y, middle.X))
    reach = 2 * big / min(cos(radians(half / 2)), 1)
    fan = [(0, 0)] + [(reach * cos(radians(facing + a)), reach * sin(radians(facing + a))) for a in (-half, -half / 2, 0, half / 2, half)]
    return [ring & (Pos(centre.X, centre.Y) * polygon(fan)), circle(2 * r, (start.X, start.Y)), circle(2 * r, (end.X, end.Y))]


def border(shape, r):
    """図形の縁から r 以内の帯の集まり。"""
    return [piece for edge in shape.edges() for piece in strip(edge, r)]


def grow(shape, r):
    """外へ r だけ広げる。出た角は丸くなる。r が負なら縮め、へこんだ角が丸くなる。

    build123d の offset は、縮めた結果が 2 つ以上に分かれると使えないため、縁に沿った帯を足し引きする。
    """
    return tidy(shape + border(shape, r) if r > 0 else shape - border(shape, -r))


def tidy(shape, shortest=0.03):
    """shortest より短い辺を取り除き、前後の辺をつなぐ。

    キーの列は座標の丸めで 0.001 mm ほどずれているため、輪郭にごく短い辺ができる。残すと、立体の足し引きや面の整理が失敗する。
    """
    faces = []
    for face in shape.faces():
        outer, *inner = [_joined(w, shortest) for w in (face.outer_wire(), *face.inner_wires())]
        faces.append(Face(outer, [w for w in inner if w]))
    new = Sketch() + faces
    if abs(new.area - shape.area) > 0.02:
        raise RuntimeError('短い辺を取り除くと、面積が %.4f mm2 変わる' % (new.area - shape.area))
    return new


def _joined(wire, shortest):
    kept = [e for e in wire.order_edges() if e.length >= shortest]
    if len(kept) == len(wire.edges()):
        return wire
    ends = [[e @ 0, e @ 1] for e in kept]
    for this, after in zip(ends, ends[1:] + ends[:1]):
        this[1] = after[0] = (this[1] + after[0]) / 2
    edges = [Line(a, b) if e.geom_type == GeomType.LINE else ThreePointArc(a, e @ 0.5, b) for e, (a, b) in zip(kept, ends)]
    return Wire(edges)


# ---- 角を丸めた多角形。ケースの外形に使う

class Outline:
    """角ごとに半径の違う多角形。"""

    def __init__(self, points, radii):
        self.points, self.radii = points, radii
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))
        self.way = 1 if area > 0 else -1  # 反時計回りなら 1

    def inset(self, d):
        """内側へ d だけ縮めた外形。"""
        n, lines = len(self.points), []
        for i in range(n):
            (x0, y0), (x1, y1) = self.points[i], self.points[(i + 1) % n]
            length = hypot(x1 - x0, y1 - y0)
            nx, ny = -(y1 - y0) / length * self.way, (x1 - x0) / length * self.way  # 内側を向く
            lines.append((nx, ny, nx * x0 + ny * y0 + d))
        points, radii = [], []
        for i in range(n):
            (a, b, c), (e, f, g) = lines[i - 1], lines[i]
            det = a * f - b * e
            points.append(((c * f - b * g) / det, (a * g - c * e) / det))
            r = self.radii[i]
            radii.append(0 if not r else r - d if self._convex(i) else r + d)
        return Outline(points, radii)

    def _convex(self, i):
        (ax, ay), (bx, by), (cx, cy) = self.points[i - 1], self.points[i], self.points[(i + 1) % len(self.points)]
        return ((bx - ax) * (cy - by) - (by - ay) * (cx - bx)) * self.way > 0

    def tangents(self, i):
        """角 i の丸みが、前後の辺から離れる 2 点。"""
        b = Vector(*self.points[i])
        to_a = (Vector(*self.points[i - 1]) - b).normalized()
        to_c = (Vector(*self.points[(i + 1) % len(self.points)]) - b).normalized()
        reach = self.radii[i] / tan(acos(to_a.dot(to_c)) / 2) if self.radii[i] else 0
        return b + to_a * reach, b + to_c * reach

    def face(self):
        n, edges = len(self.points), []
        for i in range(n):
            start, end = self.tangents(i)
            if self.radii[i]:
                turn = self.way if self._convex(i) else -self.way
                edges.append(RadiusArc(start, end, -turn * self.radii[i]))
            edges.append(Line(end, self.tangents((i + 1) % n)[0]))
        return Sketch() + Face(Wire(edges))

    def rim(self, profile, sides, corners):
        """縁を profile の形で削り取る立体。sides と corners は、削る辺と角の番号である。

        profile は、x が縁から内側への距離、y が高さの図形である。丸めていない角では、辺をまっすぐ外まで延ばす。
        """
        n, pieces = len(self.points), []
        for i in sides:
            start, end = self.tangents(i)[1], self.tangents((i + 1) % n)[0]
            along = (end - start).normalized()
            start = start if self.radii[i] else start - along * 5
            end = end if self.radii[(i + 1) % n] else end + along * 5
            inward = Vector(-along.Y, along.X) * self.way
            plane = Plane(start, x_dir=inward, z_dir=inward.cross(Vector(0, 0, 1)))
            pieces.append(extrude(plane * profile, (end - start).length, dir=along))
        for i in corners:
            start, end = self.tangents(i)
            along = (start - Vector(*self.points[i - 1])).normalized()
            inward = Vector(-along.Y, along.X) * self.way
            convex = self._convex(i)
            centre = start + inward * self.radii[i] * (1 if convex else -1)
            plane = Plane(start, x_dir=inward, z_dir=inward.cross(Vector(0, 0, 1)))
            a, b = start - centre, end - centre
            angle = degrees(atan2(a.X * b.Y - a.Y * b.X, a.dot(b)))
            axis = Axis((centre.X, centre.Y, 0), (0, 0, 1 if angle > 0 else -1))
            pieces.append(revolve(plane * profile, axis, abs(angle)))
        return union(pieces)


# ---- 立体

def between(shape, low, high):
    """xy の図形を、z が low から high までの立体にする。"""
    return extrude(Plane.XY.offset(low) * shape, high - low, dir=(0, 0, 1))


def between_y(shape, front, back):
    """(x, z) で描いた図形を、y が front から back までの立体にする。"""
    return extrude(Plane((0, front, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)) * shape, back - front, dir=(0, 1, 0))


def between_x(shape, a, b):
    """(y, z) で描いた図形を、x が a から b までの立体にする。"""
    low, high = min(a, b), max(a, b)
    return extrude(Plane((low, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * shape, high - low, dir=(1, 0, 0))


def turned(shape):
    """(半径, z) で描いた図形を、z 軸のまわりに 1 周させる。"""
    return revolve(Plane.XZ * shape, Axis.Z)


def cut(part, *tools):
    """立体から抜く。

    build123d は足し引きのたびに面を整理する。ごく短い辺があると、そのときに形が壊れ、エラーも出ない。
    そのため、整理は finish で最後に行い、ここでは体積がおかしくないかを確かめる。
    """
    with SkipClean():
        new = part - list(tools)
    _check(part.volume - sum(t.volume for t in tools), new.volume, part.volume)
    return new


def add(part, *tools):
    """立体に足す。確かめ方は cut と同じ。"""
    with SkipClean():
        new = part + list(tools)
    _check(part.volume, new.volume, part.volume + sum(t.volume for t in tools))
    return new


def _check(low, volume, high):
    if not low - 0.01 <= volume <= high + 0.01:
        raise RuntimeError('立体の足し引きに失敗した: 体積 %.3f が %.3f から %.3f の間に無い' % (volume, low, high))


def finish(part):
    """面を整理する。整理で形が壊れるときは、整理しない。"""
    tidy = deepcopy(part).clean()  # clean は、渡した立体と、面を共有する立体を書き換える
    return tidy if tidy.is_valid and abs(tidy.volume - part.volume) < 0.001 and len(tidy.solids()) == len(part.solids()) else part


def fillet_profile(r, top):
    """上の縁を半径 r で丸めるために削り取る形。"""
    return polygon([(-1, top + 1), (-1, top - r), (0, top - r), (r, top - r), (r, top), (r, top + 1)]) - circle(2 * r, (r, top - r))


def chamfer_profile(c):
    """下の縁を c だけ斜めに落とすために削り取る形。"""
    return polygon([(-1, -1), (c + 1, -1), (-1, c + 1)])


def rounded_polygon(points, radii):
    """半径の違う角を持つ、小さな多角形。"""
    shape = polygon(points)
    for p, r in zip(points, radii):
        if r:
            shape = fillet(shape.vertices().sort_by_distance((*p, 0))[0], r)
    return shape


__all__ = [n for n in dir() if not n.startswith('_')]
