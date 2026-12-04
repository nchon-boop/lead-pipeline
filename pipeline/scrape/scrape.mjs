// Google Maps → data/maps/<cc>/<segment>.jsonl   (segment × query × city), feed cards only, resumable
import { chromium } from 'playwright';
import fs from 'node:fs';
const args = process.argv.slice(2); const opt = (k, d) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : d; };
const SET = (process.argv.includes('--set') ? process.argv[process.argv.indexOf('--set') + 1] : 'clinics');
const B2B = {
  dist_abarrotes:   ['distribuidora de abarrotes', 'mayorista de abarrotes'],
  dist_bebidas:     ['distribuidora de bebidas', 'distribuidora de cerveza'],
  dist_farma:       ['distribuidora de medicamentos', 'distribuidora farmacéutica'],
  dist_materiales:  ['distribuidora de materiales para construcción', 'distribuidora de acero'],
  dist_ferreteria:  ['distribuidora ferretera', 'mayorista de ferretería'],
  dist_refacciones: ['distribuidora de refacciones', 'distribuidora de autopartes'],
  dist_limpieza:    ['distribuidora de productos de limpieza', 'distribuidora de desechables'],
  dist_alimentos:   ['distribuidora de alimentos', 'proveedor de restaurantes'],
  dist_papeleria:   ['distribuidora de papelería'],
  dist_electrico:   ['distribuidora de material eléctrico'],
  dist_agro:        ['distribuidora agropecuaria', 'distribuidora de fertilizantes'],
  logistics:        ['empresa de logística', 'empresa de transporte de carga', 'fletes y mudanzas empresariales', 'paquetería y mensajería', 'agencia aduanal', 'almacén y distribución'],
};
const ACADEMIES = {
  english:      ['escuela de inglés', 'academia de inglés', 'curso de inglés para adultos'],
  languages:    ['academia de idiomas', 'instituto de idiomas', 'centro de idiomas', 'escuela de francés', 'escuela de alemán'],
  exam_english: ['preparación TOEFL', 'preparación IELTS', 'centro examinador Cambridge'],
  exam_admin:   ['curso de preparación examen de admisión', 'curso propedéutico universidad', 'preparación examen UNAM'],
};
const MORE = {
  insurance: {
    agents:      ['agente de seguros', 'agencia de seguros', 'promotoría de seguros'],
    brokers:     ['broker de seguros', 'corredor de seguros', 'asesor de seguros'],
    lines:       ['seguros de gastos médicos mayores', 'seguros de auto agencia', 'agente de fianzas'],
  },
  lenders: {
    lenders:     ['financiera', 'préstamos personales', 'sofom', 'crédito para negocios'],
    coops:       ['caja de ahorro', 'cooperativa de ahorro y préstamo'],
    pawn:        ['casa de empeño'],
  },
  developers: {
    developers:  ['desarrolladora inmobiliaria', 'preventa de departamentos'],
    land:        ['venta de terrenos a meses', 'lotificadora', 'venta de lotes a plazos'],
  },
  condo: {
    condo:       ['administración de condominios', 'administradora de inmuebles'],
  },
  kids: {
    sports:      ['academia de futbol', 'escuela de natación', 'academia de artes marciales'],
    arts:        ['academia de danza', 'escuela de música', 'academia de ballet'],
  },
  gyms: {
    gyms:        ['gimnasio', 'crossfit', 'estudio de pilates', 'club deportivo'],
  },
  dealers: {
    cars:        ['agencia de autos seminuevos', 'autos a crédito', 'lote de autos'],
    motos:       ['agencia de motos', 'motos a crédito'],
  },
  accounting: {
    accounting:  ['despacho contable', 'contador público', 'firma de contadores', 'despacho fiscal', 'servicios contables', 'contabilidad', 'asesoría fiscal', 'consultoría fiscal', 'auditoría'],
  },
  associations: {
    associations:['colegio de profesionistas', 'cámara empresarial', 'asociación civil', 'club social'],
  },
};
export const SEGMENTS_CLINICS = {
  clinic_general:  ['clínica', 'centro médico', 'clínica de especialidades'],
  fertility:       ['clínica de fertilidad', 'reproducción asistida'],
  aesthetic:       ['clínica de cirugía estética', 'clínica de medicina estética'],
  ophthalmology:   ['clínica oftalmológica', 'cirugía láser de ojos'],
  bariatric:       ['clínica de bariatría', 'cirugía bariátrica'],
  physio_rehab:    ['clínica de fisioterapia', 'centro de rehabilitación física'],
  psychology:      ['centro de psicología', 'clínica de psicología'],
  addiction_rehab: ['clínica de rehabilitación de adicciones', 'centro de rehabilitación adicciones'],
  dermatology:     ['clínica dermatológica'],
  weight_nutrition:['clínica de control de peso', 'clínica de nutrición'],
  hair_transplant: ['clínica de trasplante capilar'],
  dental_clinic:   ['clínica dental'],
};
const COUNTRY = opt('--country', 'mx');
const CC = { mx: { locale: 'es-MX', dial: '52' }, cr: { locale: 'es-CR', dial: '506' }, co: { locale: 'es-CO', dial: '57' }, pa: { locale: 'es-PA', dial: '507' }, cl: { locale: 'es-CL', dial: '56' },
  pe: { locale: 'es-PE', dial: '51' }, ar: { locale: 'es-AR', dial: '54' }, pr: { locale: 'es-PR', dial: '1' }, uy: { locale: 'es-UY', dial: '598' },
  ec: { locale: 'es-EC', dial: '593' }, do: { locale: 'es-DO', dial: '1' }, gt: { locale: 'es-GT', dial: '502' }, py: { locale: 'es-PY', dial: '595' },
  bo: { locale: 'es-BO', dial: '591' }, hn: { locale: 'es-HN', dial: '504' }, sv: { locale: 'es-SV', dial: '503' } }[COUNTRY];
