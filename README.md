# Lead pipeline

Google Maps + business directories → verified, send-ready B2B contacts for Spanish-speaking Latin America.

I designed it and built it with Claude Code: I set the rules for each step, then ran, tested and fixed it on real data.

**Result:** 42,700+ businesses, 16 countries, 12 verticals → **8,951 verified contacts for ~$72** (~$0.008 each: ~3x cheaper than Apollo, ~8x cheaper than Clay).

## Quick start

```bash
git clone https://github.com/nchon-boop/lead-pipeline && cd lead-pipeline
make install
make check
```

`make check` runs the whole export and every add-on on fictional data: no keys, no network, nothing spent. Every line should be ✓.

## Use it as a Claude Code skill

After the quick start, install the skill so Claude Code knows how to drive the pipeline:

```bash
mkdir -p ~/.claude/skills/lead-pipeline
cp skills/lead-pipeline/SKILL.md ~/.claude/skills/lead-pipeline/
```

Then just ask, e.g. "build a verified list of gyms in Colombia" (or type `/lead-pipeline`). If you cloned somewhere other than `~/lead-pipeline`, set `LEAD_PIPELINE_HOME` to that folder. Claude asks before any step that spends money.

## What you can do with it

- **Build a list for one country:** `make country CC=co` (mx, co, cr, pa, cl, pe, ar, uy, ec, do, gt, py, bo, hn, sv, pr)
- **Or one segment:** `make segment CC=co SET=gyms` (b2b, academies, insurance, lenders, developers, condo, gyms, dealers, associations)
- **Verify for cheap:** `make verify`: shortlists only, every result cached, unknowns re-checked free
- **Short names for the email:** `make names`: Claude turns "BOX CENTRO ROMA SA DE CV" into "Box Centro Roma", flags any answer with an invented word
- **Get send-ready CSVs:** `make lists` → `data/csv/`, ready to import into Clay, HubSpot, Salesforce, Instantly, Apollo or a spreadsheet ([sample](examples/verified-mx-gyms.csv))
- **Add a country directory:** `make directory CC=uy FILES="guia.csv" OWN=guiacomercial.uy`: its businesses join the normal lists (`verified-uy-gyms.csv`…), only if not already found or contacted, matched by phone, email, website or a similar name
- **Skip closed businesses:** `make active CC=uy` checks Maps closed flags, the website's latest year and SSL before any money is spent
- **WhatsApp list:** `make whatsapp CC=uy`: phone-only businesses that are still open and were never contacted
- **Personal note per lead:** `make notes`: one real, recent mention (award, new branch, article, LinkedIn post) with its link, in `found_note`. Optional, never invented
- **Buying signals on hot leads:** `make signals`: for leads with a note (or in `data/hot/`, e.g. replies), checks the company's and the contact's LinkedIn, open jobs and funding for new hires, raises, new branches, promotions → `signals`
- **Adapt it:** new vertical or search terms in `pipeline/scrape/scrape.mjs`, scoring in `pipeline/export/`, quality rules in `pipeline/export/sweep.py`

## How it works

| Step | Folder | What it does | Cost |
|---|---|---|---|
| 1. Scrape | `pipeline/scrape/`, `pipeline/plus/directory.py` | Businesses from Google Maps by country, city and vertical (Playwright), plus any country directory | $0 |
| 1b. Still active? | `pipeline/plus/active.py` | Maps closed flags, website's latest year, SSL: closed businesses never reach a list | $0 |
| 2. Enrich | `pipeline/enrich/` | Emails and WhatsApp from each business's own website | $0 |
| 3. Export | `pipeline/export/` | Quality sweep, dedupe, ICP score, shortlist | $0 |
| 4. Verify | `pipeline/verify/` | Free checks first, then MillionVerifier on the shortlist only | ~$0.0018 per email |
| 5. People | `pipeline/people/` | A named decision-maker, kept only if their LinkedIn company matches the exact domain | $0 |
| 6. Short names | `pipeline/export/short_names.py` | What a local calls the business, by Claude, checked for invented words | ~$0.30 per 1,000 names (est.) |
| 6b. Personal note | `pipeline/plus/found_note.py` | One real recent mention + link, judged by Claude (optional) | ~$0.015 per business (est.) |
| 6c. Buying signals | `pipeline/plus/signals.py` | Hot leads only: LinkedIn posts (company + contact), open jobs, funding | ~$0.01–0.05 per lead (est.) |
| 7. Lists | `pipeline/export/assemble.py` | Contacts + send-ready columns, split into verified / unknown / invalid | $0 |

| 8. WhatsApp | `pipeline/plus/whatsapp_list.py` | Phone-only, still open, never contacted | $0 |

Every rule each step follows, and why, is in **[RULES.md](RULES.md)**. The newer steps live in `pipeline/plus/`.

## Keys

Nothing for `make check`. For real runs: `MV_KEY` (MillionVerifier) and Claude credentials (`ant auth login`, or `ANTHROPIC_API_KEY`) for short names, see `.env.example`. People search uses QuickEnrich through treg. Data lands in `data/`, which is gitignored.

## License

MIT
