"""
Builds the Word version of the GCMIB 2027 paper in ICLBM's paper template.

Input : ../paper/<NAME>.tex (text), ../paper/numbers.tex (every number), ../paper/tab_*.tex (tables),
        ../paper/<NAME>.aux and .bbl (citation numbers, table/figure numbers, reference list: run LaTeX first),
        ../figures/*.pdf (figures), ICLBM_Sample_Paper.docx (ICLBM's Sample_Paper.doc saved as .docx by Word).
Output: <NAME>.docx in this folder.

The template's styles, page setup (A4, two columns), headers, footers and numbering are kept; only the body is
replaced. No text is typed here: everything comes from the LaTeX source, so the Word and PDF versions agree.

Run:  python make_word.py        (needs pdftoppm for 300 dpi figures; falls back to the 200 dpi PNGs)
"""
import re, sys, zipfile, subprocess, tempfile, shutil
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PAPER = ROOT / 'paper'
NAME = 'Consumer_Segmentation_of_Pakistani_Households_HIES_2024-25'
TEMPLATE = HERE / 'ICLBM_Sample_Paper.docx'
OUT = HERE / f'{NAME}.docx'

COLW, FULLW = 4873, 10035          # twips: one column and the full text width of the template
EMU_PER_TWIP = 635
FONT = '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'

# ------------------------------------------------------------------ inputs
tex = (PAPER / f'{NAME}.tex').read_text(encoding='utf8')
aux = (PAPER / f'{NAME}.aux').read_text(encoding='utf8')
bbl = (PAPER / f'{NAME}.bbl').read_text(encoding='utf8')
NUM = dict(re.findall(r'\\csname n@(\w+)\\endcsname\{(.*)\}\s*$', (PAPER / 'numbers.tex').read_text(encoding='utf8'), re.M))
CITE = dict(re.findall(r'\\bibcite\{([^}]+)\}\{(\d+)\}', aux))
LABEL = dict(re.findall(r'\\newlabel\{([^}]+)\}\{\{([^}]*)\}', aux))


def strip_comments(s):
    return '\n'.join(re.sub(r'(?<!\\)%.*$', '', line) for line in s.split('\n'))


def fill_numbers(s):
    def rep(m):
        if m.group(1) not in NUM:
            sys.exit(f'number not in numbers.tex: {m.group(1)}')
        return NUM[m.group(1)]
    return re.sub(r'\\V\{(\w+)\}', rep, s)


def group(s, i):
    """s[i] == '{': return (content, index after the matching '}')."""
    assert s[i] == '{', s[i:i + 30]
    depth, j = 0, i
    while j < len(s):
        if s[j] == '\\':
            j += 2
            continue
        if s[j] == '{':
            depth += 1
        elif s[j] == '}':
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    raise ValueError('unbalanced braces: ' + s[i:i + 60])


def arg_of(s, cmd):
    """Content of the first \\cmd{...} in s."""
    i = s.index('\\' + cmd + '{') + len(cmd) + 1
    return group(s, i)[0]


def cite_text(keys):
    n = sorted(int(CITE[k.strip()]) for k in keys.split(','))
    out, i = [], 0
    while i < len(n):
        j = i
        while j + 1 < len(n) and n[j + 1] == n[j] + 1:
            j += 1
        if j - i >= 2:
            out.append(f'[{n[i]}]\u2013[{n[j]}]')
        else:
            out.extend(f'[{k}]' for k in n[i:j + 1])
        i = j + 1
    return ', '.join(out)


# ------------------------------------------------------------------ inline LaTeX -> runs [(text, fmt)]
SYM = {'kappa': '\u03ba', 'Sigma': '\u03a3', 'alpha': '\u03b1', 'beta': '\u03b2', 'geq': '\u2265', 'leq': '\u2264',
       'times': '\u00d7', 'downarrow': '\u2193', 'cdot': '\u00b7', 'ldots': '\u2026', 'quad': '\u2003', 'qquad': '\u2003\u2003',
       'relax': '', 'newblock': '', 'BIBentryALTinterwordspacing': '', 'BIBentrySTDinterwordspacing': '',
       'centering': '', 'raggedright': '', 'footnotesize': '', 'small': '', 'noindent': ''}
