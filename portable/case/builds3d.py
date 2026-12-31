"""印刷する部品を 3D Builds の設計に渡し、3D Builds の設計ファイルを 3d-builds/ に写す。

python3 builds3d.py put <3D Builds のコマンド> <設計ファイルのフォルダー>    build.py が書き出した STEP を渡す
python3 builds3d.py copy <設計ファイルのフォルダー>                          設計ファイルを写す

形は STEP で渡し、取り付け位置と寸法は部品のファイルに書く。3D Builds で寸法を変えても、取り込んだ形は変わらない。
"""
import json
import os
import re
import shutil
import subprocess
import sys

import dims
from parts import PRINTED
from seats import number

HERE = os.path.dirname(os.path.abspath(__file__))
STEPS = os.path.join(HERE, os.pardir, 'output', 'case', 'step')
COPY = os.path.join(HERE, '3d-builds')


def part_file(name, part):
    lines = [
        'partdown 3',
        'part "%s" {' % part.title,
        '  // 形の正本は GitHub の portable/case/ にある Python のコードで、このファイルもそこから作る。',
        '  material "PA12"',
        '  color "%s"' % part.color,
        *('  %smade by %s' % ('or ' if i else '', how) for i, how in enumerate(part.made)),
        *('  let %s = %s mm' % (k, number(v)) for k, v in part.values.items()),
        '  body = import("%s.step")' % name.replace('-', '_'),
        *('  frame %s = %s' % seat for seat in part.seats.items()),
        '}',
    ]
    return '\n'.join(lines) + '\n'


def check_switch(project):
    """クリック用のスイッチは 3D Builds に残るので、dims.py と同じ寸法かを確かめる。"""
    text = open(os.path.join(project, 'click-switch.part.txt'), encoding='utf-8').read()
    for theirs, ours in (('cutout', dims.switch_cutout), ('plate_t', dims.switch_plate_t), ('plate_rise', dims.switch_plate_rise)):
        found = float(re.search(r'let %s = ([\d.]+) mm' % theirs, text)[1])
        if found != ours:
            sys.exit('click-switch の %s が dims.py と違う: %s と %s' % (theirs, found, ours))


def put(cad, project):
    project = os.path.abspath(project)
    check_switch(project)
    for name, part in PRINTED.items():
        with open(os.path.join(project, name + '.part.txt'), 'w', encoding='utf-8') as f:
            f.write(part_file(name, part))
        # 3D Builds での名前は - を使えない。前の形が残っていると取り込みを断るので、変わったときは先に消す
        kept = os.path.join(project, name.replace('-', '_') + '.step.txt')
        step = os.path.join(STEPS, name + '.step')
        if os.path.exists(kept):
            if open(step, 'rb').read() == open(kept, 'rb').read():
                continue
            os.remove(kept)
        run = subprocess.run([cad, 'imports.add', project, json.dumps({'files': [step]})], capture_output=True, text=True)
        if 'ERROR' in run.stdout + run.stderr:
            sys.exit(run.stdout + run.stderr)
        print(name, 'を渡した')


def copy(project):
    """計算し直せる表示用の形と強度試験の結果、build.py で作り直せる STEP は写さない。"""
    made = ('.mesh.txt', '.stress.txt', '.step.txt')
    source = {n for n in os.listdir(project) if n.endswith(('.txt', '.json')) and not n.endswith(made) and not n.startswith('sketch-')}
    for name in set(os.listdir(COPY)) - source:
        os.remove(os.path.join(COPY, name))
    for name in source:
        shutil.copyfile(os.path.join(project, name), os.path.join(COPY, name))
    print('%d 個を写した' % len(source))


if __name__ == '__main__':
    {'put': put, 'copy': copy}[sys.argv[1]](*sys.argv[2:])
