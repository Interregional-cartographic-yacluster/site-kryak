#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Данные ЕГРОКН: извлечение объектов региона из официального дампа Минкультуры.

Главный (архивный) режим — БЕЗ ключа API:
  1) откройте в браузере https://opendata.mkrf.ru/opendata/7705851331-egrkn/
     и нажмите «Скачать» в правом верхнем углу — скачается архив data-….json.zip;
     В ЧАТ ЗАГРУЖАТЬ ЕГО НЕ НУЖНО — он остаётся на диске;
  2) py egrkn.py --out egrkn-курск-кратко.json
     (скрипт сам найдёт свежий архив в «Загрузках»; можно явно: --file "путь");
  3) в чат отправляется КОМПАКТНЫЙ файл (егрокн-курск-кратко.json, ~1 МБ):
     только номер ЕГРОКН, название, адрес, координаты, категория, типология.
     Если файл не помещается — скрипт сам создаст части (…-часть1.json, …) —
     пришлите их по очереди. Первые записи также печатаются в консоль —
     их можно скопировать в чат текстом.

Формат дампа (подтверждён по проекту how-old-is-this.house):
  .jsons — JSON-стрим: по одному объекту в строке:
    {"nativeId": …, "nativeName": …, "modified": …,
     "data": {"general": {"address": {"fullAddress": …, "mapPosition": {GeoJSON}},
                          "photo": {…}, "typologies": [{…}], "securityInfo": …}}}

