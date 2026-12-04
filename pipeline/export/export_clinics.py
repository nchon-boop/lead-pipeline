#!/usr/bin/env python3
"""Merge Doctoralia (team size, specialties, services) + Google Maps (category, reviews) + website enrichment
into out/clinics_mx.csv and out/clinics_mx_shortlist.csv, scored against the ICP (2026-10-16):
monthly close, 100-1000+ small recurring payments, manual matching, a finance manager, small overloaded team.
Proxy signals we can see from outside: team size (dentists/doctors, consultorios, sites), recurring-payment
specialties (plans, packages, sessions), review volume (patient volume), reachable (phone/WhatsApp/email)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
from lib.mdpath import md_path
import json, csv, re, glob, datetime, os, urllib.parse
CC=os.environ.get('COUNTRY','mx'); CNAME={'mx':'Mexico','cr':'Costa Rica','co':'Colombia','pa':'Panamá','cl':'Chile','pe':'Perú','ar':'Argentina','pr':'Puerto Rico','uy':'Uruguay','ec':'Ecuador','do':'República Dominicana','gt':'Guatemala','py':'Paraguay','bo':'Bolivia','hn':'Honduras','sv':'El Salvador'}[CC]
today=datetime.date.today()
RECURRING=re.compile(r'ortodon|implant|fertil|reproducci|est[ée]tic|pl[áa]stic|oftalm|l[áa]ser|bari[áa]tr|obesidad|fisioterap|rehabilit|psicolog|psiquiatr|terapia|adiccion|dermatol|capilar|nutrici|control de peso|audi[oó]log|ortoped|oncolog|di[áa]lisis|quimioterap',re.I)
CHAIN=re.compile(r'dentalia|dentix|salud digna|farmacias? similares|m[ée]dica sur|hospital [áa]ngeles|star m[ée]dica|christus|imss|issste|cruz roja|hospital general|clínicas? del azúcar',re.I)
PLAN=re.compile(r'plan(?:es)? de pago|facilidades de pago|financiamiento|mensualidad|meses sin intereses|a plazos|parcialidades|cr[ée]dito',re.I)
def dom(u):
    try: return urllib.parse.urlparse(u if '://' in u else 'http://'+u).netloc.lower().replace('www.','')
    except: return ''
cache={}
if os.path.exists('data/cache/cache.jsonl'):
    for l in open('data/cache/cache.jsonl',encoding='utf-8'):
        d=json.loads(l); cache[d['domain']]=d
def normphone(p): 
    p=re.sub(r'\D','',p or ''); 
    return p[-10:] if len(p)>=10 else p
rows={}
def key(name,phone,website):
    return (dom(website) if website else '') or normphone(phone) or re.sub(r'\W','',name.lower())[:30]
# Doctoralia
for f in glob.glob(f'data/doctoralia/{CC}/clinics*.jsonl'):
    for l in open(f,encoding='utf-8'):
        d=json.loads(l)
        if d.get('error'): continue
        phone=(d.get('phones') or [''])[0]; web=d.get('website','')
        k=key(d['name'],phone,web)
        lr=(d.get('last_review') or '')[:10]
        try: days=(today-datetime.date.fromisoformat(lr)).days if lr else None
        except: days=None
        r=rows.setdefault(k,{'name':d['name'],'sources':set(),'city':d.get('city',''),'address':d.get('address',''),'phone':phone,'phones_all':set(d.get('phones') or []),
            'whatsapp':d.get('whatsapp',''),'emails':set(d.get('emails') or []),'website':web,'instagram':d.get('instagram',''),'facebook':d.get('facebook',''),
            'category':'','specialties':'','doctors':0,'consultorios':0,'sites':0,'services':0,'rating':None,'reviews':0,'last_review':'','days_since_review':None,
            'plan_mentions':set(),'doctoralia_url':'','maps_url':'','about':''})
        r['sources'].add('doctoralia'); r['specialties']=' | '.join(d.get('specs') or []); r['doctors']=max(r['doctors'],d.get('doctors_n') or 0)
        r['consultorios']=max(r['consultorios'],d.get('consultorios') or 0); r['sites']=max(r['sites'],d.get('addresses_n') or 0); r['services']=max(r['services'],d.get('services_n') or 0)
        r['rating']=r['rating'] or d.get('rating'); r['reviews']=max(r['reviews'],d.get('opinions') or 0); r['last_review']=lr; r['days_since_review']=days
        r['plan_mentions']|=set(d.get('plan_hits') or []); r['doctoralia_url']=d['url']; r['about']=(d.get('about') or '')[:300]
        for m in PLAN.finditer(d.get('about') or ''): r['plan_mentions'].add(m.group(0).lower())
# Maps
from export import sweep
SWEPT={'wrong_segment':0,'not_owned_email':0,'foreign':0,'closed':0}
from plus import active, franchise   # add-ons: still-active check, master-franchise exception
for path in glob.glob(f'data/maps/{CC}/*.jsonl'):
    fs=os.path.basename(path)[:-6]
    for l in open(path,encoding='utf-8'):
        d=json.loads(l)
        if sweep.segment_of(d.get('category',''),fs)!='clinics':
            if fs=='clinics': SWEPT['wrong_segment']+=1
            continue
        if not sweep.in_country(d.get('maps_url',''),d.get('website',''),'',CC):
            SWEPT['foreign']+=1; continue
        if active.status(d.get('place_id',''))=='closed': SWEPT['closed']+=1; continue
        k=key(d['name'],d.get('phone',''),d.get('website',''))
        r=rows.setdefault(k,{'name':d['name'],'sources':set(),'city':d.get('city',''),'address':d.get('street',''),'phone':d.get('phone',''),'phones_all':set(),
            'whatsapp':'','emails':set(),'website':d.get('website',''),'instagram':'','facebook':'','category':'','specialties':'','doctors':0,'consultorios':0,'sites':0,'services':0,
            'rating':None,'reviews':0,'last_review':'','days_since_review':None,'plan_mentions':set(),'doctoralia_url':'','maps_url':'','about':''})
        r['sources'].add('maps:'+d['segment']); r['category']=r['category'] or d.get('category',''); r['maps_url']=d.get('maps_url','')
        if d.get('phone'): r['phones_all'].add(d['phone']); r['phone']=r['phone'] or d['phone']
        r['website']=r['website'] or d.get('website',''); r['rating']=r['rating'] or d.get('rating'); r['reviews']=max(r['reviews'],d.get('reviews') or 0)
PLACEHOLDER=re.compile(r'(^|[@.])(ejemplo|example|dominio|tucorreo|tu-correo|yourdomain|youremail)\.|^(usuario|nombre|correo|email|ejemplo|test|tucorreo|info@tudominio)@|@(correo|dominio|ejemplo|example|mail)\.com$|sentry|wixpress|noreply|no-reply',re.I)
out=[]
for k,r in rows.items():
    c=cache.get(dom(r['website'])) if r['website'] else None
    if c: r['emails']|=set(c['emails']); r['whatsapp']=r['whatsapp'] or c['whatsapp']
    _own=sweep.owned_email(sorted(e for e in r['emails'] if not PLACEHOLDER.search(e)), r['website'])
    if r['emails'] and not _own: SWEPT['not_owned_email']+=1
    if _own and not sweep.in_country('',r['website'],_own,CC): SWEPT['foreign']+=1; _own=''
    r['emails']={_own} if _own else set()
    text=' '.join([r['name'],r['specialties'],r['category'],r['about'],' '.join(r['sources'])])
    recurring=bool(RECURRING.search(text)); chain=bool(CHAIN.search(r['name'])) and not franchise.independent_office(r['name'])
    size = r['doctors'] or 0
    score=0; why=[]
    if recurring: score+=3; why.append('recurring-payment specialty')
    if r['plan_mentions']: score+=3; why.append('mentions payment plans')
    if 3<=size<=25: score+=3; why.append(f'{size} doctors')
    elif size>25: score+=1; why.append(f'{size} doctors (large)')
    elif size in (1,2): score-=1; why.append(f'{size} doctors (small)')
    if r['sites']>=2 or r['consultorios']>=3: score+=1; why.append('multi-site')
    if r['reviews']>=100: score+=2; why.append(f"{r['reviews']} reviews")
    elif r['reviews']>=20: score+=1
    if r['days_since_review'] is not None and r['days_since_review']<=180: score+=1; why.append('active')
    if r['emails']: score+=1; why.append('email')
    if r['whatsapp']: score+=1; why.append('whatsapp')
    if not r['phone'] and not r['whatsapp'] and not r['emails']: score-=3; why.append('no contact')
    if chain: score-=5; why.append('CHAIN/PUBLIC')
    if franchise.independent_office(r['name']): why.append('master franchise office')
    out.append({'score':score,'name':r['name'],'city':r['city'],'category':r['category'],'specialties':r['specialties'],'doctors':size,'consultorios':r['consultorios'],'sites':r['sites'],
        'rating':r['rating'],'reviews':r['reviews'],'last_review':r['last_review'],'phone':r['phone'],'phones_all':' | '.join(sorted(r['phones_all'])),'whatsapp':r['whatsapp'],
        'email':sorted(r['emails'])[0] if r['emails'] else '','emails_all':' | '.join(sorted(r['emails'])),'website':r['website'],'instagram':r['instagram'],'facebook':r['facebook'],
        'address':r['address'],'plan_mentions':' | '.join(sorted(r['plan_mentions'])),'recurring_specialty':recurring,'chain_or_public':chain,'why':', '.join(why),
        'sources':' | '.join(sorted(r['sources'])),'doctoralia_url':r['doctoralia_url'],'maps_url':r['maps_url']})
out=[r for r in out if r['email']]   # HARD RULE (): no email, not on the list
from lib import mv
out=[dict(r,deliverability=mv.status(r['email'])) for r in out]   # MillionVerifier: flag only, invalid rows kept for phone/WhatsApp
out.sort(key=lambda x:(-x['score'],-(x['reviews'] or 0)))
os.makedirs('out',exist_ok=True); cols=list(out[0].keys())
short=[r for r in out if r['score']>=6 and not r['chain_or_public'] and (r['phone'] or r['whatsapp'] or r['email'])]
print(f'{len(out)} clinics WITH verified email → data/out/clinics_{CC}.csv | {len(short)} shortlist (score≥6) | {sum(1 for r in out if r["email"])} with email | {sum(1 for r in out if r["whatsapp"])} with WhatsApp | {sum(1 for r in out if r["phone"])} with phone')

# ---- CSV only (all lists are CSV, no Markdown)
cols=list(out[0].keys()) if out else []
for rows_,path in ((out,f'data/out/clinics_{CC}.csv'),(short,f'data/out/clinics_{CC}_shortlist.csv')):
    with open(path,'w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=cols); w.writeheader(); w.writerows(rows_)
print(f'wrote data/out/clinics_{CC}.csv, data/out/clinics_{CC}_shortlist.csv | sweep: {SWEPT}')

MD_COLS=['score','name','city','category','specialties','doctors','reviews','phone','whatsapp','email','deliverability','website','instagram','address','plan_mentions','why']
def to_md(rows,path,title):
    esc=lambda v:str(v if v is not None else '').replace('|','\\|').replace('\n',' ')
    with open(path,'w',encoding='utf-8') as f:
        f.write(f'# {title}\n\n{len(rows)} rows · built {today}\n\n')
        f.write('| '+' | '.join(MD_COLS)+' |\n|'+'---|'*len(MD_COLS)+'\n')
        for r in rows: f.write('| '+' | '.join(esc(r[c])[:80] for c in MD_COLS)+' |\n')
to_md(out,md_path(f'clinics_{CC}.md'),f'Clinics {CNAME} — full list')
to_md(short,md_path(f'clinics_{CC}_shortlist.md'),f'Clinics {CNAME} — shortlist (ICP score ≥ 6)')
