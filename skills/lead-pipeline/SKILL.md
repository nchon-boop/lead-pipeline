---
name: lead-pipeline
description: Build verified, send-ready B2B lead lists for Spanish-speaking Latin America from Google Maps and country business directories, with the lead-pipeline repo. Use when the user asks to "build a lead list", "find leads in <country>", "get verified emails for <gyms/clinics/…> in <country>", "add a business directory", "make a WhatsApp list", "check which businesses are still open", "find a personal note for each lead", "find buying signals", "is this lead hiring or raising money", or wants send-ready CSVs for Clay, HubSpot, Instantly or any CRM.
metadata:
  version: 1.0.0
---

# Lead pipeline (Latin America)

Google Maps (+ country directories) → still-active check → website emails → quality sweep → verified emails →
named decision-maker → send-ready CSVs. The repo does the work; this skill says how to drive it.

## Setup (once)

- Repo at `$LEAD_PIPELINE_HOME`, else `~/lead-pipeline`. Missing? `git clone https://github.com/nchon-boop/lead-pipeline ~/lead-pipeline && cd ~/lead-pipeline && make install`.
- Run every command from the repo root. Check it works: `make check` must end with every line ✓.
- Read `RULES.md` before changing any list or script. Never change a rule unless the user asks.

## Build a list

| Ask | Command | Spends money? |
|---|---|---|
| Whole country | `make country CC=co` | yes: verification |
| One segment | `make segment CC=co SET=gyms` | no |
| Is it still open? | `make active CC=co` | no |
| Add a directory (CSV/JSONL from any scraper) | `make directory CC=uy FILES="guia.csv" OWN=guiacomercial.uy` | no |
| Verify emails | `make verify` | yes: ~$0.0018 per email |
| Short names for the email | `make names` | yes: Claude, ~$0.30 per 1,000 |
| Personal note per lead | `make notes` | yes: treg search + Claude |
| Buying signals for hot leads | `make signals` (`--all` = every lead) | yes: LinkedIn, jobs, funding + Claude |
| Final CSVs | `make lists` → `data/csv/` | no |
| WhatsApp list (phone only) | `make whatsapp CC=uy` | no |

Countries: mx co cr pa cl pe ar uy ec do gt py bo hn sv pr. Segments: b2b academies insurance lenders developers condo gyms dealers associations accounting (+ clinics).

## Rules for Claude

- **Ask before anything that spends money** (verify, names, notes, country runs): say what it will cost first.
- Free first: Maps, websites and QuickEnrich cost $0. No `verify.py --all` and no email guessing unless asked.
- Directory businesses join the normal lists (`verified-<cc>-<business>.csv`), never a list of their own, and only if not already found or contacted.
- Lists already sent go in `data/sent/`, WhatsApp lists already texted in `data/whatsapp-sent/`: new lists skip them.
- `found_note` is optional and never automatic: show it, let the user decide on a personal line. Never invent one.
- A lead is hot when it has a `found_note` or sits in `data/hot/` (e.g. replies). Put reply lists there before `make signals`.
- Report results as counts per file (verified / unknown / invalid / WhatsApp) and how many short names say `review`.
- Lead data stays in `data/` (gitignored). Never commit it.
