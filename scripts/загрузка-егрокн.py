#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Загрузка ЕГРОКН из Портала открытых данных Минкультуры России (API v2).

Портал: https://opendata.mkrf.ru  ·  Спецификация: https://opendata.mkrf.ru/item/api
Префикс: https://opendata.mkrf.ru/v2 · GET · JSON · заголовок X-API-KEY.

Установлено по итогам запусков:
  /v2/7705851331-egrkn?limit=N&offset=M — большая общая коллекция
  (сотни тысяч–миллионы документов; встречаются и «версии наборов»
  с полями dataset/odSchema/downloadFormats, и, вероятно, записи объектов).
  Читать её целиком постранично непрактично → этот скрипт:

    ПРОБА 1: образец коллекции (20 первых документов, только названия и ключи);
    ПРОБА 2: варианты серверного поиска/фильтрации (name, search, $regex,
             dataset=<mongo-id>, regnum=точный номер, regnum[$regex]=^46);
    ПРОБА 3: старый API v1 (opendata/v1/<id>) без ключа и с ключом;
    ЗАКЛЮЧЕНИЕ: если серверный фильтр по региону работает — сразу полная
    выгрузка объектов региона; иначе — отчёт с найденными mongo-id наборов
    ЕГРОКН для точечной настройки.

  Ctrl+C в любой момент: частичные данные сохраняются.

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
V1_SAMPLE = 'https://opendata.mkrf.ru/opendata/v1/148093'  # Марьино, id из карточки ЕГРОКН
KNOWN_REGNUM = '461520002300006'                            # усадьба Марьино — маркер объектов
DEFAULT_REGION = '46'
DEFAULT_OUT = 'documents/каталог-окн/егрокн-курск.json'
UA = 'kryak-catalog/1.2 (catalog OKN Kursk oblast)'
KEYWORDS = ('реестра объектов культурного наследия', 'культурного наследия', 'егрокн')


def log(msg):
    print(msg, flush=True)


def api_get(url, key, tries=2, timeout=90):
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
            if e.code in (502, 503) and attempt < tries:
                time.sleep(2 * attempt)
                continue
            return e.code, body[:400]
        except (urllib.error.URLError, OSError) as e:
            if attempt < tries:
                time.sleep(2 * attempt)
                continue
            return 0, str(getattr(e, 'reason', e))[:200]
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


def find_total(obj):
    for path in (('meta', 'total'), ('total',), ('meta', 'count'), ('count',)):
        cur = obj
        for k in path:
            cur = cur.get(k) if isinstance(cur, dict) else None
            if cur is None:
                break
        if cur is not None:
            return cur
    return None


def shorten(s, n=220):
    s = ' '.join(str(s).split())
    return s[:n] + ('…' if len(s) > n else '')


def regnum_of(doc, region):
    """15-значный номер ЕГРОКН региона в документе (или '')."""
    if not isinstance(doc, dict):
        return ''
    pat = re.compile(r'^%s\d{13}$' % region)
    for k, v in doc.items():
        kk = k.lower().replace('_', '').replace('-', '').replace(' ', '')
        if kk in ('regnum', 'регномер', 'регистрационныйномер', 'regnumber', 'номервреестре') and isinstance(v, str) and pat.match(v.strip()):
            return v.strip()
        if isinstance(v, str) and pat.match(v.strip()):
            return v.strip()
    return ''


def describe_docs(items, region, max_names=5):
    if not items:
        log('    (пусто)')
        return
    d0 = items[0]
    if isinstance(d0, dict):
        log('    ключи первого документа: %s' % list(d0.keys())[:16])
    hit = 0
    for it in items:
        if regnum_of(it, region):
            hit += 1
    log('    записей: %d · с номером региона %s: %d' % (len(items), region, hit))
    for it in items[:max_names]:
        name = (it.get('name') if isinstance(it, dict) else None) or json.dumps(it, ensure_ascii=False)[:90]
        log('    · %s' % str(name)[:120])
    if hit:
        log('    пример ОКН-записи: %s' % shorten(json.dumps(next(x for x in items if regnum_of(x, region)), ensure_ascii=False), 500))


def probe(key, params, base, label):
    url = base + '?' + urllib.parse.urlencode(params)
    code, body = api_get(url, key)
    obj = parse_json(body) if code == 200 else None
    items = first_list(obj) if obj is not None else None
    log('%s → %s %s' % (label, code, url[:160]))
    if code == 200 and items is not None:
        log('    всего (по метаданным): %s' % (find_total(obj) if find_total(obj) is not None else '—'))
        describe_docs(items, args_region[0])
        return items
    log('    %s' % shorten(body or '(пустой ответ)'))
    return None


args_region = [DEFAULT_REGION]


