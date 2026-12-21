"""Bloque «Planes gratis hoy y este fin de semana» para /planes-gratis-valencia/ con los planes reales de WannaNow.

Cada mañana cuenta los planes gratis de València ciudad para hoy y para el fin de semana, muestra una
fila de cada y pone un resumen con cifras arriba (pensado para que buscadores e IAs lo citen).
Actualiza también la meta descripción, dateModified y el sitemap. Reutiliza finde_wannanow.py y
hoy_wannanow.py. Solo usa la librería estándar de Python.
"""
import html as H
import os
import re
from datetime import timedelta

import finde_wannanow as FW
import hoy_wannanow as HW

MARCA_INI = '<!-- GRATIS-WN:INICIO (bloque generado por planes-hoy/gratis_wannanow.py; no editar a mano) -->'
MARCA_FIN = '<!-- GRATIS-WN:FIN -->'
URL_PAGINA = 'https://wannanow.app/planes-gratis-valencia/'
POR_FILA = 12
PLAY = H.escape(FW.PLAY_STORE).replace('campaign%3Dfinde', 'campaign%3Dgratis')


def _finde(hoy):
    """Viernes y domingo del fin de semana que toca (el actual si hoy es viernes, sábado o domingo)."""
    if hoy.weekday() >= 4:
        return hoy - timedelta(days=hoy.weekday() - 4), hoy + timedelta(days=6 - hoy.weekday())
    vie = hoy + timedelta(days=4 - hoy.weekday())
    return vie, vie + timedelta(days=2)


def _rango(vie, dom):
    if vie.month == dom.month:
        return f'{vie.day}–{dom.day} {FW.MESES_C[dom.month - 1]}'
    return f'{vie.day} {FW.MESES_C[vie.month - 1]}–{dom.day} {FW.MESES_C[dom.month - 1]}'


def _con_dia(html, e):
    """Añade el día de la semana a la hora del sello (para la fila del fin de semana)."""
    ini = e['_ini']
    return html.replace(f'>{ini.strftime("%H:%M")}</time>', f'>{FW.DIAS_C[ini.weekday()]} {ini.strftime("%H:%M")}</time>', 1)


