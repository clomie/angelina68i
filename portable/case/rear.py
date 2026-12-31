"""後ろの壁に開ける穴。左右と中央で同じ部品を使うため、形も同じにする。"""
from dims import *  # noqa: F403
from shapes import *  # noqa: F403


def rear_openings(knob_x, button_x, board_top):
    """後ろの壁に開ける、電源スイッチのつまみの穴と、リセットボタンを細い棒で押す穴。"""
    knob_z, button_z = board_top + knob_rise, board_top + reset_rise
    # つまみは左右に 1 mm ずつ動く。指先が入るくぼみの底から、つまみの先が 0.6 mm 出る
    return [between_y(rect(5.2, 2.8, (knob_x, knob_z), corner=0.6), -1, 4), between_y(rect(12, 4, (knob_x, knob_z), corner=1.9), 1.8, 3.8),
            between_y(circle(1.8, (button_x, button_z)), -1, 4)]
