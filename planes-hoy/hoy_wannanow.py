"""Bloque «Planes para hoy» de /planes-valencia-hoy/ con los planes reales de WannaNow.

Cada mañana cuenta y muestra los planes de València ciudad para ese día: los que empiezan hoy, por
franjas (mañana, mediodía, tarde y noche), y los que están abiertos todo el día (exposiciones,
visitas, mercadillos). Arriba va un resumen con cifras pensado para que buscadores e IAs lo citen.
Reutiliza la lectura y el formato de finde_wannanow.py. Solo usa la librería estándar de Python.
"""
import html as H
import json
from datetime import timedelta

import finde_wannanow as FW

MARCA_INI = '<!-- HOY-WN:INICIO (bloque generado por planes-hoy/hoy_wannanow.py; no editar a mano) -->'
MARCA_FIN = '<!-- HOY-WN:FIN -->'
URL_PAGINA = 'https://wannanow.app/planes-valencia-hoy/'
POR_FRANJA = 12
CLAVES = ['lun', 'mar', 'mie', 'jue', 'vie', 'sab', 'dom']
PLAY = H.escape(FW.PLAY_STORE).replace('campaign%3Dfinde', 'campaign%3Dhoy')


def _abre_hoy(e, d):
    """Respeta el horario semanal si el evento lo tiene (p. ej. museos que cierran los lunes)."""
    hor = e.get('horario')
    if isinstance(hor, str):
        try:
            hor = json.loads(hor)
        except ValueError:
            hor = None
    if isinstance(hor, dict) and CLAVES[d.weekday()] in hor:
        return bool(hor.get(CLAVES[d.weekday()]))
    return True


def datos(d, eventos=None):
    """Devuelve (con_hora, cartel) de València ciudad para el día d."""
    evs = eventos if eventos is not None else FW.leer_eventos(d, d)
    con_hora, cartel, vistos = [], [], set()
    for e in evs:
        if not FW.en_valencia(e) or e['id'] in vistos:
            continue
        ini, fin = FW._fecha(e['hora_inicio']), FW._fecha(e.get('hora_fin'))
        if not ini:
            continue
        largo = bool(fin and (fin - ini) >= timedelta(hours=24))
        fin_d = fin.date() if largo else ini.date()
        if not (ini.date() <= d <= fin_d) or not _abre_hoy(e, d):
            continue
        vistos.add(e['id'])
        e = dict(e, _ini=ini, _fin=fin, _dias=[], _cat=((e.get('categorias') or {}).get('nombre') or 'Otros'))
        if ini.date() == d and (fin_d - ini.date()).days <= 2:
            con_hora.append(e)
        else:
            cartel.append(e)
    con_hora.sort(key=lambda e: (e['_ini'], e['titulo'].lower()))
    cartel.sort(key=lambda e: (e['_cat'], e['titulo'].lower()))
    return con_hora, cartel


def _elegir(evs, n=POR_FRANJA):
    """Hasta n: primero con foto, variando categorías (máx. 3 por categoría en la primera ronda)."""
    orden = sorted(evs, key=lambda e: (not (e.get('imagen_url') or '').startswith('http'), e['_ini']))
    elegidos, por_cat, titulos = [], {}, set()
    for ronda in (3, 99):
        for e in orden:
            if len(elegidos) >= n:
                break
            t = e['titulo'].strip().lower()
            if e in elegidos or t in titulos or por_cat.get(e['_cat'], 0) >= ronda:
                continue
            titulos.add(t)
            elegidos.append(e)
            por_cat[e['_cat']] = por_cat.get(e['_cat'], 0) + 1
    return elegidos


def _tarjeta_cartel(e, d):
    """Tarjeta de un plan abierto durante el día, con «Hasta el …» en el sello."""
    fin = e['_fin']
    cuando = 'Todo el día'
    if fin and fin.date() == d:
        cuando = f'Hoy hasta las {fin.strftime("%H:%M")}'
    elif fin:
        cuando = f'Hasta el {FW._fecha_c(fin.date())}' + (f' de {fin.year}' if fin.year != d.year else '')
    return FW._tarjeta(e, True, d.year).replace('>Abre </span>', f'>{H.escape(cuando)}</span>', 1)


def cifras(d, con_hora, cartel):
    franja = {k: 0 for k, *_ in FW.FRANJAS}
    for e in con_hora:
        franja[FW._franja(e['_ini'].hour * 60 + e['_ini'].minute)] += 1
    todos = con_hora + cartel
    return {
        'total': len(todos), 'gratis': sum(1 for e in todos if e.get('es_gratuito')),
        'con_hora': len(con_hora), 'cartel': len(cartel), **franja,
        'fecha': f'{FW.DIAS[d.weekday()]} {d.day} de {FW.MESES[d.month - 1]}',
    }


