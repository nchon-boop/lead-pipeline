import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
# verify shortlist unknowns + unchecked shortlist emails via treg (MillionVerifier), append to mv_cache.jsonl
import csv,glob,json,subprocess,time,threading,concurrent.futures as cf,os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
CACHE='data/cache/mv_cache.jsonl'; cache={}
for l in open(CACHE,encoding='utf-8'):
    d=json.loads(l); cache[d['email']]=d
short=set()
for f in glob.glob('data/out/*_shortlist.csv'):
    for r in csv.DictReader(open(f,encoding='utf-8-sig')):
        e=(r.get('email') or '').strip().lower()
        if e: short.add(e)
todo=sorted(e for e in short if cache.get(e,{}).get('result')=='unknown')+sorted(e for e in short if e not in cache)
print(len(todo),'to check',flush=True)
def check(e):
    for i in range(3):
        p=subprocess.run(['treg','call','millionverifier.people.email.verify','--method','GET','-p',f'email={e}'],capture_output=True,text=True,timeout=90)
        try:
            d=json.loads(p.stdout)
            if d.get('result') and not d.get('error'):
                return {'email':e,'result':d.get('result'),'subresult':d.get('subresult'),'quality':d.get('quality'),'role':d.get('role'),'free':d.get('free'),'checked':time.strftime('%Y-%m-%d')}
        except Exception: pass
        if 'balance' in p.stderr.lower() or '402' in p.stderr: return 'STOP'
        time.sleep(2)
    return None
n=0;fail=0;lock=threading.Lock()
from collections import Counter; c=Counter()
with open(CACHE,'a',encoding='utf-8') as out, cf.ThreadPoolExecutor(12) as ex:
    for res in ex.map(check,todo):
        if res=='STOP': print('out of treg balance',flush=True); break
        if not res: fail+=1; continue
        out.write(json.dumps(res)+'\n'); out.flush(); n+=1; c[res['result']]+=1
        if n%200==0: print(n,'checked',dict(c),flush=True)
print('done',n,'checked',fail,'failed',dict(c),flush=True)
