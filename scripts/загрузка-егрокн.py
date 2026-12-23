#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Загрузка набора ЕГРОКН из Портала открытых данных Минкультуры России (API v2).

Портал: https://opendata.mkrf.ru
Спецификация: https://opendata.mkrf.ru/item/api
  - префикс всех запросов: https://opendata.mkrf.ru/v2
  - метод: GET, ответы: JSON
  - ключ передаётся в HTTP-заголовке X-API-KEY (письмо при выдаче ключа)

Что делает скрипт:
  1) проверяет ключ и находит набор данных ЕГРОКН;
  2) берёт последнюю версию набора (wildcard $last по спецификации);
  3) читает схему и индексы (для отладки);
  4) постранично выгружает документы и оставляет только объекты
     заданного региона (по префиксу регистрационного номера ЕГРОКН);
  5) сохраняет результат в JSON для каталога ОКН.

Запуск (ключ НЕ сохраняется в репозитории — только аргумент/переменная среды):
  python3 scripts/загрузка-егрокн.py --key ВАШ_КЛЮЧ
  python3 scripts/загрузка-егрокн.py --key ВАШ_КЛЮЧ --region 46 --out documents/каталог-окн/егрокн-курск.json

Коды ответов: 401 — неверный ключ; 502/503 — перегрузка/лимит частоты
(скрипт повторяет запрос с паузой).
"""
import argparse
import datetime
import json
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


def api_get(url, key, tries=6):
    """GET с заголовком X-API-KEY; повтор при 502/503; JSON-ответ."""
    req = urllib.request.Request(url, headers={
        'Accept': 'application/json',
        'X-API-KEY': key,
        'User-Agent': UA,
    })
    last_err = None
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                return json.loads(resp.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            body = ''
            try:
                body = e.read().decode('utf-8', 'replace')[:300]
            except Exception:
                pass
            if e.code in (502, 503):
                pause = 2 * attempt
                log('  … %s, пауза %s c (попытка %d/%d)' % (e.code, pause, attempt, tries))
                time.sleep(pause)
                last_err = e
                continue
            raise RuntimeError('HTTP %s на %s\n%s' % (e.code, url, body))
        except urllib.error.URLError as e:
            last_err = e
            log('  … сеть: %s, пауза %d c' % (e.reason, 2 * attempt))
            time.sleep(2 * attempt)
    raise RuntimeError('не удалось получить %s (%s)' % (url, last_err))


def first_list(obj):
    """Первый список в ответе (форма ответа может отличаться)."""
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


def dig(obj, *keys):
    """Значение по цепочке ключей (без исключений)."""
    cur = obj
    for k in keys:
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        else:
            return None
    return cur


def find_dataset(key, dataset_id):
    """Проверка ключа и поиск набора. Сначала прямой путь, затем список наборов."""
    for path in ('/datasets/%s' % dataset_id, '/%s' % dataset_id):
        try:
            info = api_get(BASE + urllib.parse.quote(path), key)
            log('OK: набор найден напрямую (%s)' % path)
            return dataset_id, info
        except RuntimeError as e:
            if 'HTTP 404' in str(e):
                continue
            raise
    log('Прямой путь не сработал — читаю список наборов…')
    for path in ('/datasets', '/'):
        try:
            listing = api_get(BASE + path, key)
            break
        except RuntimeError as e:
            if 'HTTP 404' in str(e):
                continue
            raise
    else:
        raise RuntimeError('не удалось получить список наборов')
    items = first_list(listing) or []
    for it in items:
        iid = str(dig(it, 'id') or dig(it, 'dataset_id') or dig(it, 'name') or '')
        title = str(dig(it, 'title') or dig(it, 'name') or '')
        if 'egrkn' in iid.lower() or 'ЕГРОКН' in title or 'реестр объектов культурного наследия' in title.lower():
            log('OK: набор найден в списке: %s — %s' % (iid, title))
            return iid, it
    raise RuntimeError('набор ЕГРОКН не найден в списке наборов (%d позиций); пришлите вывод списка' % len(items))


def probe_meta(key, ds, version):
    """Схема, индексы и пример документа — в лог (для отладки и интеграции)."""
    v = urllib.parse.quote(version)
    for name in ('schema', 'indices', 'sample', 'data?limit=1&offset=0'):
        try:
            meta = api_get('%s/datasets/%s/versions/%s/%s' % (BASE, urllib.parse.quote(ds), v, name), key)
            log('--- %s ---' % name)
            log(json.dumps(meta, ensure_ascii=False)[:1500])
        except RuntimeError as e:
            log('(%s недоступен: %s)' % (name, str(e).splitlines()[0]))


def page_url_variants(ds, version):
    v = urllib.parse.quote(version)
    d = urllib.parse.quote(ds)
    return [
        '%s/datasets/%s/versions/%s/data' % (BASE, d, v),
        '%s/%s/versions/%s/data' % (BASE, d, v),
    ]


def pull_all(key, ds, version, page_size, region):
    """Постраничная выгрузка с адаптацией имён параметров; фильтр по региону."""
    variants = page_url_variants(ds, version)
    param_sets = [
        ('limit', 'offset'),
        ('size', 'offset'),
        ('size', 'skip'),
        ('count', 'offset'),
    ]
    for base_url in variants:
        for lp, op in param_sets:
            url = '%s?%s=%d&%s=0' % (base_url, lp, page_size, op)
            try:
                first = api_get(url, key)
            except RuntimeError as e:
                log('вариант %s(%s=%d,%s=0): %s' % (base_url.split('.ru')[-1], lp, page_size, op, str(e).splitlines()[0]))
                continue
            items = first_list(first)
            if items is None:
                log('вариант %s: ответ без списка — пропуск' % base_url)
                continue
            log('OK: рабочий вариант запроса — %s?%s=N&%s=OFFSET' % (base_url.split('.ru')[-1], lp, op))
            meta_total = dig(first, 'meta', 'total') or dig(first, 'total') or dig(first, 'meta', 'count')
            log('всего документов в наборе (по метаданным): %s' % (meta_total if meta_total is not None else 'неизвестно'))
            kept, scanned, offset = [], 0, 0
            while True:
                url = '%s?%s=%d&%s=%d' % (base_url, lp, page_size, op, offset)
                page = items if offset == 0 else first_list(api_get(url, key))
                if not page:
                    break
                for doc in page:
                    scanned += 1
                    regnum = ''
                    for k, v in (doc.items() if isinstance(doc, dict) else []):
                        if k.lower().replace('_', '').replace('-', '') in ('regnum', 'регномер', 'регистрационныйномер', 'regnumber', 'номервреестре'):
                            regnum = str(v)
                            break
                    if regnum.startswith(region):
                        kept.append(doc)
                offset += len(page)
                if len(page) < page_size:
                    break
                if offset % (page_size * 10) == 0:
                    log('  … просмотрено %d, отобрано %d' % (scanned, len(kept)))
                time.sleep(0.3)
            log('Итого: просмотрено %d документов, отобрано по региону %s: %d' % (scanned, region, len(kept)))
            return kept, version
    raise RuntimeError('ни один вариант запроса не подошёл — пришлите вывод «probe» в баг-репорт')


def main():
    ap = argparse.ArgumentParser(description='Загрузка ЕГРОКН (opendata.mkrf.ru API v2)')
    ap.add_argument('--key', help='ключ API (или переменная окружения MKRF_API_KEY)')
    ap.add_argument('--dataset', default=DEFAULT_DATASET)
    ap.add_argument('--version', default='$last')
    ap.add_argument('--region', default=DEFAULT_REGION, help='префикс регномера (46 — Курская область)')
    ap.add_argument('--page-size', type=int, default=500)
    ap.add_argument('--out', default=DEFAULT_OUT)
    args = ap.parse_args()
    key = args.key or __import__('os').environ.get('MKRF_API_KEY')
    if not key:
        ap.error('укажите --key или переменную окружения MKRF_API_KEY (ключ из письма opendata.mkrf.ru)')

    log('== 1/4. Проверка ключа и набора данных ==')
    ds, info = find_dataset(key, args.dataset)

    log('== 2/4. Схема, индексы, пример документа ==')
    probe_meta(key, ds, args.version)

    log('== 3/4. Постраничная выгрузка (регион %s) ==' % args.region)
    kept, ver = pull_all(key, ds, args.version, args.page_size, args.region)

    log('== 4/4. Сохранение ==')
    out = {
        'source': 'opendata.mkrf.ru API v2 (ЕГРОКН)',
        'dataset': ds,
        'version': ver,
        'region': args.region,
        'fetched_at': datetime.datetime.now().isoformat(timespec='seconds'),
        'count': len(kept),
        'objects': kept,
    }
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False)
    log('Сохранено: %s (%d объектов Курской области)' % (args.out, len(kept)))
    log('Пришлите этот файл в беседу — каталог будет наполнен официальными данными ЕГРОКН.')


if __name__ == '__main__':
    try:
        main()
    except RuntimeError as e:
        log('ОШИБКА: %s' % e)
        sys.exit(1)