const B2B_CITIES = {
  pe: 'Lima,Ate,Callao,Lurín,Independencia,Arequipa,Trujillo,Chiclayo', ar: 'Buenos Aires,Avellaneda,Lanús,San Martín,Tigre,Pilar,Córdoba,Rosario,Mendoza,Mar del Plata',
  pr: 'San Juan,Guaynabo,Bayamón,Carolina,Caguas,Ponce,Mayagüez', uy: 'Montevideo,Canelones,Las Piedras,Paysandú', ec: 'Quito,Guayaquil,Durán,Cuenca,Manta',
  do: 'Santo Domingo,Santo Domingo Oeste,Santiago de los Caballeros,Haina', gt: 'Ciudad de Guatemala,Mixco,Villa Nueva,Escuintla', py: 'Asunción,Luque,Ciudad del Este',
  bo: 'Santa Cruz de la Sierra,La Paz,Cochabamba,El Alto', hn: 'Tegucigalpa,San Pedro Sula', sv: 'San Salvador,Antiguo Cuscatlán,Soyapango',
  cl: 'Santiago,Quilicura,Pudahuel,Renca,Cerrillos,San Bernardo,Lampa,Huechuraba,Estación Central,Maipú,Quinta Normal,Ñuñoa,Valparaíso,Viña del Mar,San Antonio,Concepción,Talcahuano,Antofagasta,Iquique,La Serena,Rancagua,Talca,Temuco,Puerto Montt', pa: 'Ciudad de Panamá,Juan Díaz,Tocumen,Costa del Este,Albrook,Panamá Pacífico,Zona Libre de Colón,Colón,San Miguelito,Arraiján,La Chorrera,David', cr: 'San José,La Uruca,Pavas,Zapote,Curridabat,Escazú,Santa Ana,Heredia,Belén,Alajuela,El Coyol Alajuela,Cartago,Liberia,Limón,Puntarenas', co: 'Bogotá,Puente Aranda Bogotá,Fontibón Bogotá,Montevideo Bogotá,Kennedy Bogotá,Engativá Bogotá,Usaquén Bogotá,Funza,Mosquera,Cota,Soacha,Medellín,Guayabal Medellín,Itagüí,Envigado,Sabaneta,Bello,Rionegro,Cali,Yumbo,Acopi Yumbo,Palmira,Jamundí', mx: 'Ciudad de México,Iztapalapa,Azcapotzalco,Naucalpan,Tlalnepantla,Ecatepec,Cuautitlán Izcalli,Guadalajara,Zapopan,Tlaquepaque,Monterrey,Apodaca,San Nicolás de los Garza,Guadalupe Nuevo León,Puebla,Querétaro,León,Toluca,Tijuana,Mexicali,Ciudad Juárez,Chihuahua,Saltillo,Torreón,San Luis Potosí,Aguascalientes,Mérida,Veracruz,Villahermosa,Hermosillo,Culiacán,Morelia,Celaya,Irapuato,Cancún' };