def frases(c, anio):
    """Textos con cifras para la cabecera, la meta descripción y la FAQ."""
    f = c['fecha']
    partes = [f'{n} {t}' for n, t in ((c['manana'], 'por la mañana'), (c['mediodia'], 'a mediodía'),
                                       (c['tarde'], 'por la tarde'), (c['noche'], 'por la noche')) if n]
    detalle = f' ({", ".join(partes[:-1]) + " y " + partes[-1] if len(partes) > 1 else partes[0]})' if partes else ''
    resumen = (f'Hoy, {f} de {anio}, hay <strong>{c["total"]} planes en València</strong> publicados en WannaNow, '
               f'y <strong>{c["gratis"]} son gratis</strong>. {c["con_hora"]} empiezan hoy a una hora concreta{detalle} '
               f'y {c["cartel"]} exposiciones, visitas y mercadillos están abiertos durante el día.')
    desc = (f'Hoy, {f}, hay {c["total"]} planes en Valencia y {c["gratis"]} son gratis: conciertos, teatro, '
            f'tardeo, mercadillos y exposiciones, por horas. Se actualiza cada mañana.')
    faq = (f'Hoy, {f}, hay {c["total"]} planes en València ciudad en WannaNow, {c["gratis"]} de ellos gratis: '
           f'{c["con_hora"]} empiezan hoy a una hora concreta y {c["cartel"]} exposiciones, visitas y '
           f'mercadillos están abiertos durante el día. En esta página los tienes ordenados por franjas, y en la app '
           f'WannaNow los ves en un mapa y en tiempo real, con el filtro NOW para lo que está pasando ahora mismo.')
    return resumen, desc, faq


def generar(d, eventos=None):
    """Devuelve (bloque_html, cifras, (resumen, desc, faq)) o None si no hay datos."""
    con_hora, cartel = datos(d, eventos)
    if not con_hora and not cartel:
        return None
    c = cifras(d, con_hora, cartel)
    resumen, desc, faq = frases(c, d.year)
    filas, mostrados = [], []
    for clave, nombre, _, _, rango in FW.FRANJAS:
        evs = [e for e in con_hora if FW._franja(e['_ini'].hour * 60 + e['_ini'].minute) == clave]
        if not evs:
            continue
        el = sorted(_elegir(evs), key=lambda e: (e['_ini'], e['titulo'].lower()))
        mostrados += el
        extra = len(evs) - len(el)
        filas.append(
            f'<div class="fw-franja" data-franja="{clave}"><div class="fw-franja-cab"><h3 class="fw-franja-t">{nombre} '
            f'<span>{rango}</span></h3><span class="fw-franja-n">{len(evs)}</span></div>'
            f'<ol class="fw-fila fw-fila--slide">{"".join(FW._tarjeta(e) for e in el)}</ol>'
            + (f'<p class="ev-mas">{extra} más en la app</p>' if extra > 0 else '') + '</div>')
    if cartel:
        el = _elegir(cartel)
        extra = len(cartel) - len(el)
        filas.append(
            f'<div class="fw-franja" data-franja="cartel"><div class="fw-franja-cab"><h3 class="fw-franja-t">Abierto durante el día '
            f'<span>exposiciones, visitas y mercadillos</span></h3><span class="fw-franja-n">{len(cartel)}</span></div>'
            f'<ul class="fw-fila fw-fila--slide">{"".join(_tarjeta_cartel(e, d) for e in el)}</ul>'
            + (f'<p class="ev-mas">{extra} más en la app</p>' if extra > 0 else '') + '</div>')
    schema = FW._schema(sorted(mostrados, key=lambda e: e['_ini'])[:40]).replace(
        'Planes del fin de semana en Valencia publicados en WannaNow', 'Planes para hoy en Valencia publicados en WannaNow').replace(
        FW.URL_PAGINA, URL_PAGINA)
    cifras_html = (f'<ul class="hoy-cifras" aria-label="Resumen de hoy">'
                   f'<li><strong>{c["total"]}</strong><span>planes hoy</span></li>'
                   f'<li><strong>{c["gratis"]}</strong><span>gratis</span></li>'
                   f'<li><strong>{c["con_hora"]}</strong><span>empiezan hoy</span></li>'
                   f'<li><strong>{c["cartel"]}</strong><span>abiertos todo el día</span></li></ul>')
    html = f'''{MARCA_INI}
    <section class="l-sec fw hoy-wn" id="hoy">
        <div class="container">
            <p class="label">Hoy · {c["fecha"]}</p>
            <h2>{c["total"]} planes para hoy <em>en Valencia</em></h2>
            {cifras_html}
            <label class="fw-gratis hoy-filtro"><input type="checkbox" id="hoyGratis"><span>Solo gratis</span></label>
            {"".join(filas)}
            <p class="hoy-vacio" id="hoyVacio" hidden>Hoy no hay planes gratis en esta selección. Quita el filtro o mira todos en la app con el filtro FREE.</p>
            <div class="l-prose"><p>Toca cualquier plan para verlo en la app WannaNow, con el mapa, el horario y cómo llegar. ¿Buscas solo planes sin coste? Mira los <a href="/planes-gratis-valencia/">planes gratis en Valencia</a>. ¿Pensando en el sábado y el domingo? Tienes <a href="/que-hacer-fin-de-semana-valencia/">qué hacer este fin de semana en Valencia</a> y los <a href="/eventos-valencia/">eventos de los próximos 7 días</a>.</p></div>
            <dialog class="fw-modal" id="fwModal" aria-labelledby="fwModalT"><form method="dialog"><button class="fw-cerrar" aria-label="Cerrar">×</button></form>
                <p class="fw-modal-plan" id="fwModalPlan"></p><h3 id="fwModalT">Este plan y todos los de hoy, en la app</h3>
                <p>Descarga WannaNow gratis para ver el plan en el mapa, con horario, precio y cómo llegar, y lo que está pasando ahora cerca de ti.</p>
                <div class="l-cta-row"><a href="{FW.APP_STORE}" class="btn-appstore" target="_blank" rel="noopener"><img src="/img/app-store-es.svg" alt="Consíguelo en el App Store" width="180" height="60" loading="lazy"></a>
                <a href="{PLAY}" class="btn-play" target="_blank" rel="noopener"><img src="/img/google-play-es.svg" alt="Descargar en Google Play" width="203" height="60" loading="lazy"></a></div></dialog>
            <p class="l-src">Planes publicados en WannaNow para València ciudad. Datos de la app del {d.day} de {FW.MESES[d.month - 1]} de {d.year}, actualizados cada mañana; los horarios pueden cambiar.</p>
        </div>
    </section>
    {schema}
    {FW.CSS}
    <style>
    .hoy-wn .fw-franja{{margin-bottom:26px}}
    .ev-mas{{margin:6px 0 0;font-size:.85rem;font-weight:700;color:var(--muted)}}
    .hoy-resumen{{font-size:1.1rem;line-height:1.6;max-width:68ch;margin:0 0 18px}}
    .hoy-cifras{{list-style:none;display:flex;flex-wrap:wrap;gap:12px;padding:0;margin:0 0 20px}}
    .hoy-cifras li{{display:flex;flex-direction:column;min-width:120px;padding:10px 16px;border:3px solid var(--ink);border-radius:14px;background:#fff;box-shadow:4px 4px 0 var(--pink)}}
    .hoy-cifras li:nth-child(2){{box-shadow:4px 4px 0 var(--cyan)}}
    .hoy-cifras strong{{font-family:'Archivo Black',sans-serif;font-size:2rem;line-height:1}}
    .hoy-cifras span{{font-size:.85rem;font-weight:700;color:var(--muted)}}
    .hoy-filtro{{display:inline-block;margin:0 0 14px}}
    .hoy-vacio{{padding:18px;border:3px dashed var(--ink);border-radius:14px}}
    </style>
    {JS}
    {MARCA_FIN}'''
    return html.replace(H.escape(FW.PLAY_STORE), PLAY), c, (resumen, desc, faq)