ACCENT = {"'": {'a': '\u00e1', 'e': '\u00e9', 'i': '\u00ed', 'o': '\u00f3', 'u': '\u00fa', '\\i': '\u00ed'},
          '"': {'a': '\u00e4', 'o': '\u00f6', 'u': '\u00fc'}}
RELATION = {'=': '=', '<': '<', '>': '>', 'geq': '\u2265', 'leq': '\u2264'}


def add(runs, text, fmt):
    if text:
        if runs and runs[-1][1] == fmt and runs[-1][0] != '\n':
            runs[-1] = (runs[-1][0] + text, fmt)
        else:
            runs.append((text, fmt))


def inline(s, fmt=frozenset(), math=False, runs=None):
    runs = [] if runs is None else runs
    i = 0
    while i < len(s):
        c = s[i]
        if c == '\\':
            m = re.match(r'\\([A-Za-z]+)\s*', s[i:])
            if m:
                cmd, i = m.group(1), i + m.end()
                if cmd in ('emph', 'textit'):
                    a, i = group(s, i); inline(a, fmt | {'i'}, math, runs)
                elif cmd == 'textbf':
                    a, i = group(s, i); inline(a, fmt | {'b'}, math, runs)
                elif cmd == 'textsuperscript':
                    a, i = group(s, i); inline(a, fmt | {'sup'}, math, runs)
                elif cmd in ('mathrm', 'text', 'textrm'):
                    a, i = group(s, i); inline(a, fmt - {'i'}, False, runs)
                elif cmd == 'cite':
                    a, i = group(s, i); add(runs, cite_text(a), fmt - {'i', 'sub', 'sup'})
                elif cmd == 'ref':
                    a, i = group(s, i); add(runs, LABEL[a], fmt)
                elif cmd == 'url':
                    a, i = group(s, i); add(runs, a, fmt)
                elif cmd == 'hskip':
                    j = s.index('\\relax', i); i = j + len('\\relax'); add(runs, ' ', fmt)
                elif cmd == 'i':
                    add(runs, '\u0131', fmt)
                elif math and cmd in RELATION:
                    add(runs, ' ' + RELATION[cmd] + ' ', fmt - {'i'})
                elif cmd in SYM:
                    ch = SYM[cmd]
                    add(runs, ch, (fmt | {'i'}) if (math and ch.islower()) else (fmt - {'i'} if math else fmt))
                else:
                    sys.exit(f'unhandled LaTeX command \\{cmd} near: {s[max(0, i - 40):i + 20]!r}')
                continue
            nxt = s[i + 1]
            i += 2
            if nxt in '%$&_#{}':
                add(runs, nxt, fmt)
            elif nxt == ' ' or nxt == '\n':
                add(runs, ' ', fmt)
            elif nxt == ',':
                add(runs, '\u2009', fmt)
            elif nxt == '\\':
                runs.append(('\n', fmt))
            elif nxt in ACCENT:
                if s[i] == '{':
                    a, i = group(s, i)
                else:
                    a, i = s[i], i + 1
                add(runs, ACCENT[nxt][a.strip()], fmt)
            else:
                sys.exit(f'unhandled control symbol \\{nxt}')
        elif c == '{':
            a, i = group(s, i)
            if re.match(r"\\['\"]", a):
                inline(a, fmt, math, runs)
            else:
                inline(a, fmt, math, runs)
        elif c == '$' and not math:
            j = i + 1
            while s[j] != '$' or s[j - 1] == '\\':
                j += 1
            inline(s[i + 1:j], fmt, True, runs)
            i = j + 1
        elif math and c in '_^':
            i += 1
            if s[i] == '{':
                a, i = group(s, i)
            elif s[i] == '\\':
                m = re.match(r'\\[A-Za-z]+', s[i:]); a, i = m.group(0), i + m.end()
            else:
                a, i = s[i], i + 1
            inline(a, fmt | {'sub' if c == '_' else 'sup'}, True, runs)
        elif math and c in '=<>':
            add(runs, ' ' + c + ' ', fmt - {'i'}); i += 1
        elif math and c == '-':
            prev = ''.join(t for t, _ in runs)[-1:] if runs else ''
            add(runs, ' \u2212 ' if prev and prev not in '( ' else '\u2212', fmt - {'i'}); i += 1
        elif math and c.isspace():
            i += 1
        elif math and c.isalpha():
            add(runs, c, fmt | {'i'}); i += 1
        elif math:
            add(runs, c, fmt - {'i'}); i += 1
        elif c == '~':
            add(runs, '\u00a0', fmt); i += 1
        elif s.startswith('---', i):
            add(runs, '\u2014', fmt); i += 3
        elif s.startswith('--', i):
            add(runs, '\u2013', fmt); i += 2
        elif s.startswith('``', i):
            add(runs, '\u201c', fmt); i += 2
        elif s.startswith("''", i):
            add(runs, '\u201d', fmt); i += 2
        elif c == '`':
            add(runs, '\u2018', fmt); i += 1
        elif c == "'":
            add(runs, '\u2019', fmt); i += 1
        elif c.isspace():
            j = i
            while j < len(s) and s[j].isspace():
                j += 1
            add(runs, ' ', fmt); i = j
        else:
            add(runs, c, fmt); i += 1
    return runs


