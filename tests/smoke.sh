#!/bin/sh
# Offline end-to-end check on fictional data: export → final lists. No keys, no network, no spend.
set -e
cd "$(dirname "$0")/.."
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
cp -R examples/fixtures/data "$T/data"
export LEADS_HOME="$T"
for f in pipeline/*/*.py; do python3 -m py_compile "$f"; done; echo "✓ all scripts compile"
COUNTRY=mx SET=gyms python3 pipeline/export/export_b2b.py | tail -n1
python3 pipeline/export/assemble.py > /dev/null
V="$T/data/csv/verified-mx-gyms.csv"; I="$T/data/csv/invalid/invalid-mx-gyms.csv"
python3 - "$V" "$I" <<'P'
import csv, sys
v = list(csv.DictReader(open(sys.argv[1], encoding='utf-8-sig'))); inv = list(csv.DictReader(open(sys.argv[2], encoding='utf-8-sig')))
emails = {r['email'] for r in v}
checks = {
  'verified list has ok + catch-all only': emails == {'hola@gimnasiofuerzanorte.example', 'info@boxcentroroma.example', 'pilatesluz@gmail.com'},
  'ok rows come first': v[-1]['deliverability'] == 'catch_all',
  'invalid email kept in invalid/': [r['email'] for r in inv] == ['socios@clubatleticolomas.example'],
  'foreign, directory and driving-school rows dropped': not any(x in ' '.join(emails) for x in ('.es', 'facebook', 'manejo')),
  'placeholder + agency emails rejected': not any(x in ' '.join(emails) for x in ('dominio.com', 'agencia')),
  'contact added': any(r['contact_name'] == 'Laura Méndez' and r['first_name'] == 'Laura' for r in v),
  'whatsapp is just the number': any(r['whatsapp'] == '+525510000001' for r in v),
  'short names applied': any(r['short_name'] == 'Box Centro Roma' for r in v),
  'send-ready columns present': all(c in v[0] for c in ('short_name', 'first_name', 'business_type_plural', 'currency')),
  'every cell ≤ 70 chars': all(len(x or '') <= 70 for r in v for x in r.values()),
}
for k, ok in checks.items(): print(('✓ ' if ok else '✗ ') + k)
sys.exit(0 if all(checks.values()) else 1)
P
echo "smoke test passed"
