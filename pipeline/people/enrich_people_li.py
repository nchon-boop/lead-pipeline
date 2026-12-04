#!/usr/bin/env python3
"""Named decision-maker for every business on the verified lists (data/csv/verified-*.csv).

Step 1 — who: QuickEnrich's LinkedIn-backed people search through treg (free), batched 40 company domains
         per call and filtered to leadership titles. Per business we keep the most senior person:
         owner / founder / CEO / director general first, then finance, then other directors / managers.
Step 2 — their email: the usual address formats at the business's own domain (first@, first.last@,
         flast@, firstl@), each checked with MillionVerifier; only a result of "ok" is kept, and domains
         that accept everything (catch-all) are skipped because a guess can't be confirmed there.

Results cache in enrich/people_li.jsonl (one row per domain) and enrich/name_email.jsonl; re-runs only
do new work.   python3 enrich_people_li.py [--no-email]
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import csv, glob, json, os, re, subprocess, sys, time, unicodedata, urllib.parse, urllib.request
import concurrent.futures as cf

D = os.environ.get('LEADS_CSV_DIR', 'data/csv')
PEOPLE = 'data/cache/people_li.jsonl'
NAMEMAIL = 'data/cache/name_email.jsonl'
TITLES = ['director', 'directora', 'dueño', 'dueña', 'propietario', 'propietaria', 'fundador', 'fundadora', 'cofundador', 'ceo',
          'socio', 'socia', 'gerente general', 'presidente', 'presidenta', 'owner', 'founder', 'co-founder', 'managing',
          'cfo', 'finanzas', 'administrador', 'administradora', 'gerente', 'general manager', 'rector', 'rectora', 'coordinador general']

def dom(u):
    try: return urllib.parse.urlparse(u if '://' in u else 'http://' + u).netloc.lower().split(':')[0].removeprefix('www.')
    except Exception: return ''

def rank(title):
    t = (title or '').lower()
    if re.search(r'recursos humanos|\brh\b|human|talent|reclut|marketing|ventas|sales|comercial|operaciones|sistemas|\bti\b|it |compras|logíst|logistic|calidad|mantenimiento|seguridad|regional|region|sucursal|planta|proyecto|promoci|riesgo|risk|product owner|producto|subdirector|sub-director|academic|académ|escuela|innovaci|tecnolog|digital|diseño|design|e-commerce|ecommerce|comisi|committee|division|división|mercadeo|registro|jur[ií]dic|legal|secretari|spa\b|conocimiento|desarrollo empresarial|adjunto|t[eé]cnic|establecimiento|cultural|social|deport|entrenador|coach|acad[eé]mic', t):
        base = 4
    else:
        base = 3
    if re.search(r'dueñ|propietari|(?<!product )\bowner\b|fundador|founder|ceo|chief executive|presidente|presidenta|director(a)? general|gerente general|general manager|managing director|\bsocio\b|\bsocia\b|\brector', t):
        return 0 if base == 3 else 2
    if re.search(r'cfo|finanz|financ|contralor|administraci[oó]n y finanzas|tesor', t): return 1
    if re.search(r'director|directora', t): return base - 1
    return base

def search(domains):
    body = {'company_url': {'include': domains, 'exclude': []}, 'title': {'include': TITLES, 'exclude': []}, 'per_page': 100}
    rows, cursor = [], None
    for _ in range(8):
        if cursor: body['cursor'] = cursor
        r = subprocess.run(['treg', '--json', 'call', 'quickenrich.people.search', '--data', json.dumps(body)], capture_output=True, text=True, timeout=180)
        try: j = json.loads(r.stdout)
        except Exception: return rows, 'parse'
        if j['_treg'].get('http_status') != 200: return rows, f"http {j['_treg'].get('http_status')}"
        res = j['result']; rows += res.get('data') or []
        meta = res.get('meta') or {}
        if not meta.get('has_more'): break
        cursor = meta.get('next_cursor')
        if not cursor: break
    return rows, ''

def strip(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(c)).lower()

def patterns(first, last, d):
    f, l = re.sub(r'[^a-z]', '', strip(first.split()[0] if first else '')), re.sub(r'[^a-z]', '', strip(last.split()[0] if last else ''))
    if not f: return []
    out = [f'{f}@{d}']
    if l: out += [f'{f}.{l}@{d}', f'{f[0]}{l}@{d}', f'{f}{l[0]}@{d}']
    return out

def rest_domains():
    """{domain: ok|catch_all} for every full-list business in csv/unverified/ whose email MillionVerifier passed."""
    mvc = {}
    for l in open('data/cache/mv_cache.jsonl', encoding='utf-8'):
        x = json.loads(l); mvc[x['email']] = x['result']
    out = {}
    for f in glob.glob(f'{D}/unverified/*.csv'):
        if 'shortlist' in f or 'first20' in f: continue
        for r in csv.DictReader(open(f, encoding='utf-8-sig')):
            d, v = dom(r.get('website') or ''), mvc.get((r.get('email') or '').strip().lower())
            if d and v in ('ok', 'catch_all'): out.setdefault(d, v)
    return out

def main():
    # businesses on the verified lists
    biz = {}
    for f in glob.glob(f'{D}/verified-*.csv'):
        for r in csv.DictReader(open(f, encoding='utf-8-sig')):
            d = dom(r.get('website') or '')
            if d: biz.setdefault(d, r.get('deliverability') or '')
    if '--rest' in sys.argv:   # also the full lists, sendable emails only (MillionVerifier cache)
        for d, v in rest_domains().items(): biz.setdefault(d, v)
    done = {}
    if os.path.exists(PEOPLE):
        for l in open(PEOPLE, encoding='utf-8'):
            x = json.loads(l); done[x['domain']] = x
    todo = sorted(d for d in biz if d not in done)
    print(f'{len(biz)} businesses, {len(done)} already looked up, {len(todo)} to search', flush=True)
    batches = [todo[i:i + 40] for i in range(0, len(todo), 40)]
    found = 0
    with open(PEOPLE, 'a', encoding='utf-8') as out:
        for bi, b in enumerate(batches, 1):
            rows, err = search(b)
            if err: print('batch', bi, 'error', err, flush=True); time.sleep(5)
            by = {}
            for p in rows:
                d = dom(p.get('company_url') or '') or (p.get('email_domain') or '').lower()
                d = next((x for x in b if d == x or d.endswith('.' + x) or x.endswith('.' + d)), None)
                if d: by.setdefault(d, []).append(p)
            for d in b:
                ppl = sorted(by.get(d, []), key=lambda p: rank(p.get('title')))
                best = ppl[0] if ppl else None
                rec = {'domain': d, 'name': '', 'position': '', 'linkedin': '', 'first': '', 'last': '', 'others': []}
                if best and rank(best.get('title')) <= 3:
                    rec.update(name=f"{(best.get('first_name') or '').strip()} {(best.get('last_name') or '').strip()}".strip(),
                               position=(best.get('title') or '').strip()[:80], linkedin=best.get('employee_linkedin') or '',
                               first=best.get('first_name') or '', last=best.get('last_name') or '')
                    found += 1
                rec['others'] = [f"{p.get('first_name','')} {p.get('last_name','')} — {p.get('title','')}"[:90] for p in ppl[1:4]]
                if not err: out.write(json.dumps(rec, ensure_ascii=False) + '\n')
            out.flush()
            if bi % 10 == 0 or bi == len(batches): print(f'batch {bi}/{len(batches)}  names so far {found}', flush=True)
    if '--no-email' in sys.argv: return

    # step 2: guess + verify the named person's own address
    KEY = (os.environ.get('MV_KEY') or open(os.path.expanduser('~/.config/lead-pipeline/millionverifier-key')).read()).strip()
    people = {}
    for l in open(PEOPLE, encoding='utf-8'):
        x = json.loads(l); people[x['domain']] = x
    tried = {}
    if os.path.exists(NAMEMAIL):
        for l in open(NAMEMAIL, encoding='utf-8'):
            x = json.loads(l); tried[x['domain']] = x
    jobs = [(d, x) for d, x in people.items() if x['name'] and d not in tried and biz.get(d) == 'ok']   # catch-all domains can't confirm a guess
    print(f'guessing emails for {len(jobs)} named people (catch-all domains skipped)', flush=True)
    def mv(e):
        for _ in range(3):
            try:
                with urllib.request.urlopen(f'https://api.millionverifier.com/api/v3/?api={KEY}&email={urllib.parse.quote(e)}&timeout=20', timeout=40) as r:
                    return json.load(r).get('result')
            except Exception: time.sleep(2)
        return None
    def guess(job):
        d, x = job
        for e in patterns(x['first'], x['last'], d):
            res = mv(e)
            if res == 'ok': return {'domain': d, 'email': e, 'result': 'ok'}
            if res == 'catch_all': return {'domain': d, 'email': '', 'result': 'catch_all'}
        return {'domain': d, 'email': '', 'result': 'none'}
    hit = 0
    with open(NAMEMAIL, 'a', encoding='utf-8') as out, cf.ThreadPoolExecutor(12) as ex:
        for i, r in enumerate(ex.map(guess, jobs), 1):
            out.write(json.dumps(r) + '\n'); out.flush(); hit += bool(r['email'])
            if i % 100 == 0: print(f'{i}/{len(jobs)} checked, {hit} personal emails', flush=True)
    print(f'done: {hit} personal emails found', flush=True)

if __name__ == '__main__':
    main()
