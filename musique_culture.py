"""Musique et Culture : ajoute à la bibliothèque de vidéos des concerts d'ARTE Concert et des vidéos « Culture et pop » d'ARTE,
sans modifier videos.py.
- Musique : les concerts sont ajoutés à static/videos.json (rubrique « Musique ») et listés aussi sur la page /musique.
- Culture : les vidéos « Culture et pop » sont écrites dans static/culture.json et affichées sur la page /culture.
Lecteur officiel d'ARTE intégré (aucune copie). Les vidéos qui ne sont plus disponibles disparaissent toutes seules.
Tri automatique : sont écartés rap, metal, punk, rave, clubs, contenus pour adultes. Pour changer, modifiez EXCLUS ci-dessous.
Pour retirer une vidéo précise : « masque la vidéo ... » dans le chat. Pour désactiver : retirez "musique_culture" de podcasts_filtre.py."""
import html as H
import os
import re
import unicodedata

PAGES_MUSIQUE = ["/fr/arte-concert/", "/fr/videos/RC-025617/des-concerts-et-spectacles-a-volonte/"]
PAGES_CULTURE = ["/fr/videos/culture-et-pop/", "/fr/videos/culture-et-pop/culture-pop/", "/fr/videos/RC-014037/tracks/",
                 "/fr/videos/RC-018547/icones-pop/", "/fr/videos/RC-018164/grandes-oeuvres-et-grands-artistes/"]
MAX_MUSIQUE = 24
MAX_CULTURE = 24
MAX_APPELS = 60
MARQUEUR = "les videos les plus vues"
NIVEAUX = ["6e", "5e", "4e", "3e"]
EXCLUS = re.compile(r"\b(rap|rappeur|rappeuse|hip-hop|trap|drill|metal|punk|hellfest|rave|raves|techno|club|sleaze|porno\w*|erotique\w*|"
                    r"sexe|sexuel\w*|drogue\w*|gore|suicide|meurtre|tueur)\b")
REQUIS_MUSIQUE = ("concert", "festival", "orchestre", "opera", "jazz", "piano", "symphon", "quatuor", "violon", "chant", "chanson",
                  "pop", "rock", "soul", "folk", "blues", "musique", "session", "live", "requiem", "concerto", "sonate",
                  "guitare", "voix", "danse", "ballet", "choeur", "mozart", "bach", "beethoven")


