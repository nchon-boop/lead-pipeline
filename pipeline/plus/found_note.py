#!/usr/bin/env python3
"""found_note: one short, real, recent fact about a business, with its link, for an optional personal line.

For every business on a verified list: search recent news and LinkedIn posts for its name (treg web search),
then Claude reads the results and keeps at most one mention that is clearly about THIS business and recent
(an award, a promotion, a new location, a local article, a useful LinkedIn post).
Never automatic, never invented: the link must be one of the search results, otherwise the note stays blank.
You read the note and decide whether to write a personal line in email 1. Blank → the normal email.
Notes go to data/cache/found_notes.jsonl; `make lists` adds the `found_note` + `found_note_link` columns.

   python3 pipeline/plus/found_note.py            businesses without a note yet
   python3 pipeline/plus/found_note.py --dry-run  count only
Needs treg (search, ~$0.001 a query) and Claude credentials (`ant auth login`, or ANTHROPIC_API_KEY).
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import concurrent.futures as cf, csv, datetime, glob, json, os, subprocess, sys
from plus.match import domain

MODEL = 'claude-opus-5-5'
OUT = 'data/cache/found_notes.jsonl'
MONTHS = 12

PROMPT = f"""You check search results about one Latin American business for a cold-email researcher.
Pick at most ONE result that is clearly about this exact business (same name AND same city, website or country)
and is from the last {MONTHS} months: an award, a promotion, a new location or branch, a local article, or a
useful/informative LinkedIn post by the business or its owner.
Write `note` as a short fact in English, under 70 characters, e.g. "Won the 2026 ___ award" or "Opened a second branch in ___".
`url` must be copied exactly from one of the results. If nothing qualifies, return empty strings: never guess, never invent."""

SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['note', 'url'],
          'properties': {'note': {'type': 'string'}, 'url': {'type': 'string'}}}

def search(endpoint, q):
    try:
        r = subprocess.run(['treg', '--json', 'call', endpoint, '--data', json.dumps({'q': q, 'limit': 8})],
                           capture_output=True, text=True, timeout=120)
        res = json.loads(r.stdout).get('result') or {}
        return (res.get('output') or {}).get('results') or []
    except (ValueError, subprocess.SubprocessError, OSError):
        return []

def results_for(r):
    name, city = r.get('name', ''), r.get('city', '')
    rows = search('treg.web.search.news', f'"{name}" {city}') + search('treg.web.search', f'site:linkedin.com "{name}"')
    keep = ('title', 'url', 'date', 'snippet', 'publisher', 'site_name')
    return [{k: x.get(k) for k in keep if x.get(k)} for x in rows if x.get('url')][:16]

def judge(client, r, results):
    import anthropic
    if not results: return '', ''
    biz = {'name': r.get('name'), 'city': r.get('city'), 'website': r.get('website'), 'category': r.get('category')}
    try:
        resp = client.beta.messages.create(
            model=MODEL, max_tokens=4000,
            output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': SCHEMA}},
            betas=['server-side-fallback-2026-07-01'], fallbacks='default', system=PROMPT,
            messages=[{'role': 'user', 'content': json.dumps({'today': str(datetime.date.today()), 'business': biz,
                                                              'results': results}, ensure_ascii=False)}])
    except anthropic.AuthenticationError:
        sys.exit('No valid Claude credentials: run `ant auth login`, or set ANTHROPIC_API_KEY.')
    except (anthropic.RateLimitError, anthropic.APIConnectionError, anthropic.APIStatusError) as e:
        print(f'  skipped {biz["name"]}: {type(e).__name__}'); return None
    if resp.stop_reason != 'end_turn': return '', ''
    j = json.loads(next(b.text for b in resp.content if b.type == 'text'))
    if j['url'] not in {x['url'] for x in results}: return '', ''   # a link not in the results is never kept
    return j['note'].strip()[:70], j['url']

def main():
    done = set()
    if os.path.exists(OUT):
        for l in open(OUT, encoding='utf-8'): done.add(json.loads(l)['key'])
    todo = {}
    for f in glob.glob('data/csv/verified-*.csv'):
        for r in csv.DictReader(open(f, encoding='utf-8-sig')):
            k = domain(r.get('website')) or (r.get('email') or '').lower()
            if k and k not in done: todo.setdefault(k, r)
    print(f'{len(todo)} businesses to look up, {len(done)} already done')
    if '--dry-run' in sys.argv or not todo: return
    import anthropic
    client = anthropic.Anthropic(); n = 0
    with open(OUT, 'a', encoding='utf-8') as out, cf.ThreadPoolExecutor(6) as ex:
        items = list(todo.items())
        for (k, r), res in zip(items, ex.map(lambda kv: results_for(kv[1]), items)):
            got = judge(client, r, res)
            if got is None: continue
            note, url = got
            out.write(json.dumps({'key': k, 'note': note, 'url': url, 'checked': str(datetime.date.today())}, ensure_ascii=False) + '\n')
            n += bool(note)
    print(f'done | {n} notes found')

def note_for(row):
    """(note, link) or ('', '') for a row; used by assemble.py."""
    global _NOTES
    if '_NOTES' not in globals():
        _NOTES = {}
        if os.path.exists(OUT):
            for l in open(OUT, encoding='utf-8'):
                d = json.loads(l)
                _NOTES[d['key']] = (d['note'], d['url']) if d.get('note') else ('', '')
    return _NOTES.get(domain(row.get('website')) or (row.get('email') or '').lower(), ('', ''))

if __name__ == '__main__':
    main()