def esc(t):
    return t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def runs_xml(runs, size=None, base=''):
    out = []
    for k, (t, f) in enumerate(runs):
        if t == '\n':
            out.append(f'<w:r><w:rPr>{FONT}</w:rPr><w:br/></w:r>')
            continue
        if k == 0:
            t = t.lstrip()
        if k == len(runs) - 1:
            t = t.rstrip()
        if not t:
            continue
        rpr = FONT + base + ('<w:b/><w:bCs/>' if 'b' in f else '') + ('<w:i/><w:iCs/>' if 'i' in f else '')
        if 'sub' in f:
            rpr += '<w:vertAlign w:val="subscript"/>'
        elif 'sup' in f:
            rpr += '<w:vertAlign w:val="superscript"/>'
        if size:
            rpr += f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
        out.append(f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{esc(t)}</w:t></w:r>')
    return ''.join(out)


def para(content_xml, style='Text', ppr=''):
    return f'<w:p><w:pPr><w:pStyle w:val="{style}"/>{ppr}<w:rPr>{FONT}</w:rPr></w:pPr>{content_xml}</w:p>'


def text_para(s, style='Text', ppr='', size=None, fmt=frozenset()):
    return para(runs_xml(inline(s, frozenset(fmt)), size), style, ppr)


# ------------------------------------------------------------------ equations (OMML)
def mr(t, plain=False):
    sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if plain else ''
    return f'<m:r>{sty}<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/></w:rPr><m:t xml:space="preserve">{esc(t)}</m:t></m:r>'


def msub(b, s):
    return f'<m:sSub><m:e>{b}</m:e><m:sub>{s}</m:sub></m:sSub>'


def msup(b, s):
    return f'<m:sSup><m:e>{b}</m:e><m:sup>{s}</m:sup></m:sSup>'


def msubsup(b, s, p):
    return f'<m:sSubSup><m:e>{b}</m:e><m:sub>{s}</m:sub><m:sup>{p}</m:sup></m:sSubSup>'


def mfrac(n, d):
    return f'<m:f><m:num>{n}</m:num><m:den>{d}</m:den></m:f>'


def msum(sub, e):
    return ('<m:nary><m:naryPr><m:chr m:val="\u2211"/><m:limLoc m:val="undOvr"/><m:supHide m:val="1"/></m:naryPr>'
            f'<m:sub>{sub}</m:sub><m:sup/><m:e>{e}</m:e></m:nary>')


# The two display equations of the paper, written out in OMML. The LaTeX is checked so that a change in the paper
# stops the build instead of leaving a stale equation in the Word file.
EQ_TEX = [
    r'c^{\mathrm{PPP}}_{2023} = \frac{c^{\mathrm{Rs}}}{\mathrm{PPP}_{2023}\times \mathrm{CPI}_{\mathrm{survey}}/ \mathrm{CPI}_{2023}},',
    r'H = 1 - \frac{\sum_{i<j} F_{ij}}{\sum_{i<j} p_j (1-p_i)},',
]
ilj = mr('i') + mr('<', True) + mr('j')
EQ_OMML = [
    msubsup(mr('c'), mr('2023', True), mr('PPP', True)) + mr('=', True)
    + mfrac(msup(mr('c'), mr('Rs', True)),
            msub(mr('PPP', True), mr('2023', True)) + mr('\u00d7', True) + msub(mr('CPI', True), mr('survey', True))
            + mr('/', True) + msub(mr('CPI', True), mr('2023', True))) + mr(',', True),
    mr('H') + mr('=', True) + mr('1', True) + mr('\u2212', True)
    + mfrac(msum(ilj, msub(mr('F'), mr('ij'))),
            msum(ilj, msub(mr('p'), mr('j')) + mr('(1\u2212', True) + msub(mr('p'), mr('i')) + mr(')', True))) + mr(',', True),
]


def equation(body, n):
    """A display equation, numbered at the right margin: a borderless two-cell table, as in many Word templates."""
    norm = ' '.join(body.split())
    if norm != ' '.join(EQ_TEX[n - 1].split()):
        sys.exit(f'equation {n} changed in the LaTeX; update EQ_TEX/EQ_OMML in make_word.py:\n{norm}')
    numw = 520
    nob = '<w:tblBorders>' + ''.join(f'<w:{b} w:val="nil"/>' for b in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')) + '</w:tblBorders>'
    cell = lambda w, inner, va: (f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/><w:vAlign w:val="{va}"/></w:tcPr>{inner}</w:tc>')
    eq_p = (f'<w:p><w:pPr><w:spacing w:before="60" w:after="60"/><w:jc w:val="center"/><w:rPr>{FONT}</w:rPr></w:pPr>'
            f'<m:oMathPara><m:oMathParaPr><m:jc m:val="center"/></m:oMathParaPr><m:oMath>{EQ_OMML[n - 1]}</m:oMath></m:oMathPara></w:p>')
    num_p = (f'<w:p><w:pPr><w:jc w:val="right"/><w:rPr>{FONT}</w:rPr></w:pPr>'
             f'<w:r><w:rPr>{FONT}</w:rPr><w:t>({n})</w:t></w:r></w:p>')
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{COLW}" w:type="dxa"/>{nob}<w:tblLayout w:type="fixed"/>'
            '<w:tblCellMar><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar><w:tblLook w:val="0000"/></w:tblPr>'
            f'<w:tblGrid><w:gridCol w:w="{COLW - numw}"/><w:gridCol w:w="{numw}"/></w:tblGrid>'
            f'<w:tr><w:trPr><w:cantSplit/></w:trPr>{cell(COLW - numw, eq_p, "center")}{cell(numw, num_p, "center")}</w:tr></w:tbl>')


# ------------------------------------------------------------------ tables
def _calibri():
    """Calibri fonts at 8 pt (size 80 = tenths of a point), to measure table text; None if not installed."""
    from PIL import ImageFont
    fonts = {}
    for key, file in (('', 'calibri.ttf'), ('b', 'calibrib.ttf'), ('i', 'calibrii.ttf'), ('bi', 'calibriz.ttf')):
        try:
            fonts[key] = ImageFont.truetype(str(Path('C:/Windows/Fonts') / file), 80)
        except OSError:
            return None
    return fonts


CALIBRI = _calibri()


def text_width(runs):
    """Width in twips of the runs set in 8 pt Calibri (measured with the font if available, else estimated)."""
    w = 0.0
    for t, f in runs:
        if CALIBRI:
            font = CALIBRI[('b' if 'b' in f else '') + ('i' if 'i' in f else '')]
            w += font.getlength(t) * 2 * (0.7 if ({'sub', 'sup'} & f) else 1)       # 1/10 pt -> twips
        else:
            w += sum(50 if ch in ' .,;:()[]|il!\'\u2009' else (115 if ch.isupper() or ch in 'mw%' else 92) for ch in t)
    return int(w) + 1


def table_xml(tabular, avail, sep=60):
    spec = re.match(r'\\begin\{tabular\}\{(.*?)\}\s*\n', tabular)
    cols = list(re.sub(r'@\{[^}]*\}', '', spec.group(1)))
    body = tabular[spec.end():tabular.rindex('\\end{tabular}')]
    rows, pending = [], None
    for line in body.split('\n'):
        line = line.strip()
        if not line:
            continue
        if line.startswith('\\toprule'):
            pending = 8; continue
        if line.startswith('\\midrule'):
            pending = 4; continue
        if line.startswith('\\bottomrule'):
            rows[-1]['bottom'] = 8; continue
        if line.startswith('\\cmidrule'):
            for a, b in re.findall(r'\\cmidrule(?:\([lr]*\))?\{(\d+)-(\d+)\}', line):
                rows[-1]['cmid'].update(range(int(a) - 1, int(b)))
            continue
        line = re.sub(r'\\\\\s*$', '', line)
        cells, c0 = [], 0
        for raw in re.split(r'(?<!\\)&', line):
            raw = raw.strip()
            m = re.match(r'\\multicolumn\{(\d+)\}', raw)
            if m:
                al_spec, k = group(raw, m.end())
                span, al = int(m.group(1)), re.sub(r'@\{[^}]*\}', '', al_spec)
                content = group(raw, k)[0]
            else:
                span, al, content = 1, cols[c0], raw
            cells.append({'runs': inline(content), 'span': span, 'al': al, 'c0': c0})
            c0 += span
        rows.append({'cells': cells, 'top': pending, 'bottom': None, 'cmid': set()})
        pending = None
    n = len(cols)
    def widths(margin, air):
        w = [200] * n
        for r in rows:
            for c in r['cells']:
                if c['span'] == 1:
                    w[c['c0']] = max(w[c['c0']], text_width(c['runs']) + 2 * margin + air)
        for r in rows:                               # spanning cells must fit over their columns
            for c in r['cells']:
                if c['span'] > 1:
                    need = text_width(c['runs']) + 2 * margin + air - sum(w[c['c0']:c['c0'] + c['span']])
                    for k in range(c['c0'], c['c0'] + c['span']):
                        w[k] += max(0, need) // c['span'] + 1
        return w

    # Natural widths; if too wide for the column, reduce the air, then narrow the cell margins to about LaTeX's
    # smallest column gap, and only then let the first (label) column wrap.
    for margin, air in ((sep, 100), (sep, 60), (min(sep, 40), 60), (min(sep, 30), 60)):   # Word sets text ~3% wider than PIL
        width = widths(margin, air)
        if sum(width) <= avail:
            break
    sep = margin
    if sum(width) > avail:
        print(f'  table {sum(width)} twips wide, column {avail}: the first column wraps')
        width[0] = max(1100, avail - sum(width[1:]))
        if sum(width) > avail:
            f = avail / sum(width)
            width = [int(w * f) for w in width]
    grid = ''.join(f'<w:gridCol w:w="{w}"/>' for w in width)
    out = [f'<w:tbl><w:tblPr><w:tblW w:w="{sum(width)}" w:type="dxa"/><w:jc w:val="center"/><w:tblLayout w:type="fixed"/>'
           f'<w:tblCellMar><w:left w:w="{sep}" w:type="dxa"/><w:right w:w="{sep}" w:type="dxa"/></w:tblCellMar>'
           f'<w:tblLook w:val="0000"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>']
    jc = {'l': 'left', 'r': 'right', 'c': 'center'}
    for ri, r in enumerate(rows):
        out.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>')
        for c in r['cells']:
            b = ''
            if r['top']:
                b += f'<w:top w:val="single" w:sz="{r["top"]}" w:space="0" w:color="000000"/>'
            if r['bottom']:
                b += f'<w:bottom w:val="single" w:sz="{r["bottom"]}" w:space="0" w:color="000000"/>'
            elif set(range(c['c0'], c['c0'] + c['span'])) & r['cmid']:
                b += '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="000000"/>'
            w = sum(width[c['c0']:c['c0'] + c['span']])
            tcpr = f'<w:tcW w:w="{w}" w:type="dxa"/>' + (f'<w:gridSpan w:val="{c["span"]}"/>' if c['span'] > 1 else '')
            tcpr += f'<w:tcBorders>{b}</w:tcBorders>' if b else ''
            keep = '<w:keepNext/>' if ri < len(rows) - 1 else ''
            out.append(f'<w:tc><w:tcPr>{tcpr}<w:vAlign w:val="bottom"/></w:tcPr><w:p><w:pPr>{keep}<w:spacing w:before="10" w:after="10"/>'
                       f'<w:jc w:val="{jc[c["al"]]}"/><w:rPr>{FONT}<w:sz w:val="16"/></w:rPr></w:pPr>{runs_xml(c["runs"], 16)}</w:p></w:tc>')
        out.append('</w:tr>')
    out.append('</w:tbl>')
    return ''.join(out)


def caption_of(env):
    return group(env, env.index('\\caption{') + len('\\caption'))[0]


def table_block(env, wide):
    label = arg_of(env, 'label')
    cap = caption_of(env)
    name = re.search(r'\\input\{(tab_\w+)\}', env).group(1)
    tabular = (PAPER / f'{name}.tex').read_text(encoding='utf8')
    note = env[env.index('\\input{' + name + '}') + len('\\input{' + name + '}'):]
    note = re.sub(r'\\vspace\{[^}]*\}|\\setlength\{[^}]*\}\{[^}]*\}', '', note).strip()
    title = para(f'<w:r><w:rPr>{FONT}</w:rPr><w:t xml:space="preserve">Table {LABEL[label]}</w:t></w:r>'
                 f'<w:r><w:rPr>{FONT}</w:rPr><w:br/></w:r>' + runs_xml(inline(cap)),
                 'TableTitle', '<w:keepNext/><w:spacing w:before="160" w:after="60"/>')
    sep = re.search(r'\\tabcolsep\}\{([\d.]+)pt\}', env)
    tbl = table_xml(tabular, FULLW if wide else COLW, int(float(sep.group(1)) * 20) if sep else 60)
    note_p = text_para(note, 'FigureCaption', '<w:spacing w:before="40" w:after="160"/><w:jc w:val="left"/>', 16) if note else ''
    return title + tbl + note_p


figure_files = []                                    # (rId, media name, png path)


def figure_block(env):
    label = arg_of(env, 'label')
    cap = caption_of(env)
    name = re.search(r'\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}', env).group(1)
    png = render_png(name)
    k = len(figure_files) + 1
    rid, media = f'rIdFig{k}', f'fig{k}_{name}.png'
    figure_files.append((rid, media, png))
    with Image.open(png) as im:
        w, h = im.size
    cx = COLW * EMU_PER_TWIP
    cy = int(cx * h / w)
    pid = 1000 + k
    drawing = (f'<w:r><w:rPr>{FONT}</w:rPr><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
               f'<wp:docPr id="{pid}" name="Figure {k}"/><wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
               '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
               f'<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:nvPicPr><pic:cNvPr id="{pid}" name="{media}"/><pic:cNvPicPr/></pic:nvPicPr>'
               f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
               f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
               '</a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')
    img_p = f'<w:p><w:pPr><w:keepNext/><w:spacing w:before="160" w:after="60"/><w:jc w:val="center"/></w:pPr>{drawing}</w:p>'
    cap_p = para(runs_xml([(f'Fig. {LABEL[label]}. ', frozenset())] + inline(cap), 16), 'FigureCaption',
                 '<w:spacing w:after="160"/>')
    return img_p + cap_p


TMP = Path(tempfile.mkdtemp(prefix='gcmib_word_'))


def render_png(name):
    pdf = ROOT / 'figures' / f'{name}.pdf'
    out = TMP / name
    try:
        subprocess.run(['pdftoppm', '-png', '-r', '300', '-singlefile', str(pdf), str(out)], check=True, capture_output=True)
        return out.with_suffix('.png')
    except (OSError, subprocess.CalledProcessError):
        return ROOT / 'figures' / f'{name}.png'


# ------------------------------------------------------------------ front matter
def title_case(s):
    small = {'of', 'and', 'from', 'the', 'a', 'an', 'in', 'for', 'on', 'to', 'by', 'with', 'or'}
    words, out, cap_next = s.split(), [], True
    for w in words:
        lw = w.lower()
        if w in {'HIES', 'PPP', 'ML'} or any(ch.isdigit() for ch in w):
            out.append(w)
        elif lw in small and not cap_next:
            out.append(lw)
        else:
            out.append('-'.join(p[:1].upper() + p[1:] for p in lw.split('-')))
        cap_next = w.endswith(':')
    return ' '.join(out)


tex = fill_numbers(strip_comments(tex))
title = title_case(' '.join(arg_of(tex, 'title').split()))
author_block = arg_of(tex, 'author')
author = title_case(' '.join(arg_of(author_block, 'IEEEauthorblockN').split()))
aff_lines = [l.strip() for l in arg_of(author_block, 'IEEEauthorblockA').split('\\\\')]
affiliation = aff_lines[0]
email = re.sub(r'^E-mail:\s*', '', aff_lines[1])
abstract = tex.split('\\begin{abstract}')[1].split('\\end{abstract}')[0]
keywords = tex.split('\\begin{IEEEkeywords}')[1].split('\\end{IEEEkeywords}')[0].strip()

tpl = zipfile.ZipFile(TEMPLATE)
doc = tpl.read('word/document.xml').decode('utf8')
head = doc[:doc.index('<w:body>') + len('<w:body>')]
first_sect = re.findall(r'<w:sectPr\b.*?</w:sectPr>', doc, re.S)[0]          # two columns, with headers and footers
first_sect = re.sub(r' w:rsid\w*="[^"]*"', '', first_sect)
COLS2 = '<w:cols w:num="2" w:space="288"/>'
page = re.search(r'<w:pgSz[^>]*/><w:pgMar[^>]*/>', first_sect).group(0)


def sect(cols2):
    return f'<w:sectPr><w:type w:val="continuous"/>{page}' + (COLS2 if cols2 else '<w:cols w:space="288"/>') + '</w:sectPr>'


body = []
# The template's first paragraph holds an empty footnote that keeps the first column's footnote space; keep it.
first_p = re.search(r'<w:body>(<w:p\b.*?</w:p>)', doc, re.S).group(1)
body.append(re.sub(r' w14:\w+="[^"]*"', '', first_p))
body.append(f'<w:p><w:pPr><w:pStyle w:val="Title"/><w:framePr w:wrap="notBeside"/><w:rPr>{FONT}</w:rPr></w:pPr>'
            + runs_xml(inline(title)) + '</w:p>')
AUTH_PPR = f'<w:pPr><w:pStyle w:val="Authors"/><w:framePr w:wrap="notBeside" w:x="1335" w:y="-359"/><w:spacing w:after="0"/><w:rPr>{FONT}<w:b/></w:rPr></w:pPr>'
for line in (author, affiliation, email):
    body.append(f'<w:p>{AUTH_PPR}{runs_xml(inline(line), base="<w:b/>")}</w:p>')
body.append(para(runs_xml([('Abstract\u2014', frozenset({'i'}))] + inline(abstract, frozenset({'i'}))), 'Abstract'))
body.append(f'<w:p><w:pPr><w:rPr>{FONT}</w:rPr></w:pPr></w:p>')
body.append(para(runs_xml([('Keywords', frozenset({'i'})), ('\u2014', frozenset())] + inline(keywords)), 'IndexTerms'))
body.append(f'<w:p><w:pPr><w:rPr>{FONT}</w:rPr></w:pPr></w:p>')

# ------------------------------------------------------------------ main text
main = tex[tex.index('\\end{IEEEkeywords}') + len('\\end{IEEEkeywords}'):tex.index('\\bibliographystyle')]
TOKEN = re.compile(r'\\section\{([^}]*)\}|\\subsection\{([^}]*)\}|\\begin\{(table\*?|figure|equation)\}(.*?)\\end\{\3\}', re.S)
pos, eq_n, after_eq, first_section = 0, 0, False, True


def flush_text(chunk, after_equation):
    """Paragraphs are separated by blank lines; text that follows an equation directly continues its paragraph."""
    continues = after_equation and not re.match(r'[ \t]*\n[ \t]*\n', chunk)
    first = True
    for p in re.split(r'\n\s*\n', chunk):
        if not p.strip():
            continue
        body.append(text_para(p.strip(), 'Text', '<w:ind w:firstLine="0"/>' if (first and continues) else ''))
        first = False


def end_section_here(sectpr):
    """End the current section with an empty, minimal paragraph that carries the section break (a break inside a
    justified paragraph would stretch its last line)."""
    body.append(f'<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/>'
                f'<w:rPr>{FONT}<w:sz w:val="2"/></w:rPr>{sectpr}</w:pPr></w:p>')


for m in TOKEN.finditer(main):
    flush_text(main[pos:m.start()], after_eq)
    after_eq = False
    if m.group(1) is not None:
        body.append(para(runs_xml(inline(m.group(1))), 'Heading1'))
    elif m.group(2) is not None:
        body.append(para(runs_xml(inline(m.group(2))), 'Heading2'))
    elif m.group(3) == 'equation':
        eq_n += 1
        body.append(equation(m.group(4), eq_n))
        after_eq = True
    elif m.group(3) == 'figure':
        body.append(figure_block(m.group(4)))
    elif m.group(3) == 'table':
        body.append(table_block(m.group(4), False))
    else:                                            # table*: full width, between continuous section breaks
        end_section_here(first_sect if first_section else sect(True))
        first_section = False
        body.append(table_block(m.group(4), True))
        end_section_here(sect(False))
    pos = m.end()
flush_text(main[pos:], after_eq)

# ------------------------------------------------------------------ references (order and numbers from the .bbl/.aux)
body.append(para(f'<w:r><w:rPr>{FONT}</w:rPr><w:t>References</w:t></w:r>', 'ReferenceHead'))
items = re.split(r'\\bibitem\{([^}]+)\}', bbl.split('\\end{thebibliography}')[0])[1:]
for k in range(0, len(items), 2):
    key, entry = items[k], items[k + 1]
    assert int(CITE[key]) == k // 2 + 1, key
    body.append(para(runs_xml(inline(' '.join(entry.split()))), 'References', '<w:spacing w:after="20"/>'))
end_section_here(first_sect if first_section else sect(True))
body.append(para(f'<w:r><w:rPr>{FONT}<w:b/></w:rPr><w:t>***</w:t></w:r>', 'FigureCaption', '<w:spacing w:before="240"/><w:jc w:val="center"/>'))
document = head + ''.join(body) + sect(False) + '</w:body></w:document>'

# ------------------------------------------------------------------ write the package
rels = tpl.read('word/_rels/document.xml.rels').decode('utf8')
rels = rels.replace('</Relationships>', ''.join(
    f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{media}"/>'
    for rid, media, _ in figure_files) + '</Relationships>')
core = tpl.read('docProps/core.xml').decode('utf8')
core = re.sub(r'<dc:title>.*?</dc:title>|<dc:title/>', f'<dc:title>{esc(title)}</dc:title>', core)
core = re.sub(r'<dc:subject>.*?</dc:subject>', '<dc:subject>GCMIB 2027, ICLBM, Lahore</dc:subject>', core)
core = re.sub(r'<dc:creator>.*?</dc:creator>', f'<dc:creator>{esc(author)}</dc:creator>', core)
core = re.sub(r'<cp:lastModifiedBy>.*?</cp:lastModifiedBy>', f'<cp:lastModifiedBy>{esc(author)}</cp:lastModifiedBy>', core)
core = re.sub(r'<cp:keywords>.*?</cp:keywords>|<cp:keywords/>', f'<cp:keywords>{esc(keywords.rstrip("."))}</cp:keywords>', core)

tmp_out = OUT.with_suffix('.tmp')
with zipfile.ZipFile(tmp_out, 'w', zipfile.ZIP_DEFLATED) as z:
    for item in tpl.infolist():
        if item.filename.endswith('/'):
            continue
        data = tpl.read(item.filename)
        if item.filename == 'word/document.xml':
            data = document.encode('utf8')
        elif item.filename == 'word/_rels/document.xml.rels':
            data = rels.encode('utf8')
        elif item.filename == 'docProps/core.xml':
            data = core.encode('utf8')
        z.writestr(item.filename, data)
    for rid, media, png in figure_files:
        z.write(png, f'word/media/{media}')
tmp_out.replace(OUT)
shutil.rmtree(TMP, ignore_errors=True)
print(f'wrote {OUT.name}: {len(body)} blocks, {eq_n} equations, {len(figure_files)} figures, {len(items) // 2} references')
