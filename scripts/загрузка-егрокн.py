#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Загрузка ЕГРОКН из Портала открытых данных Минкультуры России (API v2).

Портал: https://opendata.mkrf.ru  ·  Спецификация: https://opendata.mkrf.ru/item/api
Префикс: https://opendata.mkrf.ru/v2 · GET · JSON · заголовок X-API-KEY.

Установлено по итогам запусков v1–v5:
  · GET /v2/7705851331-egrkn (без версии) отдаёт ИНДЕКС ВЕРСИЙ: 16712 документов
    с ключами _id/dataset/odSchema/version/name/modified/downloadFormats;
    параметры (limit/offset/фильтры) игнорируются;
  · ошибка версии: 400 «Bad version request…», схема не найдена: 404 «Schema not found»;
  · по спецификации версия указывается: числом (поле version), идентификатором
    с префиксом @ (пример: @583363b3cfd69c6b301b455f), wildcard $ / $last / $first.

Стратегия v6:
  ШАГ 1. Один запрос — весь индекс версий (сохраняется в файл-справку);
  ШАГ 2. Поиск наборов ЕГРОКН по названию у КАЖДОЙ версии (исправление v5),
         печать кандидатов и сохранение «егрокн-наборы.json»;
  ШАГ 3. Матрица проб путей данных:
           {алиас, dataset-mongo, odSchema} × {$last, $, $first, @{_id}, число}
         (у каждого кандидата берутся его _id и максимальная version);
         рабочий путь = 200 и документы БЕЗ пары ключей odSchema+dataset;
  ШАГ 4. Полная выгрузка по рабочему пути, отбор региона (регномер 46…,
         резерв — адрес «Курск»), сохранение JSON.

Запуск:  py egrkn.py --key ВАШ_КЛЮЧ --out egrkn-kursk.json
Ключ НЕ сохраняется в репозитории (аргумент или переменная среды MKRF_API_KEY).
Ctrl+C: частичные данные сохраняются.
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
ALIAS = '7705851331-egrkn'
DEFAULT_REGION = '46'
DEFAULT_OUT = 'егрокн-курск.json'
DUMP_FILE = 'opendata-индекс-версий.json'
SETS_FILE = 'егрокн-наборы.json'
SAMPLE_FILE = 'егрокн-образец.json'
UA = 'kryak-catalog/1.4 (catalog OKN Kursk oblast)'
KEYWORDS = ('культурного наследия', 'егрокн')


def log(msg):
    print(msg, flush=True)


def api_get(url, key, tries=3, timeout=300):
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
            return e.code, body[:300]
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


def is_version_doc(d):
    return isinstance(d, dict) and 'odSchema' in d and 'dataset' in d


def ver_int(d):
    v = d.get('version')
    return v if isinstance(v, int) else 0


def regnum_of(doc, region):
    """15-значный номер ЕГРОКН региона в документе ('' если нет)."""
    if not isinstance(doc, dict):
        return ''
    pat = re.compile(r'^%s\d{13}$' % region)
    for k, v in doc.items():
        if isinstance(v, str) and pat.match(v.strip()):
            return v.strip()
    return ''


def region_docs(items, region):
    by_reg, by_addr = [], []
    for x in items:
        if regnum_of(x, region):
            by_reg.append(x)
            continue
        s = json.dumps(x, ensure_ascii=False).lower() if isinstance(x, dict) else str(x).lower()
        if 'курская обл' in s or 'г. курск' in s or '"курск"' in s:
            by_addr.append(x)
    return by_reg, by_addr


def save_json(path, obj):
    try:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(obj, f, ensure_ascii=False, indent=1)
        log('сохранено: %s' % path)
        return True
    except OSError as e:
        log('%s не сохранён: %s' % (path, e))
        return False


def save_out(out_path, kept, region, note=None):
    out = {
        'source': 'opendata.mkrf.ru API v2 (ЕГРОКН)',
        'region': region,
        'fetched_at': datetime.datetime.now().isoformat(timespec='seconds'),
        'note': note,
        'count': len(kept),
        'objects': kept,
    }
    save_json(out_path, out)
    log('Записей региона: %d' % len(kept))


def save_sample(items, note):
    save_json(SAMPLE_FILE, {'note': note, 'sample': items[:30] if isinstance(items, list) else items})


