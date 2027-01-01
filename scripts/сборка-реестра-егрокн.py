#!/usr/bin/env python3
"""Сборка полного реестра ОКН Курской области для каталога.

Вход:  выжимка ЕГРОКН, сделанная scripts/загрузка-егрокн.py (v12.2+, поле st
       — категория значения из categoryType записи дампа).
Выход: documents/каталог-окн/егрокн-реестр-курск.json.

Критерии отбора (зафиксированы в _описание файла):
  * адрес начинается с «Курская обл…» — отсекает записи соседних областей,
    попавшие в выжимку по координатам и улицам-тёзкам (например
    «г. Орёл, ул. 4-я Курская»);
  * записи без адреса — только по точному прямоугольнику области
    (долгота 34.3–38.4, широта 51.0–52.35);
  * исключены nativeId, покрытые карточками-ансамблями каталога
    (documents/каталог-окн/сопоставление-егрокн.json), и дубли 502182, 536610.

Типы (t): temple/arch/civil/culture/estate. Для записей из предыдущей версии
реестра тип сохраняется (стабильность); новые определяются по стемам названия.
"""
import argparse
import json
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SRC = '/tmp/arena-coding-uploads/egrkn-kursk-4.json'
OUT = os.path.join(REPO, 'documents', 'каталог-окн', 'егрокн-реестр-курск.json')
PAIRS = os.path.join(REPO, 'documents', 'каталог-окн', 'сопоставление-егрокн.json')
EXTRA_EXCLUDE = {'502182', '536610', '552325'}  # дубли карточек (ансамбли);
# 552325 — «Комплекс зданий Никольского монастыря» (Рыльск): регномер
# 461520236820006 совпадает с карточкой 23 и дубль-записью 536610
BBOX = (34.3, 38.4, 51.0, 52.35)  # lon_min, lon_max, lat_min, lat_max

STEMS = [
    ('temple', ('церк', 'храм', 'собор', 'часовн', 'мечет', 'синагог',
                'монастыр', 'придел')),
    ('arch', ('городищ', 'селищ', 'курган', 'стоянк', 'могильник',
              'комплекс памятников', 'поселени', 'дюна')),
    ('estate', ('усадьб', 'парк', 'парков', 'дача')),
    ('culture', ('памятник', 'могил', 'монумент', 'обелиск', 'стел',
                 'захоронен', 'братск', 'мемориал', 'место казни',
                 'землянк', 'штабн')),
]


def derive_type(name):
    s = name.lower()
    for t, pats in STEMS:
        if any(p in s for p in pats):
            return t
    return 'civil'


def status_of(st):
    """Категория значения → короткий код f/r/m (None если не определена)."""
    s = (st or '').lower()
    if 'федеральн' in s:
        return 'f'
    if 'региональн' in s:
        return 'r'
    if 'местного' in s:
        return 'm'
    return None


def in_bbox(o):
    c = o.get('c')
    if not c:
        return False
    lon, lat = c
    return BBOX[0] <= lon <= BBOX[1] and BBOX[2] <= lat <= BBOX[3]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=DEFAULT_SRC)
    args = ap.parse_args()

    src = json.load(open(args.src, encoding='utf-8'))
    objs = src['objects']
    print('выжимка: %s, записей %d' % (args.src, len(objs)))

    excluded = {p['nativeId'] for p in json.load(
        open(PAIRS, encoding='utf-8'))['pairs'].values()}
    excluded |= EXTRA_EXCLUDE

    old = {}
    if os.path.exists(OUT):
        for o in json.load(open(OUT, encoding='utf-8'))['objects']:
            old[o['i']] = o

    reg, dropped_foreign, dropped_excl = [], 0, 0
    n_rg = n_addr = n_bbox = 0
    for o in objs:
        if o['id'] in excluded:
            dropped_excl += 1
            continue
        a = (o.get('ad') or '').strip()
        aa = a.lower()
        if aa.startswith('российская федерация'):
            aa = aa.split('федерация', 1)[1].lstrip(' ,')
        # регион записи (поле region дампа) — авторитетнее адреса
        rg = (o.get('rg') or '').strip().lower()
        by_rg = 'курская' in rg or rg == 'id 46'
        by_addr = aa.startswith('курская обл')
        by_bbox = not a and not by_rg and not by_addr and in_bbox(o)
        if not (by_rg or by_addr or by_bbox):
            dropped_foreign += 1
            continue
        if by_rg:
            n_rg += 1
        elif by_addr:
            n_addr += 1
        else:
            n_bbox += 1
        t = old.get(o['id'], {}).get('t') or derive_type(o['nm'])
        rec = {'i': o['id'], 'n': (o['nm'] or '').strip(), 'a': a, 't': t}
        if o.get('c'):
            rec['c'] = o['c']
        if o.get('regnum'):
            rec['r'] = o['regnum']
        if o.get('tp'):
            rec['v'] = o['tp']
        s = status_of(o.get('st'))
        if s:
            rec['s'] = s
        reg.append(rec)
    reg.sort(key=lambda r: r['n'].lower())

    n_s = {'f': 0, 'r': 0, 'm': 0, None: 0}
    for r in reg:
        n_s[r.get('s')] += 1
    n_t = {}
    for r in reg:
        n_t[r['t']] = n_t.get(r['t'], 0) + 1
    new_ids = {r['i'] for r in reg} - set(old)
    gone_ids = set(old) - {r['i'] for r in reg}

    desc = (
        'Полный реестр объектов культурного наследия Курской области из '
        'официального дампа ЕГРОКН (data-70-structure-16.json.zip, версия 70 '
        'от 30.10.2026; выжимка scripts/загрузка-егрокн.py v13, собирается '
        'scripts/сборка-реестра-егрокн.py). Отбор: поле region записи = '
        '«Курская область» (авторитетнее адреса — включает объекты без адреса '
        'и координат); без региона — адрес начинается с «Курская обл…» '
        '(соседние области и тёзки-улицы отфильтрованы); без адреса и '
        'региона — только по точному прямоугольнику области. Исключены '
        '%d записей, покрытых карточками-ансамблями каталога, и дубли. '
        'Поля: i — nativeId дампа, n — название, a — адрес, c — координаты '
        '[долгота, широта], r — регномер ЕГРОКН, t — тип каталога '
        '(temple/estate/civil/culture), v — вид объекта по ЕГРОКН, s — '
        'категория значения (f — федеральный, r — региональный, m — местный) '
        'из categoryType записи дампа. Категории «выявленный», «утраченный» '
        'и «без статуса» (легенда карты РСК) в ЕГРОКН не встречаются — их '
        'перечни может предоставить Управление по госохране ОКН.'
    ) % len(excluded - EXTRA_EXCLUDE)
    out = {'_описание': desc, 'source': src.get('source'), 'objects': reg}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print('в реестр отобрано: %d (по региону %d, по адресу %d, по прямоугольнику %d; чужих отброшено %d, исключено-карточек %d)'
          % (len(reg), n_rg, n_addr, n_bbox, dropped_foreign, dropped_excl))
    print('категории: федеральных %d, региональных %d, местных %d, без категории %d'
          % (n_s['f'], n_s['r'], n_s['m'], n_s[None]))
    print('типы:', n_t)
    print('координат: %d, регномеров: %d' % (
        sum(1 for r in reg if 'c' in r), sum(1 for r in reg if 'r' in r)))
    print('новых по сравнению с прошлой версией: %d, выпало: %d'
          % (len(new_ids), len(gone_ids)))
    if new_ids:
        print('  примеры новых:', sorted(new_ids)[:8])
    print('сохранено:', OUT)


if __name__ == '__main__':
    main()
