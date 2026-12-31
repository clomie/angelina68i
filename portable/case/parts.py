"""印刷する部品の一覧。3D Builds へ渡す題名・色・作り方・取り付け位置・寸法を決める。"""
from dataclasses import dataclass, field

import dims
import seats

MJF = ['print(process: "MJF")', 'print(process: "SLS")']
CASE_MADE = MJF + ['injection_mold, material "ABS"']
LID_MADE = MJF + ['laser, material "ABS"']
RESIN = 'print(process: "SLA"), material "Tough resin" (density: 1180 kg/m3)'
SHARED = {k: v for k, v in vars(dims).items() if isinstance(v, float) and k not in ('sensor_tilt', 'slope')}  # 長さだけ
CASE_GREY, SMALL_GREY = '#8f9190', '#a5a7a4'


@dataclass
class Printed:
    title: str
    color: str
    made: list
    seats: dict
    values: dict = field(default_factory=dict)  # 3D Builds に残る部品と手順が使う寸法


def foot(title, name):
    return Printed(title, SMALL_GREY, MJF + ['turn then machine, material "6061-T6"'], seats.foot(dims.foot_spots[name][0]), {'lift': dims.lift})


PRINTED = {
    'right-case': Printed('右手ケース', CASE_GREY, CASE_MADE, seats.side_case(1), SHARED),
    'right-lid': Printed('右手底板', CASE_GREY, LID_MADE, seats.lid(dims.right_inner + dims.right_edge, dims.right_pads, dims.right_feet)),
    'contact-clip': Printed('接点基板の押さえ', SMALL_GREY, MJF + [RESIN], seats.BASE),
    'left-case': Printed('左手ケース', CASE_GREY, CASE_MADE, seats.side_case(-1), SHARED),
    'left-lid': Printed('左手底板', CASE_GREY, LID_MADE, seats.lid(dims.left_inner + dims.left_edge, dims.left_pads, dims.left_feet)),
    'centre-case': Printed('中央ケース', CASE_GREY, CASE_MADE, seats.centre_case, SHARED),
    'centre-lid': Printed('中央底板', CASE_GREY, LID_MADE, seats.lid(dims.centre_screws, dims.centre_pads, dims.centre_feet)),
    'ball-cup': Printed('ボール受け', SMALL_GREY, MJF + [RESIN], seats.ball_cup, SHARED),
    'ball-ring': Printed('ボール押さえ輪', SMALL_GREY, MJF + ['turn, material "6061-T6"'], seats.BASE),
    'foot-centre': foot('中央の足', 'centre'),
    'foot-inner': foot('後ろの内側の足', 'inner'),
    'foot-outer': foot('後ろの外側の足', 'outer'),
    'foot-front': foot('手前の足', 'front'),
}
