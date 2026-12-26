"""Rebuild the tiny Didona face used exclusively inside image references."""
from pathlib import Path
import sys

import pathops
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / 'vectors'))
from build_fonts import SCALE
from font_outlines import Outliner, STYLES
from font_kerning import build as kern


def build():
    original = TTFont(ROOT / 'fonts/XSF-Didona-Regular.woff2')
    pen = Outliner(next(s for s in STYLES if s.name == 'Didona'))
    cmap = {32: 'minspace'}
    for cp, name in original.getBestCmap().items():
        if name.startswith(('low_', 'upper_')):
            lower = original.getBestCmap().get(ord(chr(cp).lower()), name)
            small = 'minc_' + lower.split('_', 1)[1]
            if small in original['glyf']:
                cmap[cp] = small
    names = ['.notdef', *sorted(set(cmap.values()))]
    glyphs = {name: original['glyf'][name] for name in names}
    metrics = {name: original['hmtx'][name] for name in names}

    # Use the decimal VALUE, not the physical numeral key (0 would mean 10).
    # Expand the reduced KIB paths with the regular pen, never scale the ink.
    alternates = {}
    for key, record in pen.records.items():
        if record['system'] != 'num' or record.get('power') or record['value'] >= 10:
            continue
        digit = str(record['value'])
        name = 'numsmall' + digit
        piece = pen.core(key.replace('num-', 'piece-'))
        # Centre of the 20-unit piece at 16 units above the baseline, like minc.
        ink = piece.transform(SCALE, 0, 0, -SCALE, -piece.bounds[0]*SCALE, 26*SCALE)
        glyph = TTGlyphPen(None)
        ink.draw(Cu2QuPen(glyph, max_err=.35, reverse_direction=True))
        glyphs[name] = glyph.glyph()
        metrics[name] = (round(ink.bounds[2]), 0)
        alternates[cmap[ord(digit)]] = name
    assert len(alternates) == 10

    builder = FontBuilder(original['head'].unitsPerEm, isTTF=True)
    builder.setupGlyphOrder(list(glyphs))
    builder.setupCharacterMap(cmap)
    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics(metrics)
    builder.setupHorizontalHeader(ascent=1050, descent=-350)
    builder.setupOS2(sTypoAscender=1050, sTypoDescender=-350, usWinAscent=1050, usWinDescent=350)
    builder.setupNameTable(dict(familyName='XSF Didona Arguments', styleName='Regular',
                                fullName='XSF Didona Arguments', psName='XSFDidonaArguments'))
    builder.setupPost()
    font = builder.font
    rules = ''.join(f'sub {a} by {b};' for a, b in alternates.items())
    addOpenTypeFeaturesFromString(font, 'feature ss01 {' + rules + '} ss01;')
    outlines, advances = {}, {}
    for name in list(glyphs)[1:]:
        if name == 'minspace':
            continue
        path = pathops.Path()
        glyphs[name].draw(path.getPen(), font['glyf'])
        outlines[name] = path.transform(1/SCALE, 0, 0, 1/SCALE, 0, 0)
        advances[name] = metrics[name][0]/SCALE
    kern(font, outlines, advances, SCALE)
    font['head'].created = original['head'].created
    font['head'].modified = original['head'].modified
    font.recalcTimestamp = False
    font.flavor = 'woff2'
    dest = ROOT / 'fonts/XSF-Didona-Arguments.woff2'
    font.save(dest)
    print(dest, len(glyphs), 'glyphs,', dest.stat().st_size, 'bytes')


if __name__ == '__main__':
    build()
