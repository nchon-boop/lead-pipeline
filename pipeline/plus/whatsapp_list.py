#!/usr/bin/env python3
"""WhatsApp list: businesses that fit a segment but still have only a phone after the full scrape.

A separate list for texting, never for email. A business is on it only if:
  - its Maps category fits one of our segments, and it isn't on any email list (data/out/)
  - it has a WhatsApp link or a phone
  - the still-active check passed (status active, or unsure with --include-unsure), so nobody texts a closed business
  - it was never contacted before (data/sent/ + data/whatsapp-sent/: phone, email, website, similar name)
Output: data/csv/whatsapp/whatsapp-<cc>.csv

   python3 pipeline/plus/whatsapp_list.py <cc> [--include-unsure]
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import csv, glob, json, os, sys
from plus import active, contacted
from plus.match import Index, domain
from export import sweep, send_ready

def main():
    cc = sys.argv[1] if len(sys.argv) > 1 else sys.exit(__doc__)
    ok = {'active', 'unsure'} if '--include-unsure' in sys.argv else {'active'}
    cache = {}
    if os.path.exists('data/cache/cache.jsonl'):
        for l in open('data/cache/cache.jsonl', encoding='utf-8'): d = json.loads(l); cache[d['domain']] = d
    on_email = Index()
    for f in glob.glob('data/out/*.csv'):
        for r in csv.DictReader(open(f, encoding='utf-8-sig')): on_email.add(r)
    done, seen, out = contacted.load(), Index(), []
    why = {'no_segment': 0, 'on_email_list': 0, 'no_number': 0, 'not_active': 0, 'contacted': 0, 'duplicate': 0}
    for f in sorted(glob.glob(f'data/maps/{cc}/*.jsonl')):
        for l in open(f, encoding='utf-8'):
            d = json.loads(l)
            seg = sweep.segment_of(d.get('category', ''), d.get('segment', ''))
            if not seg: why['no_segment'] += 1; continue
            wa = send_ready.whatsapp((cache.get(domain(d.get('website'))) or {}).get('whatsapp', ''))
            r = {'name': d.get('name', ''), 'segment': seg, 'city': d.get('city', ''), 'category': d.get('category', ''),
                 'whatsapp': wa, 'phone': d.get('phone', ''), 'website': d.get('website', ''), 'maps_url': d.get('maps_url', ''),
                 'reviews': d.get('reviews') or 0, 'active': active.status(d.get('place_id', ''))}
            if on_email.find(r): why['on_email_list'] += 1; continue
            if not (r['whatsapp'] or r['phone']): why['no_number'] += 1; continue
            if r['active'] not in ok: why['not_active'] += 1; continue
            if done.find(r): why['contacted'] += 1; continue
            if seen.find(r): why['duplicate'] += 1; continue
            seen.add(r); out.append(r)
    out.sort(key=lambda r: (not r['whatsapp'], -int(r['reviews'] or 0)))
    os.makedirs('data/csv/whatsapp', exist_ok=True)
    path = f'data/csv/whatsapp/whatsapp-{cc}.csv'
    with open(path, 'w', newline='', encoding='utf-8-sig') as f:
        cols = ['name', 'segment', 'city', 'category', 'whatsapp', 'phone', 'website', 'reviews', 'active', 'maps_url']
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader(); w.writerows(out)
    print(f'{len(out)} businesses → {path} | skipped {why}')

if __name__ == '__main__':
    main()
