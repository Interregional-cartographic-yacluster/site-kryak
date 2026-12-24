#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Загрузка ЕГРОКН из Портала открытых данных Минкультуры России (API v2).

Портал: https://opendata.mkrf.ru  ·  Спецификация: https://opendata.mkrf.ru/item/api
Префикс: https://opendata.mkrf.ru/v2 · GET · JSON · заголовок X-API-KEY.

Установлено по итогам запусков v1–v4:
  · /v2/7705851331-egrkn возвращает ИНДЕКС ВЕРСИЙ всех наборов (16712 док-в,
    ключи _id/created/dataset/odSchema/version/name/modified/downloadFormats),
    параметры limit/offset и любые фильтры ИГНОРИРУЮТСЯ — дамп целиком ~6 МБ;
  · среди них 384 версии наборов ЕГРОКН (dataset = внутренний mongo-id);
  · /v2/{mongo-id}/$last → 404 «Schema not found» (mongo-id не является схемой);
  · старый API v1 требует логин («Login disabled for …») — не используется.

Стратегия v5 (мало запросов):
  ШАГ 1. Один запрос — весь индекс версий (сохраняется в файл-справку);
  ШАГ 2. Группировка по dataset; для наборов ЕГРОКН берём последнюю версию
         (name/dataset/odSchema/version/modified) и печатаем список;
  ШАГ 3. Калибровка вида пути данных на первом документе индекса:
         /v2/{odSchema}/{version} и /v2/{odSchema}/$last;
  ШАГ 4. Пробуем пути данных наборов ЕГРОКН: /v2/7705851331-egrkn/$last,
         /v2/{odSchema}/{version}, /v2/{odSchema}/$last, /v2/{dataset}/{version};
         при успехе — полная выгрузка и отбор записей региона (регномер 46…,
         резерв — адрес «Курская область»); образец записей сохраняется всегда.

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
SAMPLE_FILE = 'егрокн-образец.json'
UA = 'kryak-catalog/1.3 (catalog OKN Kursk oblast)'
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


def regnum_of(doc, region):
    """15-значный номер ЕГРОКН региона в документе ('' если нет)."""
    if not isinstance(doc, dict):
        return ''
    pat = re.compile(r'^%s\d{13}$' % region)
    for k, v in doc.items():
        if not isinstance(v, str):
            continue
        kk = k.lower().replace('_', '').replace('-', '').replace(' ', '')
        if pat.match(v.strip()):
            return v.strip()
        if kk in ('regnum', 'регномер', 'регистрационныйномер', 'regnumber', 'номервреестре') and pat.match(v.strip()):
            return v.strip()
    return ''


def region_docs(items, region):
    by_reg, by_addr = [], []
    for x in items:
        if regnum_of(x, region):
            by_reg.append(x)
            continue
        s = json.dumps(x, ensure_ascii=False).lower() if isinstance(x, dict) else str(x).lower()
        if 'курская обл' in s or 'г. курск' in s or 'г. курске' in s or '"курск"' in s:
            by_addr.append(x)
    return by_reg, by_addr


def probe_url(key, url, region, label):
    """Один запрос; определяет, данные ли это (не индекс версий)."""
    code, body = api_get(url, key)
    obj = parse_json(body) if code == 200 else None
    items = first_list(obj) if obj is not None else None
    log('%s → %s %s' % (label, code, url[:150]))
    if items is None:
        log('    %s' % shorten(body or '(пусто)'))
        return None
    log('    записей в ответе: %d · всего (мета): %s' % (len(items), find_total(obj) or '—'))
    d0 = items[0] if items else None
    if isinstance(d0, dict):
        log('    ключи первого: %s' % list(d0.keys())[:18])
    if items and is_version_doc(d0):
        log('    (это индекс версий, не данные набора)')
        return None
    hits = sum(1 for x in items if regnum_of(x, region))
    log('    записей региона %s: %d' % (region, hits))
    if d0 is not None:
        log('    пример: %s' % shorten(json.dumps(d0, ensure_ascii=False), 600))
    return {'url': url, 'items': items, 'obj': obj}


def full_items(key, url, first_probe, region, out_path):
    """Полная выгрузка: сервер либо отдаёт всё сразу (параметры игнорируются),
    либо поддерживает limit/offset — покрываются оба случая."""
    items = first_probe['items']
    if len(items) > 1000:
        log('параметры игнорируются — весь набор уже в одном ответе (%d записей)' % len(items))
        return items
    sep = '&' if '?' in url else '?'
    total = find_total(first_probe['obj'])
    all_items, offset = list(items), len(items)
    try:
        while total is None or offset < (total or 0):
            code, body = api_get('%s%slimit=1000&offset=%d' % (url, sep, offset), key)
            obj = parse_json(body) if code == 200 else None
            page = first_list(obj) if obj is not None else None
            if not page:
                if code != 200:
                    log('  страница offset=%d: %s %s' % (offset, code, shorten(body)))
                break
            all_items.extend(page)
            offset += len(page)
            if offset % 10000 < 1000:
                log('  … получено %d' % len(all_items))
            if len(page) < 1000:
                break
    except KeyboardInterrupt:
        log('  прервано — сохраняю полученное')
    log('получено записей: %d' % len(all_items))
    return all_items


def save(out_path, kept, region, note=None):
    out = {
        'source': 'opendata.mkrf.ru API v2 (ЕГРОКН)',
        'region': region,
        'fetched_at': datetime.datetime.now().isoformat(timespec='seconds'),
        'note': note,
        'count': len(kept),
        'objects': kept,
    }
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False)
    log('Сохранено: %s (%d объектов региона %s)' % (out_path, len(kept), region))


