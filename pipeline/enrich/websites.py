#!/usr/bin/env python3
"""Email + WhatsApp enrichment from each business's own website. Reads every JSONL given, caches per domain in
enrich/cache.jsonl, so it can be re-run as the scrapers add rows.   python3 enrich.py scrape/out/mx/clinics.jsonl"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import json, re, sys, os, concurrent.futures as cf, urllib.request, urllib.parse, ssl, time
CACHE='data/cache/cache.jsonl'; os.makedirs('data/cache',exist_ok=True)
cache={}
if os.path.exists(CACHE):
    for l in open(CACHE,encoding='utf-8'):
        d=json.loads(l); cache[d['domain']]=d
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36'
ctx=ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
EMAIL=re.compile(r'[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}',re.I)
BAD=re.compile(r'\.(png|jpg|jpeg|gif|svg|webp|css|js)$|sentry|wixpress|example|domain\.com|email\.com|godaddy|yourdomain|@2x|noreply|no-reply|mailer-daemon|w3\.org|schema\.org',re.I)
WA=re.compile(r'https?://(?:wa\.me|api\.whatsapp\.com/send|web\.whatsapp\.com/send)[^"\'\s<)]*',re.I)
import subprocess
mx_cache={}
def mx_ok(email):
    d=email.split('@')[-1].lower()
    if d not in mx_cache:
        try: out=subprocess.run(['dig','+short','+time=3','+tries=1','MX',d],capture_output=True,text=True,timeout=8).stdout.strip()
        except Exception: out=''
        if not out:
            try: out=subprocess.run(['dig','+short','+time=3','+tries=1','A',d],capture_output=True,text=True,timeout=8).stdout.strip()
            except Exception: out=''
        mx_cache[d]=bool(out)
    return mx_cache[d]
def domain(u):
    try: return urllib.parse.urlparse(u if '://' in u else 'http://'+u).netloc.lower().replace('www.','')
    except: return ''
def fetch(u):
    req=urllib.request.Request(u,headers={'User-Agent':UA,'Accept-Language':'es-MX,es'})
    with urllib.request.urlopen(req,timeout=8,context=ctx) as r:
        return r.read(600000).decode('utf-8','ignore')
def work(site):
    dom=domain(site); base=('http://'+dom) if '://' not in site else site.rstrip('/')
    emails=[]; wa=''
    for path in ['','/contacto']:
        try: h=fetch(base+path)
        except Exception: 
            if path=='': break
            continue
        for e in EMAIL.findall(h):
            e=e.lower()
            if not BAD.search(e) and e not in emails: emails.append(e)
        m=WA.search(h)
        if m and not wa: wa=m.group(0)
        if emails and (wa or path): break
    emails=[e for e in emails[:5] if mx_ok(e)]   # keep only addresses whose domain can receive mail
    return {'domain':dom,'emails':emails,'whatsapp':wa,'checked':time.strftime('%Y-%m-%d')}
sites=set()
for f in sys.argv[1:]:
    for l in open(f,encoding='utf-8'):
        try: d=json.loads(l)
        except: continue
        w=d.get('website') or ''
        if w and domain(w) and domain(w) not in cache and not re.search(r'facebook|instagram|linktr|wa\.me|whatsapp|doctoralia|google',w): sites.add(w)
print(f'{len(cache)} cached, {len(sites)} new sites to check', flush=True)
with open(CACHE,'a',encoding='utf-8') as out, cf.ThreadPoolExecutor(32) as ex:
    for i,res in enumerate(ex.map(work,sorted(sites)),1):
        cache[res['domain']]=res; out.write(json.dumps(res,ensure_ascii=False)+'\n'); out.flush()
        if i%50==0: print(i,'done,',flush=True) if False else print(i,'done,',sum(1 for r in cache.values() if r['emails']),'with email')
print('total cached',len(cache),'with email',sum(1 for r in cache.values() if r['emails']),'with whatsapp',sum(1 for r in cache.values() if r['whatsapp']))
