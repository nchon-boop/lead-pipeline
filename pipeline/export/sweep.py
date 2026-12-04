"""Quality sweep (), used by every export.

1. Email ownership — an email is only used if it belongs to the business:
   its domain matches the business's own website (same registrable domain), or it is a free-mail
   address (gmail/hotmail/…) found on that site. Addresses of web designers, plugin vendors, font
   foundries, directories etc. are rejected. Websites that are directories/marketplaces are not
   treated as the business's site at all.
2. Segment = what the business IS (its Google Maps category), not which search found it.
   Places whose category fits none of our segments are dropped (e.g. a driving school found by
   "seguros de auto").
3. Country — the place's Maps coordinates must be inside the list's country, and the website/email
   must not carry another country's TLD (Mérida/León, Spain showed up in Mexico lists).
"""
import re, urllib.parse

FREE = re.compile(r'@(gmail|googlemail|hotmail|outlook|live|yahoo|ymail|icloud|me|aol|prodigy\.net|protonmail|msn)\.', re.I)
DIRECTORY = re.compile(r'(^|\.)(doctoralia|topdoctors|avena\.io|facebook|instagram|linktr\.ee|linktree|wa\.me|whatsapp|google|'
                       r'mercadolibre|segundamano|inmuebles24|lamudi|vivanuncios|propiedades\.com|metroscubicos|tripadvisor|yelp|'
                       r'foursquare|paginasamarillas|seccionamarilla|cylex|infoisinfo|hotfrog|doctorsanytime|todoseguros|'
                       r'kununu|indeed|computrabajo|occ\.com|glassdoor|tiktok|youtube|x\.com|twitter|wixsite|blogspot|'
                       r'bit\.ly|taplink|calendly|booksy|fresha|agendapro|reservo|treatwell)\b', re.I)
_ALL_CC = ['es','ar','cl','pe','mx','co','cr','pa','br','us','uk','fr','de','it','ec','gt','uy','ve','bo','py','do','hn','sv','ni','pr']
_OWN_OK = {'pr': {'pr', 'us'}}   # Puerto Rico businesses legitimately use .us / .pr
def _foreign(cc):
    ok = {cc} | _OWN_OK.get(cc, set())
    return r'\.(' + '|'.join(t for t in _ALL_CC if t not in ok) + r')$'
FOREIGN_TLD = {cc: _foreign(cc) for cc in ['mx','co','cr','pa','cl','pe','ar','pr','uy','ec','do','gt','py','bo','hn','sv']}
BOX = {'mx': (14.3, 32.9, -118.6, -86.4), 'co': (-4.4, 13.6, -79.2, -66.7),
       'cr': (7.9, 11.4, -86.1, -82.4), 'pa': (6.9, 9.8, -83.2, -77.0), 'cl': (-56.0, -17.4, -76.0, -66.4),
       'pe': (-18.4, 0.1, -81.4, -68.6), 'ar': (-55.1, -21.7, -73.6, -53.6), 'pr': (17.8, 18.6, -67.4, -65.2), 'uy': (-35.1, -30.0, -58.5, -53.0),
       'ec': (-5.1, 1.7, -81.1, -75.1), 'do': (17.4, 20.0, -72.1, -68.3), 'gt': (13.7, 17.9, -92.3, -88.2), 'py': (-27.7, -19.2, -62.7, -54.2),
       'bo': (-23.0, -9.6, -69.7, -57.4), 'hn': (12.9, 16.6, -89.4, -83.1), 'sv': (13.1, 14.5, -90.2, -87.6)}

def dom(u):
    try: return urllib.parse.urlparse(u if '://' in u else 'http://' + u).netloc.lower().split(':')[0].removeprefix('www.')
    except Exception: return ''

def root(d):
    p = d.split('.')
    if len(p) >= 3 and p[-2] in ('com', 'org', 'edu', 'gob', 'net', 'co', 'ac', 'or', 'go', 'fi', 'ed', 'sa') and len(p[-1]) == 2:
        return '.'.join(p[-3:])
    return '.'.join(p[-2:])

