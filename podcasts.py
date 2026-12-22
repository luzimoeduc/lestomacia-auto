"""Bibliothèque de podcasts Radio France pour la classe (dont « Mon petit France Inter » pour les plus grands).
Lit les pages publiques de Radio France toutes les 3 heures tant que l'agent est allumé
et écrit static/podcasts.json, que l'onglet « À écouter » du site affiche.
Rien n'est copié : le site renvoie vers Radio France pour l'écoute."""
import html as _html
import json
import os
import re
import threading
import time
from datetime import datetime, timezone

import requests

BASE = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(BASE, "static", "podcasts.json")
CACHE = os.path.join(BASE, "podcasts_cache.json")
PERSO = os.path.join(BASE, "podcasts_perso.json")
A_VALIDER = os.path.join(BASE, "podcasts_a_valider.json")
RACINE = "https://www.radiofrance.fr"
INTERVALLE = 3 * 3600
MAX_EPISODES = 8
MAX_PAGES_PAR_PASSE = 60
UA = {"User-Agent": "Mozilla/5.0 (compatible; LestomaIA/1.0; usage pedagogique)", "Accept-Language": "fr-FR,fr;q=0.9"}
MPFI = "Mon petit France Inter"

MATIERES = ["Histoire", "Français et littérature", "Géographie et environnement", "EMC et actualité"]