Ключ/персональные данные НЕ сохраняются в репозитории. Ctrl+C сохраняет частичное.
"""
import argparse
import datetime
import glob
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

ALIAS = '7705851331-egrkn'
BASE = 'https://opendata.mkrf.ru/v2'
DEFAULT_REGION = '46'
DEFAULT_OUT = 'егрокн-курск-кратко.json'
SEARCH_DIRS = ['Downloads', '.']
UA = 'kryak-catalog/2.1 (catalog OKN Kursk oblast)'
REGION_WORDS = ('курская обл', 'г. курск', '"курск"')
SPLIT_BYTES = 3500000   # размер, при котором файл дополнительно делится на части
SPLIT_COUNT = 1500      # объектов в части


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------- архивный режим

def archive_valid(path):
    """Проверка: zip открывается и содержит крупный файл; json/jsons — не крошечный."""
    if path.lower().endswith('.zip'):
        if not zipfile.is_zipfile(path):
            return False
        try:
            with zipfile.ZipFile(path) as zf:
                return max((i.file_size for i in zf.infolist()), default=0) > 1000
        except Exception:
            return False
    try:
        return os.path.getsize(path) > 10000
    except OSError:
        return False


def find_archive():
    home = os.path.expanduser('~')
    cands = []
    for d in SEARCH_DIRS:
        base = d if os.path.isabs(d) else os.path.join(home, d)
        if not os.path.isdir(base):
            continue
        for pat in ('*.json.zip', '*.jsons', '*egrkn*.zip', '*.zip'):
            cands.extend(glob.glob(os.path.join(base, pat)))
    cands = [c for c in cands if not os.path.basename(c).startswith('егрокн')]
    cands.sort(key=os.path.getmtime, reverse=True)
    for c in cands:
        if archive_valid(c):
            return c
        log('пропущен невалидный файл (не архив/ошибка сервера, %d байт): %s'
            % (os.path.getsize(c), os.path.basename(c)))
    log('Подсказка: если скачивали прямой ссылкой — сервер может отдать страницу ошибки вместо архива.')
    log('Надёжный способ — кнопка «Скачать» на странице набора, или curl с браузерным User-Agent:')
    log('  curl -L -A "Mozilla/5.0" -o data-70-structure-17.json.zip "https://opendata.mkrf.ru/opendata/7705851331-egrkn/data-70-structure-17.json.zip"')
    return None


def iter_docs(path):
    """Генератор (имя_файла, документы) из архива/файла.

    Реальная структура архива data-70-structure-16.json.zip: файлы-части
    1.json, 2.json, … — каждый цельный JSON (обычно массив записей).
    Запасные варианты: один массив в файле, объект, поток строк (.jsons).
    """
    def parse_whole(text):
        try:
            return json.loads(text)
        except Exception:
            return None

    if path.lower().endswith('.zip'):
        zf = zipfile.ZipFile(path)
        members = [n for n in sorted(zf.namelist()) if not zf.getinfo(n).is_dir()]
        log('в архиве %d файлов: %s%s' % (len(members), ', '.join(members[:12]), ' …' if len(members) > 12 else ''))
        for name in members:
            try:
                with zf.open(name) as f:
                    text = f.read().decode('utf-8', 'replace')
            except Exception as e:
                log('  %s: не читается (%s)' % (name, e))
                continue
            obj = parse_whole(text)
            del text
            if isinstance(obj, list):
                yield name, obj
            elif isinstance(obj, dict):
                yield name, [obj]
            else:
                # цельно не распарсился — поток строк
                cnt, buf = 0, []
                try:
                    with zf.open(name) as f:
                        for raw in io.TextIOWrapper(f, encoding='utf-8', errors='replace'):
                            line = raw.strip()
                            if not line:
                                continue
                            d = parse_whole(line)
                            if d is None:
                                continue
                            cnt += 1
                            buf.append(d)
                            if len(buf) >= 20000:
                                yield name, buf
                                buf = []
                except Exception as e:
                    log('  %s: поток прерван (%s)' % (name, e))
                if buf:
                    yield name, buf
                if cnt:
                    log('  %s: построчно %d документов' % (name, cnt))
    else:
        text = open(path, 'r', encoding='utf-8', errors='replace').read()
        obj = parse_whole(text)
        if isinstance(obj, list):
            yield os.path.basename(path), obj
        elif isinstance(obj, dict):
            yield os.path.basename(path), [obj]
        else:
            buf = []
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                d = parse_whole(line)
                if d is not None:
                    buf.append(d)
            if buf:
                yield os.path.basename(path), buf


def find_regnum(obj, pat, depth=0):
    if depth > 6:
        return ''
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and pat.match(v.strip()):
                return v.strip()
            r = find_regnum(v, pat, depth + 1)
            if r:
                return r
    elif isinstance(obj, list):
        for x in obj:
            r = find_regnum(x, pat, depth + 1)
            if r:
                return r
    elif isinstance(obj, str):
        if pat.match(obj.strip()):
            return obj.strip()
    return ''


def in_kursk_bbox(coords):
    # прямоугольник Курской области (с запасом): lon 33.2–38.6, lat 50.6–52.9
    try:
        lon, lat = float(coords[0]), float(coords[1])
        return 33.2 <= lon <= 38.6 and 50.6 <= lat <= 52.9
    except Exception:
        return False


def is_region_obj(obj, pat):
    if not isinstance(obj, dict):
        return False
    gen = general_of(obj)
    addr = (gen.get('address') or {}) if isinstance(gen, dict) else {}
    fa = str(addr.get('fullAddress') or '').lower()
    if 'курская' in fa or 'курск,' in fa or fa.startswith('г. курск'):
        return True
    reg_val = str((gen.get('region') or {}).get('value') or '').lower() if isinstance(gen.get('region'), dict) else ''
    if 'курская' in reg_val:
        return True
    # адрес-строка (структура 17 может хранить адрес иначе)
    addr_str = ' '.join(str(v) for v in addr.values() if isinstance(v, str)).lower()
    if 'курская' in addr_str or addr_str.startswith('г. курск'):
        return True
    return in_kursk_bbox(addr.get('mapPosition', {}).get('coordinates'))
    # прим.: регномер 46… НЕ является критерием включения — в дампе он бывает
    # и у записей других регионов (связанные поля); сам регномер сохраняется
    # в поле regnum отобранных записей.


KAT_RE = re.compile(r'федеральн|региональн|местного|выявлен|утрач|категор|историко-культурн', re.I)


def status_of(gen, doc):
    """Категория охраны (фед./рег./местн./выявленный) из полей записи."""
    out = []
    def add(pair):
        pair = pair.strip('; ')
        if pair and pair not in out:
            out.append(pair)
    # структура 17: categoryType.value — категория значения
    ct = gen.get('categoryType')
    if isinstance(ct, dict) and ct.get('value'):
        add(str(ct['value']).strip())
    # прямые поля (schema kachkaev: securityInfo; прочие возможные имена)
    for src_obj in (gen, doc):
        if not isinstance(src_obj, dict):
            continue
        for k, v in src_obj.items():
            kk = str(k).lower()
            if isinstance(v, str) and v and len(v) < 400:
                if KAT_RE.search(kk) and 'памятник' not in v.lower():
                    add('%s: %s' % (k, v.strip()))
                elif re.search(r'федеральн|региональн|местного знач|выявленн|утраченн', v.lower()):
                    add('%s: %s' % (k, v.strip()))
    # typologies с категорией (не «вид объекта»)
    tp = gen.get('typologies')
    if isinstance(tp, list):
        for t in tp:
            if isinstance(t, dict):
                ty, va = str(t.get('type') or ''), str(t.get('value') or '')
                if va and KAT_RE.search(ty + ' ' + va) and 'памятник' not in (ty + ' ' + va).lower():
                    add(((ty + ': ' + va) if ty else va).strip())
    return '; '.join(out)[:300]


def general_of(doc):
    """Блок general записи: структура 16 — doc.data.general, структура 17 — doc.general."""
    if not isinstance(doc, dict):
        return {}
    gen = doc.get('general')
    if not isinstance(gen, dict):
        gen = (doc.get('data') or {}).get('general') if isinstance(doc.get('data'), dict) else {}
    return gen if isinstance(gen, dict) else {}


def first_coord(obj):
    """(долгота, широта) из {x, y} или {coordinates: [...]} либо None."""
    if not isinstance(obj, dict):
        return None
    try:
        x, y = obj.get('x'), obj.get('y')
        if x is not None and y is not None:
            lon, lat = float(x), float(y)
            return (lon, lat) if abs(lon) <= 180 and abs(lat) <= 90 else None
        c = obj.get('coordinates')
        if isinstance(c, (list, tuple)) and len(c) >= 2:
            return (float(c[0]), float(c[1]))
    except Exception:
        pass
    return None


def compact(doc, pat):
    """Компактная запись каталога: только нужные поля (структуры 16 и 17)."""
    if not isinstance(doc, dict):
        return None
    gen = general_of(doc)
    addr = gen.get('address') or {}
    if not isinstance(addr, dict):
        addr = {}

    rid = str(doc.get('nativeId') or gen.get('id') or (doc.get('info') or {}).get('id') if isinstance(doc.get('info'), dict) else doc.get('nativeId') or gen.get('id') or '')
    if not rid:
        rid = str(find_regnum(doc, pat) or '')
    name = str(doc.get('nativeName') or gen.get('name') or doc.get('name') or '')
    full_addr = str(addr.get('fullAddress') or doc.get('address') or '')
    coords = None
    mp = addr.get('mapPosition')
    if isinstance(mp, dict) and isinstance(mp.get('coordinates'), (list, tuple)):
        coords = list(mp['coordinates'][:2])
    else:
        addc = gen.get('additionalCoordinates')
        if isinstance(addc, list) and addc and isinstance(addc[0], dict) and isinstance(addc[0].get('coordinates'), (list, tuple)):
            coords = list(addc[0]['coordinates'][:2])
        else:
            crd = gen.get('coords')
            if isinstance(crd, dict):
                cand = first_coord(crd.get('center'))
                if cand is None and isinstance(crd.get('selfCoord'), list) and crd['selfCoord']:
                    cand = first_coord(crd['selfCoord'][0])
                coords = list(cand) if cand else None
    tp = '; '.join('%s: %s' % (t.get('type', ''), t.get('value', '')) for t in gen.get('typologies') or [] if isinstance(t, dict) if str(t.get('value') or '').strip())
    for tk, tv in (('objectType', gen.get('objectType')), ('heritageType', gen.get('heritageType'))):
        if isinstance(tv, dict) and tv.get('value'):
            tp = (tp + '; ' if tp else '') + ('%s: %s' % (tk, tv['value']) if tk == 'heritageType' else str(tv['value']))
    st = status_of(gen, doc)
    rec = {'id': rid, 'nm': name, 'ad': full_addr}
    reg = find_regnum(doc, pat)
    if not reg and isinstance(gen.get('id'), str) and pat.match(gen['id'].strip()):
        reg = gen['id'].strip()
    if reg:
        rec['regnum'] = reg
    if coords:
        rec['c'] = coords
    if tp:
        rec['tp'] = tp
    if st:
        rec['st'] = st
    rgn = gen.get('region')
    if isinstance(rgn, dict):
        rgv = str(rgn.get('value') or '').strip()
        if rgv:
            rec['rg'] = rgv[:80]
        elif rgn.get('id') is not None:
            rec['rg'] = 'id ' + str(rgn['id'])
    md = doc.get('modified') or doc.get('lastNativeModified')
    if md:
        rec['md'] = str(md)
    if not name and not full_addr and not rid:
        rec['raw'] = json.dumps(doc, ensure_ascii=False)[:4000]
    return rec


def run_file(file_path, region, out_path):
    pat = re.compile(r'^%s\d{13}$' % region)
    log('== Архивный режим: %s ==' % file_path)
    kept, scanned, errors = [], 0, 0
    seen_ids, dup = set(), 0
    sample_shown = False
    try:
        for name, docs in iter_docs(file_path):
            before = len(kept)
            for doc in docs:
                scanned += 1
                if not isinstance(doc, dict):
                    errors += 1
                    continue
                if not sample_shown:
                    log('поля записи: %s' % sorted(doc.keys())[:20])
                    gen = (doc.get('data') or {}).get('general')
                    if isinstance(gen, dict):
                        log('поля data.general: %s' % sorted(gen.keys())[:24])
                    sample_shown = True
                if is_region_obj(doc, pat):
                    rec = compact(doc, pat)
                    if rec:
                        key = rec.get('id') or json.dumps(rec, sort_keys=True, ensure_ascii=False)[:200]
                        if key in seen_ids:
                            dup += 1
                            continue
                        seen_ids.add(key)
                        kept.append(rec)
                        if len(kept) <= 2:
                            log('пример отобранной записи: %s' % json.dumps(rec, ensure_ascii=False)[:400])
            log('  %s: записей %d, отобрано %d (просмотрено всего %d)' % (name, len(docs), len(kept) - before, scanned))
    except KeyboardInterrupt:
        log('\nпрервано — сохраняю полученное')
    log('Итого: просмотрено %d, пропущено не-словарей: %d, отобрано региона %s: %d (дубликатов: %d, с регномером: %d)'
        % (scanned, errors, region, len(kept), dup, sum(1 for o in kept if o.get('regnum'))))
    out = {
        'source': 'ЕГРОКН: официальный дамп opendata.mkrf.ru (%s)' % os.path.basename(file_path),
        'region': region,
        'fetched_at': datetime.datetime.now().isoformat(timespec='seconds'),
        'scanned': scanned,
        'count': len(kept),
        'objects': kept,
    }
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False)
    size = os.path.getsize(out_path)
    log('Сохранено: %s (%d объектов, %.1f КБ)' % (out_path, len(kept), size / 1e3))
    if size > SPLIT_BYTES and kept:
        base, ext = os.path.splitext(out_path)
        n = 0
        for i in range(0, len(kept), SPLIT_COUNT):
            n += 1
            part = '%s-часть%d%s' % (base, n, ext)
            with open(part, 'w', encoding='utf-8') as f:
                json.dump({'region': region, 'count': len(kept[i:i + SPLIT_COUNT]), 'objects': kept[i:i + SPLIT_COUNT]},
                          f, ensure_ascii=False)
            log('часть: %s (%d объектов, %.1f КБ)' % (part, len(kept[i:i + SPLIT_COUNT]), os.path.getsize(part) / 1e3))
        log('Файл велик для чата — пришлите части по очереди.')
    if kept:
        log('\nГОТОВО. Пришлите в чат %s (или части) — каталог будет наполнен данными ЕГРОКН.'
            % (out_path if size <= SPLIT_BYTES else 'части'))
    else:
        log('Объектов региона не найдено — пришлите вывод скрипта текстом, разберёмся по полям.')


# ------------------------------------------------------------------ API-режим (резерв)

def api_get(url, key, tries=3, timeout=300):
    req = urllib.request.Request(url, headers={
        'Accept': 'application/json', 'X-API-KEY': key, 'User-Agent': UA})
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.getcode(), resp.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            body = ''
            try:
                body = e.read().decode('utf-8', 'replace')
            except Exception:
                pass
            if e.code in (502, 503) and attempt < tries:
                time.sleep(2 * attempt)
                continue
            return e.code, body[:300]
        except (urllib.error.URLError, OSError) as e:
            if attempt < tries:
                time.sleep(2 * attempt)
                continue
            return 0, str(getattr(e, 'reason', e))[:200]
    return 0, ''


def first_list(obj):
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for k in ('data', 'items', 'result', 'results', 'rows', 'docs'):
            if isinstance(obj.get(k), list):
                return obj[k]
        for v in obj.values():
            if isinstance(v, list):
                return v
    return None


def run_api(key, region, out_path):
    log('== API-режим (резервный): индекс версий + пробы путей ==')
    code, body = api_get('%s/%s' % (BASE, urllib.parse.quote(ALIAS)), key)
    docs = json.loads(body) if code == 200 else None
    docs = first_list(docs) if docs is not None else None
    if not docs:
        log('индекс не получен: %s %s' % (code, body[:200]))
        return
    log('документов индекса: %d' % len(docs))
    matches = [d for d in docs if isinstance(d, dict)
               and ('егрокн' in str(d.get('name') or '').lower() or 'культурного наследия' in str(d.get('name') or '').lower())]
    groups = {}
    for d in matches:
        groups.setdefault(d.get('dataset'), []).append(d)
    log('наборов ЕГРОКН по названиям: %d' % len(groups))
    pat = re.compile(r'^%s\d{13}$' % region)
    for ds, g in list(groups.items())[:2]:
        latest = max(g, key=lambda d: d.get('version') if isinstance(d.get('version'), int) else 0)
        log('  dataset=%s odSchema=%s v=%s @%s — %s' % (ds, latest.get('odSchema'), latest.get('version'),
                                                        latest.get('_id'), str(latest.get('name'))[:80]))
        for tail in ('$last', '@%s' % latest.get('_id'), str(latest.get('version'))):
            for head in (urllib.parse.quote(str(ds)), urllib.parse.quote(str(latest.get('odSchema') or 'x'))):
                url = '%s/%s/%s' % (BASE, head, urllib.parse.quote(tail))
                c2, b2 = api_get(url, key)
                items = first_list(json.loads(b2)) if c2 == 200 else None
                verdict = 'записей: %s' % len(items) if items is not None else (b2[:120] or '?')
                log('  %s %s → %s' % (c2, url.split('.ru')[-1][:60], verdict))
                if items and not (isinstance(items[0], dict) and 'odSchema' in items[0]):
                    kept = [compact(x, pat) for x in items if find_regnum(x, pat)]
                    log('  записей региона: %d' % len(kept))
                    if kept:
                        with open(out_path, 'w', encoding='utf-8') as f:
                            json.dump({'source': 'opendata.mkrf.ru API v2 (ЕГРОКН)', 'region': region,
                                       'count': len(kept), 'objects': kept}, f, ensure_ascii=False)
                        log('Сохранено: %s (%d)' % (out_path, len(kept)))
                        return
    log('API-режим не дал записей региона — используйте архивный режим (шапка файла).')


# ---------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description='ЕГРОКН: компактное извлечение объектов региона из дампа opendata.mkrf.ru')
    ap.add_argument('--file', help='путь к data-….json.zip или .jsons (по умолчанию — автопоиск в «Загрузках»)')
    ap.add_argument('--region', default=DEFAULT_REGION, help='префикс номера ЕГРОКН (46 — Курская область)')
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--api', action='store_true', help='резервный режим: REST API v2 (нужен --key)')
    ap.add_argument('--key', help='ключ API для --api')
    args = ap.parse_args()
    if args.api:
        key = args.key or os.environ.get('MKRF_API_KEY')
        if not key:
            ap.error('для --api укажите --key или переменную окружения MKRF_API_KEY')
        try:
            run_api(key, args.region, args.out)
        except KeyboardInterrupt:
            log('\nПрервано.')
        return
    file_path = args.file or find_archive()
    if not file_path:
        log('Архив не найден. Инструкция:')
        log('  1) откройте https://opendata.mkrf.ru/opendata/7705851331-egrkn/ в браузере')
        log('  2) нажмите «Скачать» (правый верхний угол) — скачается data-….json.zip')
        log('  3) запустите скрипт снова — он найдёт архив в «Загрузках» сам.')
        log('Или укажите путь явно: --file "путь\\к\\data-….json.zip"')
        sys.exit(1)
    run_file(file_path, args.region, args.out)


if __name__ == '__main__':
    main()