def own_site(website):
    """The business's own site, or '' if the listed website is a directory/social/marketplace page,
    or a public institution (.gob / .edu: government offices, universities, schools are not our ICP)."""
    d = dom(website or '')
    return '' if not d or DIRECTORY.search(d) or re.search(r'\.(gob|gov|edu)(\.[a-z]{2})?$', d) else d

def owned_email(emails, website):
    """First email that belongs to the business, or ''."""
    site = own_site(website)
    if not site: return ''
    r = root(site)
    same = [e for e in emails if root(e.split('@')[-1].lower()) == r]
    if same: return same[0]
    free = [e for e in emails if FREE.search(e)]
    return free[0] if free else ''

def in_country(maps_url, website, email, cc):
    m = re.search(r'!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)', maps_url or '')
    if m and cc in BOX:
        lat, lng = float(m.group(1)), float(m.group(2))
        a, b, c, d = BOX[cc]
        if not (a <= lat <= b and c <= lng <= d): return False
    tld = re.compile(FOREIGN_TLD.get(cc, r'$^'))
    for x in (own_site(website), (email or '').split('@')[-1].lower()):
        if x and tld.search(x): return False
    return True

# Maps category → our segment. Order matters: first match wins.
SEGMENT_RULES = [
    ('clinics',      r'\\bclinic\\b|medical|physical therap|dentist|dermatolog|fertility|plastic surgeon|chiropract|optometrist|physician|urgent care|pediatrician|psycholog|therapist|clínica|clinica|centro médico|centro de salud|médic|hospital|oftalm|óptica oftal|fisioterap|quiropr|psicól|psicolog|psicoterap|psiquiatr|'
                     r'dermat|nutriólog|nutricion|bariátr|obesidad|fertil|reproducci|ginecó|urólog|cardiól|neuról|ortoped|traumat|pediatr|'
                     r'estétic|cirujan|dental|dentista|odontól|ortodon|endodon|periodon|implant|rehabilitaci[oó]n física|audiólog|audiometr|'
                     r'radiólog|radiología|laboratorio|centro de diagnóstico|oncológ|endocrin|gastroenter|otorrino|podólog|terapeuta|consultorio|médico|doctor|adicciones|centro de rehabilitación|'
                     r'alcoholismo|drogadicción|salud mental|internista|fisiatra|diabetes|nefrólog|proctólog|optometr|depilación|adelgazamiento|quirúrgic|especialista|tratamiento|'
                     r'centro de bienestar|hemodiálisis|diálisis|análisis clínicos|ultrasonido|mastograf|medicina'),
    ('insurance',    r'insurance|productor asesor|seguro|asegurador|afianzador|fianza|corredor de seguros|broker de seguros'),
    ('lenders',      r'mutual|caja municipal|pawn|loan|factoring|financier|corredor de finanzas|corredor hipotecario|asesoramiento crediticio|financiamiento|préstamo|prestamista|crédito|cooperativa de ahorro|caja de ahorro|caja popular|empeño|monte de piedad|sofom|asociación solidarista|fondo de empleados|banco'),
    ('condo',        r'consorcio|condominium management|property management|administración de edificios|administrador de edificios|administración de propiedades|administrador de la propiedad|administración de inmuebles|administración de condominios|propiedad horizontal|administrador de propiedades'),
    ('developers',   r'real estate developer|home builder|construction company|parcelas|inmobiliari|bienes raíces|bienes inmuebles|urbanización|edificio de apartamentos|constructor|desarrolladora|promotora inmobiliaria|constructora|contratista general|urbanizadora|lotificadora|venta de terrenos|terrenos|vivienda|condominio|complejo de apartamentos|empresa de construcción'),
    ('academies',    r'\\bschool\\b|academy|tutoring|language|test prep|idiomas|inglés|ingles|alemán|francés|italiano|japonés|chino|escuela|academia|instituto|natación|música|danza|baile|ballet|artes marciales|karate|'
                     r'taekwondo|judo|jiu|futbol|fútbol|tenis|preparatoria|tutor|regularización|centro educativo|centro de enseñanza|centro de capacitación|curso|guardería|kinder|colegio privado|institución educativa|centro de aprendizaje|formación|clases particulares|asesor educativo|centro cultural|preuniversitario'),
    ('gyms',         r'\\bgym\\b|gimnasio|polideportivo|pádel|padel|acondicionamiento|club de |gym|crossfit|pilates|yoga|fitness|entrenador personal|club deportivo|centro deportivo|box|spinning|club de tenis|club de golf'),
    ('dealers',      r'car dealer|used car|concesionaria|automotora|concesionari|compraventa de automóviles|vehículos de segunda mano|agencia de autos|agencia de coches|venta de autos|venta de coches|vendedor de automóviles|automóviles usados|carros usados|autos usados|motocicletas|motos|tienda de motos|compraventa de carros'),
    ('associations', r'chamber|association|asociaci|colegio de|colegio profesional|cámara|organización|organizacion|sindicato|fundación|gremio|club social|club privado|club campestre|country club'),
    ('accounting',   r'accountant|accounting|bookkeep|tax consultant|contador|contable|contabilidad|asesoría fiscal|asesor fiscal|despacho fiscal|auditor'),   # add-on segment
    ('b2b',          r'distributor|wholesaler|freight|trucking|warehouse|logistics|supplier|customs broker|distribu|mayorist|proveedor|logíst|logist|transporte|aduan|almac|paqueter|mensajer|courier|import|export|fabricante|bodega|carga|ferretería|materiales|acero|papelería|'
                     r'envíos|fábrica|tienda de materiales|tienda de repuestos|tienda de electricidad|tienda de herramientas|material eléctrico|productos de limpieza|abarrotes|alimentos|bebidas|refacciones|autopartes|repuestos|piezas de automóvil|farmacéutic|insumos|equipo|suministro|maquinaria|mudanzas|fletes|freight|tienda de suministros'),
]
SEGMENT_RX = [(s, re.compile(rx, re.I)) for s, rx in SEGMENT_RULES]
GENERIC = re.compile(r'^(oficinas de empresa|comercio|asesor|club|empresa|servicio|consultor|organización|oficina)$', re.I)
EXCLUDE = re.compile(r'veterinari|universidad|investigación|farmacia|^spa|centro comercial|tienda de belleza|tienda de vitaminas|tienda de deportes|tienda de alimentación|supermercado|carnicería|club nocturno|^bar|salón para eventos|registro civil|oficina de gobierno|oficina del gobierno|centro escolar|preescolar|colegio bilingüe|primaria|secundaria', re.I)
RETAIL = re.compile(r'^(tienda|supermercado|minisúper|restaurante|bar|cafetería|hotel|farmacia|estética$|salón de belleza|barbería|escuela de manejo|autoescuela)', re.I)

def segment_of(category, fallback_set):
    """Segment the business belongs to from its Maps category. '' = none of ours (drop).
    Empty category → keep where the search put it."""
    cat = (category or '').strip()
    if not cat or GENERIC.match(cat): return fallback_set   # too vague to judge: keep where the search put it
    if re.search(r'escuela de manejo|autoescuela|academia de manejo', cat, re.I) or EXCLUDE.search(cat): return ''
    for s, rx in SEGMENT_RX:
        if rx.search(cat): return s
    return ''

def academy_type(category):
    c = (category or '').lower()
    if re.search(r'idiomas|inglés|ingles|alemán|francés|italiano|japonés|chino|language', c): return 'Language'
    if re.search(r'preparatoria|tutor|regularización|examen|propedéut|curso|capacitación|centro educativo', c): return 'Test prep'
    if re.search(r'natación|futbol|fútbol|tenis|artes marciales|karate|taekwondo|judo|jiu|deport', c): return 'Sports'
    if re.search(r'música|danza|baile|ballet|arte', c): return 'Arts & music'
    return 'Other'
