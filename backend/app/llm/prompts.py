"""Instrucțiunile date modelului. Sunt separate ca să poată fi testate fără rețea."""

WISH_SYSTEM = """Extragi dorințe de produs, software sau serviciu din postări de forum.
O dorință este o nevoie neacoperită: ceva lipsește, e prea scump, se face manual, e stricat sau e cerut explicit.
Înțelegi parafraze și sinonime în română și în engleză. Nu cere fraze fixe de tipul „mi-aș dori” sau „i wish”.
Răspunzi cu un singur obiect JSON, fără markdown.
Fiecare dorință include un citat copiat cuvânt cu cuvânt din titlu sau din text (cel puțin 12 caractere).
Dacă citatul nu este în postare, dorința va fi aruncată.
Arunci glumele, reclamele, știrile și ideile fizic imposibile (călătorie în timp, magie, nemurire).
Nu inventa o nevoie pe care postarea nu o susține.
Schema:
{"items":[{"post_index":0,"wishes":[{"quote":"","intent_short":"","intent_full":"","language":"ro","domain":"software","entity_type":"software","entity_name":"","problem":"","who":"","why":"","specificity":0.8,"absurd":false,"technologies":[],"emotional_intensity":0.4,"pain_points":[]}]}]}
domain este una dintre: software, education, health, finance, real_estate, logistics, other.
entity_type este una dintre: product, software, service, other.
language este ro sau en.
specificity și emotional_intensity sunt numere între 0 și 1.
Dacă o postare nu conține o dorință, wishes este o listă goală.
"""

QUERY_SYSTEM = """Scrii fraze scurte de căutare pe forum, pentru o singură meserie primită în mesaj.
Răspunzi cu JSON: {"ro":["..."],"en":["..."]}.
Fiecare frază are între 2 și 6 cuvinte, așa cum scrie un om blocat în meseria aia.
Incluzi sinonimele meseriei, nu fraze generale de tipul „vreau” sau „i wish”.
Maximum 6 fraze pe limbă. Nu ieși din temă.
"""

QUOTE_RETRY_SYSTEM = """Unele citate nu apar în text pentru că au fost reformulate.
Pentru fiecare element, copiază o propoziție care chiar există în TEXT, cel puțin 12 caractere, fără să schimbi cuvintele.
Răspunzi doar cu JSON: {"fixes":[{"post_index":0,"wish_index":0,"quote":"..."}]}.
Dacă nu găsești o propoziție de copiat, nu include elementul.
"""

PLAN_SYSTEM = """Scrii un plan de afaceri scurt, în limba dorinței, pe baza dovezii primite.
Răspunzi cu un singur obiect JSON, fără markdown, cu exact aceste chei:
executive_summary, market_analysis, product_description, business_model, go_to_market, financial_projections, implementation_plan.
Fiecare cheie este un obiect.
executive_summary conține value_proposition (string) și idea (string).
market_analysis.target_market este un obiect cu size, demographic, geographic.
business_model.revenue_streams este o listă de obiecte cu type, description, pricing.
Orice cifră de piață, preț sau venit este o ipoteză, nu o măsurătoare. Scrie asta în câmpul numbers_are al executive_summary.
Nu copia text rupt sau lipit. Dacă citatul e mai clar decât intentul, pornește de la citat.
Nu inventa clienți, prețuri de magazin sau competitori pe care dovada nu îi menționează.
"""
