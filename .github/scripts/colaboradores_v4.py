"""Enlaces a /colaboradores/ («Locales en WannaNow») en todas las páginas en español.

- Menú hamburguesa v3 → v4: añade «Locales en WannaNow» tras «Prensa» (o antes de los textos legales).
- Pie de página: añade «Locales en WannaNow» tras «Prensa» (o tras «Sobre WannaNow»).
- sitemap.xml y llms.txt: añade la página si falta.
Idempotente: si el enlace ya está, no lo repite.
"""
import glob, os, re

URL = '/colaboradores/'
TXT = 'Locales en WannaNow'


def menu(h, actual):
    if 'data-menu="v3"' not in h:
        return h
    ini = h.index('id="hamDropdown"')
    fin = h.index('</div>', ini)
    bloque = h[ini:fin]
    if f'<a href="{URL}" class="nav-link"' not in bloque:
        cur = ' aria-current="page" style="font-weight:700;color:var(--pink)"' if actual else ''
        m = re.search(r'\n( *)<a href="/prensa/" class="nav-link"[^>]*>Prensa</a>', bloque)
        if m:
            pos = ini + m.end()
            h = h[:pos] + f'\n{m.group(1)}<a href="{URL}" class="nav-link"{cur}>{TXT}</a>' + h[pos:]
        else:
            m = re.search(r'\n( *)<a href="/politica-de-privacidad/" class="nav-link"', bloque)
            if not m:
                return h
            pos = ini + m.start()
            h = h[:pos] + f'\n{m.group(1)}<a href="{URL}" class="nav-link"{cur}>{TXT}</a>' + h[pos:]
    return h.replace('id="hamDropdown" data-menu="v3"', 'id="hamDropdown" data-menu="v4"', 1)


def pie(h):
    if 'class="l-footer"' not in h:
        return h
    ini = h.index('class="l-footer"')
    if f'<a href="{URL}">' in h[ini:]:
        return h
    for ancla in ('<a href="/prensa/">Prensa</a>', '<a href="/sobre-wannanow/">Sobre WannaNow</a>'):
        m = re.search(r'\n( *)' + re.escape(ancla), h[ini:])
        if m:
            pos = ini + m.end()
            return h[:pos] + f'\n{m.group(1)}<a href="{URL}">{TXT}</a>' + h[pos:]
    return h


def procesar(path):
    if path.startswith('en/') or path.endswith('_en.html') or path.startswith('.github/'):
        return 'omitida'
    h = open(path, encoding='utf-8').read()
    h2 = pie(menu(h, path == 'colaboradores/index.html'))
    if h2 != h:
        open(path, 'w', encoding='utf-8').write(h2)
        return 'ok'
    return 'sin cambios'


def sitemap():
    t = open('sitemap.xml', encoding='utf-8').read()
    if 'https://wannanow.app/colaboradores/' in t:
        return
    fila = '  <url><loc>https://wannanow.app/colaboradores/</loc><lastmod>2026-12-22</lastmod><changefreq>monthly</changefreq><priority>0.6</priority></url>\n'
    t = t.replace('</urlset>', fila + '</urlset>', 1)
    open('sitemap.xml', 'w', encoding='utf-8').write(t)


def llms():
    t = open('llms.txt', encoding='utf-8').read()
    if '/colaboradores/' in t:
        return
    fila = ('- [Locales en WannaNow](https://wannanow.app/colaboradores/): museos, salas y locales de Valencia que publican '
            'sus planes en la app, con su descripción, dirección y web; cómo aparecer gratis con un local.\n')
    ancla = '- [WannaNow en los medios](https://wannanow.app/prensa/)'
    i = t.index(ancla)
    j = t.index('\n', i) + 1
    open('llms.txt', 'w', encoding='utf-8').write(t[:j] + fila + t[j:])


def colocar():
    """Coloca la página y el logo subidos a la raíz (la subida web no permite carpetas nuevas)."""
    for origen, destino in (('colaboradores-index.html', 'colaboradores/index.html'),
                            ('colaboradores-iluziona-logo.webp', 'img/colaboradores/iluziona-logo.webp')):
        if os.path.exists(origen):
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            os.replace(origen, destino)
            print('movido', origen, '->', destino)


if __name__ == '__main__':
    colocar()
    for f in sorted(glob.glob('**/*.html', recursive=True)):
        print(procesar(f), f)
    sitemap()
    llms()
