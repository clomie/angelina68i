"""費用のページの図に使う形を、基板データから取り出して drawing.json に書く。KiCad 付属の Python で実行する。

図は 2 つある。map はキーボードを上から透かして見た図、flat は傾けずに正面から見た 1 枚ずつの基板の図である。
1 行が 1 つの図形で、d は mm 単位の SVG のパスである。item は cost.py の費目の番号と対応する。
"""
import json
import math
import pathlib

import pcbnew

ROOT = pathlib.Path(__file__).resolve().parents[2]
PAGES = ROOT / 'output/pages'  # 基板の置き方と電線の道は、「部品を載せた基板」のデータを使う
VIEWER = json.loads((PAGES / 'boards/boards.json').read_text())
CABLES = json.loads((PAGES / 'boards/cables.json').read_text())
mm = pcbnew.ToMM
NAME = {'left': 'hands', 'right': 'hands', 'centre': 'main', 'link': 'link', 'sensor': 'sensor', 'click': 'click'}


def item(board, fp):
    """部品が、どの費目に入るかを返す。None の部品は、ほかの費目に入るため、端子だけを描く。"""
    kind = str(fp.GetFPID().GetLibItemName())
    if kind.startswith('WirePads'):
        return None
    if 'Contact' in kind:
        return 'contact'
    if board in ('left', 'right'):
        return 'socket' if 'Hotswap' in kind else 'ic' if kind.startswith('DIP') else 'diode' if kind.startswith('D_') else 'small'
    return 'xiao' if 'XIAO' in kind else 'sensor' if 'PMW' in kind else 'small' if kind.startswith(('C_', 'R_', 'SOT', 'SC-')) else 'hand'


def thin(points, tol):
    """ほぼ一直線に並ぶ点を省く。"""
    if len(points) < 3:
        return points
    (x0, y0), (x1, y1) = points[0], points[-1]
    length = math.hypot(x1 - x0, y1 - y0)
    far = [abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / length if length > 1e-9 else math.hypot(x - x0, y - y0) for x, y in points]
    k = max(range(len(points)), key=far.__getitem__)
    return [points[0], points[-1]] if far[k] <= tol else thin(points[:k + 1], tol)[:-1] + thin(points[k:], tol)


def loop(chain):
    return [(mm(chain.CPoint(i).x), mm(chain.CPoint(i).y)) for i in range(chain.PointCount())]


def load(board):
    """基板の形を、(層, 費目, 図形) の並びで返す。図形は、点の並びか、円 (x, y, 半径) である。"""
    b, out = pcbnew.LoadBoard(str(ROOT / board / f'{board}.kicad_pcb')), []
    poly = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(poly, False)
    for i in range(poly.OutlineCount()):
        out.append(('edge', '', loop(poly.Outline(i))))
        out += [('hole', '', loop(poly.Hole(i, h))) for h in range(poly.HoleCount(i))]
    for fp in b.GetFootprints():
        out += shapes(board, fp)
    return b, out


def shapes(board, fp):
    out, name = [], item(board, fp)
    screw = str(fp.GetFPID().GetLibItemName()).startswith('ScrewHole')
    layer = pcbnew.B_CrtYd if fp.IsFlipped() or 'MX_' in str(fp.GetFPID().GetLibItemName()) else pcbnew.F_CrtYd
    yard = pcbnew.SHAPE_POLY_SET(fp.GetCourtyard(layer))
    if name and not screw:
        yard.Deflate(pcbnew.FromMM(0.25), pcbnew.CORNER_STRATEGY_CHAMFER_ALL_CORNERS, pcbnew.FromMM(0.01))
        out += [('part', name, loop(yard.Outline(i))) for i in range(yard.OutlineCount())]
    for p in fp.Pads():
        q, s, d = p.GetPosition(), p.GetSize(), mm(p.GetDrillSize().x)
        x, y, w, h = mm(q.x), mm(q.y), mm(s.x) / 2, mm(s.y) / 2
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH and p.IsOnCopperLayer():
            if p.GetShape() == pcbnew.PAD_SHAPE_CIRCLE:
                out.append(('pad', name or '', (x, y, w)))
            else:
                a = -p.GetOrientation().AsRadians()
                out.append(('pad', name or '', [(x + u * w * math.cos(a) - v * h * math.sin(a), y + u * w * math.sin(a) + v * h * math.cos(a)) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]))
        if d:
            out.append(('hole' if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH else 'drill', name or '', (x, y, d / 2)))
    return out


def path(shape, move, digits):
    f = lambda v: f'{round(v, digits):g}'  # noqa: E731
    if isinstance(shape, tuple):
        (x, y), r = move(*shape[:2]), shape[2]
        return f'M{f(x - r)} {f(y)}a{f(r)} {f(r)} 0 1 0 {f(2 * r)} 0a{f(r)} {f(r)} 0 1 0 {f(-2 * r)} 0z'
    half = len(shape) // 2  # 輪を 2 つの線に分けて間引く
    pts = [move(*p) for p in thin(shape[:half + 1], .04)[:-1] + thin(shape[half:] + shape[:1], .04)[:-1]]
    return 'M' + 'L'.join(f'{f(x)} {f(y)}' for x, y in pts) + 'z'


