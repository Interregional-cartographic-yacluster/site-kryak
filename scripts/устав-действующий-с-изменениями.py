# -*- coding: utf-8 -*-
"""Действующая редакция Устава МХ «КРЯК» с изменениями от 25.11.2026 — полный пакет.

Читает documents/устав-мх-кряк-действующий.pdf (все 43 страницы, 6 составных
частей: Устав с Приложением 1, Положение об отделениях, Положение о Совете
Активистов, Регламент проведения выборов Президента, Приложения 1 и 2 к
Регламенту) и вносит два изменения в уставную часть:
  1) п. 2.2 (задача 2) - внешние картографические источники допустимы,
     если это разрешено законодательством и правилами Народной карты;
     возможны проверки наличия объектов на местности;
  2) новый п. 7.6 - если кворум для формирования Совета Активистов
     не собирается, его функции выполняет Совет Движения (в него входят
     все участники).

Выдача: documents/устав-мх-кряк-действующий-с-изменениями.{md,docx,pdf}.
PDF свёрстан тем же шрифтом (Roboto), что и исходный документ (шрифты
извлекаются из исходного PDF); вёрстка частей воспроизводится (размеры,
отступы, маркеры, формы, таблица протокола).
"""
import io
import re
import subprocess

import pymupdf
from docx import Document
from docx.shared import Pt, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from fpdf.fonts import FontFace

SRC = 'documents/устав-мх-кряк-действующий.pdf'
OUT_MD = 'documents/устав-мх-кряк-действующий-с-изменениями.md'
OUT_DOCX = 'documents/устав-мх-кряк-действующий-с-изменениями.docx'
OUT_PDF = 'documents/устав-мх-кряк-действующий-с-изменениями.pdf'
BASE_PROEKT = 'a8529b6364c3cbf96b7dc647abca6828251a86a3'

OLD22 = ('2. при редактировании карт использует исключительно данные, '
         'предоставленные в интерфейсе сервиса «Народная карта - редактор Яндекс '
         'Карт», в том числе доступные в сервисе аэрофотоснимки и спутниковые '
         'снимки; данные сторонних картографических сервисов и иные внешние '
         'картографические источники для внесения правок не используются;')
NEW22 = ('2. при редактировании карт использует данные, '
         'предоставленные в интерфейсе сервиса «Народная карта - редактор Яндекс '
         'Карт», в том числе доступные в сервисе аэрофотоснимки и спутниковые '
         'снимки; данные сторонних картографических сервисов и иные внешние '
         'картографические источники для внесения правок могут использоваться, '
         'если это допустимо законодательством и правилами сервиса «Народная '
         'карта - редактор Яндекс Карт»; для уточнения картографических данных '
         'могут проводиться проверки наличия объектов на местности;')
NEW76 = ('Если кворум, необходимый для формирования Совета Активистов, собрать '
         'не удаётся, его функции выполняет Совет Движения. В таком случае в '
         'состав Совета Движения входят все участники Движения.')

SECTIONS_USTAV = [
    '1. Общие положения',
    '2. Цели, задачи и основные направления деятельности',
    '3. Участники Движения',
    '4. Органы Движения и общие правила управления',
    '5. Президент МХ «КРЯК»',
    '6. Совет Движения',
    '7. Совет Активистов',
    '8. Срок полномочий и порядок замещения должности Президента',
    '9. Отделения, направления и проекты',
    '10. Имущество, расходы и поддержка деятельности',
    '11. Интеллектуальная собственность и символика',
    '12. Архив Движения',
    '13. Персональные данные, безопасность и открытость',
    '14. Конфликт интересов и этика',
    '15. Внутренние документы и соотношение актов',
    '16. Изменение Устава и прекращение деятельности',
    '17. Заключительные и переходные положения',
    'Приложение 1. Историческое и неофициальное наименование Курского регионального отделения',
]

TABLE_HEADER = ['№п/п', 'Фамилия, имя, отчество кандидата',
                'Число голосов, поданных за кандидата',
                '% от числа принявших участие в голосовании']
TABLE_COL_W = (44, 208, 96, 104)   # pt, сумма ~452 = ширина полосы набора

