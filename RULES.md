# List rules

Every rule came from a real correction on live data. The scripts enforce them. Point your coding agent at this file before changing anything.

**Where businesses come from**
- **Google Maps** by country, city and segment, scraped in Spanish (`hl=es`) so names aren't translated into English.
- **Country directories** (like guiacomercial.uy) add businesses Maps missed. They go into the same lists as everything else, never a list of their own.
- **No business twice:** a directory business is only added if it's not already in Maps, an earlier directory run, or a list already sent or texted. Match by phone (last 8 digits), email, website domain, then a similar name (catches renamed businesses with the same number or email). Several directories in one run: the first listed goes first.
- **The directory's own email is rejected** (e.g. info@guiacomercial.uy on a listing).
- **Every business gets the website scrape**, even when the directory lists an email. Then the rules below decide.

**Still open?** (checked right after the scrape, before any time or credits are spent)
- A live website alone doesn't prove a business is open, so signals are combined: Maps closed flags, the latest year on the website, SSL still valid.
- `closed` never reaches a list. `unsure` stays and is flagged.
- Not automated yet: last social post, WhatsApp account check, official registries (DGI/BPS, SAT, RUES, SII), job posts.

**Who gets on a list**
- **No email, not on the list.** It must come from the business's own site or listing, on a domain that accepts mail. Placeholders (`ejemplo@`, `nombre@correo.com`) are removed.
- **The email must belong to the business:** its own domain, or a free-mail address published on its own site. Web-designer, plugin, directory and agency addresses are rejected.
- **Directories aren't websites:** Facebook, Linktree, Doctoralia and similar don't count as the business's site.
- **No public institutions:** .gob and .edu are out.
- **Segment = what the business is,** from its Maps category, not the search that found it. Categories that fit no segment are dropped.
- **Country check:** the Maps pin must be in-country and the domain can't be foreign (.es).
- **One business, one list:** duplicates across lists are removed; the earliest list wins.
- **Lists are named** `<prefix>-<country>-<business>.csv` (`verified-ar-gyms.csv`; raw lists in `unverified/` have no prefix: `ar-gyms.csv`).

**Shortlist and verification**
- **Shortlist = ICP score threshold:** the businesses most likely to fit. Big chains and centrally billed franchises are scored out.
- **Master-franchise exception:** offices of brands where a master franchisee oversees independent offices that pick their own tools (RE/MAX, Century 21, School of Rock, Club Pilates…) are kept and tagged `master franchise office`. One master deal can open a whole country. The brand list is a starter list: confirm brands before relying on it.
- Directory businesses have no Maps reviews, so they score lower: check their full lists before relying on the shortlist.
- **Verify shortlists first.** The rest of the full lists only when you choose to spend leftover credits, best score first.
- **ok and catch-all ship together** in one verified file, ok first; a `deliverability` column says which.
- **Invalid emails are kept,** never deleted: they're for phone or WhatsApp, never email.
- **Free first:** Maps, the business's own site and QuickEnrich cost $0. Guessing contact emails is off by default (~3 paid checks per person for a ~15% hit rate).
- **Cache every result** so no email is paid for twice; unknowns are refunded, so re-check them free.

**Contacts**
- **Most senior person first:** owner, founder, CEO, director general, then finance. Functional roles (marketing, sales…) are rejected.
- **Right name or no name:** kept only if their LinkedIn company has the business's exact domain, a matching name and a leadership title. Blank = write to the general inbox.
- A guessed contact email is kept only if it verifies **ok**; catch-all domains are skipped. A first-name-only address is flagged low confidence.

**Notes and signals** (context for a human, never sent automatically, never invented)
- **`found_note`:** one real, recent mention of the business (award, promotion, new location, local article, useful LinkedIn post) + `found_note_link`. Gives the right person's name, proof it's still active, and something to personalize with. A human decides whether to write a personal line in email 1; blank → the normal email.
- **A lead is hot** when it has a `found_note`, or is in `data/hot/` (e.g. people who replied).
- **`signals` for hot leads:** the company's LinkedIn page, the contact's LinkedIn posts, open jobs and funding rounds. Only recent ones (posts 6 months, funding 12 months): hiring or new hires, a raise, a new branch or country, a promotion, an award, a partnership, a launch. Newest first + `signals_link`.
- Every note and signal must link to a real search result or post, or it's dropped.

**Send-ready columns** (added at export, so files import as-is)
- `short_name`: what a local would call the business, 1–3 words, written by Claude (`make names`), never regex alone: the acronym if there is one (CINME); else the distinctive word ("Mutual Maestra" → "Maestra"); else the first natural phrase ("Club de Regatas"). Drop cities, branches, taglines and legal suffixes. Never a word that isn't in the name: those are flagged `review`, as are long or missing ones. Human fixes go in `data/cache/short_names_manual.json` and always win.
- `first_name` (titles like Dr., Lic. skipped; under 3 letters or an article → blank), `business_type_plural`, `currency` (local casual word), `city`, `whatsapp` (`+digits` only).
- **Every cell ≤ 70 characters:** long lists keep the first 3 + "+N", tracking parameters are stripped, Maps links shortened. Raw names lose legal suffixes, ALL CAPS and taglines.
- Every list ships as **CSV + Markdown**.

**Sending**
- **Never contact anyone twice:** every new list (email or WhatsApp) is checked against lists already sent (`data/sent/`) and texted (`data/whatsapp-sent/`), by email, phone, website and similar name. Imports skip leads already in your tool.
- **Order:** verified ok → catch-all in small batches (watch bounces) → re-checked unknowns → the rest → invalid by phone/WhatsApp only.
- **WhatsApp list:** still only a phone after the full scrape? It goes on a separate WhatsApp list, only once the still-open check passes, so nobody texts a closed business. Never emailed.
- **Links match the sending domain** of the inbox that sends them.
- **Human-looking send times:** weekdays 10:04–13:34 local, never starting or ending on :00/:15/:30/:45, random gaps between emails.
