#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генератор листа A4 со всеми заполненными инвентарными наклейками.

Позиции берутся из списка DATA ниже: каждая запись — одна наклейка.
Для многотиражных позиций создаётся отдельная запись на каждый экземпляр
со своим инвентарным кодом; code=None → пунктирная линия под ручное
заполнение. Сетка 2 колонки, размер наклейки 96×27 мм.

Запуск:  python3 scripts/лист-наклеек.py
Зависимости: pip install --break-system-packages pillow fonttools brotli zxing-cpp
Выход:  documents/qr-коды/наклейки-а4-Т001-Т015.pdf
"""
import os
import tempfile

from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PDF = os.path.join(ROOT, "documents", "qr-коды", "наклейки-а4-Т001-Т015.pdf")

# ── данные наклеек: одна запись = один экземпляр ─────────────────────────
# (инв. №, производитель или None, наименование, подпись поля, код или None)
DATA = [
    ("Т-001", "Kyocera", "Лазерный монохромный принтер «Kyocera ECOSYS P2040dn KX»", "Серийный №", "VCY8142968"),
    ("Т-002", "Epson", "Сканер «Epson Perfection 39V II» планшетный А4", "Серийный №", "XC24012998"),
    ("Т-003", "Roborock", "Робот-пылесос Xiaomi Mi Vacuum Cleaner 1S (SDJQR03RR)", "Серийный №", "2202900299069"),
    ("Т-004", None, "Модуль индикатора TM1638 LED&KEY (8 цифр + кнопки)", "Инв. код", "TM1638-0001"),
    ("Т-005", "Wireless-Tag", "Отладочная плата WT9932P4-TINY-1V2 (ESP32-P4)", "Инв. код", "WT9932P4-TN-1V2-0001"),
    ("Т-006", "GUITION", "Отладочная плата ESP32P4-M3", "Инв. код", "JS-ESP32P4-M3-0001"),
    ("Т-007", "Espressif", "Модуль ESP32-WROOM-32D", "Инв. код", "ESP32-WM-32D-0001"),
    ("Т-007", "Espressif", "Модуль ESP32-WROOM-32D", "Инв. код", "ESP32-WM-32D-0002"),
    ("Т-008", None, "Плата расширения ESP32 30P", "Инв. код", "ESP32 Exp. board 0001"),
    ("Т-009", "Waveshare", "Отладочная плата ESP32-P4-WiFi6 (ESP32-P4 + ESP32-C6-MINI-1)", "Инв. код", "ESP32-P4-WF-0001"),
    ("Т-010", "Espressif", "Модуль ESP32-S3-N16R8", "Инв. код", "ESP32-S3-0001"),
    ("Т-010", "Espressif", "Модуль ESP32-S3-N16R8", "Инв. код", "ESP32-S3-0002"),
    ("Т-011", "Espressif", "Модуль ESP32-WROOM-32", "Инв. код", "ESP32-WM-32-0001"),
    ("Т-012", None, "Дисплей ST7789P3 284x76 px", "Инв. код", "ST7789-0001"),
    ("Т-012", None, "Дисплей ST7789P3 284x76 px", "Инв. код", "ST7789-0002"),
    ("Т-013", None, "Дисплей ST7789V 1.14\" (RGB) 135x240 IPS", "Инв. код", "ST7789-0003"),
    ("Т-013", None, "Дисплей ST7789V 1.14\" (RGB) 135x240 IPS", "Инв. код", "ST7789-0004"),
    ("Т-014", None, "Модуль часов реального времени DS3231", "Инв. код", "DS3231-0001"),
    ("Т-015", "Dreame", "Робот-пылесос Xiaomi Mijia Robot Vacuum-Mop 2 (C102CN)", "Серийный №", "48889/BFACWF3ZD01748"),
]
QR_URL = "https://www.yacluster-kryak.ru/реестр-имущества"

# ── шрифты: конвертация woff2 → ttf во временный каталог ─────────────────
FONT_DIR = tempfile.mkdtemp(prefix="kryak-fonts-")
for w in (400, 700):
    for part in ("cyrillic", "latin"):
        src = os.path.join(ROOT, "assets", "fonts", f"montserrat-{part}-{w}.woff2")
        tt = TTFont(src)
        tt.flavor = None
        tt.save(os.path.join(FONT_DIR, f"montserrat-{part}-{w}.ttf"))


def _cmap(path):
    return set(TTFont(path).getBestCmap().keys())


CMAPS = {
    "cyr400": _cmap(os.path.join(FONT_DIR, "montserrat-cyrillic-400.ttf")),
    "cyr700": _cmap(os.path.join(FONT_DIR, "montserrat-cyrillic-700.ttf")),
    "lat400": _cmap(os.path.join(FONT_DIR, "montserrat-latin-400.ttf")),
    "lat700": _cmap(os.path.join(FONT_DIR, "montserrat-latin-700.ttf")),
}

_CACHE = {}


def _fonts(weight, size):
    key = (weight, size)
    if key not in _CACHE:
        _CACHE[key] = [
            (
                CMAPS[f"cyr{weight}"],
                ImageFont.truetype(os.path.join(FONT_DIR, f"montserrat-cyrillic-{weight}.ttf"), size),
            ),
            (
                CMAPS[f"lat{weight}"],
                ImageFont.truetype(os.path.join(FONT_DIR, f"montserrat-latin-{weight}.ttf"), size),
            ),
            (None, ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)),
        ]
    return _CACHE[key]


INK = (48, 45, 59)
MUTED = (108, 102, 120)
PURPLE = (114, 96, 194)
BORDER = (186, 179, 212)
LINE = (216, 211, 232)
DOT = (150, 143, 175)
W, H = 1160, 320  # 96 × 27 мм при печати на A4 300 dpi (2 колонки × 10 рядов)

_d = None  # активный ImageDraw


def _pick(weight, size, ch):
    if not ch.strip():
        return _fonts(weight, size)[1][1]
    for cm, f in _fonts(weight, size):
        if cm is not None and ord(ch) in cm:
            return f
        if cm is None:
            return f
    return _fonts(weight, size)[2][1]


def _text(x, y_baseline, s, weight, size, color):
    for ch in s:
        f = _pick(weight, size, ch)
        _d.text((x, y_baseline), ch, font=f, fill=color, anchor="ls")
        x += _d.textlength(ch, font=f)
    return x


def _width(s, weight, size):
    return sum(_d.textlength(ch, font=_pick(weight, size, ch)) for ch in s)


def _fit(s, weight, start, maxw):
    size = start
    while size > 16 and _width(s, weight, size) > maxw:
        size -= 2
    return size


def _wrap(name, size, maxw):
    words = name.split()
    lines, cur = [], ""
    for w_ in words:
        cand = (cur + " " + w_).strip()
        if _width(cand, 400, size) <= maxw:
            cur = cand
        else:
            if cur:
                lines.append(cur)
            cur = w_
    lines.append(cur)
    return lines


LOGO = Image.open(os.path.join(ROOT, "assets", "documents", "new_logo_kryak.png"))
LOGO = LOGO.convert("RGBA").resize((52, 52), Image.LANCZOS)
QR = Image.open(os.path.join(ROOT, "documents", "qr-коды", "qr-реестр-имущества.png"))
QR = QR.resize((240, 240), Image.NEAREST)

X0, X1 = 268, 1146
COLM = 700


def sticker(inv, mfr=None, name=None, serial=None, serial_label="Серийный № / артикул"):
    img = Image.new("RGB", (W, H), "white")
    global _d
    _d = ImageDraw.Draw(img)
    _d.rounded_rectangle([3, 3, W - 3, H - 3], radius=20, outline=BORDER, width=3)
    img.paste(LOGO, (16, 6), LOGO)
    _text(80, 40, "МХ «КРЯК»", 700, 38, INK)
    t = "Инвентарная наклейка"
    ts = _fit(t, 400, 26, 320)
    _text(W - 14 - _width(t, 400, ts), 36, t, 400, ts, MUTED)
    _d.line([(16, 52), (W - 16, 52)], fill=LINE, width=2)
    img.paste(QR, (14, 62))
    # ряд 1: инвентарный номер + производитель
    x_num = _text(X0, 94, "Инв. №", 400, 30, MUTED)
    isz = _fit(inv, 700, 54, COLM - 24 - x_num)
    _text(x_num + 12, 98, inv, 700, isz, INK)
    _text(COLM, 94, "Производитель", 400, 26, MUTED)
    if mfr:
        msz = _fit(mfr, 400, 36, X1 - (COLM + 12))
        _text(COLM + 12, 132, mfr, 400, msz, INK)
    else:
        _d.line([(COLM, 138), (X1, 138)], fill=DOT, width=2)
    # ряд 2: наименование (до двух строк)
    _text(X0, 164, "Наименование", 400, 26, MUTED)
    if name:
        size = 32
        while size > 16:
            lines = _wrap(name, size, X1 - X0)
            if len(lines) <= 2:
                break
            size -= 2
        _text(X0, 200, lines[0], 400, size, INK)
        if len(lines) > 1:
            _text(X0, 200 + size + 8, lines[1], 400, size, INK)
    else:
        _d.line([(X0, 204), (X1, 204)], fill=DOT, width=2)
        _d.line([(X0, 244), (X1, 244)], fill=DOT, width=2)
    # ряд 3: серийный № / артикул + домен
    dom = "www.yacluster-kryak.ru"
    dw = _width(dom, 700, 30)
    _text(X1 - dw, 278, dom, 700, 30, PURPLE)
    if serial:
        sl = _text(X0, 282, serial_label, 400, 26, MUTED)
        ssz = _fit(serial, 700, 44, (X1 - dw - 20) - sl - 16)
        _text(sl + 12, 286, serial, 700, ssz, INK)
    else:
        sl0 = _text(X0, 282, serial_label, 400, 26, MUTED)
        _d.line([(sl0 + 24, 288), (X1 - dw - 20, 288)], fill=DOT, width=2)
    return img


def main():
    stickers = []
    for inv, mfr, name, slabel, code in DATA:
        stickers.append(sticker(inv, mfr, name, code, slabel))

    sheet = Image.new("RGB", (2480, 3508), "white")  # A4 300 dpi
    xs = [60, 1260]
    y0, step = 100, 332
    for k, st in enumerate(stickers):
        sheet.paste(st, (xs[k % 2], y0 + (k // 2) * step))
    sheet.save(OUT_PDF, resolution=300)
    print(f"лист сохранён: {OUT_PDF} ({len(stickers)} наклеек)")

    # контроль: QR читается в масштабе печати
    from zxingcpp import read_barcodes

    r = read_barcodes(sheet)
    ok = r and r[0].text == QR_URL
    print(("QR OK: " + r[0].text) if ok else "QR FAIL")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
