"""Bloque «Eventos en Valencia esta semana» para /eventos-valencia/ con los planes reales de WannaNow.

Cada día se regenera con los próximos 7 días (hoy incluido): por día, una fila deslizable con hasta
12 eventos de València ciudad (con hora, foto y precio). Las tarjetas llevan a la tienda de apps,
igual que en la página del fin de semana. Reutiliza la lectura y el formato de finde_wannanow.py.
Solo usa la librería estándar de Python.
"""
import json, os, re, html as H
from datetime import timedelta

import finde_wannanow as FW

MARCA_INI = '<!-- EVENTOS-SEMANA:INICIO (bloque generado por planes-hoy/eventos_semana.py; no editar a mano) -->'
MARCA_FIN = '<!-- EVENTOS-SEMANA:FIN -->'
POR_DIA = 12
URL_PAGINA = 'https://wannanow.app/eventos-valencia/'


def _del_dia(evs, desde, hasta):
    """Eventos de València ciudad que empiezan entre desde y hasta y duran como mucho 2 días."""
    out, vistos = [], set()
    for e in evs:
        if not FW.en_valencia(e) or e['id'] in vistos:
            continue
        ini, fin = FW._fecha(e['hora_inicio']), FW._fecha(e.get('hora_fin'))
        if not ini or not (desde <= ini.date() <= hasta):
            continue
        if fin and (fin.date() - ini.date()).days > 2:
            continue
        vistos.add(e['id'])
        out.append(dict(e, _ini=ini, _fin=fin, _dias=[], _cat=((e.get('categorias') or {}).get('nombre') or 'Otros')))
    return out


def _elegir(evs):
    """Hasta POR_DIA eventos: primero con foto, variando categorías, y luego por hora."""
    con_foto = sorted(evs, key=lambda e: (not (e.get('imagen_url') or '').startswith('http'), e['_ini']))
    elegidos, por_cat = [], {}
    for ronda in (3, 99):
        for e in con_foto:
            if len(elegidos) >= POR_DIA:
                break
            if e in elegidos or por_cat.get(e['_cat'], 0) >= ronda:
                continue
            elegidos.append(e)
            por_cat[e['_cat']] = por_cat.get(e['_cat'], 0) + 1
    return sorted(elegidos, key=lambda e: (e['_ini'], e['titulo'].lower()))


def generar_bloque(hoy, eventos=None):
    """Devuelve (html, total_eventos_semana)."""
    hasta = hoy + timedelta(days=6)
    evs = eventos if eventos is not None else FW.leer_eventos(hoy, hasta)
    semana = _del_dia(evs, hoy, hasta)
    dias_html, todos = [], []
    for i in range(7):
        d = hoy + timedelta(days=i)
        del_dia = [e for e in semana if e['_ini'].date() == d]
        if not del_dia:
            continue
        elegidos = _elegir(del_dia)
        todos += elegidos
        nombre = 'Hoy' if i == 0 else ('Mañana' if i == 1 else FW.DIAS[d.weekday()].capitalize())
        extra = f'{len(del_dia) - len(elegidos)} más en la app' if len(del_dia) > len(elegidos) else ''
        dias_html.append(
            f'<div class="fw-franja"><div class="fw-franja-cab"><h3 class="fw-franja-t">{nombre} '
            f'<span>{(FW.DIAS[d.weekday()] + " ") if i < 2 else ""}{d.day} de {FW.MESES[d.month - 1]}</span></h3>'
            f'<span class="fw-franja-n">{len(del_dia)}</span></div>'
            f'<ol class="fw-fila fw-fila--slide">{"".join(FW._tarjeta(e) for e in elegidos)}</ol>'
            + (f'<p class="ev-mas">{extra}</p>' if extra else '') + '</div>')
    total = len(semana)
    if not dias_html:
        return '', 0
    schema = FW._schema(sorted(todos, key=lambda e: e['_ini'])[:40]).replace(
        'Planes del fin de semana en Valencia publicados en WannaNow', 'Eventos en Valencia esta semana publicados en WannaNow').replace(
        FW.URL_PAGINA, URL_PAGINA)
    rango = f'del {hoy.day} de {FW.MESES[hoy.month - 1]} al {hasta.day} de {FW.MESES[hasta.month - 1]}'
    html = f'''{MARCA_INI}
    <section class="l-sec fw ev-semana" id="esta-semana">
        <div class="container">
            <p class="label">Esta semana</p>
            <h2>{total} eventos en Valencia <em>en los próximos 7 días</em></h2>
            <div class="l-prose"><p>Los eventos publicados en WannaNow en València ciudad {rango}: conciertos, teatro, tardeo, exposiciones, mercadillos y planes en familia. Se actualiza cada mañana. Toca cualquiera para verlo en la app, con el mapa y cómo llegar. ¿Buscas solo el sábado y el domingo? Mira <a href="/que-hacer-fin-de-semana-valencia/">qué hacer este fin de semana en Valencia</a>, con filtros por día, hora y categoría.</p></div>
            {"".join(dias_html)}
            <dialog class="fw-modal" id="fwModal" aria-labelledby="fwModalT"><form method="dialog"><button class="fw-cerrar" aria-label="Cerrar">×</button></form>
                <p class="fw-modal-plan" id="fwModalPlan"></p><h3 id="fwModalT">Este evento y todos los de la semana, en la app</h3>
                <p>Descarga WannaNow gratis para ver el evento en el mapa, con horario, precio y cómo llegar, y lo que está pasando ahora cerca de ti.</p>
                <div class="l-cta-row"><a href="{FW.APP_STORE}" class="btn-appstore" target="_blank" rel="noopener"><img src="/img/app-store-es.svg" alt="Consíguelo en el App Store" width="180" height="60" loading="lazy"></a>
                <a href="{H.escape(FW.PLAY_STORE).replace('campaign%3Dfinde', 'campaign%3Deventos')}" class="btn-play" target="_blank" rel="noopener"><img src="/img/google-play-es.svg" alt="Descargar en Google Play" width="203" height="60" loading="lazy"></a></div></dialog>
            <p class="l-src">Eventos publicados en WannaNow para València ciudad. Datos actualizados el {hoy.day} de {FW.MESES[hoy.month - 1]} de {hoy.year}; los horarios pueden cambiar.</p>
        </div>
    </section>
    {schema}
    {FW.CSS}
    <style>.ev-semana .fw-franja{{margin-bottom:26px}}.ev-mas{{margin:6px 0 0;font-size:.85rem;font-weight:700;color:var(--muted)}}</style>
    {JS}
    {MARCA_FIN}'''
    return html.replace(H.escape(FW.PLAY_STORE), H.escape(FW.PLAY_STORE).replace('campaign%3Dfinde', 'campaign%3Deventos')), total