CATALOGUE = [
    {"id": "cours-histoire", "titre": "Le Cours de l'histoire", "chaine": "France Culture", "age": "grand public, épisodes d'une heure",
     "matiere": "Histoire", "niveaux": ["3e"], "une": True, "page": "/franceculture/podcasts/le-cours-de-l-histoire",
     "description": "Du lundi au vendredi, un récit de l'histoire attentif à la recherche. Émission pour adultes : à écouter avec un adulte ou en 3e."},
    {"id": "tina", "titre": "Les aventures de Tina", "chaine": "France Inter", "age": "dès 12 ans", "collection": MPFI,
     "matiere": "Histoire", "niveaux": ["6e", "5e"], "page": "/franceinter/podcasts/les-aventures-de-tina",
     "description": "Tina et son ami Mouss voyagent dans le temps sur les traces des trésors de l'Antiquité."},
    {"id": "odyssees", "titre": "Les Odyssées", "chaine": "France Inter", "age": "7-12 ans", "collection": MPFI,
     "matiere": "Histoire", "niveaux": ["6e", "5e"], "page": "/franceinter/podcasts/les-odyssees",
     "description": "Les aventures des grandes figures de l'histoire, racontées aux enfants. Nouveaux épisodes chaque semaine."},
    {"id": "odyssees-ww2", "titre": "Les Odyssées au cœur de la Seconde Guerre mondiale", "chaine": "France Inter", "age": "7-12 ans", "collection": MPFI,
     "matiere": "Histoire", "niveaux": ["3e"], "page": "/franceinter/podcasts/serie-les-odyssees-au-coeur-de-la-seconde-guerre-mondiale",
     "chemin_episodes": "/franceinter/podcasts/les-odyssees", "serie": "Les Odyssées au cœur de la Seconde Guerre mondiale",
     "description": "Cinq destins restés longtemps inconnus : Alan Turing, Irena Sendler, Simon Gronowski, Marcel Ouimet."},
    {"id": "odyssees-versailles", "titre": "Les Odyssées du château de Versailles", "chaine": "France Inter", "age": "7-12 ans", "collection": MPFI,
     "matiere": "Histoire", "niveaux": ["4e"], "page": "/franceinter/podcasts/serie-les-odyssees-au-chateau-de-versailles",
     "chemin_episodes": "/franceinter/podcasts/les-odyssees", "serie": "Les Odyssées du château de Versailles",
     "description": "De Louis XIV à Marie-Antoinette, l'histoire du château en cinq épisodes."},
    {"id": "ils-l-ont-vecu", "titre": "Ils l'ont vécu", "chaine": "France Culture", "age": "dès 14 ans",
     "matiere": "Histoire", "niveaux": ["4e", "3e"], "page": "/franceculture/podcasts/ils-l-ont-vecu",
     "description": "Une journée qui a fait basculer l'histoire, racontée heure par heure par des témoins."},
    {"id": "enfants-liberation", "titre": "Les enfants de la Libération", "chaine": "franceinfo", "age": "témoignages",
     "matiere": "Histoire", "niveaux": ["3e"], "page": "/franceinfo/podcasts/les-enfants-de-la-liberation",
     "description": "Ils avaient 9, 10 ou 14 ans en 1944 et se souviennent de la Libération."},
    {"id": "bibliotheque-ados", "titre": "La bibliothèque des ados", "chaine": "France Inter", "age": "dès 12 ans",
     "matiere": "Français et littérature", "niveaux": ["6e", "5e", "4e", "3e"], "page": "/franceinter/podcasts/la-bibliotheque-des-ados",
     "description": "Un livre pour ados présenté chaque semaine en quelques minutes."},
    {"id": "iliade-odyssee", "titre": "L'Iliade et l'Odyssée", "chaine": "France Inter", "age": "7-12 ans", "collection": MPFI,
     "matiere": "Français et littérature", "niveaux": ["6e"], "page": "/franceinter/podcasts/serie-l-iliade",
     "chemin_episodes": "/franceinter/podcasts/les-odyssees", "serie": "L'Iliade et l'Odyssée",
     "description": "Les deux chefs-d'œuvre d'Homère racontés en six épisodes : guerre de Troie, Ulysse, Circé et les sirènes."},
    {"id": "odyssees-verne", "titre": "Les Odyssées de Jules Verne", "chaine": "France Inter", "age": "7-12 ans", "collection": MPFI,
     "matiere": "Français et littérature", "niveaux": ["5e", "4e"], "page": "/franceinter/podcasts/serie-les-odyssees-de-jules-verne",
     "chemin_episodes": "/franceinter/podcasts/les-odyssees", "serie": "Les Odyssées de Jules Verne",
     "description": "Vingt mille lieues sous les mers, Voyage au centre de la Terre, Le Tour du monde en 80 jours, De la Terre à la Lune."},
    {"id": "prince-rama", "titre": "Les aventures du Prince Rama", "chaine": "France Musique", "age": "dès 9 ans", "collection": MPFI,
     "matiere": "Français et littérature", "niveaux": ["6e", "5e"], "page": "/francemusique/podcasts/serie-les-aventures-du-prince-rama",
     "chemin_episodes": "/francemusique/podcasts/les-contes-de-la-maison-ronde", "serie": "Les aventures du Prince Rama",
     "description": "Le Ramayana en sept épisodes : exil de Rama, enlèvement de Sita, grande bataille."},
    {"id": "malefiques", "titre": "Les Maléfiques", "chaine": "ICI", "age": "6-11 ans", "collection": MPFI,
     "matiere": "Français et littérature", "niveaux": ["6e"],
     "page": "/ici/podcasts/les-malefiques-ces-creatures-fantastiques-qui-peuplent-les-contes-en-france-8963679",
     "chemin_episodes": "/ici/podcasts/les-malefiques-ces-creatures-fantastiques-qui-peuplent-les-contes-en-france",
     "description": "Les créatures fantastiques des contes et légendes de France : Mélusine, la Tarasque, le Graoully, l'Ankou."},
    {"id": "histoires-merveilleuses", "titre": "Des histoires merveilleuses", "chaine": "France Culture", "age": "dès 12 ans",
     "matiere": "Français et littérature", "niveaux": ["6e", "5e"], "page": "/franceculture/podcasts/selection-des-histoires-merveilleuses",
     "description": "Des classiques de la littérature à écouter en famille."},
    {"id": "instant-poesie", "titre": "L'Instant poésie", "chaine": "France Culture", "age": "dès 13 ans",
     "matiere": "Français et littérature", "niveaux": ["4e", "3e"], "page": "/franceculture/podcasts/l-instant-poesie",
     "description": "Un poème classique ou contemporain, lu par un comédien et commenté, chaque jour de semaine."},
    {"id": "playlist-ados", "titre": "Playlist pour grands enfants et jeunes ados", "chaine": "France Culture", "age": "grands enfants et jeunes ados",
     "matiere": "Français et littérature", "niveaux": ["6e", "5e"], "page": "/franceculture/podcasts/serie-playlist-pour-grands-enfants-et-jeunes-ados",
     "chemin_episodes": "/franceculture/podcasts/les-pieds-sur-terre", "serie": "Playlist pour grands enfants",
     "description": "Une sélection d'histoires vraies et extraordinaires."},
    {"id": "mission-poseidon", "titre": "Mission Poséidon", "chaine": "France Inter", "age": "dès 13 ans", "collection": MPFI,
     "matiere": "Géographie et environnement", "niveaux": ["6e", "5e"], "page": "/franceinter/podcasts/mission-poseidon",
     "description": "L'océan, le climat et la biodiversité vus par deux enfants de 13 ans."},
    {"id": "empreinte", "titre": "C'est notre empreinte", "chaine": "franceinfo", "age": "dès 11 ans",
     "matiere": "Géographie et environnement", "niveaux": ["4e", "3e"], "page": "/franceinfo/podcasts/c-est-notre-empreinte",
     "description": "L'impact sur la planète des objets du quotidien, et les solutions."},
    {"id": "franceinfo-junior", "titre": "franceinfo junior", "chaine": "franceinfo", "age": "dès 10 ans",
     "matiere": "EMC et actualité", "niveaux": ["6e", "5e", "4e", "3e"], "page": "/franceinfo/podcasts/franceinfo-junior",
     "description": "L'actualité expliquée aux jeunes, avec des collégiens."},
    {"id": "salut-l-info", "titre": "Salut l'info !", "chaine": "franceinfo", "age": "7-11 ans", "collection": MPFI,
     "matiere": "EMC et actualité", "niveaux": ["6e"], "page": "/franceinfo/podcasts/salut-l-info",
     "description": "L'actualité de la semaine racontée aux enfants, avec le magazine Astrapi."},
    {"id": "vrai-faux-junior", "titre": "Le vrai ou faux junior", "chaine": "franceinfo", "age": "dès 11 ans", "collection": MPFI,
     "matiere": "EMC et actualité", "niveaux": ["6e", "5e", "4e", "3e"], "page": "/franceinfo/podcasts/le-vrai-ou-faux-junior",
     "description": "Éducation aux médias : on vérifie ce qu'on voit et ce qu'on entend."},
]

