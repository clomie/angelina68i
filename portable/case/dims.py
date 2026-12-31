"""印刷する部品が共有する寸法。単位は mm、x は右、y は奥、z は上を向く。原点は、合体したときの中央の後ろの縁の近くにある。"""
from math import cos, radians, sin, sqrt

# 左右と中央のケースに共通の高さ
plate_t = 1.5  # スイッチを留める天板の厚み
wall = 2.0  # 側面の壁の厚み
floor_t = 2.0  # 底板の厚み
pcb_gap = 2.8  # 底板と基板のすき間
pcb_t = 1.6  # 左右の基板の厚み
small_t = 1.2  # 小さな基板の厚み。接点の足が裏へ出るように薄くしてある
plate_rise = 5.0  # 基板の上面から天板の上面まで。MX スイッチは、5.0 mm でないと差し込めない
rim_h = 8.0  # 縁の高さ (天板の上面から)。横からスイッチが見えない高さにする
deck_t = 1.8  # 縁の上面の厚み
well_wall = 1.6  # キーを囲う内側の壁の厚み
key_gap = 1.4  # 縁とキーキャップのすき間。キーキャップを抜く針金の工具が入る
soft_edge = 1.2  # 上面の縁の丸み
rebate = 1.2  # 底板を落とし込む段の、外形からの深さ

pcb_z = floor_t + pcb_gap
pcb_top = pcb_z + pcb_t
plate_top = pcb_top + plate_rise
body_h = plate_top + rim_h
deck_z = body_h - deck_t

# 口と接点
port_z = pcb_top + 2.6  # 無線モジュールの USB-C の口の中心。中央のプラグも同じ高さにする
main_top = pcb_z + 0.4  # 中央の主基板の上面
usb_z = main_top + 1.88  # 中央の USB-C の口 (USB4085-GF-A) の中心
left_contact_y = -19.2  # 左の 3 極接点の前後の位置
left_contact_z = main_top + 2.0
contact_z = 15.4  # 8 極接点の中心の高さ。無線モジュールの口の真上に重ねる

# 左右と中央の連結。中央の突起を、左右の溝に差し込む
joint_x = 27.874  # 左右のケースの内側の面
centre_x = 27.724  # 中央のケースの側面
slide = 0.25  # 片側のすき間
rear_len = 10.0  # 後ろの突起の長さ
front_len = 5.0  # 手前の突起の長さ
rear_y = -2.9
front_y = -89.2
rear_low = pcb_z + 0.8  # 突起は縦に長くし、溝の上下に 2 mm 以上の厚みを残す。片手で持ち上げても折れにくくする
front_low = pcb_z - 0.3
key_high = body_h - 3.2
magnet_d = 5.0  # 磁石の直径
magnet_t = 3.0  # 磁石の厚み
magnet_hole = magnet_d + 0.25
rear_magnet_z = rear_low + 4.0
front_magnet_z = front_low + 3.5  # 親指キーの天板に穴が開かないように低くする

# 中央
ball_y = -65.0  # ボールの中心。右手をホームポジションから中央へ動かすと、人差し指と中指がここに着く
ball_hole = 42.6  # 押さえ輪を通す穴の直径
click_z = 14.35  # クリックキーの板の上面。押し切ってもキーキャップが天板より沈まない高さにする
switch_cutout = 14.0  # Kailh Choc V2 の穴
switch_plate_t = 1.2  # Kailh Choc V2 のつめが掛かる厚み
switch_plate_rise = 2.2  # Kailh Choc V2 の、基板の上面から板の上面まで
click_low = click_z - 1.6
click_pcb = click_z - switch_plate_rise

# ボール受け
ball_d = 34.0
ball_z = 19.4  # ボールの中心の高さ
bearing_d = 3.0  # 支えの小さな球の直径
sensor_gap = 2.4  # レンズの底からボールまで。仕様書では 2.2 – 2.6 mm
lens_h = 3.8  # センサー基板の裏面からレンズの底まで
sensor_tilt = 28.0  # センサーの傾き (度、水平から下へ)。底板のくぼみとケースの切り欠きも、この角度に合わせてある
ring_h = 5.7  # 押さえ輪の縁の高さ (ケースの上面から)
lens_seat_r = ball_d / 2 + sensor_gap
mount = lens_seat_r + lens_h
sensor_dir = (0.0, -cos(radians(sensor_tilt)), -sin(radians(sensor_tilt)))

# 足
lift = 15.0  # 後ろの持ち上げ量 (奥行き 138 mm あたり)。今の angelina68i と同じ約 6.2 度になる
foot_pad_t = 1.5  # ゴム足の厚み
slope = lift / 138


# 足の種類ごとの、取り付ける位置の y と下の直径
foot_spots = {'centre': (-17.5, 14), 'inner': (-20.5, 14), 'outer': (-18.2, 14), 'front': (-90.0, 18)}


def foot_height(at_y):
    """足の長さ。机の面は、手前のゴム足 (y -123.5、厚み 2 mm) を通る。"""
    return 2 + (at_y + 123.5) * slope - foot_pad_t * sqrt(1 + slope * slope)


# 底板のねじと、足・ゴム足の位置 (x, y)。左手は、右手の鏡写しではない
right_inner = [(45.5, -12), (156.9, -19.5), (153.9, -57.5), (93.9, -44), (56.4, -67), (130.9, -91.5)]
right_edge = [(43.2, -1.8), (64.4, -1.8), (115.4, -1.8), (192.8, -31), (192.8, -72), (97.9, -107.2), (74.4, -116.7)]
right_pads = [(60.5, -119.5), (160, -92.4), (70, -9), (172.5, -5)]
left_inner = [(-39.2, -27), (-154.7, -20.5), (-157.2, -52.5), (-93.7, -44), (-56.2, -65.5), (-131.2, -91.5)]
left_edge = [(-43.2, -1.8), (-64.2, -1.8), (-116.7, -1.8), (-185.4, -31), (-185.4, -73.5), (-98.2, -107.2), (-73.2, -117.2)]
left_pads = [(-60.5, -119.5), (-160, -92.4), (-70, -9), (-168, -5)]
centre_screws = [(22.9, -1.8), (-22.9, -1.8), (22.9, -89.2), (-23.3, -82), (22.9, -68), (-22.9, -68), (43.5, -124.9), (-43.5, -124.9)]
centre_pads = [(36, -119.5), (-36, -119.5), (8, -36), (-8, -36)]
cup_screws = [(21.8, 6.5), (-21.8, 6.5), (21.5, -11), (-21.5, -11)]  # ボールの中心から

# 足を付ける位置と、鍵穴の向き (度)
right_feet = {'rear_inner': ((37.7, -20.5), 90), 'rear_outer': ((185, -18.2), 180), 'front_outer': ((186, -90), 180)}
left_feet = {'rear_inner': ((-37.7, -20.5), 90), 'rear_outer': ((-180, -18.2), 0), 'front_outer': ((-181, -90), 90)}
centre_feet = {'foot_right': ((14, -17.5), 180), 'foot_left': ((-14, -17.5), 0)}
