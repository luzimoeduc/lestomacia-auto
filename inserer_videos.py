# Videos entre les seances.
# Mode ordre : lit la variable VIDEO (ordre envoye par l'Agent) et met a jour videos_seances.json.
# Mode inserer : place les lecteurs YouTube dans les pages de sequence du site exporte.
# Les lecteurs (YouTube, Genially, Canva) sont integres par adresse : rien n'est copie.
import html
import json
import os
import re
import sys
from urllib.parse import parse_qs, urlparse

FICHIER = 'videos_seances.json'
RE_ID = re.compile('^[a-z0-9]{3,24}$')
RE_CLASSE = re.compile('^[0-9][A-Z]$')
RE_STATION = re.compile('<div class="station" id="seance-([0-9]+)">')
RE_YT = re.compile('^https://(?:www[.]|m[.])?(?:youtube[.]com/(?:watch[?](?:[^#]*&)?v=|embed/|shorts/|live/)|youtu[.]be/|youtube-nocookie[.]com/embed/)([A-Za-z0-9_-]{11})')
RE_GENIALLY = re.compile('^https://(view[.]genial[.]ly|view[.]genially[.]com)/([0-9A-Za-z]{20,30})')
RE_CANVA = re.compile('^https://(?:www[.])?canva[.]com/design/([A-Za-z0-9_-]{8,16})(?:/([A-Za-z0-9_-]{10,40}))?/(?:view|watch)')
CLAP = chr(0x1F3AC)
NL = chr(10)


def lire():
    try:
        with open(FICHIER, encoding='utf-8-sig') as f:
            d = json.load(f)
    except Exception:
        return []
    if isinstance(d, dict):
        d = d.get('videos', [])
    return [v for v in d if isinstance(v, dict) and v.get('id')]


def ecrire(videos):
    with open(FICHIER, 'w', encoding='utf-8') as f:
        json.dump({'videos': videos}, f, ensure_ascii=False, indent=1)
        f.write(NL)


def embed(url):
    u = (url or '').strip()
    m = RE_YT.match(u)
    if m:
        sortie = 'https://www.youtube-nocookie.com/embed/' + m.group(1)
        q = parse_qs(urlparse(u).query)
        t = (q.get('t') or q.get('start') or [''])[0]
        mt = re.match('^([0-9]+)s?$', t)
        if mt:
            sortie += '?start=' + mt.group(1)
        return sortie
    m = RE_GENIALLY.match(u)
    if m:
        return 'https://' + m.group(1) + '/' + m.group(2)
    m = RE_CANVA.match(u)
    if m:
        jeton = '/' + m.group(2) if m.group(2) else ''
        return 'https://www.canva.com/design/' + m.group(1) + jeton + '/view?embed'
    return None


def symbole(e):
    if 'genial' in e:
        return chr(0x1F9E9)
    if 'canva' in e:
        return chr(0x1F3A8)
    return CLAP


def ordre(texte):
    texte = (texte or '').strip()
    if not texte:
        print('Aucune video demandee.')
        return 0
    p = texte.split('|', 6)
    videos = lire()
    if p[0] == 'ajout' and len(p) == 7:
        _, c, s, k, vid, url, titre = p
        titre = ' '.join(titre.split())[:120]
        if not (RE_CLASSE.match(c) and s.isdigit() and k.isdigit() and RE_ID.match(vid) and titre and embed(url)):
            print('Ordre video refuse : donnees invalides.')
            return 1
        videos = [v for v in videos if v.get('id') != vid]
        videos.append({'id': vid, 'classe': c, 'sequence': int(s), 'apres': int(k), 'titre': titre, 'url': url.strip()})
        print('Video ajoutee : %s (%s, sequence %s, apres la seance %s)' % (titre, c, s, k))
    elif p[0] == 'retrait' and len(p) >= 2:
        vid = p[1].strip()
        avant = len(videos)
        videos = [v for v in videos if v.get('id') != vid]
        print('Video retiree.' if len(videos) < avant else 'Video introuvable.')
    else:
        print('Ordre video non reconnu.')
        return 1
    ecrire(videos)
    return 0


def dossier_site():
    base = os.environ.get('LOCALAPPDATA', '')
    candidats = [os.path.join(base, 'lestomacia_site_statique')] if base else []
    candidats += ['/home/runner/local/lestomacia_site_statique', os.path.expanduser('~/projet/site_statique')]
    for d in candidats:
        if os.path.isdir(os.path.join(d, 'classe')):
            return d
    return None


def bloc(v, e):
    t = html.escape(v['titre'], quote=True)
    modele = ('<div class="station" id="video-%s"><span class="point"></span><h3><small>%s</small>%s</h3><div class="docs">'
              '<div style="position:relative;width:100%%;padding-top:56.25%%;border-radius:14px;overflow:hidden;background:#000">'
              '<iframe src="%s" title="%s" style="position:absolute;top:0;left:0;width:100%%;height:100%%;border:0" '
              'allow="accelerometer; clipboard-write; encrypted-media; fullscreen; gyroscope; picture-in-picture; web-share" '
              'allowfullscreen loading="lazy" referrerpolicy="strict-origin-when-cross-origin"></iframe></div></div></div>')
    return (modele % (v['id'], symbole(e), t, e, t)) + NL


def placer(h, v, b):
    apres = int(v.get('apres', 0))
    for m in RE_STATION.finditer(h):
        if (int(m.group(1)) or 10 ** 6) > apres:
            return h[:m.start()] + b + h[m.start():]
    nav = h.rfind('<nav id="barre-site"')
    if nav >= 0:
        tete = h[:nav].rstrip()
        p2 = tete.rfind('</div>')
        reste = tete[:p2].rstrip()
        if p2 >= 0 and reste.endswith('</div>'):
            p1 = reste.rfind('</div>')
            return h[:p1] + b + h[p1:]
    return None


def inserer():
    videos = lire()
    if not videos:
        print('Aucune video a inserer.')
        return 0
    site = dossier_site()
    if not site:
        print('Dossier du site exporte introuvable : videos non inserees.')
        return 1
    pages = {}
    for v in videos:
        pages.setdefault((str(v.get('classe')), str(v.get('sequence'))), []).append(v)
    for (c, s), liste in sorted(pages.items()):
        chemin = os.path.join(site, 'classe', c, 'sequence', s, 'index.html')
        if not os.path.isfile(chemin):
            print('Page absente (sequence non publiee ?) : %s, sequence %s' % (c, s))
            continue
        with open(chemin, encoding='utf-8') as f:
            h = f.read()
        n = 0
        for v in liste:
            e = embed(v.get('url'))
            if not e or ('id="video-%s"' % v['id']) in h:
                continue
            nouveau = placer(h, v, bloc(v, e))
            if nouveau is None:
                print('Emplacement introuvable : %s, sequence %s, %s' % (c, s, v['titre']))
                continue
            h, n = nouveau, n + 1
        with open(chemin, 'w', encoding='utf-8') as f:
            f.write(h)
        print('%s sequence %s : %d video(s) inseree(s).' % (c, s, n))
    return 0


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else ''
    if mode == 'ordre':
        sys.exit(ordre(os.environ.get('VIDEO', '')))
    if mode == 'inserer':
        sys.exit(inserer())
    print('Usage : inserer_videos.py ordre|inserer')
    sys.exit(2)