PAGES_VEILLE = [
    "https://www.radiofrance.com/les-podcasts-pour-les-enfants-de-10-13-ans",
    "https://www.radiofrance.com/les-podcasts-pour-les-jeunes-partir-de-14-ans",
    "https://www.radiofrance.fr/podcasts/enfants",
    "https://www.radiofrance.fr/sujets/podcasts-enfants-a-partir-de-9-ans",
]


def _lire_json(chemin, defaut):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return defaut


def _ecrire_json(chemin, donnees):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=1)
    os.replace(tmp, chemin)


def _get(url, timeout=25):
    r = requests.get(url, headers=UA, timeout=timeout)
    r.raise_for_status()
    return r.content.decode("utf-8", errors="replace").replace("\\/", "/")


def _chercher(motif, texte, defaut=""):
    m = re.search(motif, texte, re.I | re.S)
    return _html.unescape(m.group(1)).strip() if m else defaut


def _meta(h, nom):
    n = re.escape(nom)
    for q in ('"', "'"):
        for motif in (
            r'<meta[^>]+(?:property|name)=["\']' + n + r'["\'][^>]*?content=' + q + "([^" + q + "]*)" + q,
            r'<meta[^>]+content=' + q + "([^" + q + "]*)" + q + r'[^>]*?(?:property|name)=["\']' + n + r'["\']',
        ):
            v = _chercher(motif, h)
            if v:
                return v
    return ""


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").replace("’", "'").lower()).strip()


