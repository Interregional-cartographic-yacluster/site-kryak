#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Данные ЕГРОКН: извлечение объектов региона из официального дампа Минкультуры.

Главный (архивный) режим — БЕЗ ключа API:
  1) откройте в браузере https://opendata.mkrf.ru/opendata/7705851331-egrkn/
     и нажмите «Скачать» в правом верхнем углу — скачается архив data-….json.zip;
  2) py egrkn.py --out egrkn-kursk.json
     (скрипт сам найдёт свежий архив в «Загрузках» или рядом;
     можно указать явно: --file "путь\к\data-….json.zip" или к распакованному .jsons);
  3) пришлите полученный egrkn-kursk.json в беседу.

Формат дампа (подтверждён по данным проекта how-old-is-this.house):
  .jsons — JSON-стрим: по одному объекту в строке:
    {"nativeId": …, "nativeName": …, "modified": …,
     "data": {"general": {"address": {"fullAddress": …, "mapPosition": {GeoJSON Point}},
                          "photo": {…}, "typologies": [{…}], "securityInfo": …, …}}}

Резервный режим (--api) — REST API v2 (X-API-KEY); установленная среда ответов
зафиксирована в историях запусков v1–v6 (индекс версий, ignored-параметры).

Ключ/персональные данные НЕ сохраняются в репозитории.
Ctrl+C: частичные данные сохраняются.
"""
import argparse
import datetime
import glob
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
DEFAULT_OUT = 'егрокн-курск.json'
SEARCH_DIRS = ['Downloads', '.']  # «Загрузки» и текущая папка
UA = 'kryak-catalog/1.5 (catalog OKN Kursk oblast)'
REGION_WORDS = ('курская обл', 'г. курск', '"курск"')


def log(msg):
    print(msg, flush=True)


# ---------------------------------------------------------------- архивный режим

def find_archive():
    home = os.path.expanduser('~')
    cands = []
    for d in SEARCH_DIRS:
        base = d if os.path.isabs(d) else os.path.join(home, d)
        if not os.path.isdir(base):
            continue
        for pat in ('*.json.zip', '*.jsons', '*egrkn*.zip', '*.zip'):
            cands.extend(glob.glob(os.path.join(base, pat)))
    if not cands:
        return None
    cands = [c for c in cands if not os.path.basename(c).startswith('егрокн')]
    cands.sort(key=os.path.getmtime, reverse=True)
    return cands[0]


def open_stream(path):
    """Возвращает поток строк (.jsons) из файла/архива."""
    if path.lower().endswith('.zip'):
        zf = zipfile.ZipFile(path)
        members = [n for n in zf.namelist() if n.lower().endswith(('.jsons', '.json', '.ndjson'))] or zf.namelist()
        log('в архиве: %s' % ', '.join(zf.namelist()[:10]))
        member = max(members, key=lambda n: zf.getinfo(n).file_size)
        log('читаю: %s (%.1f МБ в архиве)' % (member, zf.getinfo(member).file_size / 1e6))
        import io
        return io.TextIOWrapper(zf.open(member), encoding='utf-8', errors='replace')
    return open(path, 'r', encoding='utf-8', errors='replace')


def find_regnum(obj, pat):
    """Рекурсивный поиск 15-значного номера ЕГРОКН региона."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            kk = k.lower()
            if isinstance(v, str) and pat.match(v.strip()):
                return v.strip()
            if ('regnum' in kk or 'регномер' in kk) and isinstance(v, str) and pat.match(v.strip()):
                return v.strip()
            r = find_regnum(v, pat)
            if r:
                return r
    elif isinstance(obj, list):
        for x in obj:
            r = find_regnum(x, pat)
            if r:
                return r
    elif isinstance(obj, str):
        if pat.match(obj.strip()):
            return obj.strip()
    return ''


def is_region_obj(obj, pat):
    if find_regnum(obj, pat):
        return True
    try:
        s = json.dumps(obj, ensure_ascii=False).lower()
    except Exception:
        return False
    return any(w in s for w in REGION_WORDS)


