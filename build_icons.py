# -*- coding: utf-8 -*-
"""원가노트(CostNote) PWA 아이콘 · favicon.svg 생성
   ₩ 심볼 · 에스프레소 차콜(#1C1917) + 테라코타 포인트(#D96B27)
"""
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.misc.transform import Transform
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
ICONS = os.path.join(ROOT, 'icons')
FONT = '/workspace/mizi-lab/ep01/build/Pretendard-ExtraBold.otf'
CHARCOAL = (0x1C, 0x19, 0x17)
CREAM = (0xF8, 0xF6, 0xF1)
TERRA = (0xD9, 0x6B, 0x27)


def draw_icon(size, rounded=True, radius_ratio=0.225):
    SS = 4
    S = size * SS
    img = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if rounded:
        r = int(S * radius_ratio)
        d.rounded_rectangle([0, 0, S - 1, S - 1], radius=r, fill=CHARCOAL + (255,))
    else:
        d.rectangle([0, 0, S, S], fill=CHARCOAL + (255,))

    # ₩ glyph
    font = ImageFont.truetype(FONT, int(S * 0.60))
    bbox = d.textbbox((0, 0), '₩', font=font)
    gw, gh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (S - gw) / 2 - bbox[0]
    ty = S * 0.47 - gh / 2 - bbox[1]
    d.text((tx, ty), '₩', font=font, fill=CREAM + (255,))

    # terracotta underline capsule
    bw, bh = S * 0.30, S * 0.060
    bx0 = (S - bw) / 2
    by0 = ty + bbox[3] + S * 0.075
    d.rounded_rectangle([bx0, by0, bx0 + bw, by0 + bh], radius=bh / 2, fill=TERRA + (255,))
    return img.resize((size, size), Image.LANCZOS)


def make_pngs():
    draw_icon(512, True).save(os.path.join(ICONS, 'icon-512.png'), optimize=True)
    draw_icon(192, True).save(os.path.join(ICONS, 'icon-192.png'), optimize=True)
    draw_icon(180, False).save(os.path.join(ICONS, 'apple-touch-icon.png'), optimize=True)
    draw_icon(32, True, 0.26).save(os.path.join(ICONS, 'favicon-32.png'), optimize=True)
    draw_icon(512, False).save(os.path.join(ICONS, 'icon-512-maskable.png'), optimize=True)


def make_svg():
    # glyph outline from Pretendard-Black, normalized into a 64x64 viewBox
    f = TTFont(FONT)
    cmap = f.getBestCmap()
    gname = cmap[ord('₩')]
    gs = f.getGlyphSet()
    upm = f['head'].unitsPerEm
    pen = SVGPathPen(gs)
    gs[gname].draw(pen)
    d_raw = pen.getCommands()
    # glyph bbox from fontTools bounds pen
    from fontTools.pens.boundsPen import BoundsPen
    bp = BoundsPen(gs)
    gs[gname].draw(bp)
    xmin, ymin, xmax, ymax = bp.bounds
    gw, gh = xmax - xmin, ymax - ymin
    # target: glyph height 0.48 of 64 = 30.7 ; centered x=32 ; baseline around y=40
    scale = 30.5 / gh
    tx = 32 - (xmin + gw / 2) * scale
    ty = 39.5 + ymax * scale  # flip y
    pen2 = SVGPathPen(gs)
    tr = Transform(scale, 0, 0, -scale, tx, ty)
    gs[gname].draw(TransformPen(pen2, tr))
    glyph_d = pen2.getCommands()
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="원가노트">\n'
        '  <rect width="64" height="64" rx="14.4" fill="#1C1917"/>\n'
        f'  <path d="{glyph_d}" fill="#F8F6F1"/>\n'
        '  <rect x="22.4" y="49.2" width="19.2" height="3.8" rx="1.9" fill="#D96B27"/>\n'
        '</svg>\n'
    )
    with open(os.path.join(ROOT, 'favicon.svg'), 'w', encoding='utf-8') as fp:
        fp.write(svg)
    print('favicon.svg bytes:', len(svg))


if __name__ == '__main__':
    make_pngs()
    make_svg()
    for n in ['icons/icon-512.png', 'icons/icon-192.png', 'icons/apple-touch-icon.png', 'icons/favicon-32.png']:
        p = os.path.join(ROOT, n)
        im = Image.open(p)
        print(n, im.size, os.path.getsize(p))
