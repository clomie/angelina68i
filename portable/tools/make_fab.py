"""注文する板の製造データと、手はんだに使う図と部品表を output/ に書き出す。KiCad 付属の Python で実行する。

gerber/  基板ごとの製造データ
hand/    手はんだのときに見る組み立て図と部品表
"""
import collections
import csv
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
BOARDS = ['right', 'left', 'centre', 'link', 'sensor', 'click']
LAYERS = 'F.Cu,B.Cu,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts'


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


def shops():
    with open(SHOPS, encoding='utf-8') as f:
        return list(csv.DictReader(f))


def order(ref):
    head = ref.rstrip('0123456789')
    return head, int(ref[len(head):] or 0)


def source(fp):
    """部品を買う店の行番号を、フットプリントと値で探す。値の欄が空の行は、値を問わずに使う。"""
    footprint = str(fp.GetFPID().GetLibItemName())
    found = [i for i, row in enumerate(shops()) if row['フットプリント'] == footprint and row['値'] in ('', fp.GetValue())]
    assert len(found) == 1, (fp.GetReference(), footprint, fp.GetValue(), len(found))
    return found[0]


def hand():
    rows = []
    for name in BOARDS:
        for side, mirror in (('F', False), ('B', True)):
            # 裏に部品が付くのは、左右の基板と主基板だけである。
            if side == 'B' and name not in ('right', 'left', 'centre'):
                continue
            target = os.path.join(OUT, 'hand', f'{name}-{"front" if side == "F" else "back"}.pdf')
            run('pcb', 'export', 'pdf', path(name), '-o', target, '--mode-single', '--black-and-white', '--scale', '0', '--sketch-pads-on-fab-layers',
                '--layers', f'{side}.Fab,{side}.SilkS,Edge.Cuts', *(['--mirror'] if mirror else []))
        groups = collections.defaultdict(list)
        for fp in pcbnew.LoadBoard(path(name)).GetFootprints():
            # ねじの穴と電線の穴には、買う部品が無い。
            if order(fp.GetReference())[0] != 'H' and not str(fp.GetFPID().GetLibItemName()).startswith('WirePads'):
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
    for folder in ('gerber', 'hand'):
        shutil.rmtree(os.path.join(OUT, folder), ignore_errors=True)
        os.makedirs(os.path.join(OUT, folder))
    for name in BOARDS:
        gerber(name)
    hand()


if __name__ == '__main__':
    main()