def run_file(file_path, region, out_path):
    pat = re.compile(r'^%s\d{13}$' % region)
    log('== Архивный режим: %s ==' % file_path)
    kept, scanned, errors = [], 0, 0
    sample_shown = False
    try:
        stream = open_stream(file_path)
        for line in stream:
            line = line.strip()
            if not line:
                continue
            try:
                doc = json.loads(line)
            except Exception:
                errors += 1
                continue
            scanned += 1
            if scanned == 1 and not sample_shown:
                log('поля записи: %s' % sorted(doc.keys())[:20] if isinstance(doc, dict) else type(doc))
                sub = doc.get('data', {}).get('general') if isinstance(doc, dict) else None
                if isinstance(sub, dict):
                    log('поля data.general: %s' % sorted(sub.keys())[:24])
                log('пример первой записи: %s' % json.dumps(doc, ensure_ascii=False)[:400])
                sample_shown = True
            if is_region_obj(doc, pat):
                kept.append(doc)
            if scanned % 50000 == 0:
                log('  … просмотрено %d, отобрано %d' % (scanned, len(kept)))
    except KeyboardInterrupt:
        log('\nпрервано — сохраняю полученное')
    log('Итого: просмотрено %d, ошибок строк: %d, отобрано региона %s: %d' % (scanned, errors, region, len(kept)))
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
    log('Сохранено: %s (%d объектов региона %s, %.1f КБ)' % (out_path, len(kept), region, os.path.getsize(out_path) / 1e3))
    if kept:
        log('\nГОТОВО. Пришлите файл %s в беседу — каталог будет наполнен данными ЕГРОКН.' % out_path)
    else:
        log('Объектов региона не найдено — пришлите весь вывод скрипта, разберёмся по полям записей.')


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
        for k in ('data', 'items', 'result', 'results', 'rows', 'docs', 'documents'):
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
    matches = [d for d in docs if isinstance(d, dict) and 'егрокн' in str(d.get('name') or '').lower()
               or 'культурного наследия' in str(d.get('name') or '').lower()]
    groups = {}
    for d in matches:
        groups.setdefault(d.get('dataset'), []).append(d)
    log('наборов ЕГРОКН по названиям: %d' % len(groups))
    for ds, g in list(groups.items())[:6]:
        latest = max(g, key=lambda d: d.get('version') if isinstance(d.get('version'), int) else 0)
        log('  dataset=%s odSchema=%s v=%s @%s — %s' % (ds, latest.get('odSchema'), latest.get('version'), latest.get('_id'), str(latest.get('name'))[:80]))
    log('пробы путей (как в v6):')
    for ds, g in list(groups.items())[:2]:
        latest = max(g, key=lambda d: d.get('version') if isinstance(d.get('version'), int) else 0)
        for tail in ('$last', '@%s' % latest.get('_id'), str(latest.get('version'))):
            for head in (urllib.parse.quote(str(ds)), urllib.parse.quote(str(latest.get('odSchema')))):
                url = '%s/%s/%s' % (BASE, head, urllib.parse.quote(tail))
                c2, b2 = api_get(url, key)
                items = first_list(json.loads(b2)) if c2 == 200 else None
                verdict = 'записей: %s' % len(items) if items is not None else (b2[:120] or '?')
                log('  %s %s → %s %s' % (c2, url.split('.ru')[-1][:60], c2, verdict))
                if items is not None and items and not (isinstance(items[0], dict) and 'odSchema' in items[0]):
                    pat = re.compile(r'^%s\d{13}$' % region)
                    kept = [x for x in items if find_regnum(x, pat)]
                    log('  ЗАПИСИ, региона: %d' % len(kept))
                    if kept:
                        run_file_from_objects(kept, region, out_path)
                        return
    log('API-режим не дал записей региона. Используйте архивный режим (см. шапку файла).')


def run_file_from_objects(objects, region, out_path):
    out = {
        'source': 'opendata.mkrf.ru API v2 (ЕГРОКН)',
        'region': region,
        'fetched_at': datetime.datetime.now().isoformat(timespec='seconds'),
        'count': len(objects),
        'objects': objects,
    }
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False)
    log('Сохранено: %s (%d объектов региона %s)' % (out_path, len(objects), region))


# ---------------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description='ЕГРОКН: извлечение объектов региона из дампа opendata.mkrf.ru')
    ap.add_argument('--file', help='путь к data-….json.zip или к .jsons (по умолчанию — автопоиск в «Загрузках»)')
    ap.add_argument('--region', default=DEFAULT_REGION, help='префикс номера ЕГРОКН (46 — Курская область)')
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--api', action='store_true', help='резервный режим: REST API v2 (нужен ключ --key)')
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
        log('  2) нажмите «Скачать» в правом верхнем углу (скачается data-….json.zip)')
        log('  3) запустите скрипт снова — он найдёт архив в «Загрузках» сам.')
        log('Или укажите путь явно: --file "путь\\к\\data-….json.zip"')
        sys.exit(1)
    run_file(file_path, args.region, args.out)


if __name__ == '__main__':
    main()
