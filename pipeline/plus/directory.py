#!/usr/bin/env python3
"""Add businesses from country directories (like guiacomercial.uy) on top of the Google Maps scrape.

Input: one CSV or JSONL per directory, from any scraper, with columns
  name, category, city, phone, whatsapp, email, website, address
Directory businesses go into the same lists as everything else (verified-<cc>-<business>.csv), never a list of
their own. A business is only added if it isn't already known: not in Maps, not from an earlier directory run,
not on a list already sent or texted (same phone, email, website, or a similar name). Several directories in
one run: the first listed goes first, later ones only add what it didn't have.

Then, for every new business, even when the directory lists an email:
  - the directory's own address (e.g. info@guiacomercial.uy) is rejected
  - its website gets the usual email + WhatsApp scrape (enrich/websites.py)
  - the directory email is added to what the site gave; the export's quality sweep still decides if it belongs
Output: data/maps/<cc>/dir_<name>.jsonl (new businesses are appended), the same shape as the Maps scrape,
so the exports build them into the normal lists.

   python3 pipeline/plus/directory.py uy guiacomercial.csv otra-guia.jsonl --own-domain guiacomercial.uy,otraguia.com.uy
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import csv, glob, hashlib, json, os, re, subprocess, sys
from plus.match import Index, domain, emails_of
from plus import contacted
from export import sweep

def rows_of(path):
    if path.endswith('.jsonl'): return [json.loads(l) for l in open(path, encoding='utf-8') if l.strip()]
    return list(csv.DictReader(open(path, encoding='utf-8-sig')))

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    own = set()
    if '--own-domain' in sys.argv:
        own = {d.strip().lower() for d in sys.argv[sys.argv.index('--own-domain') + 1].split(',')}
        args = [a for a in args if a != sys.argv[sys.argv.index('--own-domain') + 1]]
    if len(args) < 2: sys.exit(__doc__)
    cc, files = args[0], [os.path.abspath(f) if os.path.exists(f) else f for f in args[1:]]
    os.makedirs(f'data/maps/{cc}', exist_ok=True)
    ix = Index()
    for f in glob.glob(f'data/maps/{cc}/*.jsonl'):
        for l in open(f, encoding='utf-8'): ix.add(json.loads(l), os.path.basename(f))
    done = contacted.load()   # lists already sent or texted
    dir_emails = {}
    for path in files:
        src = re.sub(r'[^a-z0-9]+', '_', os.path.splitext(os.path.basename(path))[0].lower()).strip('_')
        out, why = [], {'duplicate': 0, 'contacted': 0, 'not_icp': 0, 'directory_email': 0}
        for r in rows_of(path):
            em = [e for e in emails_of(r) if not any(e.endswith('@' + d) or e.endswith('.' + d) for d in own)]
            why['directory_email'] += len(emails_of(r)) - len(em)
            if ix.find(r): why['duplicate'] += 1; continue
            if done.find(r): why['contacted'] += 1; continue
            seg = sweep.segment_of(r.get('category', ''), '')
            if not seg: why['not_icp'] += 1; continue
            key = hashlib.sha1(f"{src}|{r.get('name')}|{r.get('phone')}|{r.get('website')}".encode()).hexdigest()[:16]
            d = {'segment': seg, 'query': f'directory:{src}', 'city': r.get('city', ''), 'place_id': f'dir:{key}',
                 'name': r.get('name', ''), 'category': r.get('category', ''), 'street': r.get('address', ''),
                 'rating': None, 'reviews': 0, 'phone': r.get('phone', ''), 'website': r.get('website', ''), 'maps_url': '',
                 'source': src}
            out.append(d); ix.add({**d, 'email': ' '.join(em), 'whatsapp': r.get('whatsapp', '')}, src)
            if domain(d['website']) and em: dir_emails.setdefault(domain(d['website']), []).extend(em)
        dest = f'data/maps/{cc}/dir_{src}.jsonl'
        with open(dest, 'a', encoding='utf-8') as f:   # later runs only append businesses that are new
            for d in out: f.write(json.dumps(d, ensure_ascii=False) + '\n')
        print(f'{src}: {len(out)} new businesses → {dest} | skipped {why}')
        if out and '--no-scrape' not in sys.argv:   # every business gets the website scrape, directory email or not
            subprocess.run([sys.executable, 'pipeline/enrich/websites.py', dest], check=False)
    if dir_emails:   # add directory emails next to what each website gave (last line per domain wins in the cache)
        cache = {}
        if os.path.exists('data/cache/cache.jsonl'):
            for l in open('data/cache/cache.jsonl', encoding='utf-8'): d = json.loads(l); cache[d['domain']] = d
        with open('data/cache/cache.jsonl', 'a', encoding='utf-8') as f:
            for dom_, em in dir_emails.items():
                c = cache.get(dom_, {'domain': dom_, 'emails': [], 'whatsapp': ''})
                merged = list(dict.fromkeys(c.get('emails', []) + em))
                if merged != c.get('emails'): f.write(json.dumps({**c, 'emails': merged, 'from_directory': True}) + '\n')

if __name__ == '__main__':
    main()
