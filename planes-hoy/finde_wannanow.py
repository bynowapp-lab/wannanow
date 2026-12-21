"""Agenda completa del fin de semana (viernes a domingo) con los planes publicados en WannaNow.

Lee los eventos públicos de Supabase con la clave publicable (solo ve lo que la app muestra a
cualquiera: aprobados, visibles y no caducados), se queda con los de València ciudad y genera
el HTML estático de /que-hacer-fin-de-semana-valencia/ con filtros por día, hora y categoría.

La hora que se muestra es la que figura en Supabase, tal cual (sin conversión de zona horaria).
Solo usa la librería estándar de Python.
"""
import json, os, re, urllib.parse, urllib.request, html as H
from datetime import date, datetime, timedelta

SUPABASE_URL = os.environ.get('SUPABASE_URL', 'https://fknxjxxdjanootygoduy.supabase.co')
# Clave publicable: es pública por diseño (la usa la app); la seguridad la da RLS.
SUPABASE_KEY = os.environ.get('SUPABASE_KEY', 'sb_publishable_AldBvb0i5kzX9zfyU5yQZw_TdHO_Djt')

DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
DIAS_C = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']
MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto',
         'septiembre', 'octubre', 'noviembre', 'diciembre']
MESES_C = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic']
CLAVE_DIA = {4: 'vie', 5: 'sab', 6: 'dom'}

# València ciudad: caja aproximada del término municipal + exclusión de municipios del área.
BBOX = (39.42, 39.52, -0.43, -0.30)
FUERA = re.compile(r'burjassot|paterna|mislata|xirivella|alboraia|alboraya|torrent|catarroja|sedav|'
                   r'benet[uú]sser|manises|quart|moncada|tavernes blanques|godella|algemes', re.I)
CAMPOS = ('id,titulo,descripcion,tipo,lat,lng,ubicacion,hora_inicio,hora_fin,es_gratuito,'
          'precio_condiciones,imagen_url,enlace_url,fuente_externa_url,horario,categorias(nombre)')
URL_PAGINA = 'https://wannanow.app/que-hacer-fin-de-semana-valencia/'
APP_STORE = 'https://apps.apple.com/es/app/wannanow/id6813067513'
PLAY_STORE = ('https://play.google.com/store/apps/details?id=app.wannanow'
              '&referrer=utm_source%3Dwannanow.app%26utm_medium%3Dweb%26utm_campaign%3Dfinde')


