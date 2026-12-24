#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Загрузка ЕГРОКН из Портала открытых данных Минкультуры России (API v2).

Портал: https://opendata.mkrf.ru  ·  Спецификация: https://opendata.mkrf.ru/item/api
Префикс: https://opendata.mkrf.ru/v2 · GET · JSON · заголовок X-API-KEY.

Как устроено (установлено по итогам запусков):
  /v2/7705851331-egrkn?limit=N&offset=M  — возвращает КАТАЛОГ наборов
  (документы вида {"name": "… v.1", "dataset": "<mongo-id>", "odSchema": …,
  "downloadFormats": […]}). Реальные записи об объектах лежат в наборах,
  адресуемых по внутреннему mongo-id. Скрипт:
    1) выгружает каталог целиком и печатает все названия наборов;
    2) отбирает наборы про культурное наследие / ЕГРОКН по ключевым словам;
    3) подбирает рабочий путь данных для каждого кандидата
       (/{id}/$last, /{id}/$last/data, /{id});
    4) постранично выгружает записи, отбирая объекты региона
       (15-значный номер ЕГРОКН с префиксом региона, напр. 46…);
    5) сохраняет JSON для каталога ОКН.

Запуск:
  py egrkn.py --key ВАШ_КЛЮЧ --out egrkn-kursk.json