# ------------------------------------------------------------- вспомогательные
R_BULLET = re.compile(r'^●\s*')
R_OBULLET = re.compile(r'^○\s*')
R_SUBCLAUSE = re.compile(r'^\d+\.\d+\.\d+\.?\s')
R_CLAUSE = re.compile(r'^\d+\.\d+\.\s')
R_ITEM = re.compile(r'^\d+\.\s')
R_NUMSTART = re.compile(r'^\d+\.(\d+\.)*\d*\.?\s')


def norm_text(s):
    return re.sub(r'\s+', ' ', s.replace('\u200b', '').replace('\ufeff', ''))


def is_upper_ru(s):
    letters = [c for c in s if c.isalpha()]
    return bool(letters) and all(not c.islower() for c in letters)


def page_lines(page):
    """Собирает строки страницы из спанов (группировка по y)."""
    spans = []
    for b in page.get_text('dict')['blocks']:
        for l in b.get('lines', []):
            for s in l['spans']:
                t = s['text'].replace('\u200b', '').replace('\ufeff', '')
                if not t.strip():
                    continue
                spans.append((round(s['bbox'][1], 1), s['bbox'][0], s['bbox'][2],
                              s['font'], round(s['size']), t))
    spans.sort(key=lambda x: (x[0], x[1]))
    def join_spans(spans):
        out = ''
        for _x0, _font, _size, ts in spans:
            if not out:
                out = ts
            elif out.endswith(' ') or ts.startswith(' ') \
                    or (ts and ts[0] in ',;:.!?)]»') or (out and out[-1] in '(['):
                out += ts
            else:
                out += ' ' + ts
        return out

    lines = []
    for y, x0, x1, font, size, t in spans:
        ts = t.strip()
        if lines and abs(lines[-1]['y'] - y) < 2.5:
            L = lines[-1]
            L['spans'].append((x0, font, size, ts))
            L['spans'].sort(key=lambda p: p[0])
            L['text'] = join_spans(L['spans'])
            L['x0'] = min(L['x0'], x0)
            L['x1'] = max(L['x1'], x1)
        else:
            lines.append(dict(y=y, x0=x0, x1=x1, font=font, size=size,
                              text=ts, spans=[(x0, font, size, ts)]))
    for L in lines:
        L['bold'] = 'Bold' in L['spans'][0][1]
        # x0 текстового содержимого: для маркерных строк - первый не-маркерный спан
        tx0 = L['x0']
        first = L['spans'][0][3]
        if R_BULLET.match(first) or R_OBULLET.match(first):
            for x0, font, size, t in L['spans'][1:]:
                if t.strip() and t.strip() not in ('●', '○'):
                    tx0 = x0
                    break
        elif R_NUMSTART.match(L['text']) and len(L['spans']) > 1 and L['bold'] \
                and 'Regular' in L['spans'][1][1]:
            tx0 = L['spans'][1][0]
        L['tx0'] = tx0
    return lines


