#!/usr/bin/env python3
"""Free verification through treg's ContactOut verifier (no MillionVerifier credits). Slow on purpose: it rate-limits.
Order: backup addresses for invalid rows, then unknowns, then shortlist emails never verified.
Results go into enrich/mv_cache.jsonl (same format, `via: contactout`), so every export picks them up.
Status map: valid→ok, accept_all→catch_all, invalid→invalid, anything else→unknown."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import csv, glob, json, os, subprocess, time
D = os.environ.get('LEADS_CSV_DIR', 'data/csv')
CACHE = 'data/cache/mv_cache.jsonl'
MAP = {'valid': 'ok', 'accept_all': 'catch_all', 'invalid': 'invalid'}
cache = {}
for l in open(CACHE, encoding='utf-8'):
    d = json.loads(l); cache[d['email']] = d
def emails(pattern, field='email', cond=lambda r: True):
    out = []
    for f in glob.glob(pattern):
        for r in csv.DictReader(open(f, encoding='utf-8-sig')):
            e = (r.get(field) or '').strip().lower()
            if e and cond(r): out.append(e)
    return out
todo = []
todo += [e for e in emails(f'{D}/invalid/*.csv', 'alt_email') if e not in cache]                       # 1. backup addresses
todo += [e for e in emails(f'{D}/unknown/*.csv') if cache.get(e, {}).get('via') != 'contactout']        # 2. unknowns (second opinion)
todo += [e for e in emails(f'{D}/unverified/*-shortlist.csv') if e not in cache]                        # 3. shortlists never verified
todo = list(dict.fromkeys(todo))
print(f'{len(todo)} to check', flush=True)
wait, n, res = 1.0, 0, {}
with open(CACHE, 'a', encoding='utf-8') as out:
    for e in todo:
        for attempt in range(6):
            r = subprocess.run(['treg', '--json', 'call', 'contactout.people.email.verify', '--method', 'GET', '--query', f'email={e}'],
                               capture_output=True, text=True, timeout=60)
            try: j = json.loads(r.stdout); st = j['_treg'].get('http_status')
            except Exception: st = None; j = {}
            if st == 429 or st is None:
                wait = min(wait * 2, 60); time.sleep(wait); continue
            break
        else:
            print('stopped: still rate-limited', flush=True); break
        status = ((j.get('result') or {}).get('data') or {}).get('status', '') if st == 200 else ''
        result = MAP.get(status, 'unknown')
        rec = {'email': e, 'result': result, 'subresult': status, 'via': 'contactout', 'checked': time.strftime('%Y-%m-%d')}
        out.write(json.dumps(rec) + '\n'); out.flush()
        n += 1; res[result] = res.get(result, 0) + 1
        wait = max(1.0, wait * 0.8); time.sleep(wait)
        if n % 100 == 0: print(n, 'checked', res, flush=True)
print('done', n, res, flush=True)
