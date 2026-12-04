"""Offline checks for the add-ons in pipeline/plus/ (fictional data, no keys, no network)."""
import csv, json, os, shutil, subprocess, sys, tempfile, types
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
T = tempfile.mkdtemp(); shutil.copytree(f'{ROOT}/examples/fixtures/data', f'{T}/data')
os.environ['LEADS_HOME'] = T
sys.path.insert(0, f'{ROOT}/pipeline'); import lib.boot  # noqa: chdir to T
from plus import match, franchise, active
checks = {}
def run(*a, **env): return subprocess.run([sys.executable, *a], env={**os.environ, **env}, capture_output=True, text=True, check=True).stdout
def rows(p): return list(csv.DictReader(open(p, encoding='utf-8-sig')))

# match: same business written differently
ix = match.Index(); ix.add({'name': 'Laguna club', 'phone': '+598 91 516 171', 'website': 'https://www.lagunaclub.uy/'})
checks['match: phone written differently'] = ix.find({'phone': '091516171'}) is not None
checks['match: similar name, legal suffix'] = ix.find({'name': 'Laguna Club S.A.'}) is not None
checks['match: website with www/path'] = ix.find({'website': 'lagunaclub.uy/contacto'}) is not None
checks['match: different business not matched'] = ix.find({'name': 'Club Náutico Sur', 'phone': '+598 99 000 111'}) is None
# franchise
checks['franchise: RE/MAX office kept'] = franchise.independent_office('RE/MAX Arcos') and not franchise.independent_office('Walmart Polanco')
# active verdicts
checks['active: Maps closed → closed'] = active.verdict({'perm': True}, None)[0] == 'closed'
checks['active: Maps open + recent site → active'] = active.verdict({'perm': False, 'temp': False}, {'up': True, 'year': 2026, 'ssl_days': 90})[0] == 'active'
checks['active: old site, no Maps → unsure'] = active.verdict(None, {'up': True, 'year': 2019, 'ssl_days': -3})[0] == 'unsure'

# directory merge: dedupe vs Maps + lists already sent, reject the directory's own email, ICP only
os.makedirs(f'{T}/data/sent/prev', exist_ok=True)
open(f'{T}/data/sent/prev/verified-mx-academies.csv', 'w').write('name,email,phone\nOtra Academia,hola@solnaciente-old.example,+52 55 9999 0000\nContadores Ruiz y Asociados,x@y.example,\n')
out = run(f'{ROOT}/pipeline/plus/directory.py', 'mx', f'{ROOT}/examples/fixtures/directory/guia-demo.csv', '--own-domain', 'guia-demo.example', '--no-scrape')
d = [json.loads(l) for l in open(f'{T}/data/maps/mx/dir_guia_demo.jsonl')]
names = {x['name'] for x in d}
checks['directory: duplicate by phone dropped'] = 'Laguna Club S.A.' not in names
checks['directory: similar name dropped'] = 'Gimnasio Fuerza Nortee' not in names
checks['directory: non-ICP dropped'] = 'Panadería La Espiga' not in names
checks['directory: already-sent business (similar name) dropped'] = 'Contadores Ruiz' not in names
checks['directory: new ICP businesses added'] = names == {'Academia Sol Naciente'}
run(f'{ROOT}/pipeline/plus/directory.py', 'mx', f'{ROOT}/examples/fixtures/directory/guia-demo.csv', '--own-domain', 'guia-demo.example', '--no-scrape')
checks['directory: second run adds nothing twice'] = len(open(f'{T}/data/maps/mx/dir_guia_demo.jsonl').readlines()) == 1
shutil.rmtree(f'{T}/data/sent/prev')
cache = open(f'{T}/data/cache/cache.jsonl').read()
checks["directory: its own email rejected"] = 'guia-demo.example' not in cache and 'hola@solnaciente.example' in cache

# closed businesses never reach a list; contacted check by phone
with open(f'{T}/data/cache/active.jsonl', 'w') as f:
    for pid, st in (('fx0', 'active'), ('fx1', 'closed'), ('fx2', 'active'), ('fx3', 'active')): f.write(json.dumps({'place_id': pid, 'status': st}) + '\n')
active._STATUS = None
os.makedirs(f'{T}/data/sent/old', exist_ok=True)
with open(f'{T}/data/sent/old/list.csv', 'w') as f: f.write('name,phone,email\nOtro nombre,55 1000 0003,otro@x.example\n')
run(f'{ROOT}/pipeline/export/export_b2b.py', COUNTRY='mx', SET='gyms'); run(f'{ROOT}/pipeline/export/assemble.py')
run(f'{ROOT}/pipeline/export/export_b2b.py', COUNTRY='mx', SET='academies'); run(f'{ROOT}/pipeline/export/assemble.py')
checks['directory: lands in the normal list (unverified/mx-academies.csv)'] = [r['name'] for r in rows(f'{T}/data/csv/unverified/mx-academies.csv')] == ['Academia Sol Naciente']
v = {r['name'] for r in rows(f'{T}/data/csv/verified-mx-gyms.csv')}
checks['active: closed business left out'] = 'BOX CENTRO ROMA SA DE CV' not in v
checks['contacted: already sent (matched by phone) left out'] = 'Pilates Luz Coyoacán' not in v and 'Gimnasio Fuerza Norte' in v

