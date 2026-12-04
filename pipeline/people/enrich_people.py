#!/usr/bin/env python3
"""Find a named decision-maker (name + position) for each business, from its OWN website. Free.

Sources, strongest first:
  1. Privacy notice (aviso de privacidad). Mexican law makes it name the "responsable"; for a sole trader
     that is a person: "Alejandro Avila Santoyo, mejor conocido como American English 4U, ... es el responsable".
  2. Team / about pages: a person's name next to a leadership title (Director, Fundador, CEO, Socio, Dueño…).
  3. A personal-looking address on the site (alejandro@…, a.avila@…) that matches the name found.

Cached per domain in enrich/people_cache.jsonl, so re-runs only fetch new domains.
   python3 enrich_people.py            all shortlist businesses with a sendable email (ok / catch-all)
   python3 enrich_people.py --all      every business on every list
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import csv, glob, html, json, os, re, ssl, sys, time, urllib.parse, urllib.request
import concurrent.futures as cf, threading

CACHE = 'data/cache/people_cache.jsonl'
UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36',
      'Accept-Language': 'es-MX,es;q=0.9'}
ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE

LINK_KW = re.compile(r'privacidad|privacy|aviso|nosotros|quienes|quiénes|acerca|about|equipo|team|staff|direct|fundador|historia|conocenos|conócenos|staff|socios', re.I)
DEFAULT_PATHS = ['/aviso-de-privacidad', '/aviso-de-privacidad/', '/nosotros', '/quienes-somos', '/equipo', '/about']

W = r"[A-ZÁÉÍÓÚÑÜ][a-záéíóúñü'’\-]+"
NAME = rf"(?:{W}|de|del|la|las|los|y)"                      # name tokens incl. particles
PERSON = rf"((?:(?:Dr|Dra|Lic|Ing|Mtro|Mtra|Arq|C\.P|Psic)\.?\s+)?{W}(?:\s+{NAME}){{1,5}})"
TITLES = (r"Director(?:a)?(?:\s+(?:General|Médic[oa]|Ejecutiv[oa]|Comercial|Administrativ[oa]|de Operaciones))?|Fundador(?:a)?|Co-?[Ff]undador(?:a)?|"
          r"CEO|COO|CFO|Socio(?:\s+(?:Director|Fundador|Mayoritario))?|Socia(?:\s+(?:Directora|Fundadora))?|Gerente(?:\s+General)?|Presidente|Presidenta|"
          r"Propietari[oa]|Dueñ[oa]|Administrador(?:a)?\s+(?:General|Único)|Rector(?:a)?|Coordinador(?:a)?\s+General|Managing Director|Founder|Owner|General Manager")
NAME_TITLE = re.compile(rf"{PERSON}\s*(?:[,\-–—|:·•]|\s)\s*({TITLES})\b")
TITLE_NAME = re.compile(rf"\b({TITLES})\s*(?:[,\-–—|:·•]|\s)\s*{PERSON}")
OWNER = re.compile(rf"{PERSON},?\s+(?:mejor\s+conocid[oa]\s+como|quien\s+se\s+ostenta|con\s+nombre\s+comercial|que\s+opera\s+bajo)", re.I)
RESPONSABLE_CO = re.compile(r"([A-ZÁÉÍÓÚÑ0-9][\w&.,'’ \-]{2,80}?\s(?:S\.?\s?A\.?P?\.?I?\.?\s?de\s?C\.?\s?V\.?|S\.?\s?de\s?R\.?\s?L\.?(?:\s?de\s?C\.?\s?V\.?)?|S\.?\s?C\.?|A\.?\s?C\.?|S\.?\s?A\.?S\.?|Ltda\.?))")
EMAIL = re.compile(r'[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}', re.I)
BAD_NAME = re.compile(r'\b(No|Núm|Num|Col|Aviso|Privacidad|Datos|Personales|Responsable|Calle|Colonia|Avenida|Av|Ciudad|México|Mexico|Jalisco|Nuevo|León|Estado|Términos|'
                      r'Política|Inicio|Contacto|Servicios|Nosotros|Clínica|Clinica|Centro|Grupo|Empresa|Sociedad|Equipo|Nuestro|Nuestra|Somos|Cookies|Derechos|'
                      r'Reservados|Copyright|Click|Leer|Ver|Más|Agenda|Cita|Whatsapp|Facebook|Instagram|Google|Bienvenido|Bienvenida|Programa|Departamento|Área|'
                      r'Universidad|Instituto|Escuela|Academia|Colegio|Asociación|Hospital|Seguros|Inmobiliaria|Administración|Desarrollos|Constructora)\b')
RANK = {'privacy notice': 3, 'team page': 2, 'site': 1}

def dom(u):
    try: return urllib.parse.urlparse(u if '://' in u else 'http://' + u).netloc.lower().split(':')[0].removeprefix('www.')
    except Exception: return ''

def fetch(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=10, context=ctx) as r:
            return r.read(700000).decode('utf-8', 'ignore')
    except Exception:
        return ''

def text(h):
    t = re.sub(r'<script[\s\S]*?</script>|<style[\s\S]*?</style>|<noscript[\s\S]*?</noscript>', ' ', h)
    t = re.sub(r'<(br|/p|/div|/h\d|/li|/td|/span|/a)[^>]*>', ' | ', t, flags=re.I)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', t)))

def clean_person(p):
    p = re.sub(r'\s+', ' ', p).strip(' ,.-|')
    toks = p.split()
    while toks and toks[-1].lower() in ('de', 'del', 'la', 'las', 'los', 'y'): toks.pop()
    p = ' '.join(toks)
    if len(toks) < 2 or len(p) > 60 or BAD_NAME.search(p): return ''
    return p

def name_tokens(p):
    return [t.lower() for t in re.sub(r'^(Dr|Dra|Lic|Ing|Mtro|Mtra|Arq|C\.P|Psic)\.?\s+', '', p).split() if len(t) > 2 and t.lower() not in ('del', 'las', 'los')]

def strip_accents(s):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFKD', s) if not unicodedata.combining(c))

def work(website):
    d = dom(website)
    base = f'https://{d}' if d else ''
    out = {'domain': d, 'name': '', 'position': '', 'source': '', 'source_url': '', 'legal_entity': '', 'name_email': '', 'checked': time.strftime('%Y-%m-%d')}
    if not d: return out
    home = fetch(base) or fetch(f'http://{d}')
    if not home: return out
    links = []
    for href in re.findall(r'href=["\']([^"\'#]+)["\']', home):
        if LINK_KW.search(href):
            u = urllib.parse.urljoin(base + '/', href)
            if dom(u) == d and u not in links: links.append(u)
    for p in DEFAULT_PATHS:
        u = base + p
        if u not in links: links.append(u)
    pages = [(base, home)] + [(u, fetch(u)) for u in links[:7]]
    cands = []        # (rank, name, position, source, url)
    emails = set()
    for u, h in pages:
        if not h: continue
        t = text(h)
        for e in EMAIL.findall(h):
            e = e.lower()
            if e.split('@')[-1].endswith(d.split('.', 1)[-1] if d.count('.') > 1 else d): emails.add(e)
        is_priv = bool(re.search(r'privacidad|privacy|aviso', u, re.I)) or 'aviso de privacidad' in t.lower()[:3000]
        for m in OWNER.finditer(t):
            p = clean_person(m.group(1))
            if p: cands.append((3, p, 'Propietario (titular del negocio)', 'privacy notice', u))
        if is_priv and not out['legal_entity']:
            i = t.lower().find('responsable')
            if i >= 0:
                m = RESPONSABLE_CO.search(t[max(0, i - 400): i + 400])
                if m: out['legal_entity'] = m.group(1).strip()[:90]
        for m in NAME_TITLE.finditer(t):
            p = clean_person(m.group(1))
            if p: cands.append((2, p, m.group(2).strip(), 'team page' if u != base else 'site', u))
        for m in TITLE_NAME.finditer(t):
            p = clean_person(m.group(2))
            if p: cands.append((2, p, m.group(1).strip(), 'team page' if u != base else 'site', u))
    if cands:
        # prefer: privacy-notice owner, then the most senior title, then the most frequent name
        senior = lambda pos: 0 if re.search(r'Fundador|Founder|CEO|Dueñ|Propietari|Owner|Director(?:a)? General|Presiden|Socio Director|Managing', pos, re.I) else (1 if re.search(r'Director|Socio|Socia|Gerente General|General Manager|Rector', pos, re.I) else 2)
        freq = {}
        for c in cands: freq[c[1]] = freq.get(c[1], 0) + 1
        best = sorted(cands, key=lambda c: (-c[0], senior(c[2]), -freq[c[1]]))[0]
        out.update(name=best[1], position=best[2], source=best[3], source_url=best[4])
        toks = [strip_accents(t) for t in name_tokens(best[1])]
        if toks:
            first, last = toks[0], toks[-1] if len(toks) > 1 else ''
            for e in sorted(emails):
                lp = strip_accents(e.split('@')[0])
                if lp in (first, f'{first}.{last}', f'{first}{last}', f'{first[0]}{last}', f'{first[0]}.{last}', f'{first}_{last}', f'{last}') or (len(first) > 3 and lp.startswith(first)):
                    out['name_email'] = e; break
    return out

def main():
    cache = {}
    if os.path.exists(CACHE):
        for l in open(CACHE, encoding='utf-8'):
            x = json.loads(l); cache[x['domain']] = x
    # --rest: full lists, sendable emails only
    files = glob.glob('data/out/*.csv') if '--all' in sys.argv or '--rest' in sys.argv else glob.glob('data/out/*_shortlist.csv')
    sites = {}
    for f in files:
        if os.path.basename(f).startswith(('real_estate', 'first20', 'notion', 'slack')): continue
        for r in csv.DictReader(open(f, encoding='utf-8-sig')):
            if '--all' not in sys.argv and r.get('deliverability') not in ('ok', 'catch_all'): continue
            w = r.get('website') or ''
            d = dom(w)
            if d and d not in cache: sites[d] = w
    print(f'{len(cache)} cached, {len(sites)} new sites', flush=True)
    lock = threading.Lock(); n = 0; found = 0
    with open(CACHE, 'a', encoding='utf-8') as out, cf.ThreadPoolExecutor(24) as ex:
        for res in ex.map(work, sites.values()):
            with lock:
                out.write(json.dumps(res, ensure_ascii=False) + '\n'); out.flush()
                n += 1; found += bool(res['name'])
                if n % 200 == 0: print(n, 'done,', found, 'with a name', flush=True)
    print('done', n, 'new sites,', found, 'with a name', flush=True)

if __name__ == '__main__':
    main()
