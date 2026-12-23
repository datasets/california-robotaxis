#!/usr/bin/env python3
"""Build California robotaxi rides by month from the CPUC's quarterly reports.

The regulator's page links one ZIP per programme and quarter. Each holds, among
trip files we do not keep, a small month-level table for each company. This job
downloads only ZIPs that are new on the page or have changed (size or
Last-Modified) since the last run, one at a time, saves the month-level tables
to archive/monthly-tables/, deletes the ZIP, and rebuilds data/ from the saved
tables. `--all` downloads every ZIP again; `--offline` uses the saved tables.

Standard library only.
"""
import csv, datetime, hashlib, html, io, json, os, re, sys, tempfile, time
import urllib.parse, urllib.request, zipfile
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLES = os.path.join(ROOT, 'archive', 'monthly-tables')
LEDGER = os.path.join(ROOT, 'archive', 'source-files.csv')
PAGE = ('https://www.cpuc.ca.gov/regulatory-services/licensing/transportation-licensing-and-analysis-branch/'
        'autonomous-vehicle-programs/quarterly-reporting')
UA = {'User-Agent': 'DataHub (datahub.io)'}
PAUSE = 2  # seconds between requests
KM = 1.609344
HEADER = ['TotalTrips', 'TotalWaiting', 'TotalVMTPeriod1', 'TotalVMTPeriod2', 'TotalVMTPeriod3',
          'TotalPassengersCarried', 'TotalPMT']
CARRIERS = {'PSG0038152': 'Waymo', 'PSG0039080': 'Cruise', '0038380-P': 'Zoox', 'PSG0038380': 'Zoox', '0038380': 'Zoox'}
LEDGER_FIELDS = ['programme', 'period', 'url', 'size_bytes', 'last_modified', 'sha256', 'retrieved', 'monthly_tables']
# Pilot reports before April 2025 give monthly miles and passengers at most, never monthly trips.
PILOT_FROM = 2025, 4
MONTHS = 'January February March April May June July August September October November December'.split()


def request(url, method='GET'):
    for attempt in range(3):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA, method=method), timeout=300)
        except urllib.error.HTTPError:
            raise  # a refusal is reported, not retried
        except OSError:
            if attempt == 2:
                raise
            time.sleep(20)


def list_reports():
    """[(programme, period, url)] in page order, newest first within each programme."""
    page = request(PAGE).read().decode('utf-8', 'replace')
    text = re.sub(r'(?is)<(script|style).*?</\1>', '', page)
    start = text.rfind('Deployment Program Quarterly Reports')
    split = text.find('Pilot Program Quarterly Reports', start)
    assert 0 < start < split, 'the page no longer has the two report sections'
    out = []
    for programme, part in (('deployment', text[start:split]), ('pilot', text[split:])):
        for block in re.split(r'(?i)Reporting Period:', part)[1:]:
            plain = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', block)))  # tags can split a number
            m = re.match(r'\s*(\w+) \d+ ?, ?(\d{4})\s*\W+\s*(\w+) \d+ ?, ?(\d{4})', plain)
            assert m, 'cannot read the reporting period: ' + plain[:80]
            a, b = [(int(m[y]), MONTHS.index(m[n]) + 1) for n, y in ((1, 2), (3, 4))]
            if programme == 'pilot' and a < PILOT_FROM:
                continue
            urls = []
            for href in re.findall(r'href="([^"]+?\.zip[^"]*)"', block):
                href = html.unescape(href)
                if programme == 'deployment' and 'pilot' in href.lower():
                    continue  # a stray, empty link to an old pilot file sits in the March-May 2023 entry
                url = urllib.parse.quote(urllib.parse.urljoin(PAGE, href), safe=':/()%&?=')
                if url not in urls:
                    urls.append(url)
            assert urls, 'no ZIP for ' + plain[:80]
            for url in urls:
                out.append((programme, '%d-%02d/%d-%02d' % (a + b), url))
    return out


def read_ledger():
    if not os.path.exists(LEDGER):
        return {}
    with open(LEDGER, newline='') as f:
        return {r['url']: r for r in csv.DictReader(f)}