# WhatsApp list: phone only, active, never contacted
with open(f'{T}/data/maps/mx/gyms.jsonl', 'a') as f:
    for i, (n, ph, st) in enumerate((('Gym Solo Teléfono', '+52 55 7000 0007', 'active'), ('Gym Cerrado Tel', '+52 55 7000 0008', 'closed'), ('Gym Ya Escrito', '+52 55 7000 0009', 'active'))):
        f.write(json.dumps({'segment': 'gyms', 'city': 'Ciudad de México', 'place_id': f'wa{i}', 'name': n, 'category': 'Gimnasio', 'phone': ph, 'website': '', 'reviews': 50}) + '\n')
        open(f'{T}/data/cache/active.jsonl', 'a').write(json.dumps({'place_id': f'wa{i}', 'status': st}) + '\n')
os.makedirs(f'{T}/data/whatsapp-sent', exist_ok=True)
open(f'{T}/data/whatsapp-sent/w.csv', 'w').write('name,whatsapp\nGym Ya Escrito,+525570000009\n')
run(f'{ROOT}/pipeline/plus/whatsapp_list.py', 'mx')
w = {r['name'] for r in rows(f'{T}/data/csv/whatsapp/whatsapp-mx.csv')}
checks['whatsapp: phone-only active business listed'] = 'Gym Solo Teléfono' in w
checks['whatsapp: closed + already texted left out'] = not ({'Gym Cerrado Tel', 'Gym Ya Escrito'} & w)
checks['whatsapp: businesses on an email list left out'] = 'Gimnasio Fuerza Norte' not in w

# found_note: a link that isn't in the search results is never kept
from plus import found_note
res = [{'title': 'Gimnasio Fuerza Norte gana premio 2026', 'url': 'https://news.example/fuerza', 'date': '2026-10-01'}]
def fake(note, url):
    t = types.SimpleNamespace(type='text', text=json.dumps({'note': note, 'url': url}))
    return types.SimpleNamespace(beta=types.SimpleNamespace(messages=types.SimpleNamespace(create=lambda **k: types.SimpleNamespace(stop_reason='end_turn', content=[t]))))
sys.modules.setdefault('anthropic', types.SimpleNamespace(AuthenticationError=Exception, RateLimitError=Exception, APIConnectionError=Exception, APIStatusError=Exception))
r = {'name': 'Gimnasio Fuerza Norte', 'city': 'Ciudad de México'}
checks['found_note: real result kept'] = found_note.judge(fake('Won a 2026 local award', 'https://news.example/fuerza'), r, res) == ('Won a 2026 local award', 'https://news.example/fuerza')
checks['found_note: invented link dropped'] = found_note.judge(fake('Opened 5 branches', 'https://made-up.example'), r, res) == ('', '')
checks['found_note: no results → blank, no API call'] = found_note.judge(None, r, []) == ('', '')

# signals for hot leads: posts judged by Claude (mocked), jobs/funding from structured data (mocked)
from plus import signals
import datetime as _dt
today = str(_dt.date.today()); old = str(_dt.date.today() - _dt.timedelta(days=400))
open(found_note.OUT, 'a').write(json.dumps({'key': 'gimnasiofuerzanorte.example', 'note': 'Won a local award', 'url': 'https://news.example/fuerza'}) + '\n')
found_note.__dict__.pop('_NOTES', None)
os.makedirs(f'{T}/data/hot', exist_ok=True)
open(f'{T}/data/hot/replied.csv', 'w').write('name,email\nAlguien,info@boxcentroroma.example\n')
hot = signals.hot_leads(False)
checks['signals: hot = has a found_note'] = 'gimnasiofuerzanorte.example' in hot
posts_ = [{'url': 'https://linkedin.example/p1', 'date': today, 'text': 'Abrimos nueva sede en Puebla y contratamos 5 entrenadores'}]
def fake_sig(sig):
    t = types.SimpleNamespace(type='text', text=json.dumps({'signals': sig}))
    return types.SimpleNamespace(beta=types.SimpleNamespace(messages=types.SimpleNamespace(create=lambda **k: types.SimpleNamespace(stop_reason='end_turn', content=[t]))))
got = signals.judge(fake_sig([{'type': 'expansion', 'fact': 'Opened a new branch in Puebla', 'url': 'https://linkedin.example/p1', 'date': today},
                              {'type': 'funding', 'fact': 'Raised $5M', 'url': 'https://invented.example', 'date': today},
                              {'type': 'new_hire', 'fact': 'Hired 5 trainers', 'url': 'https://linkedin.example/p1', 'date': old}]), {'name': 'x'}, posts_)
checks['signals: real recent post kept'] = [g['fact'] for g in got] == ['Opened a new branch in Puebla']
checks['signals: invented link + old post dropped'] = len(got) == 1
signals.treg = lambda ep, data=None, query=None: {'jobs': [{'url': 'https://jobs.example/1'}, {'url': 'https://jobs.example/2'}]} if ep == 'treg.companies.jobs' else {}
st = signals.structured({'website': 'https://gimnasiofuerzanorte.example'})
checks['signals: open jobs → hiring'] = st and st[0]['fact'] == '2 open roles'
open(signals.OUT, 'a').write(json.dumps({'key': 'gimnasiofuerzanorte.example', 'signals': st + got}) + '\n')
run(f'{ROOT}/pipeline/export/assemble.py')
vr = {r['name']: r for r in rows(f'{T}/data/csv/verified-mx-gyms.csv')}['Gimnasio Fuerza Norte']
checks['signals: columns in the final list'] = 'Opened a new branch' in vr['signals'] and 'open roles' in vr['signals'] and vr['found_note'] == 'Won a local award'

shutil.rmtree(T)
for k, ok in checks.items(): print(('✓ ' if ok else '✗ ') + k)
sys.exit(0 if all(checks.values()) else 1)
