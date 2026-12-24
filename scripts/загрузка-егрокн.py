#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Загрузка набора ЕГРОКН из Портала открытых данных Минкультуры России (API v2).

Портал: https://opendata.mkrf.ru  ·  Спецификация: https://opendata.mkrf.ru/item/api
Префикс: https://opendata.mkrf.ru/v2 · GET · JSON · заголовок X-API-KEY.

Скрипт сам подбирает рабочую структуру запроса (перебирает документированные
и альтернативные пути, включая wildcard версии $last), постранично выгружает
документы и сохраняет объекты региона в JSON для каталога ОКН.

Запуск:
  py egrkn.py --key ВАШ_КЛЮЧ --out egrkn-kursk.json
  (или python3 scripts/загрузка-егрокн.py --key … --region 46)

Ключ НЕ сохраняется в репозитории — только аргумент/переменная среды MKRF_API_KEY.
Коды ответов: 401 — неверный/неактивированный ключ; 400 — неверная структура
запроса (скрипт пробует следующие варианты); 502/503 — повтор с паузой.
"""
import argparse
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = 'https://opendata.mkrf.ru/v2'
DEFAULT_DATASET = '7705851331-egrkn'
DEFAULT_REGION = '46'
DEFAULT_OUT = 'documents/каталог-окн/егрокн-курск.json'
UA = 'kryak-catalog/1.0 (catalog OKN Kursk oblast)'


def log(msg):
    print(msg, flush=True)


def api_get(url, key, tries=5, timeout=90):
    """GET с X-API-KEY; повтор при 502/503 и сетевых сбоях; возврат (код, текст)."""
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
                pause = 2 * attempt
                log('  … %s, пауза %s c (попытка %d/%d)' % (e.code, pause, attempt, tries))
                time.sleep(pause)
                continue
            return e.code, body[:400]
        except (urllib.error.URLError, OSError) as e:
            reason = getattr(e, 'reason', e)
            log('  … сеть: %s, пауза %d c' % (reason, 2 * attempt))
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


def shorten(s, n=220):
    s = ' '.join(str(s).split())
    return s[:n] + ('…' if len(s) > n else '')


# --- Кандидаты путей -------------------------------------------------------

def data_candidates(ds):
    d = urllib.parse.quote(ds)
    last = urllib.parse.quote('$last')
    return [
        '%s/%s/%s' % (BASE, d, last),
        '%s/%s/versions/%s' % (BASE, d, last),
        '%s/%s/versions/%s/data' % (BASE, d, last),
        '%s/datasets/%s/versions/%s/data' % (BASE, d, last),
        '%s/%s' % (BASE, d),
        '%s/%s/versions' % (BASE, d),
    ]


def list_candidates():
    return ['%s/datasets' % BASE, '%s' % BASE]


# --- Этапы -----------------------------------------------------------------

def find_dataset(key, ds):
    """Возвращает (dataset_id, data_base_url) — базовый URL для пагинации."""
    log('пробую пути данных набора %s…' % ds)
    for url in data_candidates(ds):
        code, body = api_get(url + '?limit=2&offset=0', key)
        head = shorten(body)
        if code == 200:
            obj = parse_json(body)
            if obj is not None and first_list(obj) is not None:
                log('РАБОЧИЙ ПУТЬ ДАННЫХ: %s' % url)
                return ds, url, obj
            log('  200, но без списка: %s' % head)
        else:
            log('  %s %s → %s' % (code, url.split('.ru')[-1], head))
    log('пути данных не подошли — ищу внутренний id набора в списке наборов…')
    for url in list_candidates():
        code, body = api_get(url, key)
        if code != 200:
            log('  %s %s → %s' % (code, url.split('.ru')[-1], shorten(body)))
            continue
        low = body.lower()
        if 'egrkn' not in low and 'культурного наследия' not in low:
            log('  %s: список без «egrkn» (%d байт) — пробую дальше' % (url.split('.ru')[-1], len(body)))
            continue
        obj = parse_json(body)
        items = first_list(obj) or []
        log('список наборов получен: %d позиций; ищу ЕГРОКН…' % len(items))
        found = None
        for it in items:
            blob = json.dumps(it, ensure_ascii=False).lower()
            if 'egrkn' in blob or 'реестр объектов культурного наследия' in blob:
                found = it
                break
        if not found:
            log('в списке нет набора с «egrkn»; первые id: %s' % shorten([ (dig(x,'id') or dig(x,'name')) for x in items[:10] ]))
            continue
        iid = str(dig(found, 'id') or dig(found, 'dataset_id') or dig(found, 'name') or ds)
        title = dig(found, 'title') or dig(found, 'name') or ''
        log('НАЙДЕН НАБОР: id=%s · %s' % (iid, title))
        log('пробую пути данных с внутренним id…')
        for url2 in data_candidates(iid):
            code2, body2 = api_get(url2 + '?limit=2&offset=0', key)
            if code2 == 200 and parse_json(body2) is not None and first_list(parse_json(body2)) is not None:
                log('РАБОЧИЙ ПУТЬ ДАННЫХ: %s' % url2)
                return iid, url2, parse_json(body2)
            log('  %s %s → %s' % (code2, url2.split('.ru')[-1], shorten(body2)))
    return None


def probe_meta(key, ds_id, data_base):
    """Лучшие усилия: показать схему/индексы/пример — в лог."""
    rest = data_base.split('.ru')[-1]
    for suffix in ('/schema', '/indices', '/sample'):
        code, body = api_get(BASE + rest + suffix, key, tries=2)
        log('--- %s%s → %s ---' % (rest, suffix, code))
        if code == 200:
            log(shorten(body, 1200))


def pull_all(key, data_base, page_size, region):
    param_sets = [('limit', 'offset'), ('size', 'offset'), ('size', 'skip'), ('count', 'offset')]
    for lp, op in param_sets:
        url = '%s?%s=%d&%s=0' % (data_base, lp, page_size, op)
        code, body = api_get(url, key)
        obj = parse_json(body) if code == 200 else None
        items = first_list(obj) if obj is not None else None
        if items is None:
            log('пагинация %s=%d,%s=0 → %s %s' % (lp, page_size, op, code, shorten(body)))
            continue
        log('РАБОЧАЯ ПАГИНАЦИЯ: %s=N&%s=OFFSET' % (lp, op))
        total = dig(obj, 'meta', 'total') or dig(obj, 'total') or dig(obj, 'meta', 'count')
        log('всего документов в наборе: %s' % (total if total is not None else 'неизвестно'))
        kept, scanned, offset = [], 0, 0
        while True:
            if offset == 0:
                page = items
            else:
                code2, body2 = api_get('%s?%s=%d&%s=%d' % (data_base, lp, page_size, op, offset), key)
                obj2 = parse_json(body2) if code2 == 200 else None
                page = first_list(obj2) if obj2 is not None else None
                if page is None:
                    log('страница на offset=%d не получена (%s) — остановка выгрузки' % (offset, code2))
                    break
            if not page:
                break
            for doc in page:
                scanned += 1
                regnum = ''
                if isinstance(doc, dict):
                    for k, v in doc.items():
                        kk = k.lower().replace('_', '').replace('-', '').replace(' ', '')
                        if kk in ('regnum', 'регномер', 'регистрационныйномер', 'regnumber', 'номервреестре', 'регномерегрокн'):
                            regnum = str(v or '')
                            break
                if regnum.startswith(region):
                    kept.append(doc)
            offset += len(page)
            if len(page) < page_size:
                break
            if scanned % (page_size * 5) == 0:
                log('  … просмотрено %d, отобрано %d' % (scanned, len(kept)))
            time.sleep(0.3)
        log('Итого: просмотрено %d, отобрано по региону %s: %d' % (scanned, region, len(kept)))
        return kept
    raise RuntimeError('рабочая пагинация не найдена — пришлите весь вывод скрипта')


def main():
    ap = argparse.ArgumentParser(description='Загрузка ЕГРОКН (opendata.mkrf.ru API v2)')
    ap.add_argument('--key', help='ключ API (или переменная окружения MKRF_API_KEY)')
    ap.add_argument('--dataset', default=DEFAULT_DATASET)
    ap.add_argument('--region', default=DEFAULT_REGION, help='префикс регномера (46 — Курская область)')
    ap.add_argument('--page-size', type=int, default=500)
    ap.add_argument('--out', default=DEFAULT_OUT)
    args = ap.parse_args()
    key = args.key or os.environ.get('MKRF_API_KEY')
    if not key:
        ap.error('укажите --key или переменную окружения MKRF_API_KEY (ключ из письма opendata.mkrf.ru)')

    log('== 1/3. Проверка ключа и поиск рабочего пути данных ==')
    found = find_dataset(key, args.dataset)
    if not found:
        log('\nОТЧЁТ ДЛЯ БАГ-РЕПОРТА: ни один путь не вернул список данных.')
        log('Пришлите весь вывод этой команды (ключ не печатается).')
        sys.exit(1)
    ds_id, data_base, first_obj = found

    log('== 2/3. Схема и пример документа (для интеграции) ==')
    probe_meta(key, ds_id, data_base)
    log('Пример документа: %s' % shorten(json.dumps((first_list(first_obj) or [None])[0], ensure_ascii=False), 1000))

    log('== 3/3. Постраничная выгрузка (регион %s) ==' % args.region)
    kept = pull_all(key, data_base, args.page_size, args.region)

    out = {
        'source': 'opendata.mkrf.ru API v2 (ЕГРОКН)',
        'dataset': ds_id,
        'region': args.region,
        'fetched_at': datetime.datetime.now().isoformat(timespec='seconds'),
        'count': len(kept),
        'objects': kept,
    }
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False)
    log('\nСохранено: %s (%d объектов региона %s)' % (args.out, len(kept), args.region))
    log('Пришлите этот файл в беседу — каталог будет наполнен данными ЕГРОКН.')


if __name__ == '__main__':
    try:
        main()
    except RuntimeError as e:
        log('ОШИБКА: %s' % e)
        sys.exit(1)