def parse_pdf():
    doc = pymupdf.open(SRC)
    units = []
    cur = None
    skip_table = False
    part_idx = 0

    def flush():
        nonlocal cur
        if cur is not None:
            units.append(cur)
            cur = None

    def start(kind, line, text=None, no_cont=False, page_break=False):
        return dict(kind=kind, text=text if text is not None else line['text'],
                    size=line['size'], bold=line['bold'],
                    centered=is_centered(line), x0=line['x0'], tx0=line['tx0'],
                    cont_x0=None, last_y=line['y'], page=line['page'],
                    no_cont=no_cont, page_break=page_break, part=part_idx)

    def is_centered(line):
        return line['x0'] > 80 and abs(line['x0'] + line['x1'] - 596) < 10

    all_lines = []
    for pno in range(len(doc)):
        ls = page_lines(doc[pno])
        for L in ls:
            L['page'] = pno + 1
        all_lines.extend(ls)

    for L in all_lines:
        t = norm_text(L['text']).strip()
        if not t:
            continue
        pitch = L['size'] * 1.68
        gap_big = (cur is not None and L['page'] == cur['page']
                   and (L['y'] - cur['last_y']) > 1.35 * max(pitch, cur['size'] * 1.68))

        # --- режим пропуска таблицы протокола
        if skip_table:
            if R_ITEM.match(t):
                skip_table = False
            else:
                continue

        # --- триггер таблицы протокола (стр. 42-43)
        if t.startswith('№п/п'):
            flush()
            units.append(dict(kind='table', text='', part=part_idx, size=11,
                              bold=False, centered=False, x0=72, tx0=72,
                              header=TABLE_HEADER, rows=[['1', '', '', ''],
                                                         ['2', '', '', ''],
                                                         ['3', '', '', '']]))
            skip_table = True
            continue

        # --- продолжение заголовков (part-title/h/title) - ДО сильных правил
        strong_kind = None
        if R_BULLET.match(t):
            strong_kind = 'bullet'
        elif R_OBULLET.match(t):
            strong_kind = 'obullet'
        elif t.startswith('Приложение'):
            strong_kind = 'h'
        elif L['bold'] and L['size'] >= 13.5 and is_centered(L):
            strong_kind = 'part-title'
        elif L['bold'] and is_centered(L) and 12 <= L['size'] < 13.5:
            if is_upper_ru(t) or R_NUMSTART.match(t):
                strong_kind = 'h'
            else:
                strong_kind = 'title'
        elif L['bold'] and not is_centered(L) and is_upper_ru(t) and len(t) < 100 \
                and '___' not in t:
            strong_kind = 'h'
        elif is_upper_ru(t) and R_NUMSTART.match(t) and len(t) < 100:
            strong_kind = 'h'
        elif R_SUBCLAUSE.match(t):
            strong_kind = 'subclause'
        elif R_CLAUSE.match(t):
            strong_kind = 'clause'
        elif R_ITEM.match(t) and not is_upper_ru(t):
            strong_kind = 'item'
        elif '___' in t:
            strong_kind = 'line'
        elif t == 'Роман Сергеевич Бугаенко' or t.startswith('Президент МХ «КРЯК»'):
            strong_kind = 'sig'
        elif t.startswith('('):
            strong_kind = 'line'

        joins_heading = cur is not None and cur['kind'] in ('part-title', 'h', 'title') \
            and (strong_kind is None or strong_kind == cur['kind']) \
            and not R_NUMSTART.match(t) \
            and not R_BULLET.match(t) and not R_OBULLET.match(t) \
            and '___' not in t and not t.startswith('(') \
            and t != 'Роман Сергеевич Бугаенко' \
            and not t.startswith('Президент МХ «КРЯК»') \
            and not t.startswith('Приложение') \
            and L['bold'] == cur['bold'] \
            and abs(L['size'] - cur['size']) <= 0.5 \
            and is_centered(L) == cur['centered'] \
            and (L['page'] != cur['page'] or L['y'] - cur['last_y'] < 1.6 * pitch)
        if joins_heading:
            cur['text'] = norm_text(cur['text'] + ' ' + t)
            cur['last_y'] = L['y']
            continue

        if strong_kind == 'part-title':
            flush()
            part_idx += 1
            cur = start('part-title', L, page_break=True)
            cur['part'] = part_idx
            continue
        if strong_kind is not None:
            flush()
            u = start(strong_kind, L,
                      page_break=(strong_kind == 'h' and t.startswith('Приложение')
                                  and 'к Регламенту' in t))
            if strong_kind in ('bullet', 'obullet'):
                u['text'] = R_BULLET.sub('', R_OBULLET.sub('', t)).strip()
                u['marker'] = '●' if strong_kind == 'bullet' else '○'
            if strong_kind in ('line', 'sig') or t.startswith('('):
                u['no_cont'] = True
            cur = u
            continue

        # --- продолжение обычных блоков
        if cur is not None and not cur.get('no_cont') \
                and cur['kind'] in ('clause', 'subclause', 'bullet', 'obullet', 'item', 'line') \
                and abs(L['size'] - cur['size']) <= 0.5 \
                and L['bold'] == cur['bold'] \
                and (cur['cont_x0'] is None or abs(L['x0'] - cur['cont_x0']) < 3) \
                and (L['page'] != cur['page'] or not gap_big) \
                and not L['text'].strip().startswith('Приложение'):
            if cur['cont_x0'] is None:
                cur['cont_x0'] = L['x0']
            joiner = '' if cur['text'].endswith('-') else ' '
            cur['text'] = norm_text(cur['text'] + joiner + t)
            cur['last_y'] = L['y']
            continue

        flush()
        cur = start('line', L)
    flush()
    return units


units = parse_pdf()
kinds = {}
for u in units:
    kinds[u['kind']] = kinds.get(u['kind'], 0) + 1