const DEFAULT_CITIES = {
  pe: 'Lima,Miraflores,San Isidro,Santiago de Surco,La Molina,San Borja,Jesús María,Lince,Los Olivos,San Miguel,Callao,Arequipa,Trujillo,Chiclayo,Piura,Cusco,Huancayo,Ica,Tacna,Chimbote',
  ar: 'Buenos Aires,Palermo,Belgrano,Recoleta,Caballito,Villa Urquiza,Vicente López,San Isidro,Pilar,Tigre,Quilmes,La Plata,Córdoba,Rosario,Mendoza,Mar del Plata,San Miguel de Tucumán,Salta,Neuquén,Santa Fe,Bahía Blanca,Corrientes',
  pr: 'San Juan,Guaynabo,Bayamón,Carolina,Caguas,Dorado,Humacao,Ponce,Mayagüez,Arecibo,Aguadilla',
  uy: 'Montevideo,Pocitos,Carrasco,Punta Carretas,Ciudad Vieja,Punta del Este,Maldonado,Canelones,Salto,Paysandú,Las Piedras',
  ec: 'Quito,Cumbayá,Guayaquil,Samborondón,Cuenca,Manta,Ambato,Loja,Machala,Santo Domingo de los Tsáchilas',
  do: 'Santo Domingo,Piantini,Naco,Santo Domingo Este,Santiago de los Caballeros,Punta Cana,La Romana,San Pedro de Macorís,Puerto Plata',
  gt: 'Ciudad de Guatemala,Zona 10,Zona 14,Zona 4,Mixco,Villa Nueva,Antigua Guatemala,Quetzaltenango,Escuintla,Cobán',
  py: 'Asunción,Villa Morra,Lambaré,San Lorenzo,Luque,Fernando de la Mora,Ciudad del Este,Encarnación',
  bo: 'Santa Cruz de la Sierra,La Paz,Cochabamba,El Alto,Sucre,Tarija',
  hn: 'Tegucigalpa,San Pedro Sula,La Ceiba,Choluteca,Comayagua',
  sv: 'San Salvador,Santa Tecla,Antiguo Cuscatlán,San Miguel,Santa Ana',
  cl: 'Santiago Centro,Providencia,Las Condes,Vitacura,Lo Barnechea,Ñuñoa,La Reina,La Florida,Maipú,Puente Alto,San Miguel,Peñalolén,Huechuraba,Viña del Mar,Valparaíso,Concepción,La Serena,Coquimbo,Antofagasta,Iquique,Arica,Calama,Rancagua,Talca,Chillán,Temuco,Los Ángeles Chile,Valdivia,Osorno,Puerto Montt,Punta Arenas', pa: 'Ciudad de Panamá,Obarrio,Bella Vista,Punta Pacífica,Costa del Este,San Francisco Panamá,El Dorado Panamá,Albrook,Clayton,Condado del Rey,San Miguelito,Arraiján,La Chorrera,Panamá Pacífico,Colón,David,Santiago de Veraguas,Chitré,Penonomé,Coronado,Boquete,Bocas del Toro', co: 'Bogotá,Chapinero Bogotá,Usaquén Bogotá,Suba Bogotá,Teusaquillo Bogotá,Kennedy Bogotá,Fontibón Bogotá,Engativá Bogotá,Cedritos Bogotá,Chía,Medellín,El Poblado Medellín,Laureles Medellín,Belén Medellín,Envigado,Sabaneta,Itagüí,Bello,Cali,Norte de Cali,Sur de Cali,Ciudad Jardín Cali,San Fernando Cali,Jamundí', cr: 'San José,Escazú,Santa Ana,Curridabat,San Pedro de Montes de Oca,Rohrmoser,Sabana,Tibás,Moravia,Desamparados,Heredia,Belén,Alajuela,Grecia,Cartago,Tres Ríos,Liberia,Puntarenas,Limón,Pérez Zeledón,Ciudad Quesada,Guápiles,Nicoya,Tamarindo,Jacó' };
