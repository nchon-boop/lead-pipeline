CC ?= mx
.PHONY: install check country segment active directory verify names notes signals lists whatsapp

install:  ## Playwright for the scraper + the Claude SDK for short names
	npm install && npx playwright install chromium && python3 -m pip install -r requirements.txt

check:    ## offline end-to-end test on fictional data: no keys, no spend
	./tests/smoke.sh && python3 tests/plus_test.py

country:  ## whole pipeline for one country: make country CC=co
	./pipeline/run_country.sh $(CC)

segment:  ## one segment: make segment CC=co SET=gyms
	node pipeline/scrape/scrape.mjs --set $(SET) --country $(CC)
	python3 pipeline/enrich/websites.py data/maps/$(CC)/$(SET).jsonl
	COUNTRY=$(CC) SET=$(SET) python3 pipeline/export/export_b2b.py

active:   ## still-active check (Maps closed flag + website + SSL): make active CC=uy
	python3 pipeline/plus/active.py $(CC)

directory: ## add a country directory on top of Maps: make directory CC=uy FILES="guia.csv" OWN=guiacomercial.uy
	python3 pipeline/plus/directory.py $(CC) $(FILES) --own-domain $(OWN)

verify:   ## MillionVerifier on shortlists, then free re-check of unknowns
	python3 pipeline/verify/verify.py && python3 pipeline/verify/verify.py --recheck-unknown

names:    ## short business names by Claude (new names only)
	python3 pipeline/export/short_names.py

notes:    ## found_note: one real recent mention per verified business (treg search + Claude)
	python3 pipeline/plus/found_note.py

signals:  ## buying signals for hot leads: hiring, funding, expansion, promotions (LinkedIn, jobs, funding)
	python3 pipeline/plus/signals.py

lists:    ## final send-ready CSVs in data/csv
	python3 pipeline/export/assemble.py

whatsapp: ## phone-only, still-active, never-contacted businesses: make whatsapp CC=uy
	python3 pipeline/plus/whatsapp_list.py $(CC)
