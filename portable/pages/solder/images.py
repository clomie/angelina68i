"""make_fab.py が書き出した組み立て図 (PDF) を、余白を切った画像に直す。"""

import io
import pathlib

import pymupdf
from PIL import Image, ImageChops

ROOT = pathlib.Path(__file__).resolve().parents[2]
DST = ROOT / 'output/pages/solder/img'
DST.mkdir(parents=True, exist_ok=True)
for f in sorted((ROOT / 'output/hand').glob('*.pdf')):
    p = pymupdf.open(f)[0]
    im = Image.open(io.BytesIO(p.get_pixmap(dpi=400).tobytes('png'))).convert('L')
    box = ImageChops.invert(im).point(lambda v: 255 if v > 40 else 0).getbbox()
    m = 30
    im = im.crop((max(0, box[0] - m), max(0, box[1] - m), min(im.width, box[2] + m), min(im.height, box[3] + m)))
    im.thumbnail((2600, 2600), Image.LANCZOS)
    out = DST / f'{f.stem}.png'
    im.quantize(16).save(out, optimize=True)
    print(f.stem, im.size, out.stat().st_size // 1024, 'KB')