print('юнитов:', len(units), '| по типам:', kinds)
parts = [u['text'] for u in units if u['kind'] == 'part-title']
print('части:', parts)
assert len(parts) == 4, parts
print('sig-юниты:', [u['text'][:40] for u in units if u['kind'] == 'sig'])

# ------------------------------------------------------------- изменения
changed_title = False
for i, u in enumerate(units):
    if u['kind'] in ('line', 'title') and u['text'] == '(с изменениями от 19 ноября 2026 года)':
        u['text'] = '(с изменениями от 19 и 25 ноября 2026 года)'
        changed_title = True
assert changed_title, 'не найдена строка даты изменений в титуле'

hit22 = 0
for i, u in enumerate(units):
    if u['kind'] == 'item' and u['text'].startswith('2. при редактировании карт'):
        assert OLD22 in u['text'], 'текст задачи 2 не совпал дословно: %r' % u['text'][:120]
        u['text'] = u['text'].replace(OLD22, NEW22)
        hit22 += 1
assert hit22 == 1, 'задача 2 п. 2.2: %d совпадений' % hit22

i75 = [i for i, u in enumerate(units) if u['kind'] == 'clause' and u['text'].startswith('7.5. ')]
assert len(i75) == 1, i75
units.insert(i75[0] + 1, dict(kind='clause', text='7.6. ' + NEW76, size=units[i75[0]]['size'],
                              bold=False, centered=False, x0=units[i75[0]]['x0'],
                              tx0=units[i75[0]]['tx0'], cont_x0=None, last_y=0,
                              page=units[i75[0]]['page'], no_cont=False,
                              page_break=False, part=units[i75[0]]['part']))
assert units[i75[0] + 2]['text'].startswith('8. Срок полномочий'), units[i75[0] + 2]['text']

# ------------------------------------------------------------- markdown
def u_md(u):
    k = u['kind']
    t = u['text']
    if k == 'part-title':
        return ['', '# ' + t, '']
    if k == 'title':
        return ['**%s**' % t, '']
    if k == 'h':
        return ['', '## ' + t, '']
    if k == 'table':
        rows = ['| ' + ' | '.join(u['header']) + ' |',
                '| ' + ' | '.join(['---'] * 4) + ' |']
        rows += ['| ' + ' | '.join(r) + ' |' for r in u['rows']]
        return rows + ['']
    if k == 'clause':
        num, rest = t.split(' ', 1)
        return ['**%s** %s' % (num, rest), '']
    if k == 'subclause':
        num, rest = t.split(' ', 1)
        return ['**%s** %s' % (num, rest), '']
    if k == 'bullet':
        return ['- ' + t, '']
    if k == 'obullet':
        return ['- ' + t, '']
    if k == 'item':
        num, rest = t.split(' ', 1)
        if u.get('bold') and num.rstrip('.').isdigit():
            return ['**%s** %s' % (num, rest), '']
        if u['x0'] < 80:
            return ['**%s** %s' % (num, rest), '']
        return ['%s' % t, '']
    return [t, '']


md_chunks = []
for u in units:
    md_chunks.extend(u_md(u))
md_text = re.sub(r'\n{3,}', '\n\n', '\n'.join(md_chunks)).strip() + '\n'
with open(OUT_MD, 'w') as f:
    f.write(md_text)
print('md:', OUT_MD, len(md_text), 'символов')

# ------------------------------------------------------------- сверка уставной части с проектом (base)
base = subprocess.check_output(
    ['git', 'show', BASE_PROEKT + ':documents/устав-мх-кряк-проект-новой-редакции.md']).decode('utf-8')
base_norm = re.sub(r'\s+', ' ', base.replace('**', '').replace('##', '').replace('#', ''))
skip_prefixes = ('2. при редактировании карт использует данные',
                 '7.6. Если кворум',
                 '(с изменениями от 19 и 25 ноября 2026 года)')
ALLOWED_MISS = {'1.2.', '1.3.', '3.2.'}
misses = []
checked = 0
for u in units:
    if u.get('part') != 1 or u['kind'] in ('part-title', 'h', 'title', 'table'):
        continue
    if u['text'].startswith(skip_prefixes):
        continue
    checked += 1
    if re.sub(r'\s+', ' ', u['text'].replace('**', '')) not in base_norm:
        misses.append(u)