JS = '''<script>
(function(){
  var raiz=document.querySelector('.hoy-wn'); if(!raiz) return;
  var ua=navigator.userAgent, ios=/iPhone|iPad|iPod/.test(ua)||(/Macintosh/.test(ua)&&navigator.maxTouchPoints>1), android=/Android/.test(ua);
  var modal=document.getElementById('fwModal');
  [].forEach.call(raiz.querySelectorAll('.fw-app'),function(a){
    if(ios) a.href='https://apps.apple.com/es/app/wannanow/id6813067513';
    a.addEventListener('click',function(ev){
      try{ if(window.fbq) fbq('trackCustom','ClicTiendaHoy',{plan:a.textContent.slice(0,80)}); }catch(e){}
      if(ios||android||!modal||!modal.showModal) return;
      ev.preventDefault(); document.getElementById('fwModalPlan').textContent=a.textContent; modal.showModal();
    });
  });
  if(modal) modal.addEventListener('click',function(ev){ if(ev.target===modal) modal.close(); });
  var g=document.getElementById('hoyGratis'), vacio=document.getElementById('hoyVacio');
  g.addEventListener('change',function(){
    var total=0;
    [].forEach.call(raiz.querySelectorAll('.fw-franja'),function(f){
      var n=0;
      [].forEach.call(f.querySelectorAll('.fw-card'),function(c){ var ok=!g.checked||c.dataset.gratis==='1'; c.hidden=!ok; if(ok) n++; });
      f.hidden=!n; total+=n;
    });
    vacio.hidden=total>0;
  });
})();
</script>'''


def actualizar(d, eventos=None):
    """Devuelve dict de sustituciones para la plantilla de /planes-valencia-hoy/ (vacío si no hay datos)."""
    r = generar(d, eventos)
    if not r:
        return {}
    bloque, c, (resumen, desc, faq) = r
    print('Hoy WannaNow ok |', c['total'], 'planes,', c['gratis'], 'gratis')
    return {'{{HOY_WN}}': bloque, '{{DESC}}': desc,
            '{{LEAD}}': resumen + ' Abajo los tienes por franjas; en la app WannaNow los ves <strong>en un mapa y en tiempo real</strong>.',
            '{{FAQ_HOY}}': faq, '{{FAQ_HOY_JSON}}': json.dumps(faq, ensure_ascii=False)[1:-1]}
