"""印刷する部品の STEP と STL を output/case/ に書き出す。

python3 build.py [部品の名前 …]    名前を省くと、全部を書き出す
"""
import json
import os
import sys
from math import atan, degrees, sqrt

from build123d import Pos, Rot, Unit, export_step, export_stl

import dims
from ball import ball_cup, ball_ring
from centre import centre_case
from feet import foot
from keys import LEFT_KEYS, RIGHT_KEYS
from lids import centre_lid, side_lid
from sides import side_case

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'output', 'case')
WIDTHS = {'1u': 1, '1.25u': 1.25, '1.5u': 1.5, '1.75u': 1.75}

SHAPES = {
    'right-case': lambda: side_case(1),
    'right-lid': lambda: side_lid(1),
    'left-case': lambda: side_case(-1),
    'left-lid': lambda: side_lid(-1),
    'centre-case': centre_case,
    'centre-lid': centre_lid,
    'ball-cup': ball_cup,
    'ball-ring': ball_ring,
    **{'foot-' + name: lambda spot=spot: foot(*spot) for name, spot in dims.foot_spots.items()},
}


def check_keys():
    """スイッチの穴が、基板のスイッチと同じ位置・向き・幅かを確かめる。"""
    sys.path.append(os.path.join(HERE, '..', 'tools'))
    from hands import ORIGIN, old_keys
    ours = list(RIGHT_KEYS + LEFT_KEYS)
    worst = 0
    for key in old_keys():
        x, y = key['at'][0] - ORIGIN[0], ORIGIN[1] - key['at'][1]
        near = min(ours, key=lambda k: (k[0] - x) ** 2 + (k[1] - y) ** 2)
        off = max(abs(near[0] - x), abs(near[1] - y))
        if off > 0.01 or near[2] != WIDTHS[key['unit']] or (near[3] - key['rot']) % 180 > 0.01:
            sys.exit('基板の %s とケースの穴が合わない: 基板 %s、ケース %s' % (key['ref'], (x, y, key['unit'], key['rot']), near))
        ours.remove(near)
        worst = max(worst, off)
    if ours:
        sys.exit('基板に無いキーの穴がある: %s' % ours)
    print('スイッチの穴は、基板のスイッチと合っている (位置の差は最大 %.4f mm)' % worst)


def check_joint(solids):
    """中央の突起が左右の溝に入り、どこでも 0.1 mm 以上のすき間があるかを確かめる。"""
    for side in ('right-case', 'left-case'):
        gap = solids['centre-case'].distance_to(solids[side])
        if gap < 0.1:
            sys.exit('centre-case と %s の間が %.3f mm しか無い' % (side, gap))
        print('centre-case と %s の間は、最小 %.2f mm' % (side, gap))


def check_ground(solids):
    """手前の台と足の下の面が、机と平行な 1 つの平面にそろい、それより下に出る物が無いかを確かめる。"""
    level = Rot(degrees(atan(dims.slope)), 0, 0)  # 接地面を水平にする向き
    want = -dims.ground(0) / sqrt(1 + dims.slope ** 2)
    kinds = {'rear_inner': 'foot-inner', 'rear_outer': 'foot-outer', 'front_outer': 'foot-front', 'foot_right': 'foot-centre', 'foot_left': 'foot-centre'}
    for side, feet, rests in (('right', dims.right_feet, 1), ('left', dims.left_feet, 1), ('centre', dims.centre_feet, 2)):
        touching = [(side + '-case', solids[side + '-case'], 0), (side + '-lid', solids[side + '-lid'], rests)]
        touching += [(kinds[name], Pos(*at, 0) * solids[kinds[name]], 1) for name, (at, _) in feet.items()]
        for name, solid, count in touching:
            solid = level * solid
            soles = [f for f in solid.faces() if f.area > 100 and f.normal_at().Z < -0.99999 and abs(f.center().Z - want) < 0.01]
            if len(soles) != count or solid.bounding_box().min.Z < want - 0.01:
                sys.exit('%s の %s が、接地面にそろっていない' % (side, name))
    print('手前の台と足の下の面は、1 つの平面にそろっている')


def main(names):
    check_keys()
    for kind in ('step', 'stl'):
        os.makedirs(os.path.join(OUT, kind), exist_ok=True)
    volumes, solids = {}, {}
    for name in names or SHAPES:
        part = SHAPES[name]()
        if not part.is_valid or len(part.solids()) != 1:
            sys.exit('%s の形が壊れている: 立体 %d 個、有効 %s' % (name, len(part.solids()), part.is_valid))
        solid = solids[name] = part.solids()[0]
        solid.label = name
        # 日時を固定し、同じ形なら同じ内容のファイルにする
        export_step(solid, os.path.join(OUT, 'step', name + '.step'), Unit.MM, write_pcurves=False, timestamp='2000-01-01T00:00:00')
        export_stl(solid, os.path.join(OUT, 'stl', name + '.stl'), tolerance=0.02, angular_tolerance=0.2)
        size = solid.bounding_box().size
        print('%-13s %6.1f x %6.1f x %5.1f mm  %6.2f cm3' % (name, size.X, size.Y, size.Z, solid.volume / 1000))
        volumes[name] = round(solid.volume, 2)
    if not names:
        check_joint(solids)
        check_ground(solids)
        with open(os.path.join(OUT, 'volumes.json'), 'w') as f:  # 3D Builds の形が古くなっていないかを見るため
            json.dump(volumes, f, indent=1)


if __name__ == '__main__':
    main(sys.argv[1:])
