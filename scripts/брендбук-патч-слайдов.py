#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Патч слайдов брендбука МХ «КРЯК» (правки по заданию, 2027).

* page-05, 06, 08, 09: «графического знака холдинга» → «графического знака движения»
  (пиксельная перерисовка строки; заодно на page-06 исправлено слитное
  «графическогознака» → «графического знака»);
* page-12: «сайтах холдинга и его подразделений» → «сайтах движения и его подразделений»;
* page-07: добавлена плашка «другие варианты — по согласованию с руководством движения»;
* page-04: полностью перегенерирован → «Охранное поле основного логотипа»
  (вместо прежнего слайда «Знак подразделения и дополнительная палитра»);
* page-19: полностью перегенерирован → «Недопустимое использование основного логотипа»
  (варианты нарушений собираются из assets/documents/new_logo_kryak.png);
* page-22: новый слайд «Примеры документов» — шаблоны благодарственного письма
  и сертификата (файлы в /tmp/arena-coding-uploads на момент генерации;
  постоянные копии не хранятся в репо).

Повторный запуск безопасен: замена текста ищет СТАРУЮ строку и, не найдя её,
пропускает (после успешного патча «холдинга» на слайдах нет).
Осторожно: page-04/19/22 перегенерируются безусловно.

Запуск:  python3 scripts/брендбук-патч-слайдов.py
Зависимости: pip install --break-system-packages pillow fonttools brotli
Выход:   assets/brandbook/pages/page-04…07, 12, 19, 22.webp + контрольный
         лист /tmp/брендбук-патч-лист.png
