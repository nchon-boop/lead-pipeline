#!/usr/bin/env python3
"""Pick one decision-maker per business: LinkedIn-backed search (people_li.jsonl) first, the business's own
website (people_cache.jsonl) as fallback. Writes enrich/people_final.json {domain: {...}}."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import json, os, re
from people.enrich_people_li import rank
JUNK = re.compile(r'\bn/?a\b|canada|\b(de|del|la|van|von)$|\s[A-ZÁÉÍÓÚ]\.?$|^(bli|juan carlos)$', re.I)
COMPANY = re.compile(r'\b(organi[sz]ation|organizaci[oó]n|corporaci[oó]n|s\.?a\.?|c\.?v\.?|ltda|sas|grupo|inc|llc|company|compañ|seguros|inmobiliaria|cl[ií]nica)\b', re.I)
_FIRSTS = set('juan carlos pablo luis alberto jose josé antonio maria maría andrea ana esteban diego alexander fernando miguel angel ángel francisco javier manuel eduardo daniel david jorge ricardo sergio alejandro andres andrés felipe sebastian sebastián camilo laura paola carolina natalia valentina lucia lucía elena isabel fernanda gabriela alejandra patricia monica mónica claudia sandra marcela juliana diana sofia sofía rosa luz mar del carmen teresa guadalupe lupita'.split())
def first_names_only(toks):
    # "Juan Carlos", "Ana María": two given names and no surname — not usable as a reference
    return len(toks) <= 3 and all(deacc(t) in _FIRSTS or deacc(t) in FIRST for t in toks)
# first-name dictionary: every first name LinkedIn returned for these businesses + common Spanish/English names
import unicodedata, csv, glob, urllib.parse
deacc = lambda t: ''.join(c for c in unicodedata.normalize('NFKD', t) if not unicodedata.combining(c)).lower()
FIRST = set()
for l in open('data/cache/people_li.jsonl', encoding='utf-8'):
    x = json.loads(l)
    for n in [x.get('name', '')] + [o.split(' — ')[0] for o in x.get('others', [])]:
        if n and len(n.split()) >= 2: FIRST.add(deacc(n.split()[0]))
FIRST |= set(deacc(n) for n in '''josé jose juan luis carlos jorge miguel antonio francisco javier alejandro manuel pedro ricardo fernando roberto eduardo
sergio raúl rafael arturo alberto enrique héctor daniel david mario oscar óscar víctor gerardo gustavo rodrigo andrés diego pablo
martín ramón jesús ignacio hugo guillermo santiago sebastián emilio adrián salvador rubén alfredo armando ernesto felipe gabriel
maría maria ana laura patricia guadalupe rosa elena carmen claudia verónica adriana gabriela silvia alejandra mónica sandra
lucía paola diana andrea mariana fernanda daniela valeria natalia karla karen leticia lorena margarita teresa beatriz sofía
isabel cristina liliana marcela juliana catalina carolina angélica marisol yolanda irma norma rocío susana araceli
john michael david james robert william richard thomas mark paul steven kevin brian jennifer linda susan lisa sarah'''.split())
final = {}
for l in open('data/cache/people_li.jsonl', encoding='utf-8'):
    x = json.loads(l)
    if re.search(r'taplink|linktr|wixsite|business\.site|negocio\.site', x['domain']): continue
    cands = []
    if x['name']: cands.append((x['name'], x['position'], x['linkedin'], x['first'], x['last']))
    for o in x.get('others', []):
        if ' — ' in o:
            n, t = o.split(' — ', 1); cands.append((n.strip(), t.strip(), '', '', ''))
    for n, t, li, f, la in sorted(cands, key=lambda c: rank(c[1])):
        toks = re.sub(r'^(Dr|Dra|Lic|Ing|Mtro|Mtra)\.?\s+', '', n).split()
        if rank(t) <= 2 and len(toks) >= 2 and not COMPANY.search(n) and not JUNK.search(n.strip()) and not first_names_only(toks):
            nm = n.title() if n.isupper() else n
            final[x['domain']] = {'name': nm, 'position': t, 'linkedin': li, 'first': f or nm.split()[0], 'last': la or nm.split()[-1],
                                  'source': 'LinkedIn (QuickEnrich)', 'confidence': 'high' if rank(t) == 0 else 'medium'}
            break
PLACEHOLDER = re.compile(r'\b(smith|john doe|jane doe|lorem|ipsum|nombre apellido|your name|tu nombre|ejemplo)\b', re.I)
GENERIC = set(deacc(w) for w in '''titular cuenta seleccione cargo oficina inmobiliaria tecnica calidad comercial experta city express sureste
power spine en el la los las del de y servicio servicios equipo nuestro nuestra contacto empresa director directora gerente general fundador fundadora presidente presidenta socio ceo owner founder manager managing partner chief executive officer'''.split())
BIZNAME = {}
for f_ in glob.glob('data/out/*.csv'):
    for r_ in csv.DictReader(open(f_, encoding='utf-8-sig')):
        w_ = r_.get('website') or ''
        d_ = urllib.parse.urlparse(w_ if '://' in w_ else 'http://' + w_).netloc.lower().removeprefix('www.')
        if d_: BIZNAME[d_] = deacc(r_.get('name') or r_.get('company') or '')
def looks_like_person(n, d):
    n2 = re.sub(r'^(Dr|Dra|Lic|Ing|Mtro|Mtra|Arq|C\.P|Psic|Sensei)\.?\s+', '', n).strip()
    toks = n2.split()
    if len(toks) < 2 or PLACEHOLDER.search(n2) or n2.isupper(): return False
    if any(deacc(t) in GENERIC for t in toks): return False
    if deacc(toks[0]) not in FIRST: return False
    biz = BIZNAME.get(d, '')
    if biz and sum(deacc(t) in biz for t in toks) >= 2: return False
    return True
if os.path.exists('data/cache/people_cache.jsonl'):
    for l in open('data/cache/people_cache.jsonl', encoding='utf-8'):
        x = json.loads(l); src = x.get('source')
        if x['domain'] in final or not x.get('name') or not looks_like_person(x['name'], x['domain']): continue
        if src != 'privacy notice' and rank(x.get('position', '')) > 2: continue
        final[x['domain']] = {'name': x['name'], 'position': x['position'], 'linkedin': '', 'first': x['name'].split()[0], 'last': x['name'].split()[-1],
                              'source': 'business website (privacy notice)' if src == 'privacy notice' else 'business website',
                              'confidence': 'high' if src == 'privacy notice' else 'medium', 'site_email': x.get('name_email', '')}
# strict, company-checked lookups (people_strict.py) win for the businesses they cover
if os.path.exists('data/cache/people_strict.jsonl'):
    for l in open('data/cache/people_strict.jsonl', encoding='utf-8'):
        x = json.loads(l)
        if x.get('name'):
            final[x['domain']] = {'name': x['name'], 'position': x['position'], 'linkedin': x.get('linkedin', ''),
                                  'first': x.get('first') or x['name'].split()[0], 'last': x.get('last') or x['name'].split()[-1],
                                  'source': f"LinkedIn (QuickEnrich), company checked: {x.get('company_on_profile','')}"[:120],
                                  'confidence': 'high' if rank(x['position']) == 0 else 'medium'}
json.dump(final, open('data/cache/people_final.json', 'w'), ensure_ascii=False, indent=0)
print(len(final), 'businesses with a named decision-maker')