def _n(s):
    s = unicodedata.normalize("NFD", (s or "").replace("’", "'").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _ids(videos, page):
    h = videos._get(videos.ARTE + page)
    i = _n(h).find(MARQUEUR)
    if i > 0:
        h = h[:i]
    return videos.ids_dans_page(h)


def _recolter(videos, pages, cache, compteur, accepte, maximum, deja):
    out, erreurs = [], []
    for page in pages:
        try:
            ids = _ids(videos, page)
        except Exception as ex:
            erreurs.append(f"{page} : page illisible ({ex})")
            continue
        for pid in ids:
            if len(out) >= maximum:
                return out, erreurs
            if pid in deja or compteur[0] >= MAX_APPELS:
                continue
            v = videos._config_cache(pid, cache, compteur)
            if not v or v.get("duree", 0) < 3:
                continue
            t = _n(v.get("titre", "") + " " + v.get("sous_titre", "") + " " + v.get("resume", ""))
            if EXCLUS.search(t) or not accepte(t):
                continue
            deja.add(pid)
            out.append(v)
    return out, erreurs


def completer(videos, log=print):
    cache = videos._lire_json(videos.CACHE, {})
    sortie = videos._lire_json(videos.SORTIE, {})
    liste = [x for x in sortie.get("videos", []) if x.get("matiere") != "Musique"]
    deja = {x.get("id") for x in liste}
    compteur = [0]
    mus, e1 = _recolter(videos, PAGES_MUSIQUE, cache, compteur, lambda t: any(m in t for m in REQUIS_MUSIQUE), MAX_MUSIQUE, deja)
    cul, e2 = _recolter(videos, PAGES_CULTURE, cache, compteur, lambda t: True, MAX_CULTURE, set())
    for v in mus:
        liste.append({**v, "source": "ARTE", "matiere": "Musique", "niveaux": NIVEAUX, "type": "Concert",
                      "serie": v.get("sous_titre", ""), "note": "Sélection automatique ARTE Concert. À vérifier avant de le proposer à une classe."})
    if "Musique" not in videos.MATIERES:
        videos.MATIERES.append("Musique")
    sortie["videos"] = liste
    sortie["erreurs"] = list(sortie.get("erreurs", [])) + e1 + e2
    videos._ecrire_json(videos.SORTIE, sortie)
    videos._ecrire_json(os.path.join(videos.BASE, "static", "culture.json"),
                        {"maj": sortie.get("maj", ""), "videos": [{**v, "source": "ARTE", "type": "Culture"} for v in cul]})
    videos._ecrire_json(videos.CACHE, cache)
    log(f"Musique et culture : {len(mus)} concert(s), {len(cul)} vidéo(s) culture et pop.")
    return len(mus), len(cul)


PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{titre}</title><style>
body{{margin:0;background:#0a0614;color:#fff;font-family:'Segoe UI',Arial,sans-serif;padding:18px 16px 96px}}
a.ret{{color:#c4b5fd;text-decoration:none;font-weight:600}}h1{{font-family:Georgia,serif;margin:.4em 0 .1em}}
p.sous{{color:#c9b8ff;margin:0 0 18px}}.grille{{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:16px}}
.carte{{background:#150b2e;border:1px solid #5b2ec0;border-radius:16px;overflow:hidden;cursor:pointer}}
.carte:focus-visible,.carte:hover{{outline:3px solid #22d3ee}}.carte img{{width:100%;aspect-ratio:16/9;object-fit:cover;display:block;background:#241347}}
.carte div{{padding:10px 14px 14px}}.carte b{{display:block;line-height:1.3}}.carte small{{color:#d4c8ff}}
#lecteur{{position:fixed;inset:0;background:#000d;display:none;align-items:center;justify-content:center;z-index:50;padding:12px}}
#lecteur .boite{{width:min(960px,100%)}}#lecteur iframe{{width:100%;aspect-ratio:16/9;border:0;background:#000}}
#lecteur button{{margin-bottom:8px;background:#7c3aed;color:#fff;border:0;border-radius:8px;padding:10px 16px;font-size:1rem}}
</style></head><body><a class="ret" href="/">&larr; Accueil</a><h1>{titre}</h1><p class="sous">{sous}</p>
<div class="grille">{cartes}</div>
<div id="lecteur"><div class="boite"><button onclick="fermer()">Fermer &times;</button><div id="zone"></div></div></div>
<script>function lire(u){{document.getElementById('zone').innerHTML='<iframe src="'+u+'" allowfullscreen allow="autoplay; fullscreen"></iframe>';
document.getElementById('lecteur').style.display='flex'}}
function fermer(){{document.getElementById('zone').innerHTML='';document.getElementById('lecteur').style.display='none'}}
document.addEventListener('keydown',function(e){{if(e.key==='Escape')fermer()}})</script></body></html>"""


def _carte(v):
    fin = f" &middot; jusqu'au {H.escape(v['fin'])}" if v.get("fin") else ""
    img = f'<img loading="lazy" alt="" src="{H.escape(v["image"])}">' if v.get("image") else '<img alt="" src="">'
    sous = H.escape(v.get("sous_titre") or "")
    return (f'<div class="carte" tabindex="0" role="button" onclick="lire(this.dataset.u)" '
            f'onkeydown="if(event.key===\'Enter\')lire(this.dataset.u)" data-u="{H.escape(v["embed"])}">{img}'
            f'<div><b>{H.escape(v["titre"])}</b><small>{sous}</small><br><small>{v.get("duree", 0)} min{fin}</small></div></div>')


def installer(app):
    try:
        import videos
        from flask import Blueprint, Response
    except Exception as ex:
        print(f"Musique et culture : modules introuvables ({ex})")
        return
    if getattr(videos, "_musique_culture", False):
        return
    bp = Blueprint("musique_culture", __name__)

    def rendre(titre, sous, vids):
        cartes = "".join(_carte(v) for v in vids) or "<p>Rien à afficher pour le moment : la liste se met à jour toute seule.</p>"
        return Response(PAGE.format(titre=H.escape(titre), sous=H.escape(sous), cartes=cartes), mimetype="text/html")

    @bp.route("/culture")
    def page_culture():
        d = videos._lire_json(os.path.join(videos.BASE, "static", "culture.json"), {})
        return rendre("Culture", "Culture et pop sur ARTE : musique, arts, tendances et grandes figures.", d.get("videos", []))

    @bp.route("/musique")
    def page_musique():
        d = videos._lire_json(videos.SORTIE, {})
        return rendre("Musique", "Concerts et spectacles d'ARTE Concert.", [x for x in d.get("videos", []) if x.get("matiere") == "Musique"])

    app.register_blueprint(bp)
    orig = videos.mettre_a_jour

    def mettre_a_jour(log=print):
        res = orig(log)
        try:
            completer(videos, log)
        except Exception as ex:
            log(f"Musique et culture : ajout impossible ({ex})")
        return res

    videos.mettre_a_jour = mettre_a_jour
    videos._musique_culture = True
    print("Musique et culture : pages /musique et /culture actives (première mise à jour dans la minute qui suit le démarrage).")
