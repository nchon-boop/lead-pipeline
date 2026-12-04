"""Send-ready columns, as the list rules in README.md define them.

short_name / short_name_check   a human-checked value kept (data/cache/short_names_manual.json); new businesses get the
                                model's answer (data/cache/short_names_model.json); none, or over 30 chars -> check = review
first_name                      first word of contact_name, titles skipped (ALL CAPS -> Capitalized)
business_type_plural(+_cap)     swap table below, by the file's business code (academies by type)
currency                        swap table, by country
whatsapp                        just +<digits>, from wa.me / api.whatsapp.com links; share links with no number -> blank
cells                           max 70 chars: lists keep first 3 + "+N"; Maps links -> maps.google.com/?cid=…; other links
                                lose ?utm_… tracking and are never cut; any other text cut with "…"
segment                         filled for clinics lists too
"""
import json, os, re, urllib.parse

def _load(p):
    try: return json.load(open(p, encoding='utf-8'))
    except Exception: return {}
MANUAL = _load('data/cache/short_names_manual.json')
MODEL = _load('data/cache/short_names_model.json')
MODEL_REVIEW = set(_load('data/cache/short_names_model_review.json') or [])   # model answers that break 'never invent words'

CURRENCY = {'mx': 'pesos', 'co': 'pesos', 'cr': 'colones', 'pa': 'dólares', 'cl': 'pesos', 'ar': 'pesos', 'uy': 'pesos',
            'do': 'pesos', 'pe': 'soles', 'bo': 'bolivianos', 'py': 'guaraníes', 'gt': 'quetzales', 'hn': 'lempiras',
            'sv': 'dólares', 'ec': 'dólares', 'pr': 'dólares'}
PLURAL = {'clinics': 'clínicas', 'gyms': 'gimnasios', 'condo': 'administradoras', 'real-estate': 'inmobiliarias',
          'real-estate-medellin': 'inmobiliarias', 'b2b': 'distribuidoras', 'developers': 'desarrolladoras', 'insurance': 'agencias',
          'lenders': 'financieras', 'dealers': 'agencias', 'associations': 'asociaciones'}
ACADEMY = {'Language': 'escuelas', 'Test prep': 'academias', 'Sports': 'academias', 'Arts & music': 'escuelas', 'Other': 'academias'}
SEGNAME = {'clinics': 'Clinics'}
# accounting firms: plural per country
ACCT_PLURAL = {'mx': 'despachos', 'co': 'firmas contables', 'cl': 'oficinas contables', 'pe': 'estudios contables',
               'ar': 'estudios contables', 'cr': 'despachos contables', 'pa': 'firmas contables'}
SEND = ['short_name', 'short_name_check', 'first_name', 'business_type_plural', 'business_type_plural_capitalized', 'currency']
TITLES = re.compile(r'^(Dr|Dra|Lic|Licda|Ing|Mtro|Mtra|Arq|C\.?P|Psic|Sr|Sra|Prof)\.?$', re.I)

def dom(u):
    try: return urllib.parse.urlparse(u if '://' in u else 'http://' + u).netloc.lower().split(':')[0].removeprefix('www.') if u else ''
    except Exception: return ''

PLURAL_MANUAL = _load('data/cache/plural_manual.json')
def plural(biz, cc, row):
    t = (row.get('type') or '').split(' / ')[0] if biz == 'academies' else ''
    if f'{biz}|{cc}|{t}' in PLURAL_MANUAL:
        p = PLURAL_MANUAL[f'{biz}|{cc}|{t}']; return p, p[:1].upper() + p[1:]
    if biz == 'academies': p = ACADEMY.get((row.get('type') or 'Other').split(' / ')[0], 'academias')
    elif biz == 'accounting': p = ACCT_PLURAL.get(cc, 'despachos')
    elif biz == 'dealers' and cc != 'mx': p = 'concesionarios'
    elif biz == 'condo' and cc in ('co', 'cl'): p = 'administraciones'
    else: p = PLURAL.get(biz, '')
    return p, p[:1].upper() + p[1:]

def first_name(contact):
    for w in (contact or '').split():
        if TITLES.match(w): continue
        return w.capitalize() if w.isupper() else w
    return ''

def whatsapp(v):
    nums = re.findall(r'(?:wa\.me/|phone=|^|\s|\|)\+?(\d{8,15})', v or '')
    out = list(dict.fromkeys('+' + n for n in nums))
    return ' | '.join(out)

def short_for(row, fname=''):
    raw = (row.get('name') or row.get('company') or '').strip()
    names = list(dict.fromkeys([raw, cell('name', raw)]))   # earlier files hold the 70-char version of long names
    e = (row.get('email') or '').lower(); d = dom(row.get('website', ''))
    keys = [f"fen:{fname}|{e}|{n.lower()}" for n in names] + [f"site:{d}|{n.lower()}" for n in names] + \
           [f"fe:{fname}|{e}", f"email:{e}"] + [f"name:{n.lower()}" for n in names]
    for k in keys:
        if k in MANUAL and k.split(':', 1)[1].strip('|') and not k.endswith('|'):
            c = MANUAL[k]; return c['short_name'], c['short_name_check'], True
    hit = next((n for n in names if n in MODEL), None)
    if hit: s_ = MODEL[hit]; return s_, ('review' if len(s_) > 30 or hit in MODEL_REVIEW else ''), False
    return '', 'review', False

LINK = re.compile(r'^https?://', re.I)
def cell(k, v):
    v = '' if v is None else str(v)
    if LINK.match(v):
        m = re.search(r'!1s0x[0-9a-f]+:(0x[0-9a-f]+)', v)
        if 'google.' in v and '/maps' in v and m: return f'https://maps.google.com/?cid={int(m.group(1), 16)}'
        u = urllib.parse.urlsplit(v)
        return urllib.parse.urlunsplit((u.scheme, u.netloc, u.path, '', ''))          # links are never cut
    for sep in (' | ', '; '):
        if sep in v and len(v) > 70:
            parts = [p for p in v.split(sep) if p]
            if len(parts) > 3: v = sep.join(parts[:3]) + f' +{len(parts) - 3}'
            break
    return v if len(v) <= 70 else v[:69].rstrip() + '…'

def apply(rows, biz, cc, fname=''):
    """Return (rows with send-ready columns, stats). Column order:
    [type,] score, name|company, <send-ready>, <contact_*>, segment, … ; clinics get `segment` filled."""
    out, review, kept, model = [], 0, 0, 0
    for r in rows:
        sn, chk, from_manual = short_for(r, fname)
        kept += from_manual; model += (not from_manual and bool(sn)); review += (chk == 'review')
        bp, bpc = plural(biz, cc, r)
        vals = {'short_name': sn, 'short_name_check': chk, 'first_name': first_name(r.get('contact_name')),
                'business_type_plural': bp, 'business_type_plural_capitalized': bpc, 'currency': CURRENCY.get(cc, '')}
        new = {}
        for k, v in r.items():
            if k in SEND: continue
            if k == 'whatsapp': v = whatsapp(v)
            if k == 'segment' and not v and biz in SEGNAME: v = SEGNAME[biz]
            new[k] = v
            if k in ('name', 'company'): new.update(vals)
            if k == 'contact_confidence' and biz in SEGNAME and 'segment' not in r: new['segment'] = SEGNAME[biz]
        if 'short_name' not in new: new.update(vals)
        out.append({k: cell(k, v) for k, v in new.items()})
    return out, {'rows': len(out), 'review': review, 'kept_manual': kept, 'model': model}
