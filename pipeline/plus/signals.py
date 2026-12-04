#!/usr/bin/env python3
"""Buying signals for hot leads: is the company hiring, raising money, opening branches, promoting people?

A lead is hot when it has a found_note, or is in a file in data/hot/ (e.g. people who replied). For each one:
  company LinkedIn  recent posts (found on the business's website, else by search)  → new hires, expansion, awards
  contact LinkedIn  recent posts by the named decision-maker                         → promotions, plans, opinions
  jobs              open roles by company domain                                     → hiring = growing
  funding           rounds by company domain                                         → a raise = budget
Claude reads the posts and keeps only signals that are recent (last 6 months), clearly about this business and
backed by a link from the data. Jobs and funding come straight from structured data. Never invented.
Saved to data/cache/signals.jsonl; `make lists` adds `signals` (short summary) + `signals_link` to verified lists.

   python3 pipeline/plus/signals.py            hot leads without signals yet
   python3 pipeline/plus/signals.py --all      every verified business (costs more)
   python3 pipeline/plus/signals.py --dry-run  count only
Cost: ~$0.002 per LinkedIn post lookup, jobs/funding $0.01–0.02 each, plus Claude; ask before running on many leads.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import csv, datetime, glob, json, os, re, ssl, subprocess, sys, urllib.request
from plus.match import domain, Index
from plus import found_note

MODEL = 'claude-opus-5-5'
OUT = 'data/cache/signals.jsonl'
DAYS = 183
TYPES = ['hiring', 'funding', 'expansion', 'new_hire', 'promotion', 'award', 'partnership', 'launch']

PROMPT = f"""You read LinkedIn posts from one Latin American business and its decision-maker, for a sales team.
Keep only buying signals from the last {DAYS} days that are clearly about this business: hiring or new hires,
a funding round or investment, expansion (new branch, new city, new country), a promotion, an award,
a partnership, a product or service launch. Each signal: `type` (one of {', '.join(TYPES)}), `fact`
(short, English, under 60 characters), `url` copied exactly from the post, `date` (YYYY-MM-DD).
Return an empty list if nothing qualifies: never guess, never invent."""

SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['signals'], 'properties': {'signals': {'type': 'array', 'items': {
    'type': 'object', 'additionalProperties': False, 'required': ['type', 'fact', 'url', 'date'],
    'properties': {'type': {'type': 'string', 'enum': TYPES}, 'fact': {'type': 'string'}, 'url': {'type': 'string'}, 'date': {'type': 'string'}}}}}}

def treg(endpoint, data=None, query=None):
    cmd = ['treg', '--json', 'call', endpoint]
    if data is not None: cmd += ['--data', json.dumps(data)]
    if query: cmd += ['--method', 'GET', '--query', query]
    try:
        j = json.loads(subprocess.run(cmd, capture_output=True, text=True, timeout=180).stdout)
        if (j.get('_treg') or {}).get('http_status') != 200: return {}
        res = j.get('result') or {}
        return res.get('output', res) if isinstance(res, dict) else {}
    except (ValueError, subprocess.SubprocessError, OSError):
        return {}

def _recent(date, days=DAYS):
    try: d = datetime.datetime.fromisoformat(str(date)[:10]).date()
    except ValueError: return False
    return (datetime.date.today() - d).days <= days

def company_linkedin(r):
    """The company's LinkedIn page: linked from its own website, else the first search result."""
    site = r.get('website') or ''
    if site:
        try:
            ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
            req = urllib.request.Request(site if '://' in site else 'https://' + site, headers={'User-Agent': 'Mozilla/5.0'})
            html = urllib.request.urlopen(req, timeout=10, context=ctx).read(400_000).decode('utf-8', 'ignore')
            m = re.search(r'https?://(?:[a-z]{2,3}\.)?linkedin\.com/company/[A-Za-z0-9_%.-]+', html)
            if m: return m.group(0)
        except Exception: pass
    for x in (treg('treg.web.search', {'q': f'site:linkedin.com/company "{r.get("name", "")}"', 'limit': 5}).get('results') or []):
        if '/company/' in (x.get('url') or ''): return x['url']
    return ''

def posts(endpoint, url):
    if not url: return []
    rows = treg(endpoint, {'linkedin_url': url, 'limit': 15}).get('posts') or []
    keep = []
    for p in rows:
        date = p.get('datePublished') or p.get('date') or p.get('posted_at') or p.get('postedAt') or ''
        if p.get('url') and _recent(date):
            keep.append({'url': p['url'], 'date': str(date)[:10], 'text': (p.get('text') or p.get('content') or '')[:1200]})
    return keep

