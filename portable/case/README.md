# ケースの設計

印刷する部品の形は、Python の CAD ライブラリ [build123d](https://build123d.readthedocs.io/) で書いている。ここのコードが正本である。

| ファイル | 内容 |
|---|---|
| `dims.py` | 部品が共有する寸法と、ねじ・ゴム足の位置 |
| `keys.py` | スイッチの穴の位置・幅・向き |
| `outlines.py` | 左右と中央の外形 |
| `sides.py` | 左右のケース |
| `centre.py` | 中央のケース |
| `base.py` | 机に当たる傾いた面に合わせて、本体を切り、穴を開ける関数 |
| `lids.py` | 底板 |
| `ball.py` | ボール受けと、ボール押さえ輪 |
| `rear.py` | 後ろの面の、電源スイッチとリセットボタンの穴 |
| `shapes.py` | 図形の補助関数 |
| `build.py` | STEP と STL を書き出す |
| `builds3d.py`・`parts.py`・`seats.py` | 3D Builds に渡すファイルを作る |
| `3d-builds/` | 3D Builds の設計ファイルの控え |
| `options.md` | ケースの作り方の比較 (立体造形の材料、FR-4 のサンドイッチなど) |

## 書き出し

STEP と STL は、GitHub Actions の「[portable のケース](https://github.com/clomie/angelina68i/actions/workflows/portable-case.yml)」で作る。
コードを変えた PR と、master への push で自動で動く。実行結果のページの Artifacts に `portable-case` ができる。印刷の注文には、この中の STL を使う。

手元では、Python 3.13 で次のように実行する。`portable/output/case/` に書き出す。

```
python3.13 -m venv portable/.venv
portable/.venv/bin/pip install -r portable/case/requirements.txt
portable/.venv/bin/python portable/case/build.py
```

`build.py` は、次のことも確かめる。

- スイッチの穴が、基板のスイッチと同じ位置・向き・幅である。
- 中央の突起と左右の溝の間に、0.1 mm 以上のすき間がある。
- 本体と底板の下の面が、机と平行な 1 つの平面にそろっている。

## 寸法の変更

`dims.py` の値を直して書き出し直す。変えてよい範囲は、値の横に書いてある。
基板の上面の高さ (`pcb_z` と `pcb_t` の合計) を変えるときは、`centre.py` と `ball.py` に書いてある高さも直す。直さないと、書き出しが止まる。
範囲の中でも、部品どうしが当たらないかは 3D Builds で確かめる。

## 印刷する部品

STL と STEP の単位は mm である。材料は PA12 (ナイロン) の MJF を想定している。

| ファイル名 | 部品 | 個数 |
|---|---|---|
| `right-case`・`left-case`・`centre-case` | 右手・左手・中央のケース | 各 1 |
| `right-lid`・`left-lid`・`centre-lid` | 右手・左手・中央の底板 | 各 1 |
| `ball-cup`・`ball-ring` | ボール受け、ボール押さえ輪 | 各 1 |

### 机に当たる面

側面の壁は机まで続き、底板はその内側に落とし込む。下の面は机と平行な 1 つの平面で、合体すると 3 つともそろう。
傾きと高さはこの面で決まり、ゴム足では調整しない。
手前の厚さは 16.9 mm、後ろの厚さは約 31 mm である (ゴム足を除く)。
ゴム足は滑り止めとして、直径 12 mm、厚さ 1.5 mm の物を、左手・右手・中央に 4 枚ずつ貼る。厚さが違う物を使ってもよいが、12 枚をすべて同じ厚さにする。

`dims.py` の z は、机ではなくキーの面に垂直な向きである。底の面は `bottom()` で計算する。

底板は M2 × 10 mm の皿タッピンねじで留める。左右の内側にある 6 本ずつは、頭が底の面から最大で約 11 mm 奥に入る。軸の太さが 4 mm 以下のドライバーを使う。

試作はまだしていない。左右とつなぐ接点・モジュール・スイッチの高さを実物で測るまで、大きいケースを注文しない。

## 3D Builds

Claude の 3D Builds には、このケースに基板・スイッチ・ねじなどを組み合わせた 3D モデルがある。部品どうしの当たり、強度、組み立ての手順を確かめるために使う。
STEP と STL を作るだけなら、3D Builds は要らない。

基板や購入する部品の形、組み立ての手順、強度試験の条件は、3D Builds が正本である。その控えを `3d-builds/` に置いている。
印刷する部品は STEP で渡しているので、3D Builds の中で寸法を変えられない。
計算し直せる表示用の形 (`*.mesh.txt`)・強度試験の結果 (`*.stress.txt`)・渡した STEP (`*.step.txt`) は、控えに入れていない。

形を変えたら、次の順に両方をそろえる。

1. `build.py` で STEP を書き出す。
2. `python3 portable/case/builds3d.py put <3D Builds のコマンド> <設計ファイルのフォルダー>` で渡し、3D Builds で検査して保存する。
3. `python3 portable/case/builds3d.py copy <設計ファイルのフォルダー>` で控えを更新する。

控えが今のコードと合わないときは、GitHub Actions の実行結果のページに警告が出る。