def save_sample(items, note):
    try:
        with open(SAMPLE_FILE, 'w', encoding='utf-8') as f:
            json.dump({'note': note, 'sample': items[:30]}, f, ensure_ascii=False, indent=1)
        log('Образец первых записей: %s (пришлите его, если полная выгрузка не удалась)' % SAMPLE_FILE)
    except OSError as e:
        log('образец не сохранён: %s' % e)


def run(key, region, out_path):
    log('== ШАГ 1. Индекс версий наборов (один запрос, ~6 МБ) ==')
    code, body = api_get('%s/%s' % (BASE, urllib.parse.quote(ALIAS)), key)
    docs = parse_json(body) if code == 200 else None
    docs = first_list(docs) if docs is not None else None
    if not docs:
        log('индекс не получен: %s %s' % (code, shorten(body)))
        log('\nОТЧЁТ: пришлите этот вывод в беседу.')
        sys.exit(1)
    log('получено документов индекса: %d' % len(docs))
    try:
        with open(DUMP_FILE, 'w', encoding='utf-8') as f:
            json.dump(docs, f, ensure_ascii=False)
        log('копия индекса сохранена для справки: %s' % DUMP_FILE)
    except OSError as e:
        log('копия индекса не сохранена: %s' % e)

    log('== ШАГ 2. Наборы ЕГРОКН в индексе ==')
    groups = {}
    for d in docs:
        if isinstance(d, dict) and d.get('dataset'):
            groups.setdefault(d['dataset'], []).append(d)
    log('уникальных наборов в индексе: %d' % len(groups))
    egrkn = []
    for ds, g in groups.items():
        latest = max(g, key=lambda d: ((d.get('version') if isinstance(d.get('version'), int) else 0), str(d.get('modified') or '')))
        name = str(latest.get('name') or '')
        if any(kw in name.lower() for kw in KEYWORDS) or 'егрокн' in name.lower():
            egrkn.append({
                'dataset': ds,
                'odSchema': latest.get('odSchema'),
                'version': latest.get('version'),
                'name': name,
                'modified': latest.get('modified'),
                'versions_count': len(g),
            })
    egrkn.sort(key=lambda c: str(c['modified'] or ''), reverse=True)
    log('наборов с «культурного наследия/ЕГРОКН» в названии: %d' % len(egrkn))
    for i, c in enumerate(egrkn[:15]):
        log('%2d. %s\n     dataset=%s · odSchema=%s · version=%s · изменён %s (версий в индексе: %d)'
            % (i + 1, c['name'][:110], c['dataset'], c['odSchema'], c['version'], c['modified'], c['versions_count']))

    log('== ШАГ 3. Калибровка пути данных (на первом документе индекса) ==')
    calib_doc = next((d for d in docs if isinstance(d, dict) and d.get('odSchema')), None)
    calib_ok = False
    if calib_doc:
        u = '%s/%s/%s' % (BASE, urllib.parse.quote(str(calib_doc['odSchema'])), urllib.parse.quote(str(calib_doc.get('version') or 1)))
        r = probe_url(key, u, region, 'КАЛИБРОВКА /v2/{odSchema}/{version}')
        calib_ok = bool(r)
        if calib_ok:
            log('    >>> вид пути /v2/{odSchema}/{version} подтверждён <<<')

    log('== ШАГ 4. Данные ЕГРОКН ==')
    attempts = [('%s/$last (алиас набора)' % ALIAS, '%s/%s/%s' % (BASE, urllib.parse.quote(ALIAS), urllib.parse.quote('$last')))]
    for c in egrkn[:4]:
        od, ds, ver = c['odSchema'], c['dataset'], c['version']
        if calib_ok and od is not None and isinstance(ver, int):
            attempts.append(('%s v%s ({odSchema}/{version})' % (c['name'][:40], ver),
                             '%s/%s/%s' % (BASE, urllib.parse.quote(str(od)), ver)))
        if od is not None:
            attempts.append(('%s ({odSchema}/$last)' % c['name'][:40],
                             '%s/%s/%s' % (BASE, urllib.parse.quote(str(od)), urllib.parse.quote('$last'))))
    last_data_probe = None
    try:
        for label, url in attempts:
            r = probe_url(key, url, region, 'ПРОБА: %s' % label)
            if not r:
                continue
            last_data_probe = r
            items = full_items(key, url, r, region, out_path)
            by_reg, by_addr = region_docs(items, region)
            log('отбор: по регномеру %s — %d; по адресу «Курск» — %d' % (region, len(by_reg), len(by_addr)))
            if by_reg or by_addr:
                save(out_path, by_reg or by_addr, region, note={'url': url, 'filter': 'regnum' if by_reg else 'address'})
                save_sample(by_reg or by_addr, note={'url': url})
                log('\nГОТОВО. Пришлите файл %s в беседу — каталог будет наполнен данными ЕГРОКН.' % out_path)
                return
            log('данные получены, но записей региона не видно — сохраняю образец структуры')
            save_sample(items, note={'url': url, 'problem': 'region filter empty'})
    except KeyboardInterrupt:
        log('\nпрервано пользователем')
    log('\nОТЧЁТ: рабочий путь данных не найден автоматически.')
    log('Пришлите в беседу: весь вывод скрипта и файл %s (если создавался).' % DUMP_FILE)


def main():
    ap = argparse.ArgumentParser(description='Загрузка ЕГРОКН (opendata.mkrf.ru API v2), стратегия v5')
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
