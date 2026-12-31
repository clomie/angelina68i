"""ケースの 3D モデルを、3D Builds の設計ファイルから case/ に写す。

python3 sync_case.py <3D Builds のコマンド> <設計ファイルのフォルダー>

設計ファイルをそのまま写し、印刷する部品を STL と STEP で書き出す。正本は 3D Builds なので、case/ の中を直接直さない。
"""
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASE = os.path.join(ROOT, 'case')

# 書き出すファイルの名前と、組み立ての中での部品の名前。足は、付ける場所で高さと傾きが違う。
PRINTED = {
    'right-case': 'right.case',
    'right-lid': 'right.lid',
    'contact-clip': 'right.contact_clip',
    'left-case': 'left.case',
    'left-lid': 'left.lid',
    'centre-case': 'centre.case',
    'centre-lid': 'centre.lid',
    'ball-cup': 'centre.cup',
    'ball-ring': 'centre.ring',
    'foot-centre': 'centre.feet[0]',
    'foot-inner': 'right.inner_foot',
    'foot-outer': 'right.outer_foot',
    'foot-front': 'right.front_foot',
}


def read(path):
    with open(path, 'rb') as f:
        return f.read()


def undated(data):
    """STEP に入る書き出しの日時を除く。形が同じなら、書き出し直しても差分を出さないためである。"""
    return re.sub(rb"(?m)^FILE_NAME\(.*$", b'', data)


def replace(folder, files):
    """フォルダーの中身を files と同じにする。変わったファイルの名前を返す。"""
    os.makedirs(folder, exist_ok=True)
    changed = []
    for name in sorted(set(os.listdir(folder)) - set(files)):
        os.remove(os.path.join(folder, name))
        changed.append('- ' + name)
    for name, data in sorted(files.items()):
        path = os.path.join(folder, name)
        if os.path.exists(path) and undated(read(path)) == undated(data):
            continue
        with open(path, 'wb') as f:
            f.write(data)
        changed.append('+ ' + name)
    return changed


def main(cad, project):
    project = os.path.abspath(project)
    # 計算し直せる表示用の形と強度試験の結果は、大きいので写さない。
    source = {n: read(os.path.join(project, n)) for n in os.listdir(project)
              if n.endswith(('.txt', '.json')) and not n.endswith(('.mesh.txt', '.stress.txt')) and not n.startswith('sketch-')}
    printed = {n[:-len('.part.txt')] for n, d in source.items() if n.endswith('.part.txt') and re.search(rb'(?m)^ *made by print', d)}
    known = {'foot' if n.startswith('foot-') else n for n in PRINTED}
    if printed != known:
        sys.exit('印刷する部品が PRINTED と違う: %s' % sorted(printed ^ known))

    out = {'stl': {}, 'step': {}}
    with tempfile.TemporaryDirectory() as tmp:
        for name, body in PRINTED.items():
            for kind in out:
                path = os.path.join(tmp, name + '.' + kind)
                run = subprocess.run([cad, 'model.export', project, json.dumps({'file': path, 'body': body})], capture_output=True, text=True)
                if not os.path.exists(path):
                    sys.exit('%s を書き出せない:\n%s' % (body, run.stdout + run.stderr))
                out[kind][name + '.' + kind] = read(path)

    for folder, files in (('source', source), *out.items()):
        changed = replace(os.path.join(CASE, folder), files)
        print('%s: %d 個、変更 %d 個' % (folder, len(files), len(changed)), *changed, sep='\n  ' if changed else ' ')


if __name__ == '__main__':
    main(*sys.argv[1:])
