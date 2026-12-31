# ケースの 3D モデル

ケースの 3D モデルの控えである。
正本は Claude の 3D Builds にあり、ここのファイルは直接直さない。

| 場所 | 内容 |
|---|---|
| `source/` | 3D Builds の設計ファイル。寸法の変更を差分で追える |
| `stl/` | 印刷する部品。GitHub の画面で回して見られる |
| `step/` | 印刷する部品。ほかの CAD で編集を続けるときに使う |

表示用の形 (`*.mesh.txt`) と強度試験の計算結果 (`*.stress.txt`) は、3D Builds で計算し直せるため写していない。

## 印刷する部品

STL と STEP の単位は mm である。材料は PA12 (ナイロン) の MJF を想定している。

| ファイル名 | 部品 | 個数 |
|---|---|---|
| `right-case`・`left-case`・`centre-case` | 右手・左手・中央のケース | 各 1 |
| `right-lid`・`left-lid`・`centre-lid` | 右手・左手・中央の底板 | 各 1 |
| `ball-cup`・`ball-ring` | ボール受け、ボール押さえ輪 | 各 1 |
| `contact-clip` | 右手側の接点基板を留める押さえ | 1 |
| `foot-inner`・`foot-outer`・`foot-front` | 左右の足 (後ろの内側・後ろの外側・手前) | 各 2 |
| `foot-centre` | 中央の足 | 2 |

試作はまだしていない。接点・USB-C の口・モジュールの高さを実物で測るまで、大きいケースを注文しない。

## 更新

3D Builds の設計を変えたら、必ずここも同じ内容にそろえる。
設計ファイルを手元に取り出し、次のコマンドを実行する。変わったファイルだけを書き換える。

```
python3 portable/tools/sync_case.py <3D Builds のコマンド> <設計ファイルのフォルダー>
```
