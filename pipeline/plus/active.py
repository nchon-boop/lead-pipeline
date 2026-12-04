#!/usr/bin/env python3
"""Still-active check, run right after the scrape so no time or credits go to closed businesses.

Combines signals, because a live website alone doesn't prove a business is open:
  maps      permanently / temporarily closed flag on Google Maps (scrape/active_check.mjs, free)
  website   latest year on the homepage (copyright, posts, prices) and whether it still answers
  ssl       certificate still valid
Result per place in data/cache/active.jsonl: status closed | active | unsure, plus the signals behind it.
Exports drop `closed`; `unsure` stays and is flagged.

   python3 pipeline/plus/active.py <cc>            Maps + website checks for every scraped place in the country
   python3 pipeline/plus/active.py <cc> --no-maps  website checks only
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import concurrent.futures as cf, datetime, glob, json, os, re, socket, ssl, subprocess, sys, urllib.request

OUT = 'data/cache/active.jsonl'
MAPS = 'data/cache/active_maps.jsonl'
SITE = 'data/cache/active_site.jsonl'
YEAR = datetime.date.today().year
UA = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 Chrome/128.0 Safari/537.36'}

def _jsonl(p, key):
    out = {}
    if os.path.exists(p):
        for l in open(p, encoding='utf-8'):
            try: d = json.loads(l); out[d[key]] = d
            except (ValueError, KeyError): pass
    return out

def places(cc):
    rows = {}
    for f in glob.glob(f'data/maps/{cc}/*.jsonl'):
        for l in open(f, encoding='utf-8'):
            d = json.loads(l)
            if d.get('place_id'): rows.setdefault(d['place_id'], d)
    return rows

def site_signals(url):
    """{'up': bool, 'year': latest year seen or None, 'ssl_days': days left or None}"""
    from plus.match import domain
    host = domain(url); out = {'up': False, 'year': None, 'ssl_days': None}
    if not host: return out
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=6) as s, ctx.wrap_socket(s, server_hostname=host) as t:
            end = datetime.datetime.strptime(t.getpeercert()['notAfter'], '%b %d %H:%M:%S %Y %Z')
            out['ssl_days'] = (end - datetime.datetime.utcnow()).days
    except Exception: pass
    try:
        loose = ssl.create_default_context(); loose.check_hostname = False; loose.verify_mode = ssl.CERT_NONE
        with urllib.request.urlopen(urllib.request.Request(url if '://' in url else 'https://' + url, headers=UA), timeout=10, context=loose) as r:
            html = r.read(400_000).decode('utf-8', 'ignore')
        out['up'] = True
        years = [int(y) for y in re.findall(r'(?:©|&copy;|copyright|derechos)[^<]{0,40}?\b(20[0-3]\d)\b', html, re.I)]
        years += [int(y) for y in re.findall(r'\b(20[12]\d)\b', html) if int(y) <= YEAR]
        out['year'] = max(years) if years else None
    except Exception: pass
    return out

def verdict(maps, site):
    sig = []
    if maps:
        if maps.get('perm'): return 'closed', ['maps: permanently closed']
        if maps.get('temp'): return 'closed', ['maps: temporarily closed']
        if maps.get('error'): sig.append('maps: not checked')
        else: sig.append('maps: open')
    if site:
        if site.get('year') and site['year'] >= YEAR - 1: sig.append(f"site: {site['year']}")
        elif site.get('year'): sig.append(f"site: last year seen {site['year']}")
        if site.get('ssl_days') is not None: sig.append('ssl: valid' if site['ssl_days'] > 0 else 'ssl: expired')
        if not site.get('up'): sig.append('site: down')
    recent = any(s.startswith('site: 20') for s in sig) or 'ssl: valid' in sig
    if 'maps: open' in sig and (recent or not site): return 'active', sig
    return 'unsure', sig

def main():
    cc = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else sys.exit('usage: active.py <cc> [--no-maps]')
    pl = places(cc); print(f'{len(pl)} places in {cc}')
    if '--no-maps' not in sys.argv:
        todo = [{'i': k, 'name': v.get('name', ''), 'maps_url': v['maps_url']} for k, v in pl.items() if v.get('maps_url')]
        inp = f'data/cache/active_input_{cc}.json'; json.dump(todo, open(inp, 'w'))
        subprocess.run(['node', 'pipeline/scrape/active_check.mjs', inp, MAPS, '3'], check=False)
    site = _jsonl(SITE, 'place_id')
    todo = [(k, v['website']) for k, v in pl.items() if v.get('website') and k not in site]
    with open(SITE, 'a', encoding='utf-8') as out, cf.ThreadPoolExecutor(16) as ex:
        for k, s in zip([k for k, _ in todo], ex.map(lambda t: site_signals(t[1]), todo)):
            out.write(json.dumps({'place_id': k, **s}) + '\n'); site[k] = s
    maps = _jsonl(MAPS, 'i')
    old = _jsonl(OUT, 'place_id'); n = {'closed': 0, 'active': 0, 'unsure': 0}
    for k in pl:
        st, sig = verdict(maps.get(k), site.get(k)); old[k] = {'place_id': k, 'status': st, 'signals': sig}; n[st] += 1
    tmp = OUT + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        for v in old.values(): f.write(json.dumps(v, ensure_ascii=False) + '\n')
    os.replace(tmp, OUT)
    print(f"{cc}: {n['active']} active · {n['unsure']} unsure · {n['closed']} closed → {OUT}")

_STATUS = None
def status(place_id):
    """closed | active | unsure | '' (never checked). Exports call this."""
    global _STATUS
    if _STATUS is None: _STATUS = {k: v['status'] for k, v in _jsonl(OUT, 'place_id').items()}
    return _STATUS.get(place_id, '')

if __name__ == '__main__':
    main()