rows = []
LAYERS = ('edge', 'hole', 'part', 'pad', 'drill')


def extent(shape, move):
    """図形を囲む四角 (左、上、右、下) を返す。"""
    if isinstance(shape, tuple):
        (x, y), r = move(*shape[:2]), shape[2]
        return x - r, y - r, x + r, y + r
    xs, ys = zip(*(move(*p) for p in shape))
    return min(xs), min(ys), max(xs), max(ys)


def draw(view, board, copy, parts, move, digits):
    """1 枚の基板を足す。box は基板と部品を囲む四角、x、y、w、h は記号を付ける部品の四角である。"""
    groups, used = {}, []
    for layer, name, shape in parts:
        groups.setdefault((layer, name), []).append(shape)
    boxes = [extent(s, move) for layer, _, s in parts if layer in ('edge', 'part')]
    box = [min(q[0] for q in boxes), min(q[1] for q in boxes), max(q[2] for q in boxes), max(q[3] for q in boxes)]
    middle = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
    for (layer, name), shapes_ in sorted(groups.items(), key=lambda g: LAYERS.index(g[0][0])):
        row = {'view': view, 'board': NAME[board], 'copy': copy, 'layer': layer, 'item': name, 'd': ''.join(path(s, move, digits) for s in shapes_)}
        if layer == 'edge':
            row['box'] = ' '.join(f'{v:.2f}' for v in (box[0], box[1], box[2] - box[0], box[3] - box[1]))
        if layer == 'part':
            # 同じ費目の部品のうち、いちばん大きい物に記号を付ける。近い大きさの物が並ぶときは、ほかの記号から離れた物を選ぶ
            spots = [extent(s, move) for s in shapes_]
            big = max((q[2] - q[0]) * (q[3] - q[1]) for q in spots)
            spots = [q for q in spots if (q[2] - q[0]) * (q[3] - q[1]) > (.25 if name == 'small' else .8) * big]
            away = lambda q: min((math.dist(q[:2], u) for u in used), default=-math.dist(q[:2], middle))  # noqa: E731
            best = max(spots, key=away)
            used.append(best[:2])
            row['x'], row['y'], row['w'], row['h'] = (round(v, 2) for v in (best[0], best[1], best[2] - best[0], best[3] - best[1]))
        rows.append(row)


# 金額と番号を書く位置 (図の座標)。基板の空いた所を目で選んだ。並べ方を変えたら直す。
LABELS = [
    ('map', 'hands', 'pill', -112, 46), ('map', 'hands', 'badge', 112, 46), ('map', 'main', 'badge', -2, 30), ('map', 'sensor', 'badge', 0, 90.4), ('map', 'click', 'badge', 0, 118),
    ('map', 'link', 'badge', -20, 53), ('map', 'link', 'badge', 20, 53), ('map', 'cable', 'badge', 12, 66)]


boards = {b: load(b) for b in NAME}
for i, outline in enumerate(VIEWER['outlines']):
    rows.append({'view': 'map', 'board': '', 'layer': 'case', 'item': '', 'd': path([(x, -y) for x, y, _ in outline], lambda x, y: (x, y), 1)})
x, y, _, r = VIEWER['ball']
rows.append({'view': 'map', 'board': '', 'layer': 'ball', 'item': '', 'd': path((x, -y, r), lambda x, y: (x, y), 1)})
for key, m in VIEWER['place']:
    board, _, side = key.partition('-')
    # 基板データの y は手前が正なので、ビューアーの行列に渡す前と後で符号を変える。上から見た図にするため、高さは捨てる
    draw('map', board, int('left' in key), boards[board][1], lambda x, y, m=m: (m[0] * x - m[4] * y + m[12], -(m[1] * x - m[5] * y + m[13])), 1)
for c in (c for c in CABLES if not c.get('ghost')):  # 電池の線は、後から足す物なので描かない
    for w in c['w']:
        points = thin([(p[0], -p[1]) for p in w], .05)
        rows.append({'view': 'map', 'board': 'cable', 'layer': 'cable', 'item': '', 'd': 'M' + 'L'.join(f'{x:.1f} {y:.1f}' for x, y in points)})
for board in ('centre', 'link', 'sensor'):
    draw('flat', board, 0, boards[board][1], lambda x, y: (x, y), 2)
rows += [{'view': v, 'board': b, 'layer': kind, 'item': '', 'x': x, 'y': y} for v, b, kind, x, y in LABELS]
text = json.dumps({'rows': rows, 'meta': [{'label': 'drawing.py', 'value': pathlib.Path(__file__).read_text(), 'type': 'code', 'lang': 'python'}]}, ensure_ascii=False)
(PAGES / 'cost').mkdir(exist_ok=True)
(PAGES / 'cost/drawing.json').write_text(text)
print(len(rows), '個の図形', len(text) // 1000, 'kB')
