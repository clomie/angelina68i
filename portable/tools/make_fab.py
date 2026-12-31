"""JLCPCB に渡すデータと、手はんだに使う図と部品表を output/ に書き出す。KiCad 付属の Python で実行する。

gerber/    基板ごとの製造データ。panel.zip は、プラグ基板 2 枚、口の基板 2 枚、センサー基板 1 枚を並べた板である
assembly/  panel の実装を頼むときの部品表 (bom) と配置の表 (cpl)
hand/      手はんだのときに見る組み立て図と部品表
"""
import collections
import csv
import math
import os
import shutil
import subprocess
import tempfile
import zipfile

import kicad

APP = kicad.start()

import pcbnew  # noqa: E402

from hands import ROOT  # noqa: E402

OUT = os.path.join(ROOT, 'output')
SHOPS = os.path.join(ROOT, 'tools', 'shops.csv')
SINGLE = ['right', 'left', 'centre', 'plug', 'port', 'sensor', 'click']
LAYERS = 'F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts'

# JLCPCB が部品の向きを決めるときに使う EasyEDA のデータと、このリポジトリのフットプリントの違い。(回転, 中心の x, 中心の y)
# EasyEDA の部品の中心は、端子の中心が広がる範囲の真ん中にある (プラグで確かめた)。
# SOT-23 の回転は、Fabrication Toolkit (bennymeg/Fabrication-Toolkit) の補正表から取った。
# USB-C の口 (TYPE-C-31-M-12) の回転は、JLCKicadTools (matthewlai/JLCKicadTools) の補正表から取った。部品のデータでは確かめていない。
# ショットキーダイオードは、どちらの補正表にも載っていない。回転 0 度は確かめていない値である。
MODEL = {
    'SOT-23': (180, 0, 0),
    'SOT-23-6': (180, 0, 0),
    'D_SOD-123': (0, 0, 0),
    'USB_C_Plug_HRO_TYPE-C-31-G-10': (0, 0, 0),
    'USB_C_Receptacle_HRO_TYPE-C-31-M-12': (180, 0, -1.4975),
}
# 向きを間違えても動く部品。ほかの部品が MODEL に無ければ、書き出しを止める。
EITHER_WAY = ('R', 'C')