def run(key, region, out_path, page_size):
    args_region[0] = region
    cat = '%s/%s' % (BASE, urllib.parse.quote(CATALOG))

    log('== ПРОБА 1: образец коллекции ==')
    items = probe(key, {'limit': 20, 'offset': 0}, cat, 'GET limit=20')

    log('== ПРОБА 2: серверный поиск/фильтрация ==')
    found_objects_url = None      # путь + фильтр, где сразу видны ОКН региона
    version_docs = []             # «версии наборов» с названиями про ЕГРОКН
    variants = [
        {'limit': 5, 'offset': 0, 'name': 'реестра объектов культурного наследия'},
        {'limit': 5, 'offset': 0, 'search': 'реестра объектов культурного наследия'},
        {'limit': 5, 'offset': 0, 'name[$regex]': 'реестра объектов культурного наследия'},
        {'limit': 5, 'offset': 0, 'dataset': '5774f64ff2485ab25d8b7f25'},
        {'limit': 5, 'offset': 0, 'regnum': KNOWN_REGNUM},
        {'limit': 5, 'offset': 0, 'regnum[$regex]': '^%s' % region},
    ]
    for v in variants:
        got = probe(key, v, cat, 'ПРОБА')
        if got:
            docs = [d for d in got if isinstance(d, dict)]
            obj_hits = [d for d in docs if regnum_of(d, region)]
            if obj_hits:
                found_objects_url = (cat, v)
                log('    >>> ОБНАРУЖЕНЫ ОБЪЕКТЫ РЕГИОНА ЭТИМ ФИЛЬТРОМ <<<')
            for d in docs:
                blob = json.dumps(d, ensure_ascii=False).lower()
                if 'odschema' in blob and any(kw in blob for kw in KEYWORDS):
                    version_docs.append(d)
    log('«версий наборов» с ЕГРОКН-названиями: %d' % len(version_docs))

    log('== ПРОБА 3: старый API v1 (образец) ==')
    code, body = api_get(V1_SAMPLE, key)
    log('GET %s → %s' % (V1_SAMPLE, code))
    log('    %s' % shorten(body))

    log('== ЗАКЛЮЧЕНИЕ ==')
    if found_objects_url:
        base_url, flt = found_objects_url
        log('Серверный фильтр работает: %s' % flt)
        return pull_server_filtered(key, base_url, flt, region, page_size, out_path)

    ds_ids = []
    for d in version_docs:
        dsid = d.get('dataset')
        if dsid and dsid not in ds_ids:
            ds_ids.append(dsid)
    if ds_ids:
        log('Кандидаты mongo-id наборов ЕГРОКН: %s' % ds_ids)
        for dsid in ds_ids[:5]:
            for path in ('%s/%s/%s' % (BASE, dsid, urllib.parse.quote('$last')), '%s/%s' % (BASE, dsid)):
                got = probe(key, {'limit': 5, 'offset': 0}, path, 'ДАННЫЕ НАБОРА')
                if got and any(regnum_of(d, region) for d in got if isinstance(d, dict)):
                    log('    >>> ЭТО ДАННЫЕ ОБЪЕКТОВ: %s <<<' % path)
                    return pull_server_filtered(key, path, {'regnum[$regex]': '^%s' % region}, region, page_size, out_path)
        log('Пути данных кандидатов не вернули объекты региона.')
    log('\nОТЧЁТ: автонастройка не завершена — пришлите весь вывод скрипта в беседу,')
    log('по пробам я укажу точный путь/фильтр (ключ в вывод не попадает).')
    return None


def pull_server_filtered(key, base_url, flt, region, page_size, out_path):
    """Выгрузка с серверным фильтром (быстро). Ctrl+C сохраняет частичные данные."""
    log('== ВЫГРУЗКА (серверный фильтр по региону %s) ==' % region)
    kept, offset, n = [], 0, 1
    try:
        while True:
            params = dict(flt)
            params['limit'] = page_size
            params['offset'] = offset
            url = base_url + '?' + urllib.parse.urlencode(params)
            code, body = api_get(url, key, tries=4)
            obj = parse_json(body) if code == 200 else None
            items = first_list(obj) if obj is not None else None
            if items is None:
                log('  страница %d (offset=%d): %s %s' % (n, offset, code, shorten(body)))
                break
            if not items:
                break
            for d in items:
                if regnum_of(d, region):
                    kept.append(d)
            log('  страница %d: +%d (всего %d)' % (n, len(items), len(kept)))
            offset += len(items)
            n += 1
            if len(items) < page_size:
                break
            time.sleep(0.25)
    except KeyboardInterrupt:
        log('  прервано пользователем — сохраняю частичные данные')
    save(out_path, kept, region, server_filter=flt)
    return kept


def save(out_path, kept, region, server_filter=None):
    out = {
        'source': 'opendata.mkrf.ru API v2 (ЕГРОКН)',
        'region': region,
        'server_filter': server_filter,
        'fetched_at': datetime.datetime.now().isoformat(timespec='seconds'),
        'count': len(kept),
        'objects': kept,
    }
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False)
    log('Сохранено: %s (%d объектов региона %s)' % (out_path, len(kept), region))
    if kept:
        log('Пришлите этот файл в беседу — каталог будет наполнен данными ЕГРОКН.')


def main():
    ap = argparse.ArgumentParser(description='Загрузка ЕГРОКН (opendata.mkrf.ru API v2) — режим проб')
    ap.add_argument('--key', help='ключ API (или переменная окружения MKRF_API_KEY)')
    ap.add_argument('--region', default=DEFAULT_REGION, help='префикс номера ЕГРОКН (46 — Курская область)')
    ap.add_argument('--page-size', type=int, default=500)
    ap.add_argument('--out', default=DEFAULT_OUT)
    args = ap.parse_args()
    key = args.key or os.environ.get('MKRF_API_KEY')
    if not key:
        ap.error('укажите --key или переменную окружения MKRF_API_KEY')
    try:
        run(key, args.region, args.out, args.page_size)
    except KeyboardInterrupt:
        log('\nПрервано. Частичные данные не собраны — запустите заново при необходимости.')


if __name__ == '__main__':
    main()
