#!/bin/sh
# One country, every segment: scrape → website emails → still-active check → export (sweep + dedupe) → verify shortlists
# → final lists → contacts → final lists again.   Usage: pipeline/run_country.sh <cc>
set -e
cd "$(dirname "$0")/.."; CC="$1"; [ -n "$CC" ] || { echo "usage: run_country.sh <cc>"; exit 1; }
P=pipeline; LOG=data/logs; mkdir -p $LOG
SEGS="${SEGS:-b2b academies insurance lenders developers condo kids gyms dealers associations accounting}"
scrape() { for i in 1 2 3 4 5 6; do node $P/scrape/scrape.mjs "$@" >> $LOG/scrape_$CC.log 2>&1 && return; sleep 30; done; }
echo "=== clinics"; scrape --country $CC; python3 $P/enrich/websites.py data/maps/$CC/clinics.jsonl > $LOG/enrich_clinics_$CC.log 2>&1
for SET in $SEGS; do
  echo "=== $SET"; scrape --set $SET --country $CC
  python3 $P/enrich/websites.py data/maps/$CC/$SET.jsonl > $LOG/enrich_${SET}_$CC.log 2>&1
done
echo "=== still-active check"; python3 $P/plus/active.py $CC | tail -n1
build() { COUNTRY=$CC python3 $P/export/export_clinics.py | tail -n1; for SET in $SEGS; do COUNTRY=$CC SET=$SET python3 $P/export/export_b2b.py | tail -n1; done; }
echo "=== export"; build
echo "=== verify shortlists"
python3 $P/verify/verify.py > $LOG/verify_$CC.log 2>&1; python3 $P/verify/verify.py --recheck-unknown >> $LOG/verify_$CC.log 2>&1; tail -n1 $LOG/verify_$CC.log
build; python3 $P/export/assemble.py | tail -n1
echo "=== contacts"
python3 $P/people/enrich_people_li.py --no-email > $LOG/people_li_$CC.log 2>&1
python3 $P/people/enrich_people.py > $LOG/people_site_$CC.log 2>&1
python3 $P/people/finalize_people.py
python3 $P/export/short_names.py || echo "short names skipped (no Claude credentials?)"
# contact-email guessing is off by default (~3 paid checks per person, ~15% hit rate): run people/guess_emails.py by hand if wanted
python3 $P/export/assemble.py | tail -n1
echo "=== WhatsApp list"; python3 $P/plus/whatsapp_list.py $CC
echo "=== $CC done → data/csv/"