def xlsx_sheet(data, wanted):
    """Rows of one worksheet of an .xlsx, as text, without extra libraries."""
    ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    rel = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
    z = zipfile.ZipFile(io.BytesIO(data))
    ids = {s.get('name'): s.get(rel) for s in ET.fromstring(z.read('xl/workbook.xml')).iter(ns + 'sheet')}
    if wanted not in ids:
        return None
    target = next(r.get('Target') for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels')) if r.get('Id') == ids[wanted])
    path = target.lstrip('/') if target.startswith('/') else 'xl/' + target
    shared = []
    if 'xl/sharedStrings.xml' in z.namelist():
        for _, el in ET.iterparse(z.open('xl/sharedStrings.xml')):
            if el.tag == ns + 'si':
                shared.append(''.join(t.text or '' for t in el.iter(ns + 't')))
                el.clear()
    rows = []
    for row in ET.fromstring(z.read(path)).iter(ns + 'row'):
        cells = {}
        for c in row.iter(ns + 'c'):
            col = 0
            for ch in re.match(r'[A-Z]+', c.get('r'))[0]:
                col = col * 26 + ord(ch) - 64
            v = c.find(ns + 'v')
            if c.get('t') == 's' and v is not None:
                cells[col] = shared[int(v.text)]
            elif c.get('t') == 'inlineStr':
                cells[col] = ''.join(t.text or '' for t in c.iter(ns + 't'))
            elif v is not None:
                cells[col] = v.text
        if cells:
            rows.append([cells.get(i, '') for i in range(1, max(cells) + 1)])
    return rows


def monthly_tables(z, prefix=''):
    """(path inside the ZIP, rows) for every month-level table; no trip file is opened."""
    for info in z.infolist():
        path, base = prefix + info.filename, os.path.basename(info.filename)
        low = base.lower()
        if info.is_dir() or base.startswith('._') or '__macosx' in path.lower():
            continue
        if low.endswith('.zip'):
            yield from monthly_tables(zipfile.ZipFile(io.BytesIO(z.read(info))), path + '/')
        elif low.endswith('.csv') and 'month' in low and 'tract' not in low:
            assert info.file_size < 100_000, 'month-level table is unexpectedly large: ' + path
            yield path, list(csv.reader(io.StringIO(z.read(info).decode('utf-8-sig'))))
        elif low.endswith('.xlsx'):
            rows = xlsx_sheet(z.read(info), 'Month-Level')
            if rows:
                yield path, rows


def fetch(programme, period, url, tmp):
    zpath = os.path.join(tmp, 'report.zip')
    digest = hashlib.sha256()
    with request(url) as r, open(zpath, 'wb') as f:
        modified = r.headers.get('Last-Modified') or ''
        while chunk := r.read(1 << 20):
            f.write(chunk)
            digest.update(chunk)
    size = os.path.getsize(zpath)
    stem = re.sub(r'[^a-z0-9]+', '-', urllib.parse.unquote(url.split('/')[-1]).lower().replace('.zip', '')).strip('-')
    names = []
    try:
        with zipfile.ZipFile(zpath) as z:
            for n, (path, rows) in enumerate(monthly_tables(z)):
                rows = [[c.strip() for c in r] for r in rows if any(c.strip() for c in r)]
                name = '%s_%s_%s_%d.csv' % (programme, period.replace('/', '_'), stem, n + 1)
                with open(os.path.join(TABLES, name), 'w', newline='') as f:
                    w = csv.writer(f, lineterminator='\n')
                    w.writerow(['# ' + path])
                    w.writerows(rows)
                names.append(name)
    finally:
        os.remove(zpath)
    assert names, 'no month-level table in ' + url
    return dict(programme=programme, period=period, url=url, size_bytes=size, last_modified=modified,
                sha256=digest.hexdigest(), retrieved=datetime.date.today().isoformat(), monthly_tables=' '.join(names))


def refresh(everything):
    os.makedirs(TABLES, exist_ok=True)
    known, ledger = read_ledger(), []
    reports = list_reports()
    assert len(reports) >= 25, 'only %d reports on the page' % len(reports)
    fresh = 0
    with tempfile.TemporaryDirectory() as tmp:
        for programme, period, url in reports:
            time.sleep(PAUSE)
            old = known.get(url)
            if old and not everything:
                with request(url, 'HEAD') as r:
                    same = (r.headers.get('Last-Modified') == old['last_modified']
                            and r.headers.get('Content-Length') == str(old['size_bytes']))
                if same:
                    ledger.append(old)
                    continue
            for name in (old or {}).get('monthly_tables', '').split():
                p = os.path.join(TABLES, name)
                if os.path.exists(p):
                    os.remove(p)
            entry = fetch(programme, period, url, tmp)
            if old and old['sha256'] == entry['sha256']:
                entry['retrieved'] = old['retrieved']
            ledger.append(entry)
            fresh += 1
            print('read', programme, period, entry['size_bytes'], entry['monthly_tables'])
    periods = {(r['programme'], r['period']) for r in ledger}
    gone = [r for u, r in known.items() if (r['programme'], r['period']) not in periods]
    assert not gone, 'reports have left the page: ' + ', '.join(r['url'] for r in gone)
    ledger.sort(key=lambda r: (r['programme'], r['period'], r['url']))
    keep = {n for r in ledger for n in r['monthly_tables'].split()}
    for name in os.listdir(TABLES):
        if name.endswith('.csv') and name not in keep:
            os.remove(os.path.join(TABLES, name))
    with open(LEDGER, 'w', newline='') as f:
        w = csv.DictWriter(f, LEDGER_FIELDS, lineterminator='\n')
        w.writeheader()
        w.writerows(ledger)
    print('%d reports on the page, %d downloaded' % (len(reports), fresh))


def number(text):
    text = text.replace(',', '').strip()
    return None if text.upper() in ('', 'N/A', 'NULL') else float(text)


def whole(value):
    return '' if value is None else round(value)


def safety_driver(path, programme, company, month):
    low = path.lower()
    if 'driverless' in low:
        return 'no'
    if 'drivered' in low:
        return 'yes'
    if programme == 'deployment' and company == 'Cruise':
        return 'no'  # Cruise's Deployment rides ran under its Driverless Deployment permit
    if programme == 'deployment' and company == 'Waymo' and month < '2023-08':
        return 'yes'  # cover letters: "Waymo's Drivered AV Deployment"
    raise AssertionError('cannot tell whether there was a safety driver: ' + path)


def build():
    rows = {}
    for entry in read_ledger().values():
        a, b = entry['period'].split('/')
        for name in entry['monthly_tables'].split():
            with open(os.path.join(TABLES, name), newline='') as f:
                path, header, *body = list(csv.reader(f))
            path = path[0]
            assert not set(HEADER) - set(header), '%s: columns changed: %s' % (name, header)
            for raw in body:
                r = dict(zip(header, raw))
                if not r['Year'].strip(' -'):
                    assert not any(c.strip(' -') for c in raw[1:]), '%s: a row without a year has figures' % name
                    continue  # blank or dashed line: no service in the quarter
                month = '%d-%02d' % (float(r['Year']), float(r['Month']))
                assert a <= month <= b, '%s: %s is outside %s' % (name, month, entry['period'])
                code = r.get('TCPID', '')
                company = CARRIERS.get(code) if code else 'Waymo' if 'waymo' in path.lower() else None
                assert company and company.lower() in (path + entry['url']).lower(), 'company unclear (%s): %s' % (code, path)
                v = {k: number(r[k]) for k in HEADER}
                if v['TotalTrips'] is None or not (v['TotalTrips'] or v['TotalVMTPeriod3']):
                    continue  # no service that month
                key = month + '-01', company, entry['programme'], safety_driver(path, entry['programme'], company, month)
                assert key not in rows, 'two rows for %s' % (key,)
                missing = [k for k in HEADER if v[k] is None]
                assert not missing or entry['programme'] == 'pilot', '%s %s: missing %s' % (name, month, missing)
                parts = [v['TotalVMTPeriod%d' % n] for n in (1, 2, 3)]
                assert v['TotalPassengersCarried'] >= v['TotalTrips'] * .9, key
                assert v['TotalPMT'] >= v['TotalVMTPeriod3'] * .9, key
                rows[key] = dict(
                    month=key[0], company=company, programme=entry['programme'], safety_driver=key[3],
                    trips=round(v['TotalTrips']), passengers=round(v['TotalPassengersCarried']),
                    passenger_miles=round(v['TotalPMT']), passenger_km=round(v['TotalPMT'] * KM),
                    vehicle_miles='' if None in parts else round(sum(parts)), vehicle_miles_with_passengers=round(v['TotalVMTPeriod3']),
                    vehicle_miles_to_pickup=round(v['TotalVMTPeriod2']),
                    vehicle_miles_between_trips=whole(v['TotalVMTPeriod1']),
                    waiting_hours=whole(v['TotalWaiting']))
    rows = [rows[k] for k in sorted(rows)]
    paid = [r for r in rows if r['programme'] == 'deployment']
    months = sorted({r['month'] for r in paid})
    assert months[0] == '2022-03-01' and len(months) >= 55, months
    y, m = int(months[-1][:4]), int(months[-1][5:7])
    assert (y - 2022) * 12 + m - 2 == len(months), 'a month is missing'
    totals = []
    for month in months:
        t = {k: sum(r[k] for r in paid if r['month'] == month)
             for k in ('trips', 'passengers', 'passenger_miles', 'passenger_km', 'vehicle_miles', 'vehicle_miles_with_passengers')}
        totals.append(dict(month=month, **t, empty_miles_percent=round(100 - 100 * t['vehicle_miles_with_passengers'] / t['vehicle_miles'], 1)))
    for name, data in (('rides-by-company', rows), ('rides-monthly', totals)):
        with open(os.path.join(ROOT, 'data', name + '.csv'), 'w', newline='') as f:
            w = csv.DictWriter(f, list(data[0]), lineterminator='\n')
            w.writeheader()
            w.writerows(data)
        print(name, len(data), 'rows', data[0]['month'], 'to', data[-1]['month'])


if __name__ == '__main__':
    os.makedirs(os.path.join(ROOT, 'data'), exist_ok=True)
    if '--offline' not in sys.argv:
        refresh('--all' in sys.argv)
    build()