def structured(r):
    """Jobs and funding: no model needed."""
    d, out = domain(r.get('website')), []
    if not d: return out
    jobs = treg('treg.companies.jobs', {'domain': d, 'name': r.get('name', '')}).get('jobs') or []
    if jobs:
        u = next((j.get('url') or j.get('apply_url') for j in jobs if j.get('url') or j.get('apply_url')), '')
        out.append({'type': 'hiring', 'fact': f'{len(jobs)} open role' + ('s' if len(jobs) > 1 else ''), 'url': u, 'date': str(datetime.date.today())})
    rounds = treg('aviato.companies.funding_rounds', query=f'website={d}&perPage=5&page=0')
    for f in (rounds.get('fundingRounds') or rounds.get('items') or rounds.get('data') or []):
        date = f.get('announcedOn') or f.get('date') or ''
        if _recent(date, 365):
            amt = f.get('moneyRaised') or f.get('amount') or ''
            out.append({'type': 'funding', 'fact': f"Raised {amt} {f.get('stage') or f.get('name') or ''}".strip()[:60], 'url': f.get('sourceURL') or f.get('url') or '', 'date': str(date)[:10]})
    return out

def judge(client, r, items):
    if not items: return []
    import anthropic
    try:
        resp = client.beta.messages.create(
            model=MODEL, max_tokens=8000,
            output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': SCHEMA}},
            betas=['server-side-fallback-2026-07-01'], fallbacks='default', system=PROMPT,
            messages=[{'role': 'user', 'content': json.dumps({'today': str(datetime.date.today()), 'business': {k: r.get(k) for k in ('name', 'city', 'website', 'contact_name')}, 'posts': items}, ensure_ascii=False)}])
    except anthropic.AuthenticationError:
        sys.exit('No valid Claude credentials: run `ant auth login`, or set ANTHROPIC_API_KEY.')
    except (anthropic.RateLimitError, anthropic.APIConnectionError, anthropic.APIStatusError) as e:
        print(f"  skipped {r.get('name')}: {type(e).__name__}"); return None
    if resp.stop_reason != 'end_turn': return []
    urls = {x['url'] for x in items}
    got = json.loads(next(b.text for b in resp.content if b.type == 'text'))['signals']
    return [s for s in got if s['url'] in urls and _recent(s['date'])]   # a link not in the posts is never kept

def hot_leads(everyone):
    hot = Index()
    for f in glob.glob('data/hot/**/*.csv', recursive=True):
        for r in csv.DictReader(open(f, encoding='utf-8-sig')): hot.add(r)
    out = {}
    for f in glob.glob('data/csv/verified-*.csv'):
        for r in csv.DictReader(open(f, encoding='utf-8-sig')):
            k = domain(r.get('website')) or (r.get('email') or '').lower()
            if k and (everyone or found_note.note_for(r)[0] or hot.find(r)): out.setdefault(k, r)
    return out

def summary(sig):
    """Short text for the CSV: newest first, at most 3."""
    sig = sorted(sig, key=lambda s: s.get('date', ''), reverse=True)[:3]
    return ' · '.join(s['fact'] for s in sig), (sig[0]['url'] if sig else '')

def main():
    done = set()
    if os.path.exists(OUT):
        for l in open(OUT, encoding='utf-8'): done.add(json.loads(l)['key'])
    todo = {k: r for k, r in hot_leads('--all' in sys.argv).items() if k not in done}
    print(f'{len(todo)} hot leads to check, {len(done)} already done')
    if '--dry-run' in sys.argv or not todo: return
    import anthropic
    client, n = anthropic.Anthropic(), 0
    with open(OUT, 'a', encoding='utf-8') as out:
        for k, r in todo.items():
            items = posts('treg.linkedin.company.posts', company_linkedin(r)) + posts('treg.linkedin.user.posts', r.get('contact_linkedin', ''))
            got = judge(client, r, items)
            if got is None: continue
            sig = structured(r) + got
            out.write(json.dumps({'key': k, 'signals': sig, 'checked': str(datetime.date.today())}, ensure_ascii=False) + '\n')
            n += bool(sig)
    print(f'done | {n} with signals')

def signals_for(row):
    """(summary, link) or ('', ''); used by assemble.py."""
    global _SIG
    if '_SIG' not in globals():
        _SIG = {}
        if os.path.exists(OUT):
            for l in open(OUT, encoding='utf-8'):
                d = json.loads(l); _SIG[d['key']] = summary(d['signals'])
    return _SIG.get(domain(row.get('website')) or (row.get('email') or '').lower(), ('', ''))

if __name__ == '__main__':
    main()