const CITIES = (opt('--cities', '') || (SET === 'b2b' ? B2B_CITIES[COUNTRY] : DEFAULT_CITIES[COUNTRY]) || 'Ciudad de México,Guadalajara,Monterrey,Puebla,Tijuana,León,Querétaro,Mérida,Chihuahua,San Luis Potosí,Zapopan,Cancún,Aguascalientes,Hermosillo,Toluca,Cuernavaca,Morelia,Saltillo,Mexicali,Culiacán,Torreón,Veracruz,Villahermosa,Tuxtla Gutiérrez,Durango,Ciudad Juárez,Tampico,Oaxaca,Mazatlán,Pachuca,Xalapa,Irapuato,Celaya,Tlaxcala,Zacatecas,Colima,Tepic,Campeche,Chetumal,La Paz,Los Cabos,Puerto Vallarta,Ensenada,Reynosa,Matamoros,Nuevo Laredo,Ciudad Obregón,Acapulco,Naucalpan,Tlalnepantla,Ecatepec,San Pedro Garza García,Polanco,Santa Fe Ciudad de México,Coyoacán,Satélite').split(',');
const B2B_CO = { ...B2B,
  dist_abarrotes:   ['distribuidora de víveres', 'mayorista de abarrotes'],
  dist_refacciones: ['distribuidora de repuestos', 'distribuidora de autopartes'],
  logistics:        ['empresa de logística', 'transportadora de carga', 'transporte de carga y acarreos', 'mensajería empresarial', 'agencia de aduanas', 'almacén y distribución'],
};
const CO_OVERRIDES = {
  academies: {
    english:      ['academia de inglés', 'instituto de inglés', 'curso de inglés para adultos'],
    languages:    ['academia de idiomas', 'centro de idiomas', 'escuela de francés', 'escuela de alemán'],
    exam_english: ['preparación TOEFL', 'preparación IELTS', 'centro examinador Cambridge'],
    exam_admin:   ['preuniversitario', 'preparación ICFES', 'preparación examen de admisión universidad'],
  },
  insurance: {
    agents:  ['agencia de seguros', 'agente de seguros', 'intermediario de seguros'],
    brokers: ['corredor de seguros', 'asesor de seguros'],
    lines:   ['seguros de salud prepagada', 'seguros de vehículos agencia', 'pólizas de cumplimiento'],
  },
  lenders: {
    lenders: ['financiera', 'crédito de libranza', 'préstamos personales', 'crédito para negocios'],
    coops:   ['cooperativa de ahorro y crédito', 'fondo de empleados'],
    pawn:    ['compraventa empeño'],
  },
  developers: {
    developers: ['constructora de vivienda', 'proyecto de vivienda sobre planos', 'sala de ventas apartamentos'],
    land:       ['venta de lotes', 'lotes campestres a cuotas'],
  },
  condo: { condo: ['administración de propiedad horizontal', 'administradora de propiedad horizontal'] },
  kids: {
    sports: ['escuela de fútbol', 'escuela de natación', 'academia de artes marciales'],
    arts:   ['academia de baile', 'escuela de música', 'academia de ballet'],
  },
  gyms: { gyms: ['gimnasio', 'crossfit', 'estudio de pilates', 'club deportivo'] },
  dealers: {
    cars:  ['concesionario de carros usados', 'compraventa de carros', 'carros a crédito'],
    motos: ['concesionario de motos', 'motos a crédito'],
  },
  associations: { associations: ['colegio profesional', 'gremio empresarial', 'asociación', 'club social'] },
};
const CR_OVERRIDES = {
  b2b: { ...B2B,
    logistics: ['empresa de logística', 'transporte de carga', 'mensajería empresarial', 'agencia de aduanas', 'almacén fiscal', 'courier'],
  },
  academies: {
    english:      ['academia de inglés', 'instituto de inglés', 'curso de inglés para adultos'],
    languages:    ['academia de idiomas', 'centro de idiomas', 'escuela de francés', 'escuela de alemán'],
    exam_english: ['preparación TOEFL', 'preparación IELTS', 'centro examinador Cambridge'],
    exam_admin:   ['preparación examen de admisión UCR', 'curso de bachillerato por madurez', 'tutorías de matemática'],
  },
  insurance: {
    agents:  ['agencia de seguros', 'agente de seguros', 'sociedad agencia de seguros'],
    brokers: ['corredora de seguros', 'asesor de seguros'],
    lines:   ['seguros de gastos médicos', 'seguros de vehículos', 'seguros INS agente'],
  },
  lenders: {
    lenders: ['financiera', 'préstamos personales', 'crédito para negocios'],
    coops:   ['cooperativa de ahorro y crédito', 'asociación solidarista'],
    pawn:    ['casa de empeño', 'compra venta de artículos'],
  },
  developers: {
    developers: ['desarrolladora inmobiliaria', 'condominio en preventa', 'proyecto de apartamentos en preventa'],
    land:       ['venta de lotes', 'lotes a plazos'],
  },
  condo: { condo: ['administración de condominios', 'administradora de condominios'] },
  dealers: {
    cars:  ['agencia de carros usados', 'carros a crédito', 'venta de carros usados'],
    motos: ['agencia de motos', 'motos a crédito'],
  },
  associations: { associations: ['colegio profesional', 'cámara empresarial', 'asociación', 'club social'] },
};
const PA_OVERRIDES = { ...CR_OVERRIDES,
  b2b: { ...B2B,
    dist_mayorista: ['distribuidora mayorista Zona Libre', 'importadora y distribuidora'],
    logistics: ['empresa de logística', 'transporte de carga', 'agencia de aduanas', 'courier', 'almacén y distribución', 'freight forwarder'],
  },
  academies: { ...CR_OVERRIDES.academies, exam_admin: ['preparación examen de admisión Universidad de Panamá', 'tutorías de matemática', 'curso propedéutico'] },
  insurance: {
    agents:  ['agencia de seguros', 'agente de seguros'],
    brokers: ['corredor de seguros', 'corredora de seguros', 'asesor de seguros'],
    lines:   ['seguros de salud', 'seguros de autos', 'fianzas'],
  },
  lenders: {
    lenders: ['financiera', 'préstamos personales', 'préstamos a jubilados', 'crédito para negocios'],
    coops:   ['cooperativa de ahorro y crédito'],
    pawn:    ['casa de empeño'],
  },
  condo: { condo: ['administración de PH', 'administración de condominios', 'administradora de propiedad horizontal'] },
};
const CL_OVERRIDES = {
  b2b: { ...B2B,
    dist_refacciones: ['distribuidora de repuestos', 'distribuidora de repuestos automotrices'],
    logistics: ['empresa de logística', 'transporte de carga', 'agencia de aduanas', 'courier empresarial', 'bodegaje y distribución'],
  },
  academies: {
    english:      ['instituto de inglés', 'academia de inglés', 'curso de inglés para adultos'],
    languages:    ['instituto de idiomas', 'centro de idiomas', 'escuela de francés', 'escuela de alemán'],
    exam_english: ['preparación TOEFL', 'preparación IELTS', 'centro examinador Cambridge'],
    exam_admin:   ['preuniversitario', 'preparación PAES', 'clases particulares de matemáticas'],
  },
  insurance: {
    agents:  ['corredora de seguros', 'agente de seguros', 'corredor de seguros'],
    brokers: ['asesor de seguros', 'corredores de seguros generales'],
    lines:   ['seguro complementario de salud', 'seguros automotrices', 'seguros de vida corredora'],
  },
  lenders: {
    lenders: ['financiera', 'créditos de consumo', 'crédito para pymes', 'factoring'],
    coops:   ['cooperativa de ahorro y crédito'],
    pawn:    ['casa de empeño', 'casa de préstamos'],
  },
  developers: {
    developers: ['inmobiliaria proyecto de departamentos', 'departamentos en verde', 'sala de ventas inmobiliaria'],
    land:       ['venta de parcelas', 'parcelas a plazo'],
  },
  condo: { condo: ['administración de edificios', 'administración de condominios', 'administradora de gastos comunes'] },
  kids: {
    sports: ['escuela de fútbol', 'escuela de natación', 'academia de artes marciales'],
    arts:   ['academia de danza', 'escuela de música', 'academia de ballet'],
  },
  gyms: { gyms: ['gimnasio', 'crossfit', 'estudio de pilates', 'club deportivo'] },
  dealers: {
    cars:  ['automotora', 'automotora autos usados', 'autos usados a crédito'],
    motos: ['venta de motos', 'motos a crédito'],
  },
  associations: { associations: ['colegio profesional', 'asociación gremial', 'cámara de comercio', 'club social'] },
};
const GENERIC_ES = { ...CR_OVERRIDES };   // neutral Spanish wording, used where a country needs no special terms
const PATCH = {
  pe: { academies: { ...CR_OVERRIDES.academies, exam_admin: ['academia preuniversitaria', 'preuniversitario', 'clases particulares de matemática'] },
        lenders: { lenders: ['financiera', 'préstamos personales', 'crédito para negocios', 'caja municipal'], coops: ['cooperativa de ahorro y crédito'], pawn: ['casa de empeño'] },
        condo: { condo: ['administración de edificios', 'administración de condominios', 'junta de propietarios administración'] },
        dealers: { cars: ['concesionario de autos', 'venta de autos usados', 'autos a crédito'], motos: ['venta de motos', 'motos a crédito'] } },
  ar: { academies: { english: ['instituto de inglés', 'academia de inglés', 'curso de inglés para adultos'], languages: ['academia de idiomas', 'instituto de idiomas', 'escuela de alemán'],
                     exam_english: ['preparación TOEFL', 'preparación IELTS', 'centro examinador Cambridge'], exam_admin: ['curso de ingreso universidad', 'clases particulares', 'apoyo escolar'] },
        insurance: { agents: ['productor asesor de seguros', 'agencia de seguros'], brokers: ['broker de seguros', 'organizador de seguros'], lines: ['seguros de auto productor', 'seguros de vida asesor'] },
        lenders: { lenders: ['financiera', 'préstamos personales', 'crédito para pymes'], coops: ['mutual', 'cooperativa de crédito'], pawn: ['casa de empeño'] },
        condo: { condo: ['administración de consorcios', 'administrador de consorcios'] },
        developers: { developers: ['desarrolladora inmobiliaria', 'fideicomiso inmobiliario', 'emprendimiento inmobiliario en pozo'], land: ['venta de lotes en cuotas', 'loteo'] },
        dealers: { cars: ['concesionaria de autos', 'agencia de autos usados', 'plan de ahorro autos'], motos: ['concesionaria de motos', 'motos en cuotas'] },
        associations: { associations: ['colegio profesional', 'cámara empresaria', 'asociación civil', 'club social y deportivo'] },
        b2b: { ...B2B, logistics: ['transporte de cargas', 'despachante de aduana', 'empresa de logística', 'depósito y distribución', 'courier', 'fletes'] } },
  pr: { academies: { english: ['English school', 'escuela de inglés'], languages: ['language school', 'academia de idiomas'], exam_english: ['tutoring center', 'SAT prep'], exam_admin: ['College Board preparación', 'tutorías'] },
        insurance: { agents: ['insurance agency', 'agencia de seguros'], brokers: ['insurance broker', 'corredor de seguros'], lines: ['health insurance agent', 'auto insurance agency'] },
        lenders: { lenders: ['financiera', 'personal loans', 'small business loans'], coops: ['cooperativa de ahorro y crédito'], pawn: ['pawn shop', 'casa de empeño'] },
        condo: { condo: ['condominium management', 'administración de condominios', 'property management'] },
        developers: { developers: ['real estate developer', 'desarrolladora', 'new construction homes'], land: ['venta de solares', 'land for sale'] },
        dealers: { cars: ['used car dealer', 'dealer de autos usados', 'auto financing'], motos: ['motorcycle dealer'] },
        associations: { associations: ['colegio profesional', 'chamber of commerce', 'asociación', 'club'] },
        gyms: { gyms: ['gym', 'gimnasio', 'crossfit', 'pilates studio'] },
        kids: { sports: ['academia de fútbol', 'swim school', 'martial arts school'], arts: ['dance academy', 'escuela de música', 'ballet school'] },
        b2b: { ...B2B, dist_abarrotes: ['food distributor', 'distribuidora de alimentos'], logistics: ['freight forwarder', 'trucking company', 'customs broker', 'warehouse logistics', 'courier'] } },
  uy: { condo: { condo: ['administración de edificios', 'administradora de propiedades'] }, dealers: { cars: ['automotora', 'autos usados', 'autos financiados'], motos: ['venta de motos'] },
        lenders: { lenders: ['financiera', 'préstamos personales', 'crédito para empresas'], coops: ['cooperativa de ahorro y crédito'], pawn: ['casa de empeño'] } },
  ec: { condo: { condo: ['administración de edificios', 'administración de conjuntos residenciales', 'administración de condominios'] },
        academies: { ...CR_OVERRIDES.academies, exam_admin: ['preuniversitario', 'curso de nivelación universidad', 'clases particulares'] },
        lenders: { lenders: ['financiera', 'préstamos personales', 'crédito para negocios'], coops: ['cooperativa de ahorro y crédito'], pawn: ['casa de empeño'] },
        dealers: { cars: ['concesionario de autos', 'autos usados', 'autos a crédito'], motos: ['venta de motos', 'motos a crédito'] } },
};
const SEGMENTS_BY_COUNTRY = ['do', 'gt', 'py', 'bo', 'hn', 'sv'].includes(COUNTRY) ? GENERIC_ES : null;
const SEGMENTS = (SET === 'accounting' && COUNTRY !== 'mx') ? { accounting: ['contador público', 'firma contable', 'estudio contable', 'asesoría contable', 'servicios contables', 'contabilidad', 'asesoría fiscal', 'consultoría fiscal', 'auditoría', ...(COUNTRY === 'cl' ? ['oficina contable'] : COUNTRY === 'co' ? ['revisor fiscal'] : [])] }
  : (PATCH[COUNTRY] && PATCH[COUNTRY][SET]) ? PATCH[COUNTRY][SET]
  : (['pe', 'ar', 'pr', 'uy', 'ec'].includes(COUNTRY) && GENERIC_ES[SET]) ? GENERIC_ES[SET]
  : (SEGMENTS_BY_COUNTRY && SEGMENTS_BY_COUNTRY[SET]) ? SEGMENTS_BY_COUNTRY[SET]
  : (COUNTRY === 'pr' && SET === 'clinics') ? { ...SEGMENTS_CLINICS, english: ['medical clinic', 'medical center', 'dental clinic', 'physical therapy clinic', 'fertility clinic', 'plastic surgery clinic', 'dermatologist'] }
  : (COUNTRY === 'cl' && CL_OVERRIDES[SET]) ? CL_OVERRIDES[SET] : (COUNTRY === 'pa' && PA_OVERRIDES[SET]) ? PA_OVERRIDES[SET] : (COUNTRY === 'cr' && CR_OVERRIDES[SET]) ? CR_OVERRIDES[SET] : (COUNTRY === 'co' && CO_OVERRIDES[SET]) ? CO_OVERRIDES[SET] : SET === 'b2b' ? (COUNTRY === 'co' ? B2B_CO : B2B) : SET === 'academies' ? ACADEMIES : MORE[SET] || SEGMENTS_CLINICS;