def catalogue():
    out = []
    for e in CATALOGUE + _lire_json(PERSO, []):
        e = dict(e)
        if e.get("page", "").startswith("/"):
            e["page"] = RACINE + e["page"]
        e.setdefault("id", re.sub(r"[^a-z0-9]+", "-", e.get("titre", "x").lower()).strip("-"))
        e.setdefault("chaine", "Radio France")
        e.setdefault("age", "")
        e.setdefault("niveaux", [])
        e.setdefault("matiere", MATIERES[-1])
        e.setdefault("description", "")
        out.append(e)
    return out


def liens_episodes(page_html, page_url, chemin=None):
    if not chemin:
        chemin = "/" + "/".join(page_url.split("/")[3:]).split("?")[0].strip("/")
    motif = re.compile(re.escape(chemin + "/") + r"([a-z0-9\-]+-\d{5,})")
    vus, out = set(), []
    for m in motif.finditer(page_html):
        u = RACINE + chemin + "/" + m.group(1)
        if u not in vus:
            vus.add(u)
            out.append(u)
    return out


def _audio_duree(h):
    """Audio et duree de CET episode, lus dans les donnees structurees (JSON-LD) de la page."""
    def parcourir(x):
        if isinstance(x, dict):
            t = x.get("@type")
            if t == "AudioObject" or (isinstance(t, list) and "AudioObject" in t):
                yield x
            for v in x.values():
                yield from parcourir(v)
        elif isinstance(x, list):
            for v in x:
                yield from parcourir(v)

    blocs = re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', h, re.S | re.I)
    trouve = False
    for b in blocs:
        try:
            data = json.loads(b)
        except Exception:
            continue
        trouve = True
        for o in parcourir(data):
            audio = o.get("contentUrl") or ""
            duree = ""
            m = re.match(r"P(?:\d+Y)?(?:\d+M)?(?:\d+D)?T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", str(o.get("duration") or ""))
            if m and (m.group(1) or m.group(2) or m.group(3)):
                mn = int(m.group(1) or 0) * 60 + int(m.group(2) or 0) + (1 if int(m.group(3) or 0) >= 30 else 0)
                if mn:
                    duree = f"{mn} min"
            return audio, duree
    if trouve:
        return "", ""
    duree = ""
    m = re.search(r'"duration"\s*:\s*"PT(?:(\d+)H)?(?:(\d+)M)?', h)
    if m and (m.group(1) or m.group(2)):
        duree = f"{int(m.group(1) or 0) * 60 + int(m.group(2) or 0)} min"
    return _chercher(r'(https://[^"\'\s<>\\]+?\.mp3[^"\'\s<>\\]*)', h), duree


def lire_episode(url):
    h = _get(url)
    brut = _meta(h, "og:title") or _chercher(r"<title>(.*?)</title>", h)
    serie = _chercher(r"\bdu podcast\s+(.+?)\s*(?:\||$)", brut)
    titre = re.sub(r"\s*\|\s*(France Culture|France Inter|franceinfo|France Musique|Mouv'?|FIP|ici)\b.*$", "", brut, flags=re.I)
    titre = re.sub(r"\s*:\s*épisode(?:\s+\d+(?:/\d+)?)?\s+du podcast\b.*$", "", titre, flags=re.I)
    if not titre:
        titre = url.rsplit("/", 1)[-1].rsplit("-", 1)[0].replace("-", " ").capitalize()
    resume = _meta(h, "og:description") or _meta(h, "description")
    date = (_meta(h, "article:published_time") or _chercher(r'"datePublished"\s*:\s*"([^"]+)"', h)
            or _chercher(r'<time[^>]+datetime=["\']([^"\']+)', h))
    audio, duree = _audio_duree(h)
    return {"titre": titre[:200], "serie": serie, "date": date, "resume": resume[:400], "duree": duree, "url": url, "audio": audio}


