"""MillionVerifier results for the exports: deliverability per email; invalid/disposable never ship."""
import json, os
_c={}
if os.path.exists('data/cache/mv_cache.jsonl'):
    for l in open('data/cache/mv_cache.jsonl',encoding='utf-8'):
        d=json.loads(l); _c[d['email']]=d
def status(email):
    d=_c.get((email or '').strip().lower())
    return d['result'] if d else 'not checked'
def dead(email): return status(email) in ('invalid','disposable')