# ─────────── datos ───────────
def leer_eventos(vie, dom):
    """Eventos que empiezan antes del final del domingo y siguen vivos el viernes."""
    q = {
        'select': CAMPOS,
        'hora_inicio': f'lte.{dom.isoformat()}T23:59:59',
        'or': f'(hora_inicio.gte.{vie.isoformat()},hora_fin.gte.{vie.isoformat()})',
        'lat': f'gte.{BBOX[0]}',
        'order': 'hora_inicio.asc',
        'limit': '1000',
    }
    url = f'{SUPABASE_URL}/rest/v1/eventos?' + urllib.parse.urlencode(q, safe='(),.:')
    url += f'&lat=lte.{BBOX[1]}&lng=gte.{BBOX[2]}&lng=lte.{BBOX[3]}'
    req = urllib.request.Request(url, headers={'apikey': SUPABASE_KEY, 'Authorization': f'Bearer {SUPABASE_KEY}',
                                               'Accept': 'application/json', 'User-Agent': 'wannanow-web'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode('utf-8'))


def _fecha(s):
    """Fecha y hora con los dígitos tal cual vienen de Supabase (sin convertir zona)."""
    return datetime.fromisoformat(s[:19].replace(' ', 'T')) if s else None


def en_valencia(e):
    try:
        la, ln = float(e['lat']), float(e['lng'])
    except (TypeError, ValueError, KeyError):
        return False
    if not (BBOX[0] <= la <= BBOX[1] and BBOX[2] <= ln <= BBOX[3]):
        return False
    return not FUERA.search(e.get('ubicacion') or '')


def preparar(evs, vie, dom):
    """Separa en 'con hora' (empiezan vie-dom) y 'en cartel' (vienen de antes o duran mucho)."""
    con_hora, cartel, vistos = [], [], set()
    for e in evs:
        if not en_valencia(e) or e['id'] in vistos:
            continue
        vistos.add(e['id'])
        ini, fin = _fecha(e['hora_inicio']), _fecha(e.get('hora_fin'))
        if not ini:
            continue
        # una sesión que acaba de madrugada cuenta solo para el día en que empieza
        fin_d = fin.date() if fin and (fin - ini) >= timedelta(hours=24) else ini.date()
        if ini.date() > dom or fin_d < vie:
            continue
        dias = [d for d in (vie, vie + timedelta(1), dom) if ini.date() <= d <= fin_d]
        hor = e.get('horario')
        if isinstance(hor, str):
            try:
                hor = json.loads(hor)
            except ValueError:
                hor = None
        if isinstance(hor, dict):
            dias = [d for d in dias if hor.get(CLAVE_DIA[d.weekday()])] or dias
        e = dict(e, _ini=ini, _fin=fin, _dias=dias, _cat=((e.get('categorias') or {}).get('nombre') or 'Otros'))
        if vie <= ini.date() <= dom and (fin_d - ini.date()).days <= 2:
            con_hora.append(e)
        else:
            cartel.append(e)
    con_hora.sort(key=lambda e: (e['_ini'], e['titulo'].lower()))
    cartel.sort(key=lambda e: (e['_cat'], e['titulo'].lower()))
    return con_hora, cartel


# ─────────── formato ───────────
def _titulo(t):
    t = (t or '').strip()
    return t[:1] + t[1:].lower() if t.isupper() else t


def _lugar(u):
    if not u:
        return ''
    partes = [p.strip() for p in u.split(',') if p.strip()]
    partes = [p for p in partes if not re.fullmatch(r'\d{5}|val[eè]ncia|valencia|espa[ñn]a|spain', p, re.I)][:2]
    txt = ', '.join(partes)
    if txt.isupper():
        txt = txt.title()
    return txt[:90]


def _precio(e):
    if e.get('es_gratuito'):
        return 'Gratis'
    p = re.sub(r'\s+', ' ', (e.get('precio_condiciones') or '')).strip().rstrip('.')
    if len(p) > 48:
        p = p[:48].rsplit(' ', 1)[0].rstrip(',;:') + '…'
    return p


def _enlace(e):
    for k in ('enlace_url', 'fuente_externa_url'):
        u = (e.get(k) or '').strip()
        if u.startswith('http'):
            return u
    return ''


def _dia_largo(d):
    return f'{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]}'


def _fecha_c(d):
    return f'{d.day} {MESES_C[d.month - 1]}'


def _slug(c):
    s = c.lower()
    for a, b in (('á', 'a'), ('é', 'e'), ('í', 'i'), ('ó', 'o'), ('ú', 'u'), ('ñ', 'n')):
        s = s.replace(a, b)
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


# Color de cada categoría (fondo de la pegatina de la hora). Texto blanco u oscuro según contraste.
COLOR_CAT = {
    'Música': ('#FF2D78', '#fff'),
    'Tardeo': ('#00D4FF', '#0A0A0A'),
    'Espectáculos': ('#7B2FBE', '#fff'),
    'Familia': ('#FFD23F', '#0A0A0A'),
    'Monumentos / Museos': ('#FF8A3D', '#0A0A0A'),
    'Gastronomía': ('#2BD98C', '#0A0A0A'),
    'Mercadillos / Ferias': ('#C6F04A', '#0A0A0A'),
    'Deporte / Aventura': ('#3D6BFF', '#fff'),
    'Especial Navidad': ('#E5383B', '#fff'),
}
FRANJAS = [('manana', 'Mañana', 6 * 60, 12 * 60 - 1, 'hasta las 12:00'),
           ('mediodia', 'Mediodía', 12 * 60, 16 * 60 - 1, 'de 12:00 a 16:00'),
           ('tarde', 'Tarde', 16 * 60, 20 * 60 - 1, 'de 16:00 a 20:00'),
           ('noche', 'Noche', 20 * 60, 24 * 60 + 6 * 60, 'desde las 20:00')]
VISIBLES = 8


def _franja(minutos):
    m = minutos if minutos >= 6 * 60 else minutos + 24 * 60  # la madrugada cuenta como noche
    for clave, _, desde, hasta, _ in FRANJAS:
        if desde <= m <= hasta:
            return clave
    return 'noche'


def _atributos(e, hora=None):
    dias = ' '.join(CLAVE_DIA[d.weekday()] for d in e['_dias'])
    a = f'data-cat="{_slug(e["_cat"])}" data-dias="{dias}" data-gratis="{1 if e.get("es_gratuito") else 0}"'
    if hora is not None:
        a += f' data-h="{hora}"'
    return a


def _tarjeta(e, en_cartel=False, dom_year=None):
    t = H.escape(_titulo(e['titulo']))
    # Cada tarjeta lleva a la tienda de apps (Android por defecto; iPhone y ordenador se ajustan con JS)
    titulo = f'<a class="fw-app" href="{H.escape(PLAY_STORE)}" target="_blank" rel="noopener">{t}</a>'
    img = (e.get('imagen_url') or '').strip()
    foto = (f'<img src="{H.escape(img)}" alt="{t}" width="320" height="200" loading="lazy" decoding="async">'
            if img.startswith('http') else '')
    lugar, precio = _lugar(e.get('ubicacion')), _precio(e)
    fondo, tinta = COLOR_CAT.get(e['_cat'], ('#FBF6FF', '#0A0A0A'))
    pie = ''
    if precio:
        pie += f'<span class="fw-precio{" fw-precio--free" if precio == "Gratis" else ""}">{H.escape(precio)}</span>'
    if en_cartel:
        fin = e['_fin']
        cuando = 'Todo el finde'
        if fin:
            cuando = f'Hasta el {_fecha_c(fin.date())}' + (f' de {fin.year}' if fin.year != dom_year else '')
        if len(e['_dias']) < 3:
            cuando = 'Abre ' + ' y '.join(DIAS[d.weekday()] for d in e['_dias'])
        sello = f'<span class="fw-sello fw-sello--txt">{H.escape(cuando)}</span>'
        attrs = _atributos(e)
    else:
        ini = e['_ini']
        sello = f'<time class="fw-sello" datetime="{ini.strftime("%Y-%m-%dT%H:%M")}">{ini.strftime("%H:%M")}</time>'
        attrs = _atributos(e, ini.hour * 60 + ini.minute)
        if len(e['_dias']) > 1:
            pie += f'<span class="fw-mas">Hasta el {DIAS[e["_dias"][-1].weekday()]}</span>'
    return (f'<li class="fw-card" {attrs} style="--c:{fondo};--ct:{tinta}">'
            f'<div class="fw-foto">{foto}{sello}</div>'
            f'<div class="fw-txt"><span class="fw-cat">{H.escape(e["_cat"])}</span><h4>{titulo}</h4>'
            f'<p class="fw-lugar">{H.escape(lugar)}</p><p class="fw-pie">{pie}<span class="fw-verapp">Ver en la app</span></p></div></li>')


def _schema(con_hora, maximo=60):
    items = []
    for i, e in enumerate(con_hora[:maximo], 1):
        ini = e['_ini']
        ev = {'@type': 'Event', 'name': _titulo(e['titulo']),
              'startDate': ini.strftime('%Y-%m-%dT%H:%M'),
              'eventStatus': 'https://schema.org/EventScheduled',
              'eventAttendanceMode': 'https://schema.org/OfflineEventAttendanceMode',
              'location': {'@type': 'Place', 'name': _lugar(e.get('ubicacion')) or 'València',
                           'address': {'@type': 'PostalAddress', 'streetAddress': e.get('ubicacion') or '',
                                       'addressLocality': 'València', 'addressCountry': 'ES'}}}
        if e['_fin'] and e['_fin'] > ini:
            ev['endDate'] = e['_fin'].strftime('%Y-%m-%dT%H:%M')
        if (e.get('imagen_url') or '').startswith('http'):
            ev['image'] = e['imagen_url']
        if _enlace(e):
            ev['url'] = _enlace(e)
        desc = (e.get('descripcion') or '').strip()
        if desc:
            ev['description'] = desc[:200]
        if e.get('es_gratuito'):
            ev['isAccessibleForFree'] = True
        items.append({'@type': 'ListItem', 'position': i, 'item': ev})
    data = {'@context': 'https://schema.org', '@type': 'ItemList',
            'name': 'Planes del fin de semana en Valencia publicados en WannaNow',
            'url': URL_PAGINA, 'numberOfItems': len(items), 'itemListElement': items}
    return ('<script type="application/ld+json">' +
            json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + '</script>')


def render(con_hora, cartel, vie, dom, hoy):
    """Devuelve el bloque HTML de la agenda (filtros + días por franjas + en cartel + schema)."""
    todos = con_hora + cartel
    cats = {}
    for e in todos:
        cats[e['_cat']] = cats.get(e['_cat'], 0) + 1
    dias_vivos = [d for d in (vie, vie + timedelta(1), dom)
                  if d >= hoy and any(x['_ini'].date() == d for x in con_hora)]
    tabs = []
    for i, d in enumerate(dias_vivos):
        n = sum(1 for e in todos if d in e['_dias'])
        clave = CLAVE_DIA[d.weekday()]
        tabs.append(f'<button type="button" class="fw-tab" role="tab" id="fwtab-{clave}" aria-controls="fw-{clave}" '
                    f'data-dia="{clave}" aria-selected="{"true" if i == 0 else "false"}">'
                    f'<span class="fw-tab-d">{DIAS[d.weekday()]}</span><span class="fw-tab-n">{d.day}</span>'
                    f'<span class="fw-tab-c">{n} planes</span></button>')
    chips_cat = [f'<button type="button" class="fw-chip" data-cat="{_slug(c)}" aria-pressed="false" '
                 f'style="--c:{COLOR_CAT.get(c, ("#FBF6FF", "#0A0A0A"))[0]};--ct:{COLOR_CAT.get(c, ("#FBF6FF", "#0A0A0A"))[1]}">'
                 f'<i aria-hidden="true"></i>{H.escape(c)}</button>'
                 for c, n in sorted(cats.items(), key=lambda x: -x[1])]
    op_desde = ''.join(f'<option value="{h * 60}">{h:02d}:00</option>' for h in range(7, 24))
    op_hasta = ''.join(f'<option value="{h * 60 + 59}">{h:02d}:59</option>' for h in range(7, 24))

    dias_html = []
    for d in dias_vivos:
        clave = CLAVE_DIA[d.weekday()]
        franjas_html = []
        for fc, nombre, _, _, rango in FRANJAS:
            evs = [e for e in con_hora if e['_ini'].date() == d
                   and _franja(e['_ini'].hour * 60 + e['_ini'].minute) == fc]
            if not evs:
                continue
            franjas_html.append(
                f'<div class="fw-franja" data-franja="{fc}"><div class="fw-franja-cab"><h4 class="fw-franja-t">{nombre}'
                f' <span>{rango}</span></h4><span class="fw-franja-n">{len(evs)}</span></div>'
                f'<ol class="fw-fila">{"".join(_tarjeta(e) for e in evs)}</ol>'
                f'<button type="button" class="fw-vermas" hidden data-nombre="{nombre.lower()}"></button></div>')
        dias_html.append(f'<section class="fw-dia" id="fw-{clave}" data-bloque="{clave}" role="tabpanel" '
                         f'aria-labelledby="fwtab-{clave}"><h3 class="fw-dia-t">{_dia_largo(d).capitalize()}</h3>'
                         f'{"".join(franjas_html)}</section>')
    cartel_html = ''
    if cartel:
        cartel_html = (f'<section class="fw-cartel" aria-labelledby="fw-cartel-t"><div class="fw-franja" data-franja="cartel">'
                       f'<div class="fw-franja-cab"><h3 class="fw-franja-t" id="fw-cartel-t">En cartel todo el finde '
                       f'<span>exposiciones, visitas y rutas que ya estaban en marcha</span></h3>'
                       f'<span class="fw-franja-n">{len(cartel)}</span></div>'
                       f'<ul class="fw-fila fw-fila--slide">{"".join(_tarjeta(e, True, dom.year) for e in cartel)}</ul></div></section>')
    total = len(todos)
    return f'''<section class="l-sec fw" id="agenda">
        <div class="container">
            <h2>{total} planes <em>del viernes al domingo</em></h2>
            <div class="l-prose"><p>Todo lo publicado en WannaNow para este fin de semana en València ciudad, {rango_texto(vie, dom)}. Elige el día, la hora y el tipo de plan, y toca cualquier plan para verlo en la app WannaNow, con el mapa, el horario y cómo llegar.</p></div>
            <div class="fw-barra" id="fwFiltros">
                <div class="fw-tabs" role="tablist" aria-label="Día del fin de semana">{"".join(tabs)}</div>
                <div class="fw-linea" role="group" aria-label="Filtros">
                    <label class="fw-gratis"><input type="checkbox" id="fwGratis"><span>Gratis</span></label>
                    <span class="fw-horas"><label for="fwDesde">De</label><select id="fwDesde"><option value="0">--:--</option>{op_desde}</select><label for="fwHasta">a</label><select id="fwHasta"><option value="1439">--:--</option>{op_hasta}</select></span>
                    {"".join(chips_cat)}
                </div>
                <p class="fw-res" aria-live="polite"><strong id="fwTotal">{total}</strong> <span id="fwTotalTxt">planes</span><button type="button" class="fw-reset" id="fwReset" hidden>Quitar filtros</button></p>
            </div>
            <div class="fw-vacio" id="fwVacio" hidden><p>Ningún plan de este día coincide con los filtros. Prueba otra hora, otro día o quita alguna categoría.</p><button type="button" class="fw-reset" data-reset>Quitar filtros</button></div>
            {"".join(dias_html)}
            {cartel_html}
            <dialog class="fw-modal" id="fwModal" aria-labelledby="fwModalT"><form method="dialog"><button class="fw-cerrar" aria-label="Cerrar">×</button></form>
                <p class="fw-modal-plan" id="fwModalPlan"></p><h3 id="fwModalT">Este plan y todos los del finde, en la app</h3>
                <p>Descarga WannaNow gratis para ver el plan en el mapa, con horario, precio y cómo llegar, y lo que está pasando ahora cerca de ti.</p>
                <div class="l-cta-row"><a href="{APP_STORE}" class="btn-appstore" target="_blank" rel="noopener"><img src="/img/app-store-es.svg" alt="Consíguelo en el App Store" width="180" height="60" loading="lazy"></a>
                <a href="{H.escape(PLAY_STORE)}" class="btn-play" target="_blank" rel="noopener"><img src="/img/google-play-es.svg" alt="Descargar en Google Play" width="203" height="60" loading="lazy"></a></div></dialog>
            <div class="l-more"><h3>Y lo que surja, en tiempo real, en WannaNow</h3><p>Esta lista es una foto de la agenda. En la app ves los planes <strong>en un mapa y en tiempo real</strong>, incluidos los espontáneos que suben otros usuarios, con el <strong>calendario</strong> para elegir día y <strong>NOW</strong> para lo que está pasando ahora mismo.</p></div>
            <p class="l-src">Planes publicados en WannaNow para València ciudad. Datos de la app actualizados el {hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}; los horarios pueden cambiar.</p>
        </div>
    </section>
    {_schema(con_hora)}
    {CSS}
    {JS}'''


def rango_texto(vie, dom):
    if vie.month == dom.month:
        return f'del viernes {vie.day} al domingo {dom.day} de {MESES[dom.month - 1]}'
    return f'del viernes {vie.day} de {MESES[vie.month - 1]} al domingo {dom.day} de {MESES[dom.month - 1]}'


def generar(vie, dom, hoy, eventos=None):
    """Devuelve (html, total). Lanza excepción si no puede leer los datos."""
    evs = eventos if eventos is not None else leer_eventos(vie, dom)
    con_hora, cartel = preparar(evs, vie, dom)
    con_hora = [e for e in con_hora if e['_ini'].date() >= hoy]
    cartel = [dict(e, _dias=[d for d in e['_dias'] if d >= hoy]) for e in cartel]
    cartel = [e for e in cartel if e['_dias']]
    return render(con_hora, cartel, vie, dom, hoy), len(con_hora) + len(cartel)


CSS = '''<style>
body{overflow-x:clip}
.fw h2{margin-bottom:12px}
.fw-barra{position:sticky;top:78px;z-index:30;margin:26px 0 30px;padding:12px 14px 10px;background:#fff;border:3px solid var(--ink);border-radius:16px;box-shadow:6px 6px 0 var(--ink)}
.fw-tabs{display:flex;gap:10px}
.fw-tab{flex:1;display:grid;grid-template-columns:auto 1fr;grid-template-rows:auto auto;column-gap:10px;align-items:center;text-align:left;font:inherit;color:var(--ink);background:var(--dark-2);border:3px solid var(--ink);border-radius:12px;padding:8px 14px;cursor:pointer;transition:transform .15s,box-shadow .15s}
.fw-tab-n{grid-row:1/3;font-family:'Archivo Black',sans-serif;font-size:2.3rem;line-height:1}
.fw-tab-d{font-family:'Archivo Black',sans-serif;text-transform:uppercase;font-size:.95rem;line-height:1}
.fw-tab-c{font-size:.78rem;font-weight:600;color:var(--muted)}
.fw-tab:hover{transform:translate(-2px,-2px);box-shadow:4px 4px 0 var(--ink)}
.fw-tab[aria-selected="true"]{background:var(--pink);color:#fff;transform:translate(-3px,-3px);box-shadow:5px 5px 0 var(--ink)}
.fw-tab[aria-selected="true"] .fw-tab-c{color:#fff}
.fw-linea{display:flex;gap:8px;align-items:center;margin-top:10px;overflow-x:auto;scrollbar-width:thin;padding:2px 2px 6px}
.fw-chip,.fw-gratis span{flex:none;display:inline-flex;align-items:center;gap:7px;font:inherit;font-size:.85rem;font-weight:700;color:var(--ink);background:#fff;border:2px solid var(--ink);border-radius:999px;padding:5px 12px 5px 9px;cursor:pointer;white-space:nowrap}
.fw-chip i{width:12px;height:12px;border-radius:50%;background:var(--c);border:2px solid var(--ink)}
.fw-chip[aria-pressed="true"]{background:var(--c);color:var(--ct)}
.fw-gratis{flex:none;position:relative}
.fw-gratis input{position:absolute;opacity:0;width:1px;height:1px}
.fw-gratis span{padding-left:12px}
.fw-gratis input:checked+span{background:var(--ink);color:#fff}
.fw-horas{flex:none;display:inline-flex;align-items:center;gap:5px;font-size:.85rem;font-weight:700;border:2px solid var(--ink);border-radius:999px;padding:2px 6px 2px 12px}
.fw-horas select{font:inherit;font-weight:700;border:0;background:var(--dark-2);border-radius:999px;padding:3px 6px;color:var(--ink)}
.fw-tab:focus-visible,.fw-chip:focus-visible,.fw-gratis input:focus-visible+span,.fw-horas select:focus-visible,.fw-reset:focus-visible,.fw-vermas:focus-visible,.fw-card a:focus-visible{outline:3px solid var(--purple);outline-offset:2px}
.fw-res{margin:2px 0 0;font-size:.85rem;color:var(--muted)}
.fw-res strong{color:var(--ink)}
.fw-reset{font:inherit;font-weight:700;font-size:.85rem;color:var(--pink);background:none;border:0;text-decoration:underline;cursor:pointer;margin-left:10px}
.fw-vacio{padding:22px;border:3px dashed var(--ink);border-radius:14px;margin-bottom:30px}
.fw-vacio p{margin:0 0 8px}
.fw-dia{margin:0 0 20px}
.fw-dia-t{font-family:'Archivo Black',sans-serif;text-transform:uppercase;font-size:clamp(1.5rem,3vw,2.3rem);line-height:1;margin:0 0 6px;color:var(--text)}
.fw-franja{margin:0 0 34px}
.fw-franja-cab{display:flex;align-items:baseline;gap:12px;border-bottom:3px solid var(--ink);padding:14px 0 8px;margin-bottom:18px}
.fw-franja-t{font-family:'DM Serif Display',serif;font-style:italic;font-weight:400;font-size:1.8rem;line-height:1;margin:0;color:var(--text)}
.fw-franja-t span{font-family:'Plus Jakarta Sans',sans-serif;font-style:normal;font-size:.85rem;font-weight:600;color:var(--muted);margin-left:6px}
.fw-franja-n{margin-left:auto;font-family:'Archivo Black',sans-serif;font-size:1rem;background:var(--ink);color:#fff;border-radius:999px;padding:3px 11px}
.fw-fila{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:22px 20px}
.fw-card{position:relative;display:flex;flex-direction:column;background:#fff;border:3px solid var(--ink);border-radius:14px;box-shadow:5px 5px 0 var(--c);min-width:0}
.fw-card[hidden],.fw-card.fw-plegada,.fw-dia[hidden],.fw-franja[hidden],.fw-cartel[hidden]{display:none}
.fw-foto{position:relative;aspect-ratio:16/10;border-bottom:3px solid var(--ink);border-radius:11px 11px 0 0;overflow:hidden;background:var(--c)}
.fw-foto img{width:100%;height:100%;object-fit:cover;display:block}
.fw-sello{position:absolute;left:10px;top:10px;font-family:'Archivo Black',sans-serif;font-size:1.35rem;line-height:1;background:var(--c);color:var(--ct);border:3px solid var(--ink);border-radius:8px;padding:5px 9px 4px;transform:rotate(-4deg);box-shadow:3px 3px 0 var(--ink)}
.fw-sello--txt{font-size:.85rem;padding:5px 8px}
.fw-txt{padding:12px 14px 14px;display:flex;flex-direction:column;gap:3px;flex:1}
.fw-cat{font-size:.75rem;font-weight:700;color:var(--muted)}
.fw-txt h4{font-size:1rem;line-height:1.3;margin:0;color:var(--text);overflow-wrap:anywhere}
.fw-txt h4 a{color:inherit;text-decoration:none}
.fw-txt h4 a::after{content:"";position:absolute;inset:0;border-radius:12px}
.fw-card:has(a:hover){transform:translate(-2px,-2px);box-shadow:7px 7px 0 var(--c)}
.fw-card{transition:transform .15s,box-shadow .15s}
.fw-lugar{margin:0;font-size:.85rem;color:var(--muted)}
.fw-pie{margin:auto 0 0;padding-top:8px;display:flex;gap:6px;flex-wrap:wrap}
.fw-precio,.fw-mas{font-size:.75rem;font-weight:700;border:2px solid var(--ink);border-radius:6px;padding:1px 7px}
.fw-precio--free{background:var(--ink);color:#fff}
.fw-verapp{margin-left:auto;font-size:.78rem;font-weight:800;color:var(--pink);align-self:center}
.fw-modal{margin:auto;max-width:460px;width:calc(100% - 32px);border:3px solid var(--ink);border-radius:18px;box-shadow:8px 8px 0 var(--pink);padding:26px 24px 22px;color:var(--text)}
.fw-modal::backdrop{background:rgba(10,10,10,.55)}
.fw-modal h3{font-family:'Archivo Black',sans-serif;text-transform:uppercase;font-size:1.3rem;line-height:1.05;margin:4px 0 10px}
.fw-modal p{margin:0 0 16px;line-height:1.55;color:var(--muted)}
.fw-modal .fw-modal-plan{display:inline-block;margin:0;font-weight:800;color:var(--ink);background:var(--cyan);border:2px solid var(--ink);border-radius:8px;padding:2px 9px;transform:rotate(-2deg)}
.fw-modal .l-cta-row{display:flex;flex-wrap:wrap;gap:10px}
.fw-modal .l-cta-row img{height:48px;width:auto}
.fw-cerrar{position:absolute;right:12px;top:8px;font-size:1.7rem;line-height:1;background:none;border:0;cursor:pointer;color:var(--ink)}
.fw-vermas{margin-top:18px;font:inherit;font-weight:800;font-size:.95rem;color:var(--ink);background:#fff;border:3px solid var(--ink);border-radius:999px;padding:9px 20px;cursor:pointer;box-shadow:4px 4px 0 var(--ink)}
.fw-vermas:hover{background:var(--dark-2)}
.fw-cartel{margin:10px 0 40px;padding-top:6px}
.fw-fila--slide{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;gap:18px;padding:4px 8px 16px 2px}
.fw-fila--slide .fw-card{flex:0 0 250px;scroll-snap-align:start}
@keyframes fwIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.fw-anim{animation:fwIn .35s cubic-bezier(.2,.8,.2,1) both;animation-delay:calc(var(--i,0) * 35ms)}
@media (max-width:720px){
 .fw-barra{top:70px;padding:10px;margin-left:-8px;margin-right:-8px;box-shadow:4px 4px 0 var(--ink)}
 .fw-tabs{gap:6px}
 .fw-tab{padding:6px 8px;column-gap:6px}
 .fw-tab-n{font-size:1.6rem}
 .fw-tab-d{font-size:.7rem}
 .fw-tab-c{font-size:.68rem}
 .fw-fila{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;gap:14px;padding:4px 8px 16px 2px;margin-right:-24px}
 .fw-fila .fw-card{flex:0 0 72%;scroll-snap-align:start}
 .fw-card.fw-plegada{display:flex}
 .fw-vermas{display:none}
 .fw-franja-t{font-size:1.5rem}
}
@media (prefers-reduced-motion:reduce){.fw-anim{animation:none}.fw-tab,.fw-card{transition:none}}
</style>'''

JS = '''<script>
(function(){
  var barra=document.getElementById('fwFiltros'); if(!barra) return;
  var Q=function(s,r){return [].slice.call((r||document).querySelectorAll(s));};
  var tabs=Q('.fw-tab',barra), chips=Q('.fw-chip',barra), dias=Q('.fw-dia'), cartel=document.querySelector('.fw-cartel');
  var desde=document.getElementById('fwDesde'), hasta=document.getElementById('fwHasta'), gratis=document.getElementById('fwGratis');
  var total=document.getElementById('fwTotal'), totalTxt=document.getElementById('fwTotalTxt'), reset=document.getElementById('fwReset'), vacio=document.getElementById('fwVacio');
  var movil=window.matchMedia('(max-width:720px)'), abiertas={}, dia=tabs.length?tabs[0].dataset.dia:'';
  var nombres={vie:'el viernes',sab:'el sábado',dom:'el domingo'};
  function cumple(c,conHora){
    var cats=chips.filter(function(x){return x.getAttribute('aria-pressed')==='true';}).map(function(x){return x.dataset.cat;});
    var d=+desde.value,h=+hasta.value;
    return (' '+c.dataset.dias+' ').indexOf(' '+dia+' ')>-1&&(!cats.length||cats.indexOf(c.dataset.cat)>-1)
      &&(!gratis.checked||c.dataset.gratis==='1')&&(!conHora||(+c.dataset.h>=d&&+c.dataset.h<=h));
  }
  function aplicar(animar){
    var n=0;
    dias.forEach(function(s){ s.hidden=s.dataset.bloque!==dia; });
    Q('.fw-franja').forEach(function(f){
      var enCartel=f.dataset.franja==='cartel', visibles=0, idx=0, clave=dia+'-'+f.dataset.franja;
      if(!enCartel&&f.parentNode.hidden) return;
      var cards=Q('.fw-card',f);
      cards.forEach(function(c){
        var ok=cumple(c,!enCartel); c.hidden=!ok; c.classList.remove('fw-plegada','fw-anim');
        if(ok){ visibles++; if(!enCartel&&!abiertas[clave]&&visibles>8) c.classList.add('fw-plegada');
          if(animar&&!c.classList.contains('fw-plegada')&&idx<12){ c.style.setProperty('--i',idx++); void c.offsetWidth; c.classList.add('fw-anim'); } }
      });
      f.hidden=!visibles; n+=visibles;
      var b=f.querySelector('.fw-vermas'), cnt=f.querySelector('.fw-franja-n'); if(cnt) cnt.textContent=visibles;
      if(b){ b.hidden=visibles<=8; b.textContent=abiertas[clave]?'Ver menos':'Ver los '+visibles+' de '+(b.dataset.nombre==='mañana'?'la mañana':b.dataset.nombre==='mediodía'?'mediodía':b.dataset.nombre==='tarde'?'la tarde':'la noche');
        b.setAttribute('aria-expanded',abiertas[clave]?'true':'false'); }
    });
    if(cartel) cartel.hidden=!cartel.querySelector('.fw-card:not([hidden])');
    total.textContent=n; totalTxt.textContent=(n===1?'plan ':'planes ')+(nombres[dia]||'');
    vacio.hidden=n>0;
    reset.hidden=!(gratis.checked||+desde.value>0||+hasta.value<1439||chips.some(function(x){return x.getAttribute('aria-pressed')==='true';}));
  }
  tabs.forEach(function(t){t.addEventListener('click',function(){
    dia=t.dataset.dia; tabs.forEach(function(x){x.setAttribute('aria-selected',x===t?'true':'false');}); aplicar(true);});});
  chips.forEach(function(c){c.addEventListener('click',function(){
    c.setAttribute('aria-pressed',c.getAttribute('aria-pressed')==='true'?'false':'true'); aplicar(true);});});
  [desde,hasta,gratis].forEach(function(el){el.addEventListener('change',function(){aplicar(true);});});
  Q('.fw-vermas').forEach(function(b){b.addEventListener('click',function(){
    var f=b.closest('.fw-franja'), clave=dia+'-'+f.dataset.franja; abiertas[clave]=!abiertas[clave]; aplicar(false);
    if(!abiertas[clave]) f.scrollIntoView({block:'start'});});});
  function limpiar(){desde.value='0';hasta.value='1439';gratis.checked=false;
    chips.forEach(function(x){x.setAttribute('aria-pressed','false');}); aplicar(true);}
  reset.addEventListener('click',limpiar); document.querySelector('[data-reset]').addEventListener('click',limpiar);
  // Tarjetas: iPhone/iPad → App Store, Android → Google Play, ordenador → ventana con las dos tiendas
  var ua=navigator.userAgent, ios=/iPhone|iPad|iPod/.test(ua)||(/Macintosh/.test(ua)&&navigator.maxTouchPoints>1), android=/Android/.test(ua);
  var modal=document.getElementById('fwModal');
  Q('.fw-app').forEach(function(a){
    if(ios) a.href='https://apps.apple.com/es/app/wannanow/id6813067513';
    a.addEventListener('click',function(ev){
      try{ if(window.fbq) fbq('trackCustom','ClicTiendaFinde',{plan:a.textContent.slice(0,80)}); }catch(e){}
      if(ios||android||!modal||!modal.showModal) return;
      ev.preventDefault(); document.getElementById('fwModalPlan').textContent=a.textContent; modal.showModal();
    });
  });
  if(modal) modal.addEventListener('click',function(ev){ if(ev.target===modal) modal.close(); });
  aplicar(false);
})();
</script>'''
