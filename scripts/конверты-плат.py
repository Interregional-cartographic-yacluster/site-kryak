#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генератор развёрток конвертов для плат и модулей «КосмоКРЯК».

Горизонтальный конверт (карман 100×64 мм): развёртка печатается на листе
А4 альбомной ориентации, одна развёртка на лист, 300 dpi. Сплошные линии —
рез, пунктирные — сгиб. Боковые створки 7,5 мм; верхний клапан 14 мм
(без логотипа); нижний клапан 7,5 мм — по высоте равен боковым створкам.
На лицевой стороне: знак «КосмоКРЯК», надпись «МХ «КРЯК»», наименование
платы, инв. №, инвентарный код и QR-код на карточку предмета в реестре.
Данные — из DATA компонентных позиций (Т-004…Т-014) в scripts/лист-наклеек.py.

Запуск:  python3 scripts/конверты-плат.py
Зависимости: pip install --break-system-packages pillow fonttools brotli qrcode zxing-cpp
Выход:  documents/qr-коды/конверты-плат-развёртки.pdf
"""
import importlib.util
import math
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PDF = os.path.join(ROOT, "documents", "qr-коды", "конверты-плат-развёртки.pdf")

# ── переиспользуем DATA и типографику генератора наклеек ──────────────────
_spec = importlib.util.spec_from_file_location(
    "лист_наклеек", os.path.join(ROOT, "scripts", "лист-наклеек.py")
)
sh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sh)

COMPONENTS = [d for d in sh.DATA if "Т-004" <= d[0] <= "Т-014"]
BASE_URL = sh.QR_URL

COSMO = Image.open(os.path.join(ROOT, "assets", "images", "космокряк-знак.png")).convert("RGBA")

INK, MUTED, PURPLE = sh.INK, sh.MUTED, sh.PURPLE
LINE, BORDER, DOT = sh.LINE, sh.BORDER, sh.DOT

# ── геометрия: лист A4 297×210 мм альбомная, 300 dpi ───────────────────────
DPI = 300
MM = DPI / 25.4
SW, SH = 3508, 2480

FW, FH = round(100 * MM), round(64 * MM)   # карман (лицевая панель) 100×64
SF = round(7.5 * MM)                        # боковые створки 7,5 мм
TF = round(14 * MM)                         # верхний клапан 14 мм (без логотипа)
BF = SF                                     # нижний клапан = боковым створкам (7,5 мм)
CUT = round(12.5 * MM)                      # скос углов верхнего клапана

UW, UH = FW + 2 * SF, TF + FH + BF
MX, MY = (SW - UW) // 2, (SH - UH) // 2
FX0, FX1 = MX, MX + FW                       # края лицевой панели
Y0 = MY                                      # верх клапана
Y1 = Y0 + TF                                 # сгиб клапан/лицо
Y2 = Y1 + FH                                 # сгиб лицо/нижний клапан
Y3 = Y2 + BF                                 # низ нижнего клапана

QR_SIZE = 250                                # ≈21 мм — читается с 15–20 см
LOGO_SIZE = 190

DASH, GAP, DW = 12, 9, 3                     # штрих пунктира


def _qr(url):
    import qrcode

    q = qrcode.QRCode(border=2, box_size=12, error_correction=qrcode.constants.ERROR_CORRECT_M)
    q.add_data(url)
    q.make(fit=True)
    img = q.make_image(fill_color="black", back_color="white").convert("RGB")
    return img.resize((QR_SIZE, QR_SIZE), Image.NEAREST)


def _dashed(d, p1, p2, dash=DASH, gap=GAP, width=DW, fill=DOT):
    x1, y1 = p1
    x2, y2 = p2
    dist = math.hypot(x2 - x1, y2 - y1)
    n = max(1, int(dist // (dash + gap)))
    for i in range(n + 1):
        a = i * (dash + gap)
        b = min(a + dash, dist)
        if a >= dist:
            break
        ax = x1 + (x2 - x1) * a / dist
        ay = y1 + (y2 - y1) * a / dist
        bx = x1 + (x2 - x1) * b / dist
        by = y1 + (y2 - y1) * b / dist
        d.line([(ax, ay), (bx, by)], fill=fill, width=width)


def unfold(inv, mfr, name, code):
    """Развёртка одной карточки: лист A4 альбомная, 300 dpi."""
    img = Image.new("RGB", (SW, SH), "white")
    d = ImageDraw.Draw(img)
    sh._d = d

    # ── контур реза: клапан → створки → низ ────────────────────────────────
    outline = [
        (FX0, Y1), (FX0 + CUT, Y0), (FX1 - CUT, Y0), (FX1, Y1),
        (FX1 + SF, Y1 + SF), (FX1 + SF, Y2 - SF), (FX1, Y2),
        (FX1, Y3), (FX0, Y3), (FX0, Y2),
        (FX0 - SF, Y2 - SF), (FX0 - SF, Y1 + SF), (FX0, Y1),
    ]
    d.line(outline, fill=INK, width=3, joint="curve")

    # ── линии сгиба (пунктир) ──────────────────────────────────────────────
    _dashed(d, (FX0, Y1), (FX1, Y1))
    _dashed(d, (FX0, Y2), (FX1, Y2))
    _dashed(d, (FX0, Y1), (FX0, Y2))
    _dashed(d, (FX1, Y1), (FX1, Y2))

    # ── верхний клапан: только легенда ─────────────────────────────────────
    leg = "линия реза — сплошная · линия сгиба — пунктир"
    ls = sh._fit(leg, 400, 17, FW - 90)
    sh._text(FX0 + (FW - sh._width(leg, 400, ls)) / 2, Y1 - 29, leg, 400, ls, MUTED)

    # ── лицевая сторона ─────────────────────────────────────────────────────
    logo = COSMO.resize((LOGO_SIZE, round(LOGO_SIZE * COSMO.height / COSMO.width)), Image.LANCZOS)
    lx, ly = FX0 + 45, Y1 + 40
    img.paste(logo, (lx, ly), logo)
    sh._text(lx + LOGO_SIZE + 35, ly + 118, "МХ «КРЯК»", 700, 48, PURPLE)
    d.line([(FX0 + 45, Y1 + 253), (FX1 - 45, Y1 + 253)], fill=LINE, width=2)

    # левая колонка: наименование, инв. №, код
    xL = FX0 + 45
    colW = 680
    y = Y1 + 295
    sh._text(xL, y, "Наименование", 400, 21, MUTED)
    y += 36
    size = 30
    lines = sh._wrap(name, size, colW)
    while len(lines) > 3 and size > 21:
        size -= 3
        lines = sh._wrap(name, size, colW)
    for ln in lines:
        sh._text(xL, y, ln, 700, size, INK)
        y += size + 8
    y += 22
    sh._text(xL, y, "Инв. №", 400, 21, MUTED)
    y += 54
    sh._text(xL, y, inv, 700, 60, INK)
    y += 46
    sh._text(xL, y, "Инвентарный код", 400, 21, MUTED)
    y += 36
    if code:
        csz = sh._fit(code, 700, 30, colW)
        sh._text(xL, y, code, 700, csz, INK)
    else:
        d.line([(xL, y + 3), (xL + colW, y + 3)], fill=DOT, width=2)

    # правая колонка: QR-код на карточку реестра
    qr = _qr(f"{BASE_URL}#{inv.lower()}")
    qx = FX1 - 45 - QR_SIZE
    img.paste(qr, (qx, Y1 + 320))
    qy = Y1 + 320 + QR_SIZE + 29
    cap1 = "Реестр имущества"
    cap2 = "www.yacluster-kryak.ru"
    zx = qx + QR_SIZE // 2
    sh._text(zx - sh._width(cap1, 400, 20) / 2, qy, cap1, 400, 20, MUTED)
    sh._text(zx - sh._width(cap2, 700, 20) / 2, qy + 29, cap2, 700, 20, PURPLE)

    # подпись развёртки в нижнем клапане
    sh._text(FX0 + 45, Y3 - 20, f"Конверт плат «КосмоКРЯК» · {inv}", 400, 18, MUTED)
    return img


def main():
    sheets = [unfold(row[0], row[1], row[2], row[4]) for row in COMPONENTS]
    sheets[0].save(OUT_PDF, resolution=DPI, save_all=True, append_images=sheets[1:])
    print(f"лист сохранён: {OUT_PDF} ({len(sheets)} развёрток)")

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

    prev = os.path.join("/tmp", "envelope-unfold.png")
    sheets[0].resize((SW // 2, SH // 2), Image.LANCZOS).save(prev)
    print("превью:", prev)


if __name__ == "__main__":
    main()