print('сверка уставной части с проектом (base): проверено %d, расхождений %d' % (checked, len(misses)))
assert {u['text'].split(' ')[0] for u in misses if u['kind'] in ('clause', 'subclause', 'item')} <= ALLOWED_MISS, \
    [u['text'][:120] for u in misses]
for u in misses:
    print('  ожидаемое расхождение (правка проекта):', u['kind'], '|', u['text'][:90])
assert re.sub(r'\s+', ' ', OLD22) in base_norm

# ------------------------------------------------------------- docx
tmpl = Document('documents/устав-мх-кряк-проект-новой-редакции.docx')
body = tmpl.element.body
for child in list(body):
    if child.tag.endswith('}p'):
        body.remove(child)


def add_par(runs, style='Normal', center=False, li=None, fli=None):
    p = tmpl.add_paragraph(style=style)
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if li is not None:
        p.paragraph_format.left_indent = li
        p.paragraph_format.first_line_indent = fli
    for text, b, size in runs:
        r = p.add_run(text)
        r.bold = b
        r.font.name = 'Roboto'
        if size:
            r.font.size = Pt(size)
    return p


def set_table_borders(table):
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    tblPr = table._tbl.tblPr
    borders = OxmlElement('w:tblBorders')
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        el = OxmlElement('w:' + edge)
        el.set(qn('w:val'), 'single')
        el.set(qn('w:sz'), '4')
        el.set(qn('w:color'), '000000')
        borders.append(el)
    tblPr.append(borders)


def num_split(text):
    return text.split(' ', 1)


for u in units:
    k, t, sz = u['kind'], u['text'], u['size']
    if k == 'part-title':
        add_par([(t, True, 14)], center=True)
    elif k == 'title':
        add_par([(t, True, sz)], center=True)
    elif k == 'h':
        add_par([(t, u['bold'] or None, 13)], style='Heading 3')
    elif k == 'table':
        table = tmpl.add_table(rows=1 + len(u['rows']), cols=4)
        table.autofit = False
        set_table_borders(table)
        data = [u['header']] + u['rows']
        for ri, row in enumerate(data):
            for ci, val in enumerate(row):
                cell = table.rows[ri].cells[ci]
                cell.width = Emu(int(TABLE_COL_W[ci] * 12700))
                p = cell.paragraphs[0]
                r = p.add_run(val)
                r.font.name = 'Roboto'
                r.font.size = Pt(11)
                r.bold = ri == 0 or ci == 0
    elif k == 'clause':
        num, rest = num_split(t)
        add_par([(num, True, sz), (' ' + rest, False, sz)], style='Heading 4')
    elif k == 'subclause':
        num, rest = num_split(t)
        add_par([(num, True, sz), (' ' + rest, False, sz)],
                li=Emu(457200), fli=None)
    elif k in ('bullet', 'obullet'):
        add_par([('%s  ' % u.get('marker', '●'), False, sz), (t, False, sz)],
                li=Emu(457200), fli=Emu(-228600))
    elif k == 'item':
        num, rest = num_split(t)
        if u['x0'] < 80:
            add_par([(num, True, sz), (' ' + rest, False, sz)])
        elif u.get('bold') and u['tx0'] > u['x0'] + 2:
            add_par([(num, True, sz), (' ' + rest, False, sz)],
                    li=Emu(457200), fli=Emu(-228600))
        else:
            add_par([(t, False, sz)], li=Emu(279400), fli=Emu(-279400))
    else:
        add_par([(t, u['bold'] or False, sz)], center=u['centered'])

tmpl.save(OUT_DOCX)
print('docx:', OUT_DOCX)

# ------------------------------------------------------------- pdf
doc = pymupdf.open(SRC)
fonts = {}
marker_font_ok = False
for pno in range(len(doc)):
    for f in doc[pno].get_fonts():
        xref, name = f[0], f[3]
        if name.endswith('Roboto-Regular') and '' not in fonts:
            fonts[''] = doc.extract_font(xref)[3]
        elif name.endswith('Roboto-Bold') and 'B' not in fonts:
            fonts['B'] = doc.extract_font(xref)[3]
        elif 'Arial' in name and 'M' not in fonts:
            fonts['M'] = doc.extract_font(xref)[3]
