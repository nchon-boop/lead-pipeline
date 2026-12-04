#!/usr/bin/env python3
"""B2B suppliers / logistics (Google Maps) -> out/b2b_<cc>.csv + out/b2b_<cc>_shortlist.csv. CSV + MD (), email required.
ICP proxy: sells to many business clients on credit (distributors, wholesalers) or bills many shippers (carriers, 3PL,
customs brokers) -> lots of small transfers to match each month. Score: review volume, own website, WhatsApp,
segment, not a national chain or retail store."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
from lib.mdpath import md_path
import json, re, os, datetime, urllib.parse
CC=os.environ.get('COUNTRY','mx'); SET=os.environ.get('SET','b2b'); CNAME={'mx':'Mexico','cr':'Costa Rica','co':'Colombia','pa':'Panamá','cl':'Chile','pe':'Perú','ar':'Argentina','pr':'Puerto Rico','uy':'Uruguay','ec':'Ecuador','do':'República Dominicana','gt':'Guatemala','py':'Paraguay','bo':'Bolivia','hn':'Honduras','sv':'El Salvador'}[CC]
today=datetime.date.today()
MERGED = SET in ('academies','kids')   # one academies list, sectioned by type
if MERGED: SET='academies'
if SET=='kids': SET='academies'
# sweep (2026-10-26): read EVERY scraped set for the country and keep the places whose Maps category
# says they belong to this segment, wherever the search found them
import glob as _g
from export import sweep
SRCS=[x for x in _g.glob(f'data/maps/{CC}/*.jsonl')]
FILESET=lambda path:{'kids':'academies'}.get(os.path.basename(path)[:-6],os.path.basename(path)[:-6])
TYPE={'english':'Language','languages':'Language','exam_english':'Test prep','exam_admin':'Test prep','sports':'Sports','arts':'Arts & music'}
SEGNAME={'b2b':'B2B suppliers & logistics','academies':'Academies (language, test prep, sports, arts)','insurance':'Insurance agencies','lenders':'Lenders, cooperatives & pawn',
         'developers':'Developers & land sold in instalments','condo':'Condo & property managers','kids':"Kids' sports & arts academies",'gyms':'Gyms & clubs',
         'dealers':'Car & moto dealers with credit','associations':'Associations & member clubs','accounting':'Accounting firms'}[SET]
FILE=SET
PLACEHOLDER=re.compile(r'(^|[@.])(ejemplo|example|dominio|tucorreo|tu-correo|yourdomain|youremail)\.|^(usuario|nombre|correo|email|ejemplo|test|tucorreo)@|@(correo|dominio|ejemplo|example|mail)\.com$|sentry|wixpress|noreply|no-reply',re.I)
BIG=re.compile(r'^(gnp|axa|metlife|qu[aá]litas|mapfre|chubb|zurich|allianz|hdi|seguros monterrey|banorte|inbursa|afirme|bbva|santander|banamex|banco azteca|coppel|elektra|nacional monte de piedad|first cash|prendamex|smart ?fit|sports world|anytime fitness|energy fitness|kavak)\b(?!.*(promotor|agente|agencia|broker|asesor|despacho))|\b(harmon hall|berlitz|wall street english|open english|interlingua|quick learning|the anglo|instituto anglo|kumon|conalep|oxxo|walmart|bodega aurrer|sam.?s club|costco|soriana|chedraui|la comer|city club|home depot|coppel|elektra|dhl|fedex|ups\b|estafeta|redpack|paquetexpress|99 ?minutos|mercado libre|amazon|femsa|coca.?cola|pepsi|bimbo|grupo modelo|heineken|cemex|holcim|truper|farmacias? (guadalajara|del ahorro|similares|benavides|san pablo)|correos de méxico)\b',re.I)
RETAIL=re.compile(r'tienda de abarrotes|supermercado|minisúper|tienda de conveniencia|farmacia$|tienda$|restaurante|bar$|cafetería',re.I)
LABEL={'logistics':'Logistics','dist_abarrotes':'Groceries wholesale','dist_bebidas':'Beverages','dist_farma':'Pharma','dist_materiales':'Construction materials',
       'dist_ferreteria':'Hardware','dist_refacciones':'Auto parts','dist_limpieza':'Cleaning & disposables','dist_alimentos':'Food service','dist_papeleria':'Stationery',
       'dist_electrico':'Electrical','dist_agro':'Agro','dist_mayorista':'Free-zone wholesale','english':'English school','languages':'Language academy','exam_english':'English exam prep','exam_admin':'Admission exam prep'}
def dom(u):
    try: return urllib.parse.urlparse(u if '://' in u else 'http://'+u).netloc.lower().replace('www.','')
    except: return ''
cache={}
for l in open('data/cache/cache.jsonl',encoding='utf-8'):
    d=json.loads(l); cache[d['domain']]=d
rows={}
import itertools
SWEPT={'wrong_segment':0,'not_owned_email':0,'foreign':0,'closed':0}
from plus import active, franchise   # add-ons: still-active check, master-franchise exception
for path in SRCS:
  fs=FILESET(path)
  for l in open(path,encoding='utf-8'):
    d=json.loads(l)
    seg=sweep.segment_of(d.get('category',''), fs)
    if seg!=SET:
        if fs==SET: SWEPT['wrong_segment']+=1
        continue
    if active.status(d.get('place_id',''))=='closed': SWEPT['closed']+=1; continue
    if not sweep.own_site(d.get('website','')): continue
    c=cache.get(dom(d.get('website',''))) if d.get('website') else None
    if not c: continue
    e=sweep.owned_email([e for e in c['emails'] if not PLACEHOLDER.search(e)], d['website'])
    if not e:
        SWEPT['not_owned_email']+=1; continue
    if not sweep.in_country(d.get('maps_url',''), d['website'], e, CC):
        SWEPT['foreign']+=1; continue
    emails=[e]
    k=dom(d['website'])
    r=rows.get(k)
    if r: r['reviews']=max(r['reviews'],d.get('reviews') or 0); r['segs'].add(d['segment']); continue
    rows[k]={'name':d['name'],'city':d['city'],'category':d.get('category',''),'segs':{d['segment']},'reviews':d.get('reviews') or 0,'rating':d.get('rating'),
             'phone':d.get('phone',''),'whatsapp':c.get('whatsapp',''),'email':emails[0],'website':d['website'],'street':d.get('street','')}
if SET=='condo':
    import csv as _c, glob as _g
    seen=set()
    for f_ in _g.glob('data/out/real_estate_*.csv'):
        for x in _c.DictReader(open(f_,encoding='utf-8-sig')):
            seen.add(dom(x.get('website',''))); seen.update(e.strip().lower() for e in (x.get('emails_all') or x.get('email') or '').split('|'))
    seen.discard('')
    rows={k:v for k,v in rows.items() if k not in seen and v['email'] not in seen}
# cross-list dedupe (): a business appears on ONE list only, the earliest one in this order
PRIORITY=['clinics','real_estate','b2b','academies','insurance','lenders','developers','condo','gyms','dealers','associations','accounting']
import csv as _c2, os as _os2
claimed=set()
for name in PRIORITY[:PRIORITY.index(FILE)]:
    for f_ in (f'data/out/{name}_{CC}.csv',) + ((f'data/out/real_estate_medellin.csv',) if CC=='co' and name=='real_estate' else ()):
        if _os2.path.exists(f_):
            for x in _c2.DictReader(open(f_,encoding='utf-8-sig')):
                claimed.update(e.strip().lower() for e in (x.get('emails_all') or x.get('email') or '').split('|') if e.strip())
before=len(rows); rows={k:v for k,v in rows.items() if v['email'].lower() not in claimed}
print(f'dropped {before-len(rows)} already on an earlier list | sweep: {SWEPT}')
out=[]
for r in rows.values():
    master=franchise.independent_office(r['name'])
    big=bool(BIG.search(r['name'])) and not master; retail=bool(RETAIL.search(r['category']))
    s=0; why=[]
    if r['reviews']>=100: s+=3; why.append(f"{r['reviews']} reviews")
    elif r['reviews']>=30: s+=2; why.append(f"{r['reviews']} reviews")
    elif r['reviews']>=10: s+=1
    if r['whatsapp']: s+=1; why.append('whatsapp')
    if r['phone']: s+=1
    if re.search(r'distribu|mayorist|logíst|transport|carga|aduan|almac|paqueter|flete|proveedor|idioma|inglés|ingles|language|english|academia|escuela|instituto|toefl|ielts|cambridge|propedéut|examen|preparaci|seguro|fianza|promotor|financi|préstamo|prestamo|crédito|credito|cooperativa|caja|empeño|desarroll|inmobili|terreno|lote|condomin|inmueble|administra|futbol|natación|danza|música|ballet|artes marciales|gimnasio|gym|crossfit|pilates|club|autos|motos|seminuevo|colegio|cámara|asociaci',r['category']+' '+r['name'],re.I): s+=2; why.append('in-segment category')
    if len(r['segs'])>1: s+=1
    if big: s-=6; why.append('NATIONAL BRAND')
    if master: why.append('master franchise office')
    if retail: s-=4; why.append('retail store')
    out.append({**r,'type':sweep.academy_type(r['category']),'score':s,'segment':SEGNAME,'why':', '.join(why),'big':big,'retail':retail})
from lib import mv
out=[dict(r,deliverability=mv.status(r['email'])) for r in out]   # MillionVerifier: flag only, invalid rows kept for phone/WhatsApp
out.sort(key=lambda x:(-x['score'],-x['reviews']))
short=[r for r in out if r['score']>=5 and not r['big'] and not r['retail']]
import csv
cols=(['type'] if MERGED else [])+['score','name','segment','city','category','reviews','rating','phone','whatsapp','email','deliverability','website','street','why']
def write(rows,path):
    with open(path,'w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=cols,extrasaction='ignore'); w.writeheader(); w.writerows(rows)
write(out,f'data/out/{FILE}_{CC}.csv')
write(short,f'data/out/{FILE}_{CC}_shortlist.csv')
mdcols=(['type'] if MERGED else [])+['score','name','segment','city','category','reviews','phone','whatsapp','email','deliverability','website','why']
esc=lambda v:str(v if v is not None else '').replace('|','\\|').replace('\n',' ')
def md(rows,path,title):
    with open(path,'w',encoding='utf-8') as f:
        f.write(f'# {title}\n\nSegment: **{SEGNAME}** · {len(rows)} businesses with a verified email · built {today}\n\n')
        groups=[(None,rows)]
        if MERGED:
            order=['Language','Test prep','Sports','Arts & music']
            groups=[(t,[r for r in rows if r['type'].split(' / ')[0]==t]) for t in order]
            groups+=[('Other',[r for r in rows if r['type'].split(' / ')[0] not in order])]
            f.write(' · '.join(f'{t}: {len(g)}' for t,g in groups if g)+'\n\n')
        for t,g in groups:
            if not g: continue
            if t: f.write(f'## {t} ({len(g)})\n\n')
            f.write('| '+' | '.join(mdcols)+' |\n|'+'---|'*len(mdcols)+'\n')
            for r in g: f.write('| '+' | '.join(esc(r[c]) for c in mdcols)+' |\n')
            f.write('\n')
md(out,md_path(f'{FILE}_{CC}.md'),f'{SEGNAME} {CNAME} — full list')
md(short,md_path(f'{FILE}_{CC}_shortlist.md'),f'{SEGNAME} {CNAME} — shortlist')
print(f'{len(out)} {SEGNAME} with verified email → data/out/{FILE}_{CC}.csv | {len(short)} shortlist | {sum(1 for r in out if r["whatsapp"])} with WhatsApp')