Ключ НЕ сохраняется в репозитории (аргумент или переменная среды MKRF_API_KEY).
"""
import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = 'https://opendata.mkrf.ru/v2'
CATALOG = '7705851331-egrkn'
DEFAULT_REGION = '46'
DEFAULT_OUT = 'documents/каталог-окн/егрокн-курск.json'
UA = 'kryak-catalog/1.1 (catalog OKN Kursk oblast)'

KEYWORDS = ('культурного наследия', 'егрокн', 'памятников истории')


def log(msg):
    print(msg, flush=True)


def api_get(url, key, tries=4, timeout=120):
    req = urllib.request.Request(url, headers={
        'Accept': 'application/json',
        'X-API-KEY': key,
        'User-Agent': UA,
    })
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
            if e.code in (502, 503):
                time.sleep(2 * attempt)
                log('  … %s, повтор %d/%d' % (e.code, attempt, tries))
                continue
            return e.code, body[:300]
        except (urllib.error.URLError, OSError) as e:
            log('  … сеть: %s, повтор %d/%d' % (getattr(e, 'reason', e), attempt, tries))
            time.sleep(2 * attempt)
    return 0, ''


def parse_json(text):
    try:
        return json.loads(text)
    except Exception:
        return None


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


def dig(obj, *keys):
    cur = obj
    for k in keys:
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        else:
            return None
    return cur


def shorten(s, n=200):
    s = ' '.join(str(s).split())
    return s[:n] + ('…' if len(s) > n else '')


def page(base_url, key, limit, offset):
    sep = '&' if '?' in base_url else '?'
    code, body = api_get('%s%s%s=%d&offset=%d' % (base_url, sep, 'limit', limit, offset), key)
    obj = parse_json(body) if code == 200 else None
    items = first_list(obj) if obj is not None else None
    return code, obj, items, body


def fetch_catalog(key):
    """Каталог наборов: пагинация по limit/offset."""
    items, offset = [], 0
    while True:
        code, obj, page_items, body = page('%s/%s' % (BASE, urllib.parse.quote(CATALOG)), key, 500, offset)
        if page_items is None:
            log('каталог: страница offset=%d не получена (%s) %s' % (offset, code, shorten(body)))
            break
        items.extend(page_items)
        offset += len(page_items)
        if len(page_items) < 500:
            break
        log('  … каталог: получено %d' % len(items))
        time.sleep(0.3)
    return items


def log_catalog(items):
    log('--- Каталог наборов Минкультуры (%d позиций) ---' % len(items))
    for i, it in enumerate(items):
        name = dig(it, 'name') or dig(it, 'title') or '(без названия)'
        ds = dig(it, 'dataset') or ''
        ver = dig(it, 'version') or ''
        log('%3d. %s | dataset=%s v=%s' % (i + 1, str(name)[:110], ds, ver))


def okn_like(doc, region):
    """Похоже ли на запись об объекте ОКН с номером региона."""
    if not isinstance(doc, dict):
        return False
    prefix = region
    for k, v in doc.items():
        if isinstance(v, str):
            kk = k.lower().replace('_', '').replace('-', '').replace(' ', '')
            if kk in ('regnum', 'регномер', 'регистрационныйномер', 'regnumber', 'номервреестре') and v.startswith(prefix):
                return True
            if re.match(r'^%s\d{13}$' % prefix, v.strip()):
                return True
    return False


def probe_dataset(key, ds_id, region):
    """Подбор пути данных набора; успех — если записи похожи на ОКН региона."""
    d = urllib.parse.quote(str(ds_id))
    last = urllib.parse.quote('$last')
    paths = [
        '%s/%s/%s' % (BASE, d, last),
        '%s/%s/%s/data' % (BASE, d, last),
        '%s/%s' % (BASE, d),
    ]
    for url in paths:
        code, obj, items, body = page(url + '?limit=5&offset=0', key, 5, 0)
        if items is None:
            log('  %s %s → %s %s' % (code, url.split('.ru')[-1], code, shorten(body)))
            continue
        sample = items[0] if items else None
        hit = any(okn_like(x, region) for x in items)
        log('  200 %s → записей на странице: %d, ОКН-записи: %s' % (url.split('.ru')[-1], len(items), 'ДА' if hit else 'нет'))
        if sample is not None:
            log('    пример: %s' % shorten(json.dumps(sample, ensure_ascii=False), 400))
        if hit:
            return url
    return None


def pull_all(key, data_url, page_size, region):
    """Постраничная выгрузка с фильтром по региону."""
    kept, scanned, offset = [], 0, 0
    while True:
        code, obj, items, body = page(data_url, key, page_size, offset)
        if items is None:
            log('  страница offset=%d не получена (%s) — остановка' % (offset, code))
            break
        if not items:
            break
        for doc in items:
            scanned += 1
            if okn_like(doc, region):
                kept.append(doc)
        offset += len(items)
        if len(items) < page_size:
            break
        if scanned % (page_size * 5) == 0:
            log('  … просмотрено %d, отобрано %d' % (scanned, len(kept)))
        time.sleep(0.3)
    log('  итог набора: просмотрено %d, отобрано %d' % (scanned, len(kept)))
    return kept


def main():
    ap = argparse.ArgumentParser(description='Загрузка ЕГРОКН (opendata.mkrf.ru API v2)')
    ap.add_argument('--key', help='ключ API (или переменная окружения MKRF_API_KEY)')
    ap.add_argument('--region', default=DEFAULT_REGION, help='префикс номера ЕГРОКН (46 — Курская область)')
    ap.add_argument('--page-size', type=int, default=500)
    ap.add_argument('--out', default=DEFAULT_OUT)
    ap.add_argument('--catalog', default=CATALOG, help='id набора-каталога (по умолчанию 7705851331-egrkn)')
    args = ap.parse_args()
    key = args.key or os.environ.get('MKRF_API_KEY')
    if not key:
        ap.error('укажите --key или переменную окружения MKRF_API_KEY')

    log('== 1/4. Каталог наборов ==')
    items = fetch_catalog(key)
    if not items:
        log('ОШИБКА: каталог пуст/недоступен — пришлите весь вывод скрипта.')
        sys.exit(1)
    log_catalog(items)

    log('== 2/4. Поиск наборов ЕГРОКН по названиям ==')
    cands = []
    seen = set()
    for it in items:
        name = str(dig(it, 'name') or dig(it, 'title') or '').lower()
        ds_id = dig(it, 'dataset')
        if not ds_id or ds_id in seen:
            continue
        if any(kw in name for kw in KEYWORDS):
            seen.add(ds_id)
            cands.append({'name': dig(it, 'name') or dig(it, 'title'), 'dataset': ds_id})
    if not cands:
        log('Наборы про культурное наследие не найдены по названиям.')
        log('ОТЧЁТ: пришлите весь вывод скрипта (список каталога) в беседу.')
        sys.exit(1)
    for c in cands:
        log('кандидат: %s | dataset=%s' % (c['name'], c['dataset']))

    log('== 3/4. Подбор путей данных кандидатов ==')
    results = []
    for c in cands[:12]:
        log('набор: %s (%s)' % (c['name'], c['dataset']))
        url = probe_dataset(key, c['dataset'], args.region)
        if not url:
            log('  рабочий путь не найден — пропуск')
            continue
        log('  РАБОЧИЙ ПУТЬ: %s' % url)
        kept = pull_all(key, url, args.page_size, args.region)
        results.append({'name': c['name'], 'dataset': c['dataset'], 'url': url, 'count': len(kept), 'objects': kept})
        if kept:
            log('  сохранено из набора: %d объектов региона %s' % (len(kept), args.region))

    log('== 4/4. Сохранение ==')
    objects, ids = [], set()
    for r in results:
        for o in r['objects']:
            oid = str(dig(o, '_id') or json.dumps(o, sort_keys=True, ensure_ascii=False)[:200])
            if oid not in ids:
                ids.add(oid)
                objects.append(o)
    out = {
        'source': 'opendata.mkrf.ru API v2 (ЕГРОКН)',
        'catalog': args.catalog,
        'region': args.region,
        'fetched_at': datetime.datetime.now().isoformat(timespec='seconds'),
        'datasets': [{k: v for k, v in r.items() if k != 'objects'} for r in results],
        'count': len(objects),
        'objects': objects,
    }
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False)
    log('\nСохранено: %s (%d уникальных объектов региона %s)' % (args.out, len(objects), args.region))
    if not objects:
        log('Записей региона не найдено — пришлите весь вывод скрипта, подберу набор точно.')
    else:
        log('Пришлите этот файл в беседу — каталог будет наполнен данными ЕГРОКН.')


if __name__ == '__main__':
    try:
        main()
    except RuntimeError as e:
        log('ОШИБКА: %s' % e)
        sys.exit(1)