assert set(fonts) == {'', 'B', 'M'}, fonts.keys()
fr, fb = '/tmp/Roboto-sub-Regular.ttf', '/tmp/Roboto-sub-Bold.ttf'
fm = '/tmp/Marker-sub-Arial.ttf'
open(fr, 'wb').write(fonts[''])
open(fb, 'wb').write(fonts['B'])
open(fm, 'wb').write(fonts['M'])

from fontTools.ttLib import TTFont
cmap = {st: set(TTFont(io.BytesIO(fonts[st])).getBestCmap()) for st in fonts}
marker_glyph = '\u25cf' if 0x25CF in cmap['M'] else None
obullet_glyph = '\u25cb' if 0x25CB in cmap['M'] else None
assert marker_glyph and obullet_glyph


def check_glyphs(text, style):
    missing = {c for c in text if ord(c) > 32 and ord(c) not in cmap[style]}
    assert not missing, 'нет глифов (%s): %r' % (style, missing)


pdf = FPDF(unit='pt', format='A4')
pdf.set_margins(71.2, 50.0, 142)
pdf.set_auto_page_break(True, 142)
pdf.add_font('Roboto', '', fr)
pdf.add_font('Roboto', 'B', fb)
pdf.add_font('Marker', '', fm)
pdf.add_page()
pdf.set_text_color(0, 0, 0)
first_page = True


def md_bold_number(text):
    num, rest = text.split(' ', 1)
    return '**%s** %s' % (num, rest)


