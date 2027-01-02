"""中央の基板と、左右をつなぐ小さな基板の回路図を書き出す。接続はすべてラベルで示す。"""
import os

from hands import ROOT
from make_sch import Sheet
from small import BOARDS

TABLES = {'fp-lib-table': '(fp_lib_table\n  (version 7)\n  (lib (name "portable")(type "KiCad")(uri "${KIPRJMOD}/../lib/portable.pretty")(options "")(descr ""))\n)\n',
          'sym-lib-table': '(sym_lib_table\n  (version 7)\n  (lib (name "portable")(type "KiCad")(uri "${KIPRJMOD}/../lib/portable.kicad_sym")(options "")(descr ""))\n)\n'}


def build(name):
    spec = BOARDS[name]
    s = Sheet(name, f'angelina68i portable {spec["title"]}')
    s.note(spec['title'], (25.4, 15.24), 2.5)
    x, y = 50.8, 45.72
    for ref, (lib_id, value, footprint, lcsc, nets, _) in spec['parts'].items():
        pins = s.lib.pins(lib_id)
        top, bottom = max(p[1] for p in pins.values()), min(p[1] for p in pins.values())
        height = max(top - bottom, 5.08) + 15.24
        if y + height > 270:
            x, y = x + 71.12, 45.72
        # 端子が KiCad の格子 (1.27 mm) に乗るように、位置を丸める。
        at = (x, round((y + top) / 2.54) * 2.54)
        s.add(lib_id, ref, value, at, 0, footprint, {p: nets.get(p) for p in pins}, {'LCSC': lcsc} if lcsc else {}, text_at=(x - 12.7, y - 6.35))
        y += height
    for i, net in enumerate(spec.get('flags', ())):
        s.flag(net, (355.6, 45.72 + 12.7 * i))
    folder = os.path.join(ROOT, name)
    os.makedirs(folder, exist_ok=True)
    for file, body in TABLES.items():
        with open(os.path.join(folder, file), 'w') as f:
            f.write(body)
    s.write(os.path.join(folder, name + '.kicad_sch'))


if __name__ == '__main__':
    for board in BOARDS:
        build(board)