"""
import importlib.util
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "assets", "brandbook", "pages")

_spec = importlib.util.spec_from_file_location(
    "лист_наклеек", os.path.join(ROOT, "scripts", "лист-наклеек.py")
)
sh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sh)
sh._d = ImageDraw.Draw(Image.new("RGB", (8, 8)))  # для sh._width (textlength)

BG = (142, 126, 214)          # фон тёмных слайдов
WHITE = (255, 255, 255)
SOFT = (238, 234, 253)
BLACK = (0, 0, 0)
INK = (18, 17, 26)            # #12111a — тёмный текст на белой плашке
RED = (226, 84, 74)
W, H = 1440, 810

LOGO = Image.open(os.path.join(ROOT, "assets", "documents", "new_logo_kryak.png")).convert("RGBA")

LETTER_SRC = "/tmp/arena-coding-uploads/Благодарственное письмо КРЯК.png"
CERT_SRC = "/tmp/arena-coding-uploads/Сертификат_КРЯК_шаблон.png"

DESC = set("рдоуфцщ")  # строчные с нижним выносом (Montserrat)


def page_path(n):
    return os.path.join(PAGES, "page-%02d.webp" % n)


def open_page(n):
    return Image.open(page_path(n)).convert("RGB")


def save_page(n, im):
    im.save(page_path(n), "WEBP", quality=90)
    print("сохранено: %s" % page_path(n))


def sample_bg(im, x, y):
    return im.getpixel((x, y))[:3]


def find_rows(im, x0, x1, y0, y1, bg, thr=30, gap=1):
    """Строки текста в зоне: проекция «непохожести на фон» по y."""
    px = im.load()
    rows = []
    run = None
    for y in range(y0, y1):
        cnt = 0
        xs = []
        for x in range(x0, x1):
            p = px[x, y][:3]
            if abs(p[0] - bg[0]) + abs(p[1] - bg[1]) + abs(p[2] - bg[2]) > thr:
                cnt += 1
                xs.append(x)
        if cnt:
            if run is None:
                run = [y, y, xs[0], xs[-1]]
            else:
                run[1] = y
                run[2] = min(run[2], xs[0])
                run[3] = max(run[3], xs[-1])
        else:
            if run is not None and y - run[1] > gap:
                rows.append(tuple(run))
                run = None
    if run is not None:
        rows.append(tuple(run))
    return rows  # (y_top, y_bottom, x_left, x_right)


def fit_size(old_text, old_width, weight=400):
    """Кегль, при котором ширина старой строки совпадает с измеренной."""
    best, best_err = 20, 1e9
    s = 10.0
    while s <= 60:
        err = abs(sh._width(old_text, weight, s) - old_width)
        if err < best_err:
            best_err, best = err, s
        s += 0.5
    return round(best * 2) / 2  # до 0.5


def baseline_of(text, size, y_bottom):
    return y_bottom - (0.22 * size if any(c in DESC for c in text.lower()) else 0.03 * size)


def replace_line(n, zone, old_text, new_text, pad=(6, 3, 6, 1), label=""):
    """Перерисовать одну строку абзаца: стереть старую, нарисовать новую."""
    im = open_page(n)
    x0, x1, y0, y1 = zone
    bg = sample_bg(im, max(x0 - 40, 2), (y0 + y1) // 2)
    rows = find_rows(im, x0, x1, y0, y1, bg)
    if not rows:
        print("!! %02d %s: строка не найдена — пропуск" % (n, label))
        return False
    r = rows[0]
    old_w = r[3] - r[2]
    size = fit_size(old_text, old_w)
    color = BLACK if sum(bg) > 600 else WHITE
    d = ImageDraw.Draw(im)
    # стирание (по pad_bottom=1 на page-12 близко линия — не задеть)
    d.rectangle([r[2] - pad[0], r[1] - pad[1], r[3] + pad[2], r[1] + pad[3]], fill=bg)
    # на всякий случай стереть и верх строки (бывают выскоки выше y_top)
    d.rectangle([r[2] - pad[0], r[0] - pad[1], r[3] + pad[2], r[1] + pad[3]], fill=bg)
    sh._d = d
    yb = baseline_of(old_text, size, r[1])
    sh._text(r[2], yb, new_text, 400, size, color)
    save_page(n, im)
    print("   %02d %s: size=%s bbox=%s «%s»" % (n, label, size, (r[0], r[1], r[2], r[3]), new_text[:46]))
    return True


def replace_paragraph_line(n, zone, all_old_lines, target_idx, new_text,
                           fit_idx=None, erase_x=None, pad=(6, 2, 6, 3)):
    """Заменить строку абзаца, сохранив общий кегль (подбор по всем строкам).

    fit_idx — какие строки использовать для подбора кегля (по умолчанию все);
    erase_x — границы стирания по x (по умолчанию bbox строки + pad);
    нужен, когда справа от строки есть чужой элемент (линия на page-12).
    """
    im = open_page(n)
    x0, x1, y0, y1 = zone
    bg = sample_bg(im, max(x0 - 40, 2), (y0 + y1) // 2)
    rows = find_rows(im, x0, x1, y0, y1, bg)
    if len(rows) != len(all_old_lines):
        print("!! %02d: строк %d, ожидалось %d — пропуск" % (n, len(rows), len(all_old_lines)))
        return False
    if fit_idx is None:
        fit_idx = list(range(len(rows)))
    # общий кегль: минимизируем невязку ширин выбранных старых строк
    best, best_err, s = 20, 1e9, 10.0
    while s <= 60:
        err = sum(abs(sh._width(all_old_lines[i], 400, s) - (rows[i][3] - rows[i][2]))
                  for i in fit_idx)
        if err < best_err:
            best_err, best = err, s
        s += 0.5
    size = round(best * 2) / 2
    r = rows[target_idx]
    color = BLACK if sum(bg) > 600 else WHITE
    d = ImageDraw.Draw(im)
    ex0 = (erase_x[0] if erase_x else r[2] - pad[0])
    ex1 = (erase_x[1] if erase_x else r[3] + pad[2])
    d.rectangle([ex0, r[0] - pad[1], ex1, r[1] + pad[3]], fill=bg)
    sh._d = d
    yb = baseline_of(all_old_lines[target_idx], size, r[1])
    sh._text(r[2], yb, new_text, 400, size, color)
    save_page(n, im)
    print("   %02d: size=%s строка %d «%s»" % (n, size, target_idx + 1, new_text[:50]))
    return True


def page7_note():
    im = open_page(7)
    d = ImageDraw.Draw(im)
    sh._d = d
    l1 = "Могут использоваться и другие варианты, но каждый"
    l2 = "из них нужно обговаривать с руководством движения."
    size = 26
    w = max(sh._width(l1, 400, size), sh._width(l2, 400, size))
    pad_x, pad_y, step = 30, 22, 42
    bw = w + 2 * pad_x
    bh = pad_y + step + size + pad_y - 8
    bx = round(720 - bw / 2)
    by = 655
    d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=16, fill=WHITE,
                        outline=BG, width=2)
    yb1 = by + pad_y + size * 0.78
    sh._text(720 - sh._width(l1, 400, size) / 2, yb1, l1, 400, size, INK)
    sh._text(720 - sh._width(l2, 400, size) / 2, yb1 + step, l2, 400, size, INK)
    save_page(7, im)
    print("   07: плашка %sx%s at (%s, %s)" % (round(bw), round(bh), bx, by))


def guard_lines(d, lx, ly, lw, lh, half, arm, color, label_size=26):
    """Угловые скобки охранного поля + подписи a/2 (как на слайде 18)."""
    x0, y0 = lx - half, ly - half
    x1, y1 = lx + lw + half, ly + lh + half
    for cx, cy, dx, dy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.line([(cx, cy), (cx + dx * arm, cy)], fill=color, width=4)
        d.line([(cx, cy), (cx, cy + dy * arm)], fill=color, width=4)
    sh._d = d
    sh._text(x0 + 6, y0 - 14, "a/2", 400, label_size, color)
    sh._text(x1 - 52, y1 + 34, "a/2", 400, label_size, color)
    d.line([(lx + lw, ly + lh // 2), (x1, ly + lh // 2)], fill=color, width=3)


def page4():
    """Новый слайд 4: охранное поле основного логотипа (белый фон)."""
    im = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(im)
    sh._d = d
    sh._text(40, 76, "Охранное поле основного логотипа", 700, 52, BLACK)
    paras = [
        ["Охранное поле — пространство вокруг логотипа, свободное",
         "от других изображений, текста и элементов оформления."],
        ["Минимальное охранное поле — половина ширины знака (a/2)",
         "с каждой стороны. Расстояние между знаком и текстовым",
         "элементом — по правилам размещения на следующих слайдах."],
    ]
    y = 210
    for p in paras:
        for ln in p:
            sh._text(40, y, ln, 400, 28, BLACK)
            y += 44
        y += 22
    logo = LOGO.resize((260, round(260 * LOGO.height / LOGO.width)), Image.LANCZOS)
    lx, ly = 1048, 280
    im.paste(logo, (lx, ly), logo)
    guard_lines(d, lx, ly, logo.width, logo.height, 110, 54, BLACK)
    sh._text(40, 790, "© МХ «КРЯК», 2027", 700, 22, BLACK)
    save_page(4, im)


def page19():
    """Новый слайд 19: недопустимое использование основного логотипа."""
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    sh._d = d
    sh._text(40, 76, "Недопустимое использование основного логотипа", 700, 48, WHITE)
    sh._text(40, 148, "Запрещено любое изменение формы, цветов и пропорций логотипа.", 400, 28, WHITE)

    base = LOGO.resize((220, round(220 * LOGO.height / LOGO.width)), Image.LANCZOS)
    alpha = base.getchannel("A")
    gray = ImageOps_grayscale(base.convert("RGB")).convert("RGBA")
    gray.putalpha(alpha)
    inverted = ImageOps_invert(base.convert("RGB")).convert("RGBA")
    inverted.putalpha(alpha)
    stretched = base.resize((150, 220), Image.LANCZOS)
    recolored = ImageOps_colorize(ImageOps_grayscale(base.convert("RGB")), black=(120, 30, 30), white=(255, 230, 210)).convert("RGBA")
    recolored.putalpha(alpha)
    rotated = base.rotate(35, expand=True, resample=Image.BICUBIC)

    busy = Image.new("RGBA", (220, 220))
    bd = ImageDraw.Draw(busy)
    for ty in range(0, 220, 55):
        for tx in range(0, 220, 55):
            c = (240, 170, 40) if (tx // 55 + ty // 55) % 2 else (40, 160, 90)
            bd.rectangle([tx, ty, tx + 55, ty + 55], fill=c + (255,))
    lb = base.resize((170, round(170 * base.height / base.width)), Image.LANCZOS)
    busy.alpha_composite(lb, (25, (220 - lb.height) // 2))

    variants = [
        (gray, "обесцвечивание"),
        (inverted, "инверсия"),
        (stretched, "растяжение"),
        (recolored, "перекраска"),
        (busy, "пёстрый фон"),
        (rotated, "наклон"),
    ]
    x = 60
    for v, cap in variants:
        tile = Image.new("RGBA", (220, 220), WHITE + (255,))
        vv = v if v.size[1] <= 200 else v.resize((round(200 * v.width / v.height), 200), Image.LANCZOS)
        tile.alpha_composite(vv, ((220 - vv.width) // 2, (220 - vv.height) // 2))
        im.paste(tile, (x, 210))
        d.line([(x + 14, 224), (x + 206, 416)], fill=RED, width=10)
        d.line([(x + 206, 224), (x + 14, 416)], fill=RED, width=10)
        cw = sh._width(cap, 400, 26)
        sh._text(x + (220 - cw) / 2, 462, cap, 400, 26, WHITE)
        x += 226

    sh._text(40, 560, "Правильно: оригинальная цветная версия логотипа на нейтральном", 400, 30, WHITE)
    sh._text(40, 606, "или фирменном фиолетовом фоне, без эффектов и трансформаций.", 400, 30, WHITE)
    ok = LOGO.resize((150, round(150 * LOGO.height / LOGO.width)), Image.LANCZOS)
    tile = Image.new("RGBA", (170, 170), WHITE + (255,))
    tile.alpha_composite(ok, (10, 10))
    im.paste(tile, (1150, 520))
    sh._text(1180, 720, "верно ✓", 400, 26, WHITE)
    sh._text(40, 790, "© МХ «КРЯК», 2027", 400, 22, SOFT)
    save_page(19, im)


def page22():
    """Новый слайд 22: примеры документов (шаблоны письма и сертификата)."""
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    sh._d = d
    sh._text(40, 76, "Примеры документов", 700, 52, WHITE)
    sh._text(40, 148, "Шаблоны благодарственного письма и сертификата движения.", 400, 28, WHITE)

    letter = Image.open(LETTER_SRC).convert("RGB")
    lh = 460
    letter = letter.resize((round(lh * letter.width / letter.height), lh), Image.LANCZOS)
    lx = 300
    im.paste(letter, (lx, 180))

    cert = Image.open(CERT_SRC).convert("RGB")
    cw = 560
    cert = cert.resize((cw, round(cw * cert.height / cert.width)), Image.LANCZOS)
    cx = 800
    im.paste(cert, (cx, 180 + (lh - cert.height) // 2))

    cap_y = 180 + lh + 34
    sh._text(lx + letter.width / 2 - sh._width("Благодарственное письмо", 700, 28) / 2, cap_y,
             "Благодарственное письмо", 700, 28, WHITE)
    sh._text(cx + cw / 2 - sh._width("Сертификат", 700, 28) / 2, cap_y, "Сертификат", 700, 28, WHITE)
    sh._text(40, 790, "© МХ «КРЯК», 2027", 400, 22, SOFT)
    save_page(22, im)


# обёртки на случай, если в модуле лист-наклеек нет ImageOps
def ImageOps_grayscale(img):
    from PIL import ImageOps
    return ImageOps.grayscale(img)


def ImageOps_invert(img):
    from PIL import ImageOps
    return ImageOps.invert(img)


def ImageOps_colorize(img, black, white):
    from PIL import ImageOps
    return ImageOps.colorize(img, black, white)


def contact_sheet(pages):
    from PIL import ImageDraw as ID
    thumbs = []
    for n in pages:
        im = Image.open(page_path(n)).convert("RGB").resize((480, 270))
        thumbs.append((n, im))
    cols = 3
    rows = (len(thumbs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 480, rows * (270 + 22)), WHITE)
    dr = ID.Draw(sheet)
    for k, (n, t) in enumerate(thumbs):
        x, y = (k % cols) * 480, (k // cols) * (270 + 22)
        sheet.paste(t, (x, y))
        dr.rectangle([x, y + 270, x + 480, y + 292], fill=WHITE)
        dr.text((x + 5, y + 274), "слайд %02d" % n, fill=(200, 0, 0))
    sheet.save("/tmp/брендбук-патч-лист.png")
    print("контрольный лист: /tmp/брендбук-патч-лист.png")


def main():
    # 1) текстовые замены (идемпотентно)
    replace_paragraph_line(
        5, (340, 1140, 55, 180),
        ["При горизонтальном размещении графического знака холдинга",
         "или его структурного подразделения вместе с текстовым",
         "элементом следует руководствоваться данным правилом:"],
        0, "При горизонтальном размещении графического знака движения")
    replace_paragraph_line(
        6, (340, 1150, 55, 180),
        ["При вертикальном размещении графическогознака холдинга или",
         "его структурного подразделения вместе с текстовым элементом",
         "следует руководствоваться данным правилом:"],
        0, "При вертикальном размещении графического знака движения или")
    replace_paragraph_line(
        8, (350, 1170, 70, 215),
        ["При размещении графического знака холдинга без текстового",
         "элемента (и/или дескриптора) рядом с графическим знаком",
         "структурногоподразделения (и/или партнёра) следует",
         "руководствоваться данным правилом:"],
        0, "При размещении графического знака движения без текстового")
    replace_paragraph_line(
        9, (350, 1170, 35, 200),
        ["При размещении графического знака холдинга с текстовым",
         "элементом (без дескриптора) рядом с графическим знаком",
         "структурногоподразделения (и/или партнёра) следует",
         "руководствоваться данным правилом:"],
        0, "При размещении графического знака движения с текстовым")
    # page-12: справа от абзаца белые линии-выноски — кегль подбираем по
    # строкам 1, 2, 4, 5 (коротким), стирание строки 3 ограничиваем x=712
    replace_paragraph_line(
        12, (100, 670, 495, 695),
        ["Используется для размещения текстовой",
         "информации на веб-ресурсах (официальных",
         "сайтах холдинга и его подразделений), а также в",
         "презентациях (если иное не оговорено",
         "организаторами внешних мероприятий)"],
        2, "сайтах движения и его подразделений), а также в",
        fit_idx=[0, 1, 3, 4], erase_x=(112, 712))
    # 2) плашка на слайде 7
    page7_note()
    # 3) перегенерация слайдов 4 и 19, новый слайд 22
    page4()
    page19()
    if os.path.exists(LETTER_SRC) and os.path.exists(CERT_SRC):
        page22()
    else:
        print("!! 22: исходники шаблонов не найдены — слайд не создан")
    contact_sheet([4, 5, 6, 7, 8, 9, 12, 19, 22])


if __name__ == "__main__":
    main()
