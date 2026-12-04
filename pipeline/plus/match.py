"""Is this business one we already have? Matches by phone, email, website domain, then similar name.
Catches the same business renamed or listed differently across Maps, directories, sent and WhatsApp lists."""
import difflib, re, unicodedata, urllib.parse

LEGAL = re.compile(r'\b(s\.?a\.?( de c\.?v\.?)?|s\.?r\.?l\.?|s\.?a\.?s\.?|ltda|limitada|a\.?c\.?|sociedad an[oó]nima|cia|y asociados)\b\.?', re.I)

def fold(s):
    return unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()

def phone(p):
    """Last 8 digits: the same line written +598 91 516 171, 091516171 or 91516171 matches."""
    d = re.sub(r'\D', '', p or '')
    return d[-8:] if len(d) >= 7 else ''

def email(e):
    return (e or '').strip().lower()

def domain(u):
    if not u: return ''
    try: d = urllib.parse.urlparse(u if '://' in u else 'http://' + u).netloc.lower().split(':')[0]
    except ValueError: return ''
    return d.removeprefix('www.')

def name(n):
    n = LEGAL.sub(' ', fold(n))
    return re.sub(r'[^a-z0-9]+', ' ', n).strip()

def emails_of(r):
    return [email(x) for x in re.split(r'[|;, ]+', (r.get('emails_all') or r.get('email') or '')) if '@' in x]

def phones_of(r):
    return [phone(x) for x in re.split(r'[|;,/]+', ' | '.join(str(r.get(k) or '') for k in ('phone', 'whatsapp', 'phones_all'))) if phone(x)]


class Index:
    """Add rows, then ask whether a new row matches one of them, and why."""
    def __init__(self, similar=0.9):
        self.p, self.e, self.d, self.names, self.similar = {}, {}, {}, {}, similar

    def add(self, r, tag=''):
        for x in phones_of(r): self.p.setdefault(x, tag)
        for x in emails_of(r): self.e.setdefault(x, tag)
        d = domain(r.get('website'))
        if d: self.d.setdefault(d, tag)
        n = name(r.get('name') or r.get('company'))
        if n: self.names.setdefault(n, tag)

    def find(self, r):
        """('phone'|'email'|'website'|'name', tag) of the first match, or None."""
        for x in phones_of(r):
            if x in self.p: return 'phone', self.p[x]
        for x in emails_of(r):
            if x in self.e: return 'email', self.e[x]
        d = domain(r.get('website'))
        if d and d in self.d: return 'website', self.d[d]
        n = name(r.get('name') or r.get('company'))
        if len(n) >= 6:
            if n in self.names: return 'name', self.names[n]
            for m in difflib.get_close_matches(n, list(self.names), n=1, cutoff=self.similar):
                return 'name', self.names[m]
        return None
