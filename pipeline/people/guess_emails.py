#!/usr/bin/env python3
"""For each named decision-maker (enrich/people_final.json): try first@, first.last@, flast@, firstl@ at the
business's own domain with MillionVerifier; keep only "ok". Domains whose general inbox is catch-all are
skipped (a guess can't be confirmed there). Cached in enrich/name_email.jsonl."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import csv, glob, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request
import concurrent.futures as cf
D = os.environ.get('LEADS_CSV_DIR', 'data/csv')
KEY = (os.environ.get('MV_KEY') or open(os.path.expanduser('~/.config/lead-pipeline/millionverifier-key')).read()).strip()
dom = lambda u: urllib.parse.urlparse(u if '://' in u else 'http://' + u).netloc.lower().split(':')[0].removeprefix('www.')
strip = lambda s: ''.join(c for c in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(c)).lower()
deliv = {}
for f in glob.glob(f'{D}/verified-*.csv'):
    for r in csv.DictReader(open(f, encoding='utf-8-sig')):
        d = dom(r.get('website') or '')
        if d: deliv[d] = r.get('deliverability') or ''
if '--rest' in sys.argv:   # full-list businesses too
    from people.enrich_people_li import rest_domains
    for d, v in rest_domains().items(): deliv.setdefault(d, v)
people = json.load(open('data/cache/people_final.json'))
tried = {}
if os.path.exists('data/cache/name_email.jsonl'):
    for l in open('data/cache/name_email.jsonl', encoding='utf-8'):
        x = json.loads(l); tried[(x['domain'], x.get('name', ''))] = x
def patterns(p, d):
    f = re.sub(r'[^a-z]', '', strip(p['first'].split()[0] if p['first'] else ''))
    l = re.sub(r'[^a-z]', '', strip(p['last'].split()[-1] if p['last'] else ''))
    if len(f) < 2: return []
    out = [f'{f}@{d}']
    if l and l != f: out += [f'{f}.{l}@{d}', f'{f[0]}{l}@{d}', f'{f}{l[0]}@{d}']
    return out
def mv(e):
    for _ in range(3):
        try:
            with urllib.request.urlopen(f'https://api.millionverifier.com/api/v3/?api={KEY}&email={urllib.parse.quote(e)}&timeout=20', timeout=40) as r:
                return json.load(r).get('result')
        except Exception: time.sleep(2)
def guess(item):
    d, p = item
    if p.get('site_email'): return {'domain': d, 'name': p['name'], 'email': p['site_email'], 'result': mv(p['site_email']) or ''}
    for e in patterns(p, d):
        r = mv(e)
        if r == 'ok': return {'domain': d, 'name': p['name'], 'email': e, 'result': 'ok'}
        if r == 'catch_all': return {'domain': d, 'name': p['name'], 'email': '', 'result': 'catch_all'}
    return {'domain': d, 'name': p['name'], 'email': '', 'result': 'none'}
jobs = [(d, p) for d, p in people.items() if (d, p['name']) not in tried and deliv.get(d) == 'ok']
# guesses are optional: keep a reserve of MillionVerifier credits for verifying shortlists 
RESERVE = 2000
with urllib.request.urlopen(f'https://api.millionverifier.com/api/v3/credits?api={KEY}', timeout=20) as _r: _cred = json.load(_r)['credits']
budget = max(0, (_cred - RESERVE) // 3)          # ~3 checks per person on average
if len(jobs) > budget:
    print(f'only {_cred} credits left: guessing for {budget} of {len(jobs)} people, keeping {RESERVE} for verification', flush=True)
    jobs = jobs[:budget]
print(f'{len(jobs)} people to try', flush=True)
hit = 0
with open('data/cache/name_email.jsonl', 'a', encoding='utf-8') as out, cf.ThreadPoolExecutor(12) as ex:
    for i, r in enumerate(ex.map(guess, jobs), 1):
        out.write(json.dumps(r, ensure_ascii=False) + '\n'); out.flush(); hit += bool(r['email']) and r['result'] == 'ok'
        if i % 100 == 0: print(i, 'tried,', hit, 'found', flush=True)
print('done,', hit, 'personal emails found', flush=True)
