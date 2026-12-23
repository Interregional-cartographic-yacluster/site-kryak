#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генератор конвертов A5 для хранения плат и модулей «КосмоКРЯК».

Один конверт = одна запись DATA компонентных позиций (Т-004…Т-014) из
scripts/лист-наклеек.py. Конверт печатается на A4 (альбомная ориентация):
две карточки A5 (148,5×210 мм, 300 dpi) на листе, линия реза — по середине
листа. На карточке: знак «КосмоКРЯК», надпись «МХ «КРЯК»», наименование,
инвентарный №/код и QR-код на карточку предмета в реестре имущества.

Запуск:  python3 scripts/конверты-плат.py
Зависимости: pip install --break-system-packages pillow fonttools brotli qrcode zxing-cpp
Выход:  documents/qr-коды/конверты-плат-А5.pdf
"""
import importlib.util
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PDF = os.path.join(ROOT, "documents", "qr-коды", "конверты-плат-А5.pdf")

# ── переиспользуем DATA и типографику генератора наклеек ──────────────────
_spec = importlib.util.spec_from_file_location(
    "лист_наклеек", os.path.join(ROOT, "scripts", "лист-наклеек.py")
)
sh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sh)

COMPONENTS = [d for d in sh.DATA if "Т-004" <= d[0] <= "Т-014"]
BASE_URL = sh.QR_URL

LOGO = Image.open(os.path.join(ROOT, "assets", "images", "космокряк-знак.png")).convert("RGBA")

# ── геометрия: карточка A5 148,5×210 мм при 300 dpi ────────────────────────
DPI = 300
MM = DPI / 25.4
W, H = round(148.5 * MM), round(210 * MM)          # 1754 × 2480 px
QR_SIZE = 430
LOGO_W = 620

INK, MUTED, PURPLE = sh.INK, sh.MUTED, sh.PURPLE
LINE, BORDER = sh.LINE, sh.BORDER


def _qr(url):
    import qrcode

    q = qrcode.QRCode(border=2, box_size=12, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(url)
    q.make(fit=True)
    img = q.make_image(fill_color="black", back_color="white").convert("RGB")
    return img.resize((QR_SIZE, QR_SIZE), Image.NEAREST)


def envelope(inv, mfr, name, code):
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    sh._d = d  # хелперы листа-наклеек рисуют в активный ImageDraw
    d.rounded_rectangle([10, 10, W - 10, H - 10], radius=60, outline=BORDER, width=6)

    # знак «КосмоКРЯК»
    lw = LOGO_W
    lh = round(lw * LOGO.height / LOGO.width)
    logo = LOGO.resize((lw, lh), Image.LANCZOS)
    img.paste(logo, ((W - lw) // 2, 95), logo)

    # надпись «МХ «КРЯК»»
    org = "МХ «КРЯК»"
    y = 95 + lh + 78
    sh._text((W - sh._width(org, 700, 96)) / 2, y, org, 700, 96, PURPLE)
    d.line([(230, y + 46), (W - 230, y + 46)], fill=LINE, width=3)

    # наименование
    label = "Наименование"
    y += 108
    sh._text((W - sh._width(label, 400, 44)) / 2, y, label, 400, 44, MUTED)
    y += 66
    size = 64
    lines = sh._wrap(name, size, W - 380)
    while len(lines) > 4 and size > 40:
        size -= 4
        lines = sh._wrap(name, size, W - 380)
    for ln in lines:
        sh._text((W - sh._width(ln, 700, size)) / 2, y, ln, 700, size, INK)
        y += size + 18

    # инвентарный № и код
    y = max(y + 70, 1350)
    label = "Инв. №"
    sh._text((W - sh._width(label, 400, 44)) / 2, y, label, 400, 44, MUTED)
    y += 118
    sh._text((W - sh._width(inv, 700, 130)) / 2, y, inv, 700, 130, INK)
    y += 96
    label = "Инвентарный код"
    sh._text((W - sh._width(label, 400, 44)) / 2, y, label, 400, 44, MUTED)
    y += 78
    if code:
        csz = sh._fit(code, 700, 62, W - 320)
        sh._text((W - sh._width(code, 700, csz)) / 2, y, code, 700, csz, INK)
    else:
        d.line([(400, y), (W - 400, y)], fill=sh.DOT, width=3)

    # QR-код на карточку предмета в реестре
    y = max(y + 46, 1780)
    img.paste(_qr(f"{BASE_URL}#{inv.lower()}"), ((W - QR_SIZE) // 2, y))
    y += QR_SIZE + 34
    cap = "Реестр имущества · www.yacluster-kryak.ru"
    sh._text((W - sh._width(cap, 400, 40)) / 2, y, cap, 400, 40, MUTED)
    return img


def main():
    cards = [envelope(row[0], row[1], row[2], row[4]) for row in COMPONENTS]

    sheets = []
    for i in range(0, len(cards), 2):
        sheet = Image.new("RGB", (3508, 2480), "white")  # A4 300 dpi, альбомная
        sheet.paste(cards[i], (0, 0))
        if i + 1 < len(cards):
            sheet.paste(cards[i + 1], (1754, 0))
        sheets.append(sheet)
    sheets[0].save(OUT_PDF, resolution=DPI, save_all=True, append_images=sheets[1:])
    print(f"лист сохранён: {OUT_PDF} ({len(cards)} конвертов на {len(sheets)} листах A4)")

    # контроль: каждый QR читается и ведёт на свою карточку реестра
    from collections import Counter

    from zxingcpp import read_barcodes

    expected = Counter(f"{BASE_URL}#{row[0].lower()}" for row in COMPONENTS)
    got = Counter()
    for sheet in sheets:
        for r in read_barcodes(sheet):
            got[r.text] += 1
    if got != expected:
        print("QR FAIL:", got, "!=", expected)
        raise SystemExit(1)
    print(f"QR OK: {sum(got.values())} кодов, все ведут на карточки Т-004…Т-014")

    # превью первой карточки (ASCII-путь, для просмотра)
    prev = os.path.join("/tmp", "envelope-preview.png")
    cards[0].resize((W // 2, H // 2), Image.LANCZOS).save(prev)
    print("превью:", prev)


if __name__ == "__main__":
    main()