for u in units:
    k, t, sz = u['kind'], u['text'], u['size']
    pitch = round(sz * 1.68, 1)
    if k in ('part-title', 'h', 'title', 'line'):
        check_glyphs(t, 'B' if (u['bold'] or k == 'part-title') else '')
    else:
        check_glyphs(t, '')
    if k == 'part-title':
        if first_page:
            pdf.ln(157)
            first_page = False
        else:
            pdf.add_page()
        pdf.set_font('Roboto', 'B', sz)
        pdf.multi_cell(0, pitch, t, align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(10.2)
        continue
    if k == 'h':
        if u.get('page_break'):
            pdf.add_page()
        if u['centered'] and u['bold']:
            pdf.ln(16)
            pdf.set_font('Roboto', 'B', sz)
            pdf.multi_cell(0, 23.8, t, align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.ln(9)
        else:
            pdf.set_font('Roboto', 'B' if u['bold'] else '', sz)
            m = 71.2 if u['x0'] < 80 else u['x0']
            pdf.set_left_margin(m)
            pdf.set_x(m)
            pdf.multi_cell(0, pitch, t, align='J', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
            pdf.set_left_margin(71.2)
            pdf.ln(10.2)
        continue
    if k == 'title':
        pdf.set_font('Roboto', 'B', sz)
        pdf.multi_cell(0, pitch, t, align='C', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(10.2)
        continue
    if k == 'table':
        pdf.ln(6)
        pdf.set_font('Roboto', '', 11)
        with pdf.table(col_widths=TABLE_COL_W, text_align=('CENTER', 'LEFT', 'LEFT', 'LEFT'),
                       line_height=pitch, borders_layout='ALL',
                       headings_style=FontFace(emphasis='')) as tb:
            hr = tb.row()
            for htxt in u['header']:
                hr.cell(htxt)
            for row in u['rows']:
                rr = tb.row()
                for val in row:
                    rr.cell(val)
        pdf.ln(10.2)
        continue
    # обычные блоки
    pdf.set_font('Roboto', 'B' if (k == 'sig' and False) else '', sz)
    text = t
    if k in ('bullet', 'obullet'):
        marker = marker_glyph if u.get('marker', '●') == '●' else obullet_glyph
        diff = u['tx0'] - u['x0']
        if diff >= 2:
            marker_x, marker_w, text_m = u['x0'], diff, u['tx0']
        else:
            marker_x, marker_w, text_m = max(71.2, u['x0'] - 18), 18, u['x0']
        pdf.set_font('Marker', '', sz)
        pdf.set_x(marker_x)
        pdf.cell(marker_w, pitch, marker, new_x=XPos.RIGHT, new_y=YPos.TOP)
        pdf.set_left_margin(text_m)
        pdf.set_font('Roboto', '', sz)
        pdf.multi_cell(0, pitch, text, align='J', new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_left_margin(71.2)
        pdf.ln(10.2)
        continue
    if k in ('clause', 'subclause', 'item') and u.get('bold') \
            and R_NUMSTART.match(t) and len(t.split(' ', 1)) > 1:
        text = md_bold_number(t)
        use_md = True
    else:
        use_md = False
    m = 71.2 if u['x0'] < 80 else u['x0']
    pdf.set_left_margin(m)
    pdf.set_x(m)
    pdf.set_font('Roboto', '', sz)
    pdf.multi_cell(0, pitch, text, align='J', markdown=use_md,
                   new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_left_margin(71.2)
    pdf.ln(10.2)
pdf.output(OUT_PDF)
print('pdf:', OUT_PDF, 'страниц:', pdf.page)

# ------------------------------------------------------------- проверка
def norm(s):
    return re.sub(r'\s+', ' ', s.replace('**', '').replace('#', '').replace('●', '').replace('○', '')
                  .replace('\u200b', '').strip())


full_norm = norm(md_text)
checks = [
    ('новая задача 2', norm(NEW22) in full_norm),
    ('старая задача 2 удалена', 'для внесения правок не используются' not in full_norm),
    ('п. 7.6 добавлен', '7.6. Если кворум, необходимый для формирования Совета Активистов' in full_norm),
    ('7.5 на месте', '7.5. Член Совета Активистов не участвует' in full_norm),
    ('дата изменений', '(с изменениями от 19 и 25 ноября 2026 года)' in full_norm),
    ('устав: 17 разделов', all(s in full_norm for s in SECTIONS_USTAV[:17])),
    ('устав: приложение 1', SECTIONS_USTAV[17] in full_norm),
    ('положение об отделениях', 'Положение об отделениях МХ «КРЯК»' in full_norm),
    ('утверждено отделениями 2024', 'Утверждено Советом Движения 21 ноября 2024 года' in full_norm),
    ('положение о совете активистов', 'Положение о Совете Активистов МХ «КРЯК»' in full_norm),
    ('утверждёно СА 2025 (как в оригинале)', 'Утверждёно Советом Движения 21 ноября 2025 года' in full_norm),
    ('регламент выборов', 'Регламент проведения выборов Президента МХ «КРЯК»' in full_norm),
    ('утверждён регламент 2026', 'Утверждён Советом Движения 6 июня 2026 года' in full_norm),
    ('форма заявления', 'ФОРМА ЗАЯВЛЕНИЯ О СОГЛАСИИ БАЛЛОТИРОВАТЬСЯ' in full_norm),
    ('форма протокола', 'ФОРМА ПРОТОКОЛА ИЗБИРАТЕЛЬНОЙ КОМИССИИ ОБ ИТОГАХ ГОЛОСОВАНИЯ' in full_norm),
    ('таблица протокола', '| №п/п | Фамилия, имя, отчество кандидата |' in full_norm),
    ('подписи', 'Подписи членов Избирательной комиссии:' in full_norm),
]
ok_all = True
for name, ok in checks:
    print('%s %s' % ('OK ' if ok else 'FAIL', name))
    ok_all = ok_all and ok
assert ok_all

pd2 = pymupdf.open(OUT_PDF)
pdf_text = norm(' '.join(pd2[p].get_text() for p in range(len(pd2))))
pdf_bad = [u['text'][:100] for u in units if u['kind'] != 'table' and norm(u['text']) not in pdf_text]
print('pdf: юнитов не найдено %d из %d' % (len(pdf_bad), len(units) - 1))
for t in pdf_bad[:20]:
    print('  PDF MISS:', t)

dx = Document(OUT_DOCX)
dx_parts = [p.text for p in dx.paragraphs]
for tb in dx.tables:
    for row in tb.rows:
        dx_parts.append(' | '.join(c.text for c in row.cells))
dx_text = norm(' '.join(dx_parts))
dx_bad = [u['text'][:100] for u in units if u['kind'] != 'table' and norm(u['text']) not in dx_text]
print('docx: юнитов не найдено %d из %d' % (len(dx_bad), len(units) - 1))
for t in dx_bad[:20]:
    print('  DOCX MISS:', t)
print('docx параграфов:', len(dx.paragraphs), '| таблиц:', len(dx.tables))
print('ВСЕ ПРОВЕРКИ ЗАВЕРШЕНЫ')
