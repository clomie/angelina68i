"""小さな基板の部品を置く。KiCad 付属の Python で実行する。"""
import sys

import pcbnew
from make_pcb import APP, MM, assemble, keep_clear, poly, rounded, smooth, text, write_project  # noqa: F401
from small import BOARDS, THICKNESS, to_board


def small_shape(spec):
    return smooth(poly([to_board(x, y) for x, y in rounded(spec['outline'])]))


def build(name):
    spec = BOARDS[name]
    where = {ref: (*to_board(x, y), rot, bool(back)) for ref, (*_, (x, y, rot, *back)) in spec['parts'].items()}
    board = assemble(name, where, [to_board(x, y) for x, y in spec['screws']], small_shape(spec), lambda ref: True)
    board.GetDesignSettings().SetBoardThickness(MM(THICKNESS))
    # KiCad 標準の小さな部品は、値の文字が隣の部品に重なって組み立て図を読めなくする。値は部品表にある。
    for fp in board.GetFootprints():
        if str(fp.GetFPID().GetLibNickname()) in ('Resistor_SMD', 'Capacitor_SMD', 'Package_TO_SOT_SMD', 'Diode_SMD', 'Connector_FFC-FPC'):
            fp.Value().SetVisible(False)
    if 'module' in spec:
        keep_clear(board, board.FindFootprintByReference(spec['module']))
    x, y, rot = spec['mark_at']
    text(board, spec['mark'], *to_board(x, y), pcbnew.B_SilkS if spec.get('mark_back') else pcbnew.F_SilkS, 0.9, rot)
    for value, x, y, rot, *back in spec['texts']:
        text(board, value, *to_board(x, y), pcbnew.B_SilkS if back else pcbnew.F_SilkS, 0.9, rot)
    pcbnew.SaveBoard(board.GetFileName(), board, True)
    write_project(name)


if __name__ == '__main__':
    for board_name in sys.argv[1:] or BOARDS:
        build(board_name)