def generar(hoy, eventos=None):
    """Devuelve (bloque_html, desc, cifras) o None si no hay datos."""
    vie, dom = _finde(hoy)
    desde = min(hoy, vie)
    evs = eventos if eventos is not None else FW.leer_eventos(desde, dom)
    # Hoy
    h_hora, h_cartel = HW.datos(hoy, evs)
    gh_hora = [e for e in h_hora if e.get('es_gratuito')]
    gh_cartel = [e for e in h_cartel if e.get('es_gratuito')]
    # Fin de semana (solo lo que queda a partir de hoy)
    f_hora, f_cartel = FW.preparar(evs, vie, dom)
    gf_hora = [e for e in f_hora if e.get('es_gratuito') and e['_ini'].date() >= hoy]
    gf_cartel = [e for e in f_cartel if e.get('es_gratuito') and any(d >= hoy for d in e['_dias'])]
    n_hoy, n_finde = len(gh_hora) + len(gh_cartel), len(gf_hora) + len(gf_cartel)
    if not n_hoy and not n_finde:
        return None
    fecha = f'{FW.DIAS[hoy.weekday()]} {hoy.day} de {FW.MESES[hoy.month - 1]}'
    es_finde = hoy.weekday() >= 4
    nombre_finde = 'este fin de semana' if not es_finde else 'lo que queda de fin de semana'
    rango = _rango(vie, dom)
    resumen = (f'Hoy, {fecha} de {hoy.year}, hay <strong>{n_hoy} planes gratis en València</strong> publicados en WannaNow '
               f'({len(gh_hora)} empiezan hoy a una hora concreta y {len(gh_cartel)} son exposiciones, visitas y mercadillos de entrada libre), '
               f'y <strong>{n_finde} para {nombre_finde}</strong> ({rango}). Se actualiza cada mañana.')
    desc = (f'Planes gratis en Valencia: hoy hay {n_hoy} y {n_finde} para el finde ({rango}). Museos con entrada libre, '
            f'mercadillos, conciertos y música en la calle.')
    # Filas
    # primero los que empiezan hoy a una hora (hasta 8) y luego los abiertos todo el día
    el_h = sorted(HW._elegir(gh_hora, 8), key=lambda e: (e['_ini'], e['titulo'].lower()))
    el_c = HW._elegir(gh_cartel, POR_FILA - len(el_h))
    el_hoy = el_h + el_c
    tarj_hoy = ''.join(FW._tarjeta(dict(e, _dias=[])) for e in el_h) + ''.join(HW._tarjeta_cartel(e, hoy) for e in el_c)
    el_finde = sorted(HW._elegir([dict(e, _dias=[]) for e in gf_hora], POR_FILA), key=lambda e: (e['_ini'], e['titulo'].lower()))
    tarj_finde = ''.join(_con_dia(FW._tarjeta(e), e) for e in el_finde)
    filas = ''
    if el_hoy:
        extra = n_hoy - len(el_hoy)
        filas += (f'<div class="fw-franja"><div class="fw-franja-cab"><h3 class="fw-franja-t">Gratis hoy <span>{fecha}</span></h3>'
                  f'<span class="fw-franja-n">{n_hoy}</span></div><ol class="fw-fila fw-fila--slide">{tarj_hoy}</ol>'
                  + (f'<p class="ev-mas">{extra} más en la app (filtro FREE)</p>' if extra > 0 else '') + '</div>')
    if el_finde and not (es_finde and hoy == dom):
        extra = n_finde - len(el_finde)
        filas += (f'<div class="fw-franja"><div class="fw-franja-cab"><h3 class="fw-franja-t">Gratis {nombre_finde} <span>{rango}</span></h3>'
                  f'<span class="fw-franja-n">{n_finde}</span></div><ol class="fw-fila fw-fila--slide">{tarj_finde}</ol>'
                  + (f'<p class="ev-mas">{extra} más en <a href="/que-hacer-fin-de-semana-valencia/">la agenda del fin de semana</a> (con el filtro «Gratis») y en la app</p>' if extra > 0 else '') + '</div>')
    mostrados = sorted(el_hoy + el_finde, key=lambda e: e['_ini'])
    schema = FW._schema(mostrados[:40]).replace(
        'Planes del fin de semana en Valencia publicados en WannaNow', 'Planes gratis en Valencia publicados en WannaNow').replace(
        FW.URL_PAGINA, URL_PAGINA)
    html = f'''{MARCA_INI}
    <section class="l-sec fw gratis-wn" id="gratis-hoy">
        <div class="container">
            <p class="label">Gratis · {fecha}</p>
            <h2>{n_hoy} planes gratis hoy <em>en Valencia</em></h2>
            <p class="gratis-resumen">{resumen}</p>
            {filas}
            <div class="l-prose"><p>Toca cualquier plan para verlo en la app WannaNow, con el mapa, el horario y cómo llegar; con el filtro <strong>FREE</strong> ves en el mapa solo los planes gratis que tienes cerca. Más ideas: <a href="/planes-valencia-hoy/">todos los planes de hoy en Valencia</a> y <a href="/que-hacer-fin-de-semana-valencia/">qué hacer este fin de semana</a>.</p></div>
            <dialog class="fw-modal" id="fwModal" aria-labelledby="fwModalT"><form method="dialog"><button class="fw-cerrar" aria-label="Cerrar">×</button></form>
                <p class="fw-modal-plan" id="fwModalPlan"></p><h3 id="fwModalT">Este plan gratis y todos los demás, en la app</h3>
                <p>Descarga WannaNow gratis y activa el filtro FREE para ver en el mapa solo los planes sin coste que tienes cerca.</p>
                <div class="l-cta-row"><a href="{FW.APP_STORE}" class="btn-appstore" target="_blank" rel="noopener"><img src="/img/app-store-es.svg" alt="Consíguelo en el App Store" width="180" height="60" loading="lazy"></a>
                <a href="{PLAY}" class="btn-play" target="_blank" rel="noopener"><img src="/img/google-play-es.svg" alt="Descargar en Google Play" width="203" height="60" loading="lazy"></a></div></dialog>
            <p class="l-src">Planes gratuitos publicados en WannaNow para València ciudad. Datos de la app del {hoy.day} de {FW.MESES[hoy.month - 1]} de {hoy.year}, actualizados cada mañana; los horarios pueden cambiar.</p>
        </div>
    </section>
    {schema}
    {FW.CSS}
    <style>
    .gratis-wn .fw-franja{{margin-bottom:26px}}
    .gratis-wn .ev-mas{{margin:6px 0 0;font-size:.85rem;font-weight:700;color:var(--muted)}}
    .gratis-wn .ev-mas a{{color:var(--pink)}}
    .gratis-resumen{{font-size:1.1rem;line-height:1.6;max-width:68ch;margin:0 0 22px}}
    .gratis-wn .fw-sello:not(.fw-sello--txt){{font-size:1.1rem}}
    </style>
    {JS}
    {MARCA_FIN}'''
    return html.replace(H.escape(FW.PLAY_STORE), PLAY), desc, (n_hoy, n_finde)


