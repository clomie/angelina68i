"""JLCPCB に渡すデータと、手はんだに使う図と部品表を output/ に書き出す。KiCad 付属の Python で実行する。

gerber/    基板ごとの製造データ。panel.zip は、中央に入る 5 枚を並べた板である
assembly/  実装を頼むときの部品表 (bom) と配置の表 (cpl)。左右の基板は、どこまで頼むかを 4 段階から選べる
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

from hands import BACK, ROOT  # noqa: E402

OUT = os.path.join(ROOT, 'output')
SHOPS = os.path.join(ROOT, 'tools', 'shops.csv')
SINGLE = ['right', 'left', 'centre', 'plug', 'sensor', 'click']
LAYERS = 'F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts'

# 左右の基板で実装を頼む範囲。後の段階は、前の段階の部品を含む。ic まで頼むときは、手ではんだ付けする U1 を付けない。
STAGES = [('1-port', BACK), ('2-diodes', ('D',)), ('3-ic', ('U2',)), ('4-sockets', ('SW',))]

# JLCPCB が部品の向きを決めるときに使う、部品ごとの端子の位置 (mm、y は下向き、原点は端子の範囲の真ん中)。
# JLCPCB の部品のページにあるフットプリントの図から、2027-01-02 に読み取った。このリポジトリのフットプリントと比べて、回転と中心の違いを求める。
JLC = {
    'C262553': {'1': (1.25, 1.09), '6': (-1.25, 1.09), 'MP': (2.95, -1.09)},
    'C7519': {'1': (-0.95, 1.15), '3': (0.95, 1.15), '4': (0.95, -1.15), '6': (-0.95, -1.15)},
    'C21659': {'1': (1.23, 0.95), '2': (1.23, -0.95), '3': (-1.23, 0)},
    'C15127': {'1': (1.15, 0.95), '2': (1.15, -0.95), '3': (-1.15, 0)},
    'C8545': {'1': (1.0, 0.95), '2': (1.0, -0.95), '3': (-1.0, 0)},
    'C8598': {'1': (-1.7, 0), '2': (1.7, 0)},
    'C81598': {'1': (-1.73, 0), '2': (1.73, 0)},
    'C5370430': {'B2': (-2.75, -2.25), 'A1': (2.75, -2.25), 'SH': (4.55, 2.25)},
    'C165948': {'A5': (-1.25, -2.47), 'B5': (1.75, -2.47), 'SH': (4.33, 2.47)},
    'C47023': {'1': (-8.26, 5.06), '14': (8.26, 5.06), '15': (8.26, -5.06), '28': (-8.26, -5.06)},
    'C5156480': {'1': (-6.73, -1.27), '2': (6.73, 1.27)},
}
# 向きを間違えても動く部品。ほかの部品が JLC に無ければ、書き出しを止める。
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


def under(fp):
    """MX のソケットは、フットプリントを表に置いたまま、端子だけが裏にある。"""
    return not fp.IsFlipped() and any(p.IsOnLayer(pcbnew.B_Cu) and not p.IsOnLayer(pcbnew.F_Cu) for p in fp.Pads() if p.GetNumber())


def seen(fp):
    """実装する面から見た、フットプリントの向きのままの端子の位置を、番号ごとに並べる。"""
    out = collections.defaultdict(list)
    for p in fp.Pads():
        if p.GetNumber():
            at = p.GetFPRelativePosition()
            u, v = pcbnew.ToMM(at.x), pcbnew.ToMM(at.y)
            out[p.GetNumber()].append((u, -v) if fp.IsFlipped() else (-u, v) if under(fp) else (u, v))
    return out


def model(fp, lcsc):
    """JLCPCB の部品データをこのリポジトリのフットプリントに重ねるための、回転と中心の位置を返す。"""
    ours, theirs = seen(fp), JLC.get(lcsc)
    if not theirs:
        assert order(fp.GetReference())[0] in EITHER_WAY, f'{fp.GetReference()} ({lcsc}) の端子の位置が JLC に無い'
        return 0, 0, 0
    every = [p for at in ours.values() for p in at]
    cx, cy = ((min(v) + max(v)) / 2 for v in zip(*every))
    fits = []
    for turn in (0, 90, 180, 270):
        off = [min(math.dist((cx + x, cy + y), p) for p in ours[n]) for n, (x, y) in ((n, spin(*at, turn)) for n, at in theirs.items())]
        fits.append((max(off), turn))
    fits.sort()
    # 端子の長さの違いで、中心は 0.4 mm ほどずれる。向きが違えば、どれかの端子が 1 mm 以上離れる。
    assert fits[0][0] < 0.5 and fits[1][0] > 1, (fp.GetReference(), lcsc, fits)
    return fits[0][1], cx, cy


def placement(fp, lcsc):
    """実装する面、部品の中心 (y は下向き)、JLCPCB の回転を返す。回転は、その面から部品を見たときの反時計回りの角度である。"""
    turn, dx, dy = model(fp, lcsc)
    r = fp.GetOrientationDegrees()
    bottom = fp.IsFlipped() or under(fp)
    angle = 180 - r if fp.IsFlipped() else -r if under(fp) else r
    ox, oy = spin(dx, dy, angle)
    x, y = pcbnew.ToMM(fp.GetPosition().x) + (-ox if bottom else ox), pcbnew.ToMM(fp.GetPosition().y) + oy
    confirm(fp, x, y, angle, (dx, dy))
    return 'bottom' if bottom else 'top', x, y, (angle + turn) % 360


def confirm(fp, x, y, angle, centre):
    """求めた中心と回転で部品を置き直し、端子が元の位置に戻るかを調べる。"""
    bottom = fp.IsFlipped() or under(fp)
    got = collections.defaultdict(list)
    for number, places in seen(fp).items():
        for at in places:
            u, v = spin(at[0] - centre[0], at[1] - centre[1], angle)
            got[number].append((x + (-u if bottom else u), y + v))
    for p in fp.Pads():
        if p.GetNumber():
            want = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
            assert min(math.dist(g, want) for g in got[p.GetNumber()]) < 0.01, (fp.GetReference(), p.GetNumber(), want)


def shops():
    with open(SHOPS, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def order(ref):
    head = ref.rstrip('0123456789')
    return head, int(ref[len(head):] or 0)


def assembly(name, wanted=lambda ref: True, suffix=''):
    """LCSC の番号がある部品のうち、wanted が選んだ物を、実装を頼む表に載せる。"""
    names = {row['LCSC']: row['型番'] for row in shops() if row['LCSC']}
    groups, rows = collections.defaultdict(list), []
    for fp in sorted(pcbnew.LoadBoard(path(name)).GetFootprints(), key=lambda f: order(f.GetReference())):
        lcsc = fp.GetFieldText('LCSC') if fp.HasField('LCSC') else ''
        if not lcsc or fp.IsDNP() or not wanted(fp.GetReference()):
            continue
        groups[lcsc].append(fp)
        side, x, y, angle = placement(fp, lcsc)
        rows.append([fp.GetReference(), f'{x:.4f}', f'{-y:.4f}', side, f'{angle:.2f}'.rstrip('0').rstrip('.')])
    assert len({row[3] for row in rows}) == 1, f'{name} の実装する部品が、両面に分かれている'
    with open(os.path.join(OUT, 'assembly', name + suffix + '-bom.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['Comment', 'Designator', 'Footprint', 'JLCPCB Part #'])
        w.writerows([names[lcsc], ','.join(f.GetReference() for f in fps), str(fps[0].GetFPID().GetLibItemName()), lcsc] for lcsc, fps in groups.items())
    with open(os.path.join(OUT, 'assembly', name + suffix + '-cpl.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        w.writerows(rows)
    print(f'{name}{suffix}: 実装する部品 {len(rows)} 個、{len(groups)} 種類、{rows[0][3]}')


def stages(name):
    """左右の基板の表を、実装を頼む段階ごとに書き出す。"""
    chosen = ()
    for suffix, more in STAGES:
        chosen += tuple(more)
        assembly(name, lambda ref: ref in chosen or order(ref)[0] in chosen, '-' + suffix)


def stage(fp):
    """手でもはんだ付けできる部品について、JLCPCB に頼むときの段階を返す。"""
    if str(fp.GetFPID().GetLibItemName()) == 'SW_MX_Hotswap':
        return '4-sockets'
    return {'D_SOD-123_Long': '2-diodes', 'DIP-28_W7.62mm': '3-ic'}.get(str(fp.GetFPID().GetLibItemName()), '')


def source(fp):
    """部品を買う店の行番号を返す。JLCPCB に必ず頼む部品は LCSC の番号で、手ではんだ付けできる部品はフットプリントと値で探す。"""
    lcsc = fp.GetFieldText('LCSC') if fp.HasField('LCSC') and not stage(fp) else ''
    footprint = str(fp.GetFPID().GetLibItemName())
    # 値の欄が空の行は、値を問わずに使う。
    found = [i for i, row in enumerate(shops()) if (row['LCSC'] == lcsc if lcsc else row['フットプリント'] == footprint and row['値'] in ('', fp.GetValue()))]
    assert len(found) == 1, (fp.GetReference(), lcsc, footprint, fp.GetValue(), len(found))
    return found[0]


def hand():
    rows = []
    for name in SINGLE:
        for side, mirror in (('F', False), ('B', True)):
            if side == 'B' and name not in ('right', 'left', 'centre'):
                continue
            target = os.path.join(OUT, 'hand', f'{name}-{"front" if side == "F" else "back"}.pdf')
            run('pcb', 'export', 'pdf', path(name), '-o', target, '--mode-single', '--black-and-white', '--scale', '0', '--sketch-pads-on-fab-layers',
                '--layers', f'{side}.Fab,{side}.SilkS,Edge.Cuts', *(['--mirror'] if mirror else []))
        groups = collections.defaultdict(list)
        for fp in pcbnew.LoadBoard(path(name)).GetFootprints():
            # U2 は、U1 の代わりに JLCPCB に頼む IC である。
            if order(fp.GetReference())[0] != 'H' and not (name in ('right', 'left') and fp.GetReference() == 'U2'):
                groups[source(fp), stage(fp)].append(fp.GetReference())
        for (index, late), refs in sorted(groups.items(), key=lambda g: min(order(r) for r in g[1])):
            row = shops()[index]
            rows.append([name, ' '.join(sorted(refs, key=order)), row['部品'], row['型番'], len(refs), row['店'], row['URL'], f'{late} まで JLCPCB に頼むときは要らない。{row["注意"]}' if late else row['注意']])
    # 基板には載らないが、同じ店でそろえる品
    rows += [['ケーブル・電池', '', row['部品'], row['型番'], row['値'], row['店'], row['URL'], row['注意']] for row in shops() if row['フットプリント'] == '-']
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
    for name in ('right', 'left'):
        stages(name)
    hand()


if __name__ == '__main__':
    main()
