"""Cambia el texto de la tarjeta Explora que enlaza a /donde-buscar-planes-valencia/ por «Agenda de Valencia»
en todas las páginas en español. Idempotente."""
import glob

VIEJO = '<strong>Dónde buscar planes en Valencia</strong><span>Webs y agendas para saber qué hacer, comparadas.</span>'
NUEVO = '<strong>Agenda de Valencia: webs comparadas</strong><span>Dónde mirar la agenda de hoy, del finde y cultural.</span>'

if __name__ == '__main__':
    n = 0
    for f in sorted(glob.glob('**/*.html', recursive=True)):
        h = open(f, encoding='utf-8').read()
        if VIEJO in h:
            open(f, 'w', encoding='utf-8').write(h.replace(VIEJO, NUEVO))
            n += 1
            print('ok', f)
    print(n, 'archivos')
