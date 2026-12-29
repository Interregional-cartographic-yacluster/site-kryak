#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Инфографика «Реконструкция трамвая в цифрах» (статья в «Светлячке», посты «Мгновений»).

Фирменный стиль: фон #12111a, лаванда #a897e8, коралл #e05c4f, Montserrat.
Шрифты берутся из assets/fonts (woff2-подмножества кириллица+латиница) и
распаковываются fonttools в /tmp/fonts с уникальными именами семейств.

Запуск: python3 scripts/инфографика-трамвай.py
Данные: лонгрид МХ «КРЯК» «От „Львят“ до Стратегии-2030» (декабрь 2026).
"""
import os
import subprocess

FONTS = {
    'assets/fonts/montserrat-cyrillic-700.woff2': ('/tmp/fonts/MontB.ttf', 'MontB'),
    'assets/fonts/montserrat-cyrillic-400.woff2': ('/tmp/fonts/MontR.ttf', 'MontR'),
    'assets/fonts/montserrat-latin-700.woff2': ('/tmp/fonts/MontBL.ttf', 'MontBL'),
    'assets/fonts/montserrat-latin-400.woff2': ('/tmp/fonts/MontRL.ttf', 'MontRL'),
}


def prepare_fonts():
    """woff2 -> ttf + уникальное имя семейства (подмножества имеют одинаковые имена)."""
    os.makedirs('/tmp/fonts', exist_ok=True)
    from fontTools.ttLib import TTFont
    for woff, (ttf, fam) in FONTS.items():
        if not os.path.exists(ttf):
            subprocess.run(['fonttools', 'ttLib.woff2', 'decompress', '-o', ttf, woff], check=True)
            f = TTFont(ttf)
            for rec in f['name'].names:
                if rec.nameID in (1, 3, 4, 6, 16):
                    rec.string = fam
            f.save(ttf)


prepare_fonts()

import matplotlib
matplotlib.use('Agg')
from matplotlib import font_manager, pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle

B = '/tmp/fonts/Montserrat-700.ttf'
R = '/tmp/fonts/Montserrat-400.ttf'
for f in (B, R, '/tmp/fonts/Montserrat-latin-700.ttf', '/tmp/fonts/Montserrat-latin-400.ttf'):
    font_manager.fontManager.addfont(f)

BG, PANEL, TRACK = '#12111a', '#1c1929', '#2a2740'
WHITE, GRAY, LAV, DEEP = '#ffffff', '#9a94a8', '#a897e8', '#7260c2'
CORAL, YELLOW, TEAL = '#e05c4f', '#f2c14e', '#0e9e94'

fig = plt.figure(figsize=(12.8, 16), dpi=160)
fig.patch.set_facecolor(BG)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis('off')
ax.set_facecolor(BG)

FB_B = ['MontB', 'MontBL', 'MontR', 'MontRL']
FB_R = ['MontR', 'MontRL', 'MontB', 'MontBL']

def T(x, y, s, size, color, bold=True, ha='left', va='center'):
    ax.text(x, y, s, fontsize=size, color=color, ha=ha, va=va,
            fontfamily=FB_B if bold else FB_R)

def bar_track(x, y, w, h):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.004,rounding_size=0.012',
                 fc=TRACK, ec='none'))

def bar_fill(x, y, w, h, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.004,rounding_size=0.012',
                 fc=color, ec='none'))

# декор: плюсы и точки
for (dx, dy, s, c) in ((0.06, 0.955, 26, CORAL), (0.94, 0.93, 22, LAV), (0.045, 0.52, 20, YELLOW),
                       (0.955, 0.47, 22, CORAL), (0.05, 0.145, 20, TEAL), (0.945, 0.115, 24, YELLOW)):
    ax.scatter([dx], [dy], marker='+', s=s**2, c=c, linewidths=3.2)
for (dx, dy, s, c) in ((0.10, 0.90, 40, YELLOW), (0.90, 0.985, 44, CORAL), (0.03, 0.33, 34, LAV),
                       (0.97, 0.24, 30, TEAL), (0.065, 0.05, 30, CORAL)):
    ax.scatter([dx], [dy], s=s, c=c, alpha=0.9)

# шапка
logo = plt.imread('assets/documents/new_logo_kryak.png')
ax.imshow(logo, extent=(0.453, 0.547, 0.905, 0.980), aspect='auto', zorder=5)
T(0.5, 0.865, 'РЕКОНСТРУКЦИЯ ТРАМВАЯ', 40, WHITE, ha='center')
T(0.5, 0.830, 'В ЦИФРАХ', 40, WHITE, ha='center')
T(0.5, 0.798, 'Мастер-план Курска · данные на декабрь 2026', 17, LAV, bold=False, ha='center')
ax.plot([0.09, 0.91], [0.775, 0.775], ls=(0, (7, 6)), color=CORAL, lw=2.4)

# ── Панель 1: уложено путей ──────────────────────────────────────────────
T(0.09, 0.748, 'УЛОЖЕНО ПУТЕЙ', 20, CORAL)
T(0.09, 0.716, 'Всего по городу', 19, WHITE)
bar_track(0.09, 0.692, 0.82, 0.030); bar_fill(0.09, 0.692, 0.82*0.867, 0.030, LAV)
T(0.91 - 0.016, 0.707, '87 %', 17, WHITE, ha='right')
T(0.09, 0.664, '35,2 из 40,6 км', 15, GRAY, bold=False)
T(0.09, 0.630, 'Маршрут № 4', 19, WHITE)
bar_track(0.09, 0.606, 0.82, 0.030); bar_fill(0.09, 0.606, 0.82*0.699, 0.030, CORAL)
T(0.91 - 0.016, 0.621, '70 %', 17, WHITE, ha='right')
T(0.09, 0.578, '10,9 из 15,6 км', 15, GRAY, bold=False)

# ── Панель 2: обещания и планы (таймлайн) ────────────────────────────────
T(0.09, 0.534, 'ЗАПУСК МАРШРУТА № 4: ОБЕЩАНИЯ И ПЛАНЫ', 20, CORAL)
ty = 0.470
ax.plot([0.17, 0.83], [ty, ty], color='#3a3653', lw=3, zorder=1)
ax.add_patch(FancyArrowPatch((0.20, ty), (0.80, ty), arrowstyle='-|>', mutation_scale=22,
             color=CORAL, lw=2.2, ls=(0, (6, 5)), zorder=2))
for x, c, d1, d2 in ((0.17, '#8a8496', 'осень 2026', 'исходное обещание'),
                     (0.50, YELLOW, '9 мая 2027', 'после переноса'),
                     (0.83, CORAL, '2029', 'горизонт мастер-плана')):
    ax.add_patch(Circle((x, ty), 0.016, fc=c, ec=BG, lw=2.5, zorder=3))
    T(x, ty + 0.042, d1, 20, WHITE, ha='center')
    T(x, ty - 0.042, d2, 14, GRAY, bold=False, ha='center')
T(0.09, 0.400, 'Каждый перенос даты — минус доверие к плану.', 15, GRAY, bold=False)

# ── Панель 3: финансирование (столбцы) ───────────────────────────────────
T(0.09, 0.360, 'ФИНАНСИРОВАНИЕ РЕКОНСТРУКЦИИ', 20, CORAL)
T(0.91, 0.360, 'около 2,7 млрд руб. суммарно', 16, LAV, ha='right')
base, bw, x0s = 0.235, 0.105, (0.20, 0.45, 0.70)
vals = (950, 976, 800); cols = (LAV, DEEP, TEAL)
for x0, v, c in zip(x0s, vals, cols):
    h = v / 976 * 0.095
    ax.add_patch(FancyBboxPatch((x0, base), bw, h, boxstyle='round,pad=0.002,rounding_size=0.008',
                 fc=c, ec='none'))
    T(x0 + bw/2, base + h + 0.018, str(v), 22, WHITE, ha='center')
caps = (('федеральные, лето 2026',), ('федеральные, осень 2026',), ('концессионер',))
for x0, (c1,) in zip(x0s, caps):
    T(x0 + bw/2, base - 0.030, c1, 13.5, GRAY, bold=False, ha='center')

# ── Панель 4: чипы ───────────────────────────────────────────────────────
chips = ((0.185, '22', '«Львёнка» на маршрутах'), (0.5, '52', 'новых павильона'),
         (0.815, '2027', 'новый срок концессии'))
for cx, big, cap in chips:
    ax.add_patch(FancyBboxPatch((cx - 0.125, 0.068), 0.25, 0.096,
                 boxstyle='round,pad=0.006,rounding_size=0.02', fc=PANEL, ec='#3a3653', lw=1.4))
    T(cx, 0.136, big, 30, LAV, ha='center')
    T(cx, 0.094, cap, 13.5, WHITE, bold=False, ha='center')

T(0.5, 0.030, 'МХ «КРЯК» и «Реновация Соловьиного края» · источник: лонгрид «От „Львят“ до Стратегии-2030»',
  13, '#6e6880', bold=False, ha='center')

fig.savefig('assets/images/tramvay-rekonstrukciya-infografika.png', facecolor=BG)
print('saved assets/images/tramvay-rekonstrukciya-infografika.png')