def actualizar_pagina(raiz, hoy, eventos=None):
    """Inserta o sustituye el bloque en eventos-valencia/index.html. Si no hay datos, no toca la página."""
    ruta = os.path.join(raiz, 'eventos-valencia', 'index.html')
    if not os.path.exists(ruta):
        return
    bloque, total = generar_bloque(hoy, eventos)
    if not bloque:
        print('Eventos semana: sin datos, no se toca la página')
        return
    h = open(ruta, encoding='utf-8').read()
    if MARCA_INI in h and MARCA_FIN in h:
        a, b = h.index(MARCA_INI), h.index(MARCA_FIN) + len(MARCA_FIN)
        h = h[:a] + bloque + h[b:]
    else:
        i = h.index('    </header>\n') + len('    </header>\n')
        h = h[:i] + '\n    ' + bloque + '\n' + h[i:]
    h = re.sub(r'("dateModified":\s*")[0-9-]+(")', r'\g<1>' + hoy.isoformat() + r'\g<2>', h)
    open(ruta, 'w', encoding='utf-8').write(h)
    sm = os.path.join(raiz, 'sitemap.xml')
    if os.path.exists(sm):
        t = open(sm, encoding='utf-8').read()
        t2 = re.sub(r'(<loc>https://wannanow.app/eventos-valencia/</loc>\s*(?:<xhtml:link[^>]*/>\s*)*<lastmod>)[0-9-]+', r'\g<1>' + hoy.isoformat(), t)
        if t2 != t:
            open(sm, 'w', encoding='utf-8').write(t2)
    print('Eventos semana ok |', total, 'eventos')


JS = '''<script>
(function(){
  var ua=navigator.userAgent, ios=/iPhone|iPad|iPod/.test(ua)||(/Macintosh/.test(ua)&&navigator.maxTouchPoints>1), android=/Android/.test(ua);
  var modal=document.getElementById('fwModal');
  [].forEach.call(document.querySelectorAll('.ev-semana .fw-app'),function(a){
    if(ios) a.href='https://apps.apple.com/es/app/wannanow/id6813067513';
    a.addEventListener('click',function(ev){
      try{ if(window.fbq) fbq('trackCustom','ClicTiendaEventos',{plan:a.textContent.slice(0,80)}); }catch(e){}
      if(ios||android||!modal||!modal.showModal) return;
      ev.preventDefault(); document.getElementById('fwModalPlan').textContent=a.textContent; modal.showModal();
    });
  });
  if(modal) modal.addEventListener('click',function(ev){ if(ev.target===modal) modal.close(); });
})();
</script>'''
