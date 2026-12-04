#!/usr/bin/env python3
"""Final lists in data/csv: <prefix>-<country>-<business>.csv (unverified/ has no prefix), with contacts + send-ready columns.
  csv/                 MillionVerifier gave a verdict: verified-… (ok + catch-all together)
  csv/invalid/         invalid-… (mailbox does not exist)
  csv/unverified/      the raw lists and raw shortlists, untouched by the verifier (<country>-<business>.csv and <country>-<business>-shortlist.csv, side by side)
  csv/unknown/         ran through it, no verdict (unknown-…)
  csv/invalid/         mailbox does not exist (invalid-…)
Shortlists live only in unverified/ as <country>-<business>-shortlist.csv (no in_shortlist column)."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import csv, glob, os, re, shutil, sys
# `--out <dir>` writes the same files somewhere else instead (a dry run to compare).
CSV='data/csv'
OUT=sys.argv[sys.argv.index('--out')+1] if '--out' in sys.argv else CSV
[os.makedirs(f'{OUT}/{x}',exist_ok=True) for x in ('unverified','invalid','unknown')]
from export import send_ready
WRITTEN=set(); CHANGED=[]; STATS={'rows':0,'review':0,'kept_manual':0,'model':0}
def write_csv(path,rows,cols):
    # Only touch files whose content actually changed. Build in memory, compare, skip if equal.
    import io
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,fieldnames=cols,extrasaction='ignore',lineterminator='\r\n'); w.writeheader(); w.writerows(rows)
    data=('\ufeff'+buf.getvalue()).encode('utf-8')
    WRITTEN.add(os.path.abspath(path))
    if os.path.exists(path) and open(path,'rb').read()==data: return
    tmp=os.path.join(os.path.dirname(path),'.'+os.path.basename(path)+'.tmp')   # same folder, renamed into place
    with open(tmp,'wb') as o: o.write(data)
    os.replace(tmp,path); CHANGED.append(path)
ROOT_TYPES={'ok':'verified','catch_all':'verified'}   # ok + catch-all share one file (deliverability column tells them apart)
UNV_TYPES={'not checked':'unverified','unknown':'unknown','':'no-email'}
# named decision-maker per business (enrich/people_final.json + enrich/name_email.jsonl), added to every file
import json as _json, urllib.parse as _up
_dom=lambda u:_up.urlparse(u if '://' in u else 'http://'+u).netloc.lower().split(':')[0].removeprefix('www.')
PEOPLE=_json.load(open('data/cache/people_final.json')) if os.path.exists('data/cache/people_final.json') else {}
NAMEMAIL={}
if os.path.exists('data/cache/name_email.jsonl'):
    for _l in open('data/cache/name_email.jsonl',encoding='utf-8'):
        _x=_json.loads(_l)
        if _x.get('email') and _x.get('result')=='ok': NAMEMAIL[(_x['domain'],_x['name'])]=_x['email']
PCOLS=['contact_name','contact_position','contact_email','contact_email_confidence','contact_linkedin','contact_source','contact_confidence']
import collections as _co, re as _re
_root=lambda d:'.'.join(d.split('.')[-3:]) if _re.search(r'\.(com|org|net|edu|gob)\.[a-z]{2}$',d) else '.'.join(d.split('.')[-2:])
_ROOTS=_co.Counter()
for _f in glob.glob('data/out/*.csv'):
    if 'shortlist' in _f: continue
    for _r in csv.DictReader(open(_f,encoding='utf-8-sig')):
        _d=_dom(_r.get('website') or '')
        if _d: _ROOTS[_root(_d)]+=1
def add_person(r):
    p=PEOPLE.get(_dom(r.get('website') or ''))
    vals={c:'' for c in PCOLS}
    if p:
        d=_dom(r.get('website') or ''); em=NAMEMAIL.get((d,p['name']),'')
        first=_re.sub('[^a-z]','',__import__('unicodedata').normalize('NFKD',p['first'].split()[0] if p['first'] else '').encode('ascii','ignore').decode().lower())
        emc='' if not em else ('low: first-name address, could be another person with that name' if em.split('@')[0]==first else 'high')
        chain=_ROOTS[_root(d)]>1
        vals.update(contact_name=p['name'],contact_position=p['position'],contact_email=em,contact_email_confidence=emc,
                    contact_linkedin=p.get('linkedin',''),contact_source=p['source']+(' — chain HQ, not this branch' if chain else ''),
                    contact_confidence=p['confidence'])
    # put the contact columns right after the business name
    out={}
    for k,v in r.items():
        if k in PCOLS: continue
        out[k]=v
        if k in ('name','company'): out.update(vals)
    if 'contact_name' not in out: out.update(vals)
    return out
SENT_E,SENT_D=set(),set()
for _f in glob.glob('data/sent/**/*.csv',recursive=True):   # lists already sent or being worked: drop these leads
    for _r in csv.DictReader(open(_f,encoding='utf-8-sig')):
        SENT_E.update(e.strip().lower() for e in (_r.get('email') or '').split('|') if e.strip()); SENT_D.add(_dom(_r.get('website') or ''))
SENT_E.discard(''); SENT_D.discard('')
SEEN_OUT=set()
from plus import contacted, found_note, signals   # add-ons: contacted check by phone/email/site/similar name, found_note column
_DONE=contacted.load()
def _is_sent(r): return (r.get('email') or '').strip().lower() in SENT_E or _dom(r.get('website') or '') in SENT_D or bool(_DONE.find(r))
ALT=_json.load(open('data/cache/alt_emails.json')) if os.path.exists('data/cache/alt_emails.json') else {}
n=0
for f in sorted(glob.glob('data/out/*.csv')):
    base=os.path.basename(f)[:-4]
    if base.endswith('_shortlist'): continue
    if base=='real_estate_medellin': biz,cc='real-estate-medellin','co'
    else:
        m=re.match(r'(.+)_([a-z]{2})$',base)
        if not m: continue   # not a segment list (e.g. first20-mx-enriched)
        biz,cc=m.group(1).replace('_','-'),m.group(2)
    rows=[add_person(r) for r in csv.DictReader(open(f,encoding='utf-8-sig'))]
    if not rows: continue
    full_rows=rows
    sl=set()
    if os.path.exists(f'data/out/{base}_shortlist.csv'):
        sl={(r.get('email') or '').lower() for r in csv.DictReader(open(f'data/out/{base}_shortlist.csv',encoding='utf-8-sig'))}
    # verifier folders only carry shortlist rows (only the shortlist is verified); real estate has no shortlist → whole list
    rows=[r for r in full_rows if (r.get('email') or '').lower() in sl] if sl else full_rows
    # no duplicates of what was already sent (data/sent/). Raw lists in unverified/ stay untouched.
    rows=[r for r in rows if not _is_sent(r)]
    # ...and no email twice across csv/ (first file in name order keeps it)
    _keep=[]
    for r in rows:
        e=(r.get('email') or '').strip().lower()
        if e and e in SEEN_OUT: continue
        if e: SEEN_OUT.add(e)
        _keep.append(r)
    rows=_keep
    groups={}
    for r in rows:
        has=r.get('email') and r.get('email_status','verified') in ('verified','mailbox does not exist')
        d=(r.get('deliverability') or 'not checked') if has else ''
        groups.setdefault(d,[]).append(r)
    files={}
    for d,g in groups.items():
        if d in ROOT_TYPES: path=f'{OUT}/{ROOT_TYPES[d]}-{cc}-{biz}.csv'
        elif d in ('invalid','disposable'):
            path=f'{OUT}/invalid/invalid-{cc}-{biz}.csv'
            g=[dict(x,alt_email=ALT.get((x.get('email') or '').lower(),{}).get('alt_email',''),alt_email_status=ALT.get((x.get('email') or '').lower(),{}).get('alt_status','')) for x in g]
        elif d=='unknown': path=f'{OUT}/unknown/unknown-{cc}-{biz}.csv'
        else: continue   # not checked / no email: covered by the raw lists in unverified/
        files.setdefault(path,[]).extend(g)
    # unverified/: the raw lists exactly as exported, before any MillionVerifier column
    drop={'deliverability','in_shortlist'}
    for src,suffix in ((f,''),(f'data/out/{base}_shortlist.csv','-shortlist')):
        if not os.path.exists(src): continue
        raw=[add_person(r) for r in csv.DictReader(open(src,encoding='utf-8-sig'))]
        if not raw: continue
        # full list: keep MillionVerifier results already paid for (backfill), blank where never checked,
        # so those addresses never need verifying again. Shortlist file stays raw.
        keep_mv = suffix=='' 
        cols=[c for c in raw[0].keys() if c not in drop or (keep_mv and c=='deliverability')]
        if keep_mv:
            raw=[dict(r,deliverability='' if r.get('deliverability') in (None,'not checked') else r['deliverability']) for r in raw]
        write_csv(f'{OUT}/unverified/{cc}-{biz}{suffix}.csv',raw,cols)
        n+=1
    for path,g in files.items():
        if 'verified-' in os.path.basename(path) and not path.endswith('unverified'):
            g.sort(key=lambda r:(r.get('deliverability')!='ok',))   # ok rows first, then catch-all
        g,st=send_ready.apply(g,biz,cc,os.path.basename(path))   # send-ready columns (RULES.md)
        if os.path.exists(found_note.OUT) and os.path.basename(path).startswith('verified-'):
            g=[dict(x,found_note=found_note.note_for(x)[0],found_note_link=found_note.note_for(x)[1]) for x in g]
        if os.path.exists(signals.OUT) and os.path.basename(path).startswith('verified-'):
            g=[dict(x,signals=signals.signals_for(x)[0],signals_link=signals.signals_for(x)[1]) for x in g]
        if os.path.basename(path).startswith('verified-'):
            for k in STATS: STATS[k]+=st[k]
        cols=list(g[0].keys())
        write_csv(path,g,cols)
        n+=1
# the build lists CSVs in csv/ that the split no longer produces
removed=0; stale=[]
for f in glob.glob(f'{OUT}/*.csv')+[x for d in ('unverified','invalid','unknown') for x in glob.glob(f'{OUT}/{d}/*.csv')]:   # only folders this build owns
    if os.path.abspath(f) not in WRITTEN: stale.append(f)
# never delete unless asked (--prune)
if '--prune' in sys.argv:
    for f in stale: os.remove(f); removed+=1
print(len(CHANGED),'files changed (rest untouched) in',OUT,'| stale removed',removed,'| stale kept',len(stale)-removed)
for f in CHANGED: print('  changed',os.path.relpath(f,OUT))
for f in stale[:50] if '--prune' not in sys.argv else []: print('  stale (kept, use --prune to delete)',os.path.relpath(f,OUT))
print(f"verified rows {STATS['rows']} | short names kept from manual edits {STATS['kept_manual']} | new from model {STATS['model']} | review {STATS['review']}")
