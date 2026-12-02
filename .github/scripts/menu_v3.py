"""Menú hamburguesa v3: añade «Agenda de Valencia» y «Apps de planes en Valencia» tras «Este fin de semana»
en todas las páginas en español con el menú v2. Idempotente (las páginas con data-menu="v3" no se tocan)."""
import glob, re

NUEVOS = [('/donde-buscar-planes-valencia/', 'Agenda de Valencia'), ('/apps-planes-valencia/', 'Apps de planes en Valencia')]
PLANTILLAS = {'planes-hoy/plantilla.html': '/planes-valencia-hoy/', 'planes-hoy/plantilla_finde.html': '/que-hacer-fin-de-semana-valencia/'}


def url_of(path):
    if path in PLANTILLAS:
        return PLANTILLAS[path]
    return '/' if path == 'index.html' else '/' + path[:-len('index.html')]


def procesar(path):
    if path.startswith('en/') or path.endswith('_en.html'):
        return 'inglés'
    h = open(path, encoding='utf-8').read()
    if 'data-menu="v2"' not in h:
        return 'sin menú v2'
    m = re.search(r'\n( *)<a href="/que-hacer-fin-de-semana-valencia/" class="nav-link"[^>]*>Este fin de semana</a>', h)
    if not m:
        return 'sin «Este fin de semana»'
    here = url_of(path)
    filas = ''
    for href, txt in NUEVOS:
        if f'<a href="{href}" class="nav-link"' in h[h.index('id="hamDropdown"'):m.end()]:
            continue
        cur = ' aria-current="page" style="font-weight:700;color:var(--pink)"' if href == here else ''
        filas += f'\n{m.group(1)}<a href="{href}" class="nav-link"{cur}>{txt}</a>'
    h = h[:m.end()] + filas + h[m.end():]
    h = h.replace('id="hamDropdown" data-menu="v2"', 'id="hamDropdown" data-menu="v3"', 1)
    open(path, 'w', encoding='utf-8').write(h)
    return 'ok'


if __name__ == '__main__':
    for f in sorted(glob.glob('**/*.html', recursive=True)):
        print(procesar(f), f)