const ONLY = opt('--segments', '') ? opt('--segments').split(',') : Object.keys(SEGMENTS);
const DIR = new URL(`../../data/maps/${COUNTRY}/`, import.meta.url).pathname;   // repo root, from any folder
fs.mkdirSync(DIR, { recursive: true });
const OUT = `${DIR}${SET}.jsonl`, PROG = `${DIR}progress_${SET}.json`;
// one scraper per country+set: a second writer is what produced duplicate rows (Chile, 2026-11-03)
const LOCK = `${DIR}${SET}.lock`;
if (fs.existsSync(LOCK)) {
  const pid = +fs.readFileSync(LOCK, 'utf8');
  let alive = false; try { process.kill(pid, 0); alive = true; } catch {}
  if (alive) { console.log(`another scraper (pid ${pid}) is already running ${COUNTRY}/${SET}; exiting`); process.exit(3); }
}
fs.writeFileSync(LOCK, String(process.pid));
process.on('exit', () => { try { fs.unlinkSync(LOCK); } catch {} });
const LOG = (...a) => console.log(new Date().toISOString().slice(11, 19), ...a);
const sleep = ms => new Promise(r => setTimeout(r, ms)); const jitter = (a, b) => a + Math.random() * (b - a);
const done = new Set(fs.existsSync(PROG) ? JSON.parse(fs.readFileSync(PROG, 'utf8')) : []);
const seen = new Set(); if (fs.existsSync(OUT)) for (const l of fs.readFileSync(OUT, 'utf8').split('\n')) if (l.trim()) seen.add(JSON.parse(l).place_id);
LOG('have', seen.size, 'places,', done.size, 'searches done');
const b = await chromium.launch(); const ctx = await b.newContext({ userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0 Safari/537.36', locale: CC.locale, viewport: { width: 1280, height: 900 } });
const p = await ctx.newPage(); const fd = fs.openSync(OUT, 'a'); let blocked = 0;
async function search(q) {
  await p.goto('https://www.google.com/maps/search/' + encodeURIComponent(q) + '?hl=es', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await p.waitForTimeout(2500);
  if (p.url().includes('/sorry/')) return null;
  const c = p.locator('button:has-text("Aceptar todo"), button:has-text("Accept all")').first(); if (await c.count()) { await c.click().catch(() => {}); await p.waitForTimeout(2000); }
  const feed = p.locator('div[role="feed"]'); if (!(await feed.count())) return [];
  let last = 0, same = 0;
  for (let i = 0; i < 40; i++) {
    await feed.evaluate(e => e.scrollBy(0, 5000)).catch(() => {}); await p.waitForTimeout(jitter(900, 1500));
    const n = await p.locator('div[role="feed"] a[href*="/maps/place/"]').count();
    if (await p.locator('text=/Has llegado al final|reached the end/').count()) break;
    same = n === last ? same + 1 : 0; if (same >= 4) break; last = n;
  }
  return p.evaluate(() => [...document.querySelectorAll('div[role="feed"] > div')].filter(d => d.querySelector('a[href*="/maps/place/"]')).map(d => {
    const a = d.querySelector('a[href*="/maps/place/"]'); const txt = d.innerText; const lines = txt.split('\n').map(s => s.trim()).filter(Boolean);
    const site = d.querySelector('a[data-value="Sitio web"], a[data-value="Website"], a[aria-label^="Visitar el sitio web"]');
    const rm = txt.match(/(\d[,.]\d)\s*\(([\d.,]+)\)/); const ph = txt.match(/\+\d{2,3}[\s\d-]{8,}|\b\d{2,3}[\s-]\d{3,4}[\s-]\d{4}\b|\b[24678]\d{3}[\s-]\d{4}\b/);
    const catLine = lines.find(l => l.includes(' · ') && !/Abierto|Cerrado|Apertura|Cierra|\+\d{2,3}\s|a\. m\.|p\. m\./.test(l)) || '';
    const [category, street] = catLine.split(' · ');
    const pid = (a.href.match(/!1s(0x[0-9a-f]+:0x[0-9a-f]+)/) || [])[1] || a.href.split('?')[0];
    return { place_id: pid, name: a.getAttribute('aria-label') || lines[0], category: category || '', street: street || '', rating: rm ? +rm[1].replace(',', '.') : null, reviews: rm ? +rm[2].replace(/[.,]/g, '') : 0, phone: ph ? ph[0].replace(/\s|-/g, '') : '', website: site ? site.href : '', maps_url: a.href.split('?')[0] };
  }));
}
let added = 0;
for (const seg of ONLY) for (const q of SEGMENTS[seg]) for (const city of CITIES) {
  const key = `${seg}|${q}|${city}`; if (done.has(key)) continue;
  let cards;
  try { cards = await search(`${q} en ${city}${({ mx: ', México', cr: ', Costa Rica', co: ', Colombia', pa: ', Panamá', cl: ', Chile', pe: ', Perú', ar: ', Argentina', pr: ', Puerto Rico', uy: ', Uruguay', ec: ', Ecuador', do: ', República Dominicana', gt: ', Guatemala', py: ', Paraguay', bo: ', Bolivia', hn: ', Honduras', sv: ', El Salvador' })[COUNTRY] || ''}`); }
  catch (e) { LOG('error on', key, '-', e.message.split('\n')[0].slice(0, 80), '→ retry later'); await sleep(20000); continue; }
  if (cards === null) { blocked++; LOG('BLOCKED (sorry page), sleeping 15 min'); await sleep(15 * 60000); if (blocked > 4) { LOG('giving up'); process.exit(2); } continue; }
  let n = 0; for (const c of cards) { if (!c.place_id || seen.has(c.place_id)) continue; seen.add(c.place_id); fs.writeSync(fd, JSON.stringify({ segment: seg, query: q, city, ...c, scraped_at: new Date().toISOString() }) + '\n'); n++; added++; }
  done.add(key); fs.writeFileSync(PROG, JSON.stringify([...done]));
  LOG(seg, '|', q, '|', city, '→', cards.length, 'cards,', n, 'new (total', seen.size + ')');
  await sleep(jitter(2500, 6000));
}
LOG('done. added', added, 'total', seen.size); await b.close();