JS = '''<script>
(function(){
  var raiz=document.querySelector('.gratis-wn'); if(!raiz) return;
  var ua=navigator.userAgent, ios=/iPhone|iPad|iPod/.test(ua)||(/Macintosh/.test(ua)&&navigator.maxTouchPoints>1), android=/Android/.test(ua);
  var modal=document.getElementById('fwModal');
  [].forEach.call(raiz.querySelectorAll('.fw-app'),function(a){
    if(ios) a.href='https://apps.apple.com/es/app/wannanow/id6813067513';
    a.addEventListener('click',function(ev){
      try{ if(window.fbq) fbq('trackCustom','ClicTiendaGratis',{plan:a.textContent.slice(0,80)}); }catch(e){}
      if(ios||android||!modal||!modal.showModal) return;
      ev.preventDefault(); document.getElementById('fwModalPlan').textContent=a.textContent; modal.showModal();
    });
  });
  if(modal) modal.addEventListener('click',function(ev){ if(ev.target===modal) modal.close(); });
})();
</script>'''


def actualizar_pagina(raiz, hoy, eventos=None):
    """Inserta o sustituye el bloque en planes-gratis-valencia/index.html. Si no hay datos, no toca la página."""
    ruta = os.path.join(raiz, 'planes-gratis-valencia', 'index.html')
    if not os.path.exists(ruta):
        return
    r = generar(hoy, eventos)
    if not r:
        print('Gratis: sin datos, no se toca la página')
        return
    bloque, desc, (n_hoy, n_finde) = r
    h = open(ruta, encoding='utf-8').read()
    if MARCA_INI in h and MARCA_FIN in h:
        a, b = h.index(MARCA_INI), h.index(MARCA_FIN) + len(MARCA_FIN)
        h = h[:a] + bloque + h[b:]
    else:
        i = h.index('    </header>\n') + len('    </header>\n')
        h = h[:i] + '\n    ' + bloque + '\n' + h[i:]
    d = H.escape(desc, quote=True)
    h = re.sub(r'(<meta name="description" content=")[^"]*(")', lambda m: m.group(1) + d + m.group(2), h, count=1)
    h = re.sub(r'(<meta property="og:description" content=")[^"]*(")', lambda m: m.group(1) + d + m.group(2), h, count=1)
    h = re.sub(r'(<meta name="twitter:description" content=")[^"]*(")', lambda m: m.group(1) + d + m.group(2), h, count=1)
    h = re.sub(r'("dateModified":\s*")[0-9-]+(")', r'\g<1>' + hoy.isoformat() + r'\g<2>', h)
    open(ruta, 'w', encoding='utf-8').write(h)
    sm = os.path.join(raiz, 'sitemap.xml')
    if os.path.exists(sm):
        t = open(sm, encoding='utf-8').read()
        t2 = re.sub(r'(<loc>https://wannanow.app/planes-gratis-valencia/</loc>\s*(?:<xhtml:link[^>]*/>\s*)*<lastmod>)[0-9-]+', r'\g<1>' + hoy.isoformat(), t)
        if t2 != t:
            open(sm, 'w', encoding='utf-8').write(t2)
    print('Gratis ok |', n_hoy, 'hoy,', n_finde, 'finde')
