#!/usr/bin/env python3
"""MillionVerifier pass over SHORTLIST emails only (out/*_shortlist.csv). Results cached in enrich/mv_cache.jsonl
(one call per address, ever). Stops cleanly when credits run out.
   python3 verify.py            verify everything not yet checked
   python3 verify.py --sample N verify a random N (to estimate quality before buying credits)"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import csv, glob, json, os, random, sys, time, urllib.request, urllib.parse, concurrent.futures as cf, threading
KEY=(os.environ.get('MV_KEY') or open(os.path.expanduser('~/.config/lead-pipeline/millionverifier-key')).read()).strip()
CACHE='data/cache/mv_cache.jsonl'
cache={}
if os.path.exists(CACHE):
    for l in open(CACHE,encoding='utf-8'):
        d=json.loads(l); cache[d['email']]=d
def credits():
    with urllib.request.urlopen(f'https://api.millionverifier.com/api/v3/credits?api={KEY}',timeout=20) as r: return json.load(r)['credits']
emails=set()
for f in glob.glob('data/out/*.csv'):
    if 'shortlist' in f: continue
    for r in csv.DictReader(open(f,encoding='utf-8-sig')):
        e=(r.get('email') or '').strip().lower()
        if e and r.get('email_status','verified') in ('verified','mailbox does not exist'): emails.add(e)
short=set()
for f in glob.glob('data/out/*_shortlist.csv'):
    for r in csv.DictReader(open(f,encoding='utf-8-sig')):
        e=(r.get('email') or '').strip().lower()
        if e: short.add(e)
# shortlist emails first, so limited credits go to the best-fit businesses
todo=sorted(e for e in short if e not in cache)   # only shortlist emails get verified
if '--all' in sys.argv:
    # "use all the credits": after the shortlist, verify the rest of the full lists,
    # best ICP score first, so whatever the credits cover is the next-best leads
    best={}
    for f in glob.glob('data/out/*.csv'):
        if 'shortlist' in f: continue
        for r in csv.DictReader(open(f,encoding='utf-8-sig')):
            e=(r.get('email') or '').strip().lower()
            if e and e in emails and e not in cache and e not in short:
                try: sc=float(r.get('score') or 0)
                except ValueError: sc=0
                best[e]=max(best.get(e,-99),sc)
    todo+=sorted(best,key=lambda e:-best[e])
if '--recheck-unknown' in sys.argv:   # unknowns are refunded, so re-asking costs nothing unless it now resolves
    todo+=sorted(e for e in short if cache.get(e,{}).get('result')=='unknown')
if '--recheck-unknown-all' in sys.argv:   # recheck full-list unknowns too
    todo+=sorted(e for e in emails-short if cache.get(e,{}).get('result')=='unknown')
if False and '--complete-lists' in sys.argv:   # retired: verification is shortlist-only
    # finish whole lists, smallest remainder first, so as many lists as possible end up fully checked
    per={}
    for f in glob.glob('data/out/*.csv'):
        if 'shortlist' in f: continue
        per[f]=[(r.get('email') or '').strip().lower() for r in csv.DictReader(open(f,encoding='utf-8-sig')) if r.get('email') and r.get('email_status','verified') in ('verified','mailbox does not exist')]
    order=sorted(per,key=lambda f:sum(1 for e in per[f] if e not in cache))
    seen=set(); todo=[]
    for f in order:
        for e in per[f]:
            if e not in cache and e not in seen: seen.add(e); todo.append(e)
    print('list order:',[f[4:-4] for f in order][:15],flush=True)
if '--sample' in sys.argv: random.seed(7); todo=random.sample(todo,min(int(sys.argv[sys.argv.index('--sample')+1]),len(todo)))
left=credits(); print(f'{len(emails)} emails on the lists, {len(cache)} already verified, {len(todo)} to check, {left} credits',flush=True)
todo=todo[:max(0,left-5)]
lock=threading.Lock(); stop=threading.Event()
def check(e):
    if stop.is_set(): return None
    for i in range(3):
        try:
            u=f'https://api.millionverifier.com/api/v3/?api={KEY}&email={urllib.parse.quote(e)}&timeout=20'
            with urllib.request.urlopen(u,timeout=40) as r: d=json.load(r)
            if d.get('error'):
                if 'credit' in d['error'].lower(): stop.set(); return None
                time.sleep(2); continue
            return {'email':e,'result':d.get('result'),'subresult':d.get('subresult'),'quality':d.get('quality'),'role':d.get('role'),'free':d.get('free'),'checked':time.strftime('%Y-%m-%d')}
        except Exception: time.sleep(2)
    return None
n=0
with open(CACHE,'a',encoding='utf-8') as out, cf.ThreadPoolExecutor(16) as ex:
    for res in ex.map(check,todo):
        if not res: continue
        with lock: out.write(json.dumps(res)+'\n'); out.flush(); cache[res['email']]=res; n+=1
        if n%200==0: print(n,'checked',flush=True)
from collections import Counter
c=Counter(v['result'] for v in cache.values())
print('checked now',n,'| all results',dict(c),'| credits left',credits(),'| stopped for credits' if stop.is_set() else '')