def run(*args):
    subprocess.run(['kicad-cli', *args], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def path(name):
    return os.path.join(ROOT, name, name + '.kicad_pcb')


def gerber(name):
    tmp = tempfile.mkdtemp()
    run('pcb', 'export', 'gerbers', path(name), '-o', tmp + '/', '--layers', LAYERS, '--subtract-soldermask', '--no-netlist')
    run('pcb', 'export', 'drill', path(name), '-o', tmp + '/', '--format', 'excellon', '--excellon-separate-th', '--excellon-units', 'mm',
        '--excellon-oval-format', 'alternate')
    with zipfile.ZipFile(os.path.join(OUT, 'gerber', name + '.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
        for file in sorted(os.listdir(tmp)):
            if not file.endswith('.gbrjob'):
                z.write(os.path.join(tmp, file), file)
    shutil.rmtree(tmp)


def spin(x, y, angle):
    """y が下向きの座標で、点を反時計回りに回す。"""
    a = math.radians(angle)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def placement(fp):
    """実装する面、部品の中心 (y は下向き)、JLCPCB の回転を返す。回転は、その面から部品を見たときの反時計回りの角度である。"""
    turn, dx, dy = MODEL.get(str(fp.GetFPID().GetLibItemName()), (0, 0, 0))
    r = fp.GetOrientationDegrees()
    x, y = pcbnew.ToMM(fp.GetPosition().x), pcbnew.ToMM(fp.GetPosition().y)
    # MX のソケットは、フットプリントを表に置いたまま、端子だけが裏にある。
    under = not fp.IsFlipped() and any(p.IsOnLayer(pcbnew.B_Cu) and not p.IsOnLayer(pcbnew.F_Cu) for p in fp.Pads() if p.GetNumber())
    ox, oy = spin(dx, -dy if fp.IsFlipped() else dy, r)
    angle = 180 - r if fp.IsFlipped() else -r if under else r
    return 'bottom' if fp.IsFlipped() or under else 'top', x + ox, y + oy, (angle + turn) % 360


def confirm(fp, side, x, y, angle):
    """求めた中心と回転で部品を置き直し、番号 1 の端子が元の位置に戻るかを調べる。式の誤りを見つけるための検査で、補正の値は確かめられない。"""
    turn, dx, dy = MODEL.get(str(fp.GetFPID().GetLibItemName()), (0, 0, 0))
    for p in fp.Pads():
        if not p.GetNumber():
            continue
        at = p.GetFPRelativePosition()
        u, v = pcbnew.ToMM(at.x), pcbnew.ToMM(at.y)
        flipped = fp.IsFlipped()
        # 部品の面から見た、フットプリントの向きのままの端子の位置。
        lib = (u, -v) if flipped else (u, v)
        part = (lib[0] - dx, lib[1] - dy)
        if side == 'bottom' and not flipped:
            part = (-part[0], part[1])
        seen = spin(*part, angle - turn)
        got = (x + (-seen[0] if side == 'bottom' else seen[0]), y + seen[1])
        want = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
        assert math.dist(got, want) < 0.01, (fp.GetReference(), p.GetNumber(), got, want)


def shops():
    with open(SHOPS, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def order(ref):
    head = ref.rstrip('0123456789')
    return head, int(ref[len(head):] or 0)


def assembly(name):
    """LCSC の番号がある部品だけを、実装を頼む表に載せる。"""
    names = {row['LCSC']: row['型番'] for row in shops() if row['LCSC']}
    groups, rows = collections.defaultdict(list), []
    for fp in sorted(pcbnew.LoadBoard(path(name)).GetFootprints(), key=lambda f: order(f.GetReference())):
        lcsc = fp.GetFieldText('LCSC') if fp.HasField('LCSC') else ''
        if not lcsc:
            continue
        groups[lcsc].append(fp)
        name_of = str(fp.GetFPID().GetLibItemName())
        assert name_of in MODEL or order(fp.GetReference())[0] in EITHER_WAY, f'{fp.GetReference()} ({name_of}) の向きの補正が MODEL に無い'
        side, x, y, angle = placement(fp)
        confirm(fp, side, x, y, angle)
        rows.append([fp.GetReference(), f'{x:.4f}', f'{-y:.4f}', side, f'{angle:.2f}'.rstrip('0').rstrip('.')])
    with open(os.path.join(OUT, 'assembly', name + '-bom.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['Comment', 'Designator', 'Footprint', 'JLCPCB Part #'])
        w.writerows([names[lcsc], ','.join(f.GetReference() for f in fps), str(fps[0].GetFPID().GetLibItemName()), lcsc] for lcsc, fps in groups.items())
    with open(os.path.join(OUT, 'assembly', name + '-cpl.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        w.writerows(rows)
    print(f'{name}: 実装する部品 {len(rows)} 個、{len(groups)} 種類')


def source(fp):
    """部品を買う店の行番号を返す。LCSC の番号がある部品は番号で、ほかはフットプリントと値で探す。"""
    lcsc = fp.GetFieldText('LCSC') if fp.HasField('LCSC') else ''
    footprint = str(fp.GetFPID().GetLibItemName())
    # 値の欄が空の行は、値を問わずに使う。
    found = [i for i, row in enumerate(shops()) if (row['LCSC'] == lcsc if lcsc else row['フットプリント'] == footprint and row['値'] in ('', fp.GetValue()))]
    assert len(found) == 1, (fp.GetReference(), lcsc, footprint, fp.GetValue(), len(found))
    return found[0]


def hand():
    rows = []
    for name in SINGLE:
        for side, mirror in (('F', False), ('B', True)):
            if side == 'B' and name not in ('right', 'left'):
                continue
            target = os.path.join(OUT, 'hand', f'{name}-{"front" if side == "F" else "back"}.pdf')
            run('pcb', 'export', 'pdf', path(name), '-o', target, '--mode-single', '--black-and-white', '--scale', '0', '--sketch-pads-on-fab-layers',
                '--layers', f'{side}.Fab,{side}.SilkS,Edge.Cuts', *(['--mirror'] if mirror else []))
        groups = collections.defaultdict(list)
        for fp in pcbnew.LoadBoard(path(name)).GetFootprints():
            if order(fp.GetReference())[0] != 'H':
                groups[source(fp)].append(fp.GetReference())
        for index, refs in sorted(groups.items(), key=lambda g: min(order(r) for r in g[1])):
            row = shops()[index]
            rows.append([name, ' '.join(sorted(refs, key=order)), row['部品'], row['型番'], len(refs), row['店'], row['URL'], row['注意']])
    # 基板には載らないが、同じ店でそろえる品
    rows += [['電線・電池', '', row['部品'], row['型番'], row['値'], row['店'], row['URL'], row['注意']] for row in shops() if row['フットプリント'] == '-']
    with open(os.path.join(OUT, 'hand', 'parts.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['基板', '記号', '部品', '型番', '個数', '店', 'URL', '注意'])
        w.writerows(rows)


def main():
    # output/case/ には、ケースの STEP と STL がある。
    for folder in ('gerber', 'assembly', 'hand'):
        shutil.rmtree(os.path.join(OUT, folder), ignore_errors=True)
        os.makedirs(os.path.join(OUT, folder))
    for name in SINGLE + ['panel']:
        gerber(name)
    assembly('panel')
    hand()


if __name__ == '__main__':
    main()
