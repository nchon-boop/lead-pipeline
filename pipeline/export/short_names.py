#!/usr/bin/env python3
"""Short business names for the {{business_name}} merge tag, written by Claude.

Reads every business name in data/out/*.csv, skips names already done, asks Claude in batches,
and saves data/cache/short_names_model.json ({"full name": "short"}). assemble.py picks them up.
Answers that use a word not in the original name go to short_names_model_review.json (flagged `review`).

   python3 pipeline/export/short_names.py            new names only
   python3 pipeline/export/short_names.py --dry-run  count what would be sent, no API call
Credentials: `ant auth login`, or set ANTHROPIC_API_KEY.
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..')); import lib.boot  # paths below are from the repo root
import csv, glob, json, os, re, sys, unicodedata

MODEL = 'claude-opus-5-5'
BATCH = 80
OUT = 'data/cache/short_names_model.json'
REVIEW = 'data/cache/short_names_model_review.json'

PROMPT = """You shorten Latin American business names for a casual cold email: "Hay negocios como {short} que…".
Return what a local would actually call the business in conversation. 1–3 words, usually 1–2.

Rules, in order:
1. If the name contains an acronym of the business, use it in CAPS: "CINME Centro de Investigaciones Metabólicas" -> "CINME", "U.C.I.M Union Comercial e Industrial de Mendoza" -> "UCIM".
2. A one-word brand written in caps is an acronym or brand: keep it as written, never Title Case it into a fake word ("CADIEEL" -> "CADIEEL", "AMET Córdoba" -> "AMET").
3. Generic word + distinctive name -> keep the distinctive part: "Mutual Maestra" -> "Maestra", "Asociacion Mutual Pavon" -> "Pavon", "Fundación SI" -> "Fundación SI" (too short alone).
4. Long institutional names with no acronym or brand -> the first natural noun phrase: "Club de Regatas Rosario" -> "Club de Regatas", "Cámara Argentina de la Industria del Juguete" -> "Cámara".
5. Plain brands stay: "Salud Total" -> "Salud Total", "NeoSonrisa | Clínica Dental" -> "NeoSonrisa", "REMAX Arcos" -> "REMAX Arcos".
6. Drop cities, branches, taglines, legal suffixes (SA de CV, SAS, SRL, Ltda, Limitada, A.C.), emoji, ®. ALL CAPS real words -> normal case ("TRANSPORTES ALGEZA" -> "Algeza").
7. A doctor's practice: "Dr. Alejandro Arellano Pérez | Ginecología" -> "Dr. Arellano".
Never invent words: every word you return must appear in the input (case, accents and dots may change).

Return one entry per input name, with the input copied exactly."""

SCHEMA = {'type': 'object', 'additionalProperties': False, 'required': ['names'],
          'properties': {'names': {'type': 'array', 'items': {
              'type': 'object', 'additionalProperties': False, 'required': ['input', 'short'],
              'properties': {'input': {'type': 'string'}, 'short': {'type': 'string'}}}}}}


def _fold(s):
    return unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower().replace('.', '')


def invented(full, short):
    """True if the short name uses a word that isn't in the full name (the model's one hard rule)."""
    words = set(re.findall(r'[a-z0-9]+', _fold(full)))
    return any(w not in words for w in re.findall(r'[a-z0-9]+', _fold(short)))


def _load(p, default):
    try: return json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError): return default


def _save(p, data):
    tmp = p + '.tmp'
    json.dump(data, open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    os.replace(tmp, p)



def names_to_do(done):
    names = []
    for f in sorted(glob.glob('data/out/*.csv')):
        for r in csv.DictReader(open(f, encoding='utf-8-sig')):
            n = (r.get('name') or r.get('company') or '').strip()
            if n and n not in done: names.append(n)
    return list(dict.fromkeys(names))


def ask(client, batch):
    import anthropic
    try:
        resp = client.beta.messages.create(
            model=MODEL, max_tokens=16000,
            output_config={'effort': 'low', 'format': {'type': 'json_schema', 'schema': SCHEMA}},
            betas=['server-side-fallback-2026-07-01'], fallbacks='default',
            system=PROMPT,
            messages=[{'role': 'user', 'content': json.dumps(batch, ensure_ascii=False)}],
        )
    except anthropic.RateLimitError:
        sys.exit('Still rate limited after retries. Run again later: finished batches are saved.')
    except anthropic.AuthenticationError:
        sys.exit('No valid credentials: run `ant auth login`, or set ANTHROPIC_API_KEY.')
    except anthropic.APIConnectionError:
        sys.exit('Network error. Run again: finished batches are saved.')
    if resp.stop_reason != 'end_turn':
        print(f'  batch skipped (stop_reason={resp.stop_reason}, request {resp._request_id})'); return {}
    text = next(b.text for b in resp.content if b.type == 'text')
    return {x['input']: x['short'].strip() for x in json.loads(text)['names'] if x['input'] in batch}


def main():
    model, review = _load(OUT, {}), set(_load(REVIEW, []))
    todo = names_to_do(model)
    print(f'{len(todo)} new names, {len(model)} already done')
    if '--dry-run' in sys.argv or not todo: return
    import anthropic
    client = anthropic.Anthropic()
    for i in range(0, len(todo), BATCH):
        got = ask(client, todo[i:i + BATCH])
        for full, short in got.items():
            model[full] = short
            if invented(full, short) or not short: review.add(full)
        _save(OUT, model); _save(REVIEW, sorted(review))   # saved per batch, so a rerun resumes
        print(f'  {min(i + BATCH, len(todo))}/{len(todo)}')
    print(f'done | {len(review)} flagged for review')


if __name__ == '__main__':
    main()