def mettre_a_jour(log=print):
    cache = _lire_json(CACHE, {})
    anciens = {e["id"]: e for e in _lire_json(SORTIE, {}).get("emissions", [])}
    emissions, erreurs, vus_liens, pages_lues = [], [], set(), 0
    for e in catalogue():
        sortie = dict(e)
        sortie["episodes"] = []
        try:
            liens = liens_episodes(_get(e["page"]), e["page"], e.get("chemin_episodes"))
            if not e.get("serie"):
                liens = liens[:MAX_EPISODES + 4]
            vus_liens.update(liens)
            eps = []
            for u in liens:
                ep = cache.get(u)
                if ep is not None and "serie" not in ep:
                    ep = None
                if ep is None and pages_lues < MAX_PAGES_PAR_PASSE:
                    time.sleep(0.4)
                    try:
                        ep = lire_episode(u)
                        cache[u] = ep
                        pages_lues += 1
                    except Exception as ex:
                        erreurs.append(f"{e['titre']} : épisode illisible ({ex})")
                        continue
                if ep and e.get("serie") and not _norm(ep.get("serie")).startswith(_norm(e["serie"])):
                    continue
                if ep:
                    eps.append(ep)
            eps.sort(key=lambda x: x.get("date") or "", reverse=True)
            sortie["episodes"] = eps[:MAX_EPISODES]
            if not liens:
                erreurs.append(f"{e['titre']} : aucun épisode repéré sur la page")
        except Exception as ex:
            erreurs.append(f"{e['titre']} : {ex}")
            sortie["episodes"] = anciens.get(e["id"], {}).get("episodes", [])
        if not sortie["episodes"]:
            sortie["episodes"] = [{"titre": "Écouter les derniers épisodes", "date": "", "resume": "", "duree": "",
                                   "url": e["page"], "audio": ""}]
        emissions.append(sortie)
        time.sleep(0.4)
    ordre = {m: i for i, m in enumerate(MATIERES)}
    emissions.sort(key=lambda x: (ordre.get(x["matiere"], 99), not x.get("une", False)))
    _ecrire_json(CACHE, {u: v for u, v in cache.items() if u in vus_liens})
    maj = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    _ecrire_json(SORTIE, {"maj": maj, "emissions": emissions, "erreurs": erreurs})
    n = sum(len(x["episodes"]) for x in emissions)
    log(f"Podcasts : {len(emissions)} émissions, {n} épisodes, {len(erreurs)} problème(s).")
    for er in erreurs:
        log("  - " + er)
    return emissions, erreurs


def veille(log=print):
    """Cherche de nouveaux podcasts jeunesse sur Radio France. Ne les ajoute jamais : ils attendent validation."""
    etat = _lire_json(A_VALIDER, {"derniere": 0, "propositions": {}})
    if time.time() - etat.get("derniere", 0) < 7 * 86400:
        return []
    connus = {e["page"] for e in catalogue()}
    nouveaux = []
    motif = re.compile(r"(?:https://www\.radiofrance\.fr)?(/(?:franceculture|franceinter|franceinfo|francemusique|mouv|fip|ici)/podcasts/[a-z0-9\-]+)(?=[\"'?#\s<])")
    for page in PAGES_VEILLE:
        try:
            h = _get(page)
        except Exception:
            continue
        for m in motif.finditer(h):
            u = RACINE + m.group(1)
            if u not in connus and u not in etat["propositions"] and not re.search(r"-\d{5,}$", u):
                etat["propositions"][u] = datetime.now().strftime("%Y-%m-%d")
                nouveaux.append(u)
    etat["derniere"] = time.time()
    _ecrire_json(A_VALIDER, etat)
    if nouveaux:
        log(f"Podcasts : {len(nouveaux)} nouveauté(s) possible(s), à valider dans podcasts_a_valider.json.")
    return nouveaux


_fil = None


def demarrer(log=print):
    global _fil
    if _fil is not None and _fil.is_alive():
        return

    def boucle():
        time.sleep(20)
        while True:
            try:
                mettre_a_jour(log)
            except Exception as ex:
                log(f"Podcasts : mise à jour impossible ({ex})")
            try:
                veille(log)
            except Exception:
                pass
            time.sleep(INTERVALLE)

    _fil = threading.Thread(target=boucle, daemon=True, name="podcasts")
    _fil.start()


if __name__ == "__main__":
    mettre_a_jour(print)
    veille(print)