def run(key, region, out_path):
    log('== ШАГ 1. Индекс версий наборов (один запрос) ==')
    code, body = api_get('%s/%s' % (BASE, urllib.parse.quote(ALIAS)), key)
    docs = parse_json(body) if code == 200 else None
    docs = first_list(docs) if docs is not None else None
    if not docs:
        log('индекс не получен: %s %s' % (code, shorten(body)))
        sys.exit(1)
    log('документов индекса: %d (GET %s)' % (len(docs), code))
    save_json(DUMP_FILE, docs)

    log('== ШАГ 2. Наборы ЕГРОКН (по названию у каждой версии) ==')
    matches = [d for d in docs if is_version_doc(d) and any(kw in str(d.get('name') or '').lower() for kw in KEYWORDS)]
    log('версий с ключевыми словами в названии: %d' % len(matches))
    groups = {}
    for d in matches:
        groups.setdefault(d['dataset'], []).append(d)
    cands = []
    for ds, g in groups.items():
        latest = max(g, key=ver_int)
        cands.append({
            'dataset': ds,
            'odSchema': latest.get('odSchema'),
            'last_version_id': latest.get('_id'),
            'max_version': ver_int(latest),
            'name': latest.get('name'),
            'modified': latest.get('modified'),
            'versions_count': len(g),
        })
    cands.sort(key=lambda c: str(c['modified'] or ''), reverse=True)
    log('уникальных наборов ЕГРОКН по названиям: %d' % len(cands))
    for i, c in enumerate(cands[:12]):
        log('%2d. %s\n     dataset=%s · odSchema=%s · max_version=%s · @%s · изменён %s (версий: %d)'
            % (i + 1, str(c['name'])[:110], c['dataset'], c['odSchema'], c['max_version'],
               c['last_version_id'], c['modified'], c['versions_count']))
    save_json(SETS_FILE, cands)

    log('== ШАГ 3. Матрица проб путей данных ==')
    attempts = []
    for form in ('$last', '$', '$first'):
        attempts.append(('алиас /%s' % form, '%s/%s/%s' % (BASE, urllib.parse.quote(ALIAS), form)))
    for c in cands[:3]:
        ds, od, vid, mv = c['dataset'], c['odSchema'], c['last_version_id'], c['max_version']
        d = urllib.parse.quote(str(ds))
        o = urllib.parse.quote(str(od)) if od else None
        attempts.append(('dataset/%s' % c['name'][:30], '%s/%s/$last' % (BASE, d)))
        if vid:
            attempts.append(('dataset/@id ' + c['name'][:25], '%s/%s/@%s' % (BASE, d, str(vid))))
        attempts.append(('dataset/%d ' % mv + c['name'][:25], '%s/%s/%d' % (BASE, d, mv)))
        if o:
            attempts.append(('odSchema/$last ' + c['name'][:22], '%s/%s/$last' % (BASE, o)))
            if vid:
                attempts.append(('odSchema/@id ' + c['name'][:22], '%s/%s/@%s' % (BASE, o, str(vid))))
            attempts.append(('odSchema/%d ' % mv + c['name'][:22], '%s/%s/%d' % (BASE, o, mv)))

    data_url = None
    seen = set()
    for label, url in attempts:
        if url in seen:
            continue
        seen.add(url)
        code, body = api_get(url, key)
        obj = parse_json(body) if code == 200 else None
        items = first_list(obj) if obj is not None else None
        verdict = '?'
        if items is None:
            verdict = shorten(body or '(пусто)', 160)
        elif items and is_version_doc(items[0]):
            verdict = 'индекс версий (%d шт.)' % len(items)
        else:
            verdict = 'ДАННЫЕ? записей: %d' % len(items)
            data_url = url
        log('ПРОБА %s → %s %s' % (label, code, url[:130]))
        log('    %s' % verdict)
        if items is not None and not (items and is_version_doc(items[0])):
            d0 = items[0] if items else None
            if d0 is not None:
                log('    ключи первого: %s' % (list(d0.keys())[:18] if isinstance(d0, dict) else type(d0).__name__))
                log('    пример: %s' % shorten(json.dumps(d0, ensure_ascii=False), 500))
            break
        time.sleep(0.3)

    if not data_url:
        log('\nОТЧЁТ: рабочий путь не найден. Пришлите в беседу: весь вывод,')
        log('%s (кандидаты) и %s (индекс) — настрою путь точно.' % (SETS_FILE, DUMP_FILE))
        return

    log('== ШАГ 4. Полная выгрузка по %s ==' % data_url)
    code, body = api_get(data_url, key)
    obj = parse_json(body) if code == 200 else None
    items = first_list(obj) if obj is not None else None
    if items is None:
        log('выгрузка не удалась: %s %s' % (code, shorten(body)))
        save_sample([], {'url': data_url, 'problem': 'full fetch failed'})
        return
    log('получено записей: %d (всего по мета: %s)' % (len(items), find_total(obj) or '—'))
    if len(items) < 1000:
        total = find_total(obj)
        if total and isinstance(total, int) and total > len(items):
            all_items, offset = list(items), len(items)
            try:
                while offset < total:
                    sep = '&' if '?' in data_url else '?'
                    code, body = api_get('%s%slimit=1000&offset=%d' % (data_url, sep, offset), key)
                    obj = parse_json(body) if code == 200 else None
                    page = first_list(obj) if obj is not None else None
                    if not page:
                        break
                    all_items.extend(page)
                    offset += len(page)
                    log('  … получено %d' % len(all_items))
                    if len(page) < 1000:
                        break
                    time.sleep(0.3)
                items = all_items
            except KeyboardInterrupt:
                log('  прервано — сохраняю полученное')
    by_reg, by_addr = region_docs(items, region)
    log('отбор: по регномеру %s — %d; по адресу «Курск» — %d' % (region, len(by_reg), len(by_addr)))
    chosen, how = (by_reg, 'regnum') if by_reg else (by_addr, 'address') if by_addr else (items, 'all')
    save_out(out_path, chosen, region, note={'url': data_url, 'filter': how})
    save_sample(chosen or items, note={'url': data_url, 'filter': how})
    log('\nГОТОВО. Пришлите файл %s в беседу — каталог будет наполнен данными ЕГРОКН.' % out_path)


def main():
    ap = argparse.ArgumentParser(description='Загрузка ЕГРОКН (opendata.mkrf.ru API v2), стратегия v6')
    ap.add_argument('--key', help='ключ API (или переменная окружения MKRF_API_KEY)')
    ap.add_argument('--region', default=DEFAULT_REGION, help='префикс номера ЕГРОКН (46 — Курская область)')
    ap.add_argument('--out', default=DEFAULT_OUT)
    args = ap.parse_args()
    key = args.key or os.environ.get('MKRF_API_KEY')
    if not key:
        ap.error('укажите --key или переменную окружения MKRF_API_KEY')
    try:
        run(key, args.region, args.out)
    except KeyboardInterrupt:
        log('\nПрервано.')


if __name__ == '__main__':
    main()
