#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генератор новых страниц брендбука МХ «КРЯК» (1440×810, webp).

Стиль повторяет действующие слайды: фон #8F7ED6, белый текст Montserrat,
тонкие белые линейки, подпись «© МХ «КРЯК», 2027» внизу слева.
Страницы 18–21: знак «КосмоКРЯК», недопустимое использование знака,
инвентарная наклейка, конверты плат «КосмоКРЯК».

Запуск:  python3 scripts/брендбук-страницы.py
Зависимости: pip install --break-system-packages pillow fonttools brotli zxing-cpp
Выход:  assets/brandbook/pages/page-18.webp … page-21.webp (+ превью в /tmp)
"""
import importlib.util
import os

from PIL import Image, ImageDraw, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = os.path.join(ROOT, "assets", "brandbook", "pages")

_spec = importlib.util.spec_from_file_location(
    "лист_наклеек", os.path.join(ROOT, "scripts", "лист-наклеек.py")
)
sh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sh)

BG = (143, 126, 214)      # --violet
WHITE = (255, 255, 255)
SOFT = (238, 234, 253)
RED = (226, 84, 74)
W, H = 1440, 810

COSMO = Image.open(os.path.join(ROOT, "assets", "images", "космокряк-знак.png")).convert("RGBA")
MAIN = Image.open(os.path.join(ROOT, "assets", "documents", "new_logo_kryak.png")).convert("RGBA")


def _slide():
    img = Image.new("RGB", (W, H), BG)
    sh._d = ImageDraw.Draw(img)
    return img, sh._d


def _footer(d):
    sh._text(40, 790, "© МХ «КРЯК», 2027", 400, 22, SOFT)


def _title(d, s, y=76, size=52):
    sh._text(40, y, s, 700, size, WHITE)


def page18():
    img, d = _slide()
    _title(d, "Знак «КосмоКРЯК»")
    paras = [
        ["Знак направления микроэлектроники и хранения",
         "компонентов. Используется на конвертах плат, наклейках",
         "и материалах проектов по радиоэлектронике."],
        ["Элементы знака не изменяются: палитра, ракурс утёнка",
         "и начертание «КОСМО КРЯК» — неизменяемая часть."],
        ["Охранное поле — половина диаметра знака (a/2)",
         "с каждой стороны. Минимальный диаметр в печати — 20 мм."],
    ]
    y = 210
    for p in paras:
        for ln in p:
            sh._text(40, y, ln, 400, 30, WHITE)
            y += 44
        y += 22

    logo = COSMO.resize((260, round(260 * COSMO.height / COSMO.width)), Image.LANCZOS)
    lx, ly = 1048, 280
    img.paste(logo, (lx, ly), logo)
    # охранное поле: угловые скобки на расстоянии a/2 от знака
    half = 110
    x0, y0 = lx - half, ly - half
    x1, y1 = lx + logo.width + half, ly + logo.height + half
    arm = 54
    for cx, cy, dx, dy in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.line([(cx, cy), (cx + dx * arm, cy)], fill=WHITE, width=4)
        d.line([(cx, cy), (cx, cy + dy * arm)], fill=WHITE, width=4)
    sh._text(x0 + 6, y0 - 14, "a/2", 400, 26, WHITE)
    sh._text(x1 - 52, y1 + 34, "a/2", 400, 26, WHITE)
    d.line([(lx + logo.width, ly + logo.height // 2), (x1, ly + logo.height // 2)], fill=WHITE, width=3)
    _footer(d)
    return img


def page19():
    img, d = _slide()
    _title(d, "Недопустимое использование основного логотипа", size=48)
    sh._text(40, 148, "Запрещено любое изменение формы, цветов и пропорций логотипа.", 400, 28, WHITE)

    base = MAIN.resize((220, round(220 * COSMO.height / COSMO.width)), Image.LANCZOS)
    # варианты нарушений
    gray = ImageOps.grayscale(base.convert("RGB")).convert("RGBA")
    alpha = base.getchannel("A")
    gray.putalpha(alpha)
    inverted = ImageOps.invert(base.convert("RGB")).convert("RGBA")
    inverted.putalpha(alpha)
    stretched = base.resize((150, 220), Image.LANCZOS)
    recolored = ImageOps.colorize(ImageOps.grayscale(base.convert("RGB")), black=(120, 30, 30), white=(255, 230, 210)).convert("RGBA")
    recolored.putalpha(alpha)
    rotated = base.rotate(35, expand=True, resample=Image.BICUBIC)

    busy = Image.new("RGBA", (220, 220))
    bd = ImageDraw.Draw(busy)
    for ty in range(0, 220, 55):
        for tx in range(0, 220, 55):
            c = (240, 170, 40) if (tx // 55 + ty // 55) % 2 else (40, 160, 90)
            bd.rectangle([tx, ty, tx + 55, ty + 55], fill=c + (255,))
    onbusy = busy.copy()
    lb = base.resize((170, round(170 * base.height / base.width)), Image.LANCZOS)
    onbusy.alpha_composite(lb, (25, (220 - lb.height) // 2))

    variants = [
        (gray, "обесцвечивание"),
        (inverted, "инверсия"),
        (stretched, "растяжение"),
        (recolored, "перекраска"),
        (onbusy, "пёстрый фон"),
        (rotated, "наклон"),
    ]
    x = 60
    for v, cap in variants:
        tile = Image.new("RGBA", (220, 220), WHITE + (255,))
        vv = v if v.size[1] <= 200 else v.resize((round(200 * v.width / v.height), 200), Image.LANCZOS)
        tile.alpha_composite(vv, ((220 - vv.width) // 2, (220 - vv.height) // 2))
        img.paste(tile, (x, 210))
        # красный крест поверх
        d.line([(x + 14, 224), (x + 206, 416)], fill=RED, width=10)
        d.line([(x + 206, 224), (x + 14, 416)], fill=RED, width=10)
        cw = sh._width(cap, 400, 26)
        sh._text(x + (220 - cw) / 2, 462, cap, 400, 26, WHITE)
        x += 226

    sh._text(40, 560, "Правильно: оригинальная цветная версия логотипа на нейтральном", 400, 30, WHITE)
    sh._text(40, 606, "или фирменном фиолетовом фоне, без эффектов и трансформаций.", 400, 30, WHITE)
    ok = MAIN.resize((150, round(150 * COSMO.height / COSMO.width)), Image.LANCZOS)
    tile = Image.new("RGBA", (170, 170), WHITE + (255,))
    tile.alpha_composite(ok, (10, 10))
    img.paste(tile, (1150, 520))
    sh._text(1180, 720, "верно ✓", 400, 26, WHITE)
    _footer(d)
    return img


def page20():
    img, d = _slide()
    _title(d, "Инвентарная наклейка")
    sh._text(40, 148, "Единица имущества получает наклейку с номером и QR-кодом на карточку реестра.", 400, 28, WHITE)
    st = sh.sticker("Т-004", None, "Модуль индикатора TM1638 LED&KEY (8 цифр + кнопки)", "Инв. код", "TM1638-0001")
    st = st.resize((1092, round(1092 * st.height / st.width)), Image.LANCZOS)
    card = Image.new("RGBA", (st.width + 48, st.height + 40), WHITE + (255,))
    card.alpha_composite(st.convert("RGBA"), (24, 20))
    img.paste(card, ((W - card.width) // 2, 200))
    lines = [
        "Формат 96 × 27 мм; сетка печати — 2 колонки × 10 рядов на листе А4 (300 dpi).",
        "QR-код ведёт на карточку предмета в «Реестре имущества»; минимальный размер — 15 мм.",
        "Печать: генератор в разделе «Генератор инвентарных наклеек» на сайте.",
    ]
    y = 520
    for ln in lines:
        sh._text(40, y, ln, 400, 28, WHITE)
        y += 50
    _footer(d)
    return img


def page21():
    img, d = _slide()
    _title(d, "Конверты плат «КосмоКРЯК»")
    sh._text(40, 148, "Формат хранения плат и модулей: конверт (карман 100×64 мм), 2 развёртки на листе А4.", 400, 28, WHITE)

    cspec = importlib.util.spec_from_file_location(
        "конверты", os.path.join(ROOT, "scripts", "конверты-плат.py")
    )
    cv = importlib.util.module_from_spec(cspec)
    cspec.loader.exec_module(cv)
    env = cv.unfold("Т-004", None, "Модуль индикатора TM1638 LED&KEY (8 цифр + кнопки)", "TM1638-0001")
    env = env.resize((round(430 * env.width / env.height), 430), Image.LANCZOS)
    card = Image.new("RGBA", (env.width + 24, env.height + 24), WHITE + (255,))
    card.alpha_composite(env.convert("RGBA"), (12, 12))
    img.paste(card, (40, 210))

    lines = [
        "Развёртка конверта (лист А4):",
        "— знак «КосмоКРЯК» на задней панели;",
        "— «МХ «КРЯК»», наименование платы;",
        "— инвентарный № и инвентарный код;",
        "— QR-код на карточку реестра.",
        "",
        "Карман 100×64 мм: плату в зип-пакете",
        "вкладываем внутрь; номер конверта",
        "совпадает с наклейкой на плате.",
    ]
    y = 230
    for ln in lines:
        w = 700 if ln.startswith("Развёртка") else 400
        sh._text(700, y, ln, w, 28, WHITE)
        y += 46
    _footer(d)
    return img


def main():
    outs = {}
    for name, fn in (("page-18", page18), ("page-19", page19), ("page-20", page20), ("page-21", page21)):
        im = fn().convert("RGB")
        path = os.path.join(PAGES, f"{name}.webp")
        im.save(path, "WEBP", quality=90)
        prev = os.path.join("/tmp", f"bb-{name}.png")
        im.save(prev)
        outs[name] = path
        print("сохранено:", path)
    # контроль: шрифты-фолбэки не потребовались (нет «тофу») — визуальная проверка превью вручную
    print("готово:", len(outs), "страниц")


if __name__ == "__main__":
    main()
