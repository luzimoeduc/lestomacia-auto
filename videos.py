"""Bibliothèque de vidéos pour la classe : documentaires et films ARTE, lisibles directement dans le site.
Lit les pages publiques d'ARTE toutes les 6 heures tant que l'agent est allumé et écrit static/videos.json.
Les vidéos s'ouvrent avec le lecteur officiel d'ARTE intégré à la page (aucune copie). Une vidéo qui n'est plus
disponible sur ARTE disparaît toute seule de la liste.
France Télévisions : ses conditions d'utilisation interdisent le référencement automatique de ses vidéos ; elles sont
donc ajoutées à la main dans videos_perso.json (voir l'exemple dans ce fichier), avec le code « Intégrer » de france.tv."""
import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from urllib.parse import quote

import requests

BASE = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(BASE, "static", "videos.json")
CACHE = os.path.join(BASE, "videos_cache.json")
PERSO = os.path.join(BASE, "videos_perso.json")
INTERVALLE = 6 * 3600
MAX_APPELS = 150
UA = {"User-Agent": "Mozilla/5.0 (compatible; LestomaIA/1.0; usage pedagogique)", "Accept-Language": "fr-FR,fr;q=0.9"}
ARTE = "https://www.arte.tv"
CONFIG = "https://api.arte.tv/api/player/v2/config/fr/"
RE_ID = re.compile(r"(?<![0-9A-Za-z-])(\d{6}-\d{3}-[AF])(?![0-9A-Za-z-])")

MATIERES = ["Histoire", "Géographie", "Français et littérature", "EMC et actualité", "Films", "Blow Up"]

COLLECTIONS = [
    {"page": "/fr/videos/RC-015950/quand-l-histoire-fait-dates/", "matiere": "Histoire", "niveaux": ["5e", "4e", "3e"],
     "type": "Documentaire", "serie": "Quand l'histoire fait dates", "max": 12,
     "note": "Patrick Boucheron revient sur les grandes dates des manuels : 1492, 1789, Hiroshima…"},
    {"page": "/fr/videos/RC-025786/14-des-armes-et-des-mots/", "matiere": "Histoire", "niveaux": ["3e"],
     "type": "Documentaire", "serie": "14 : des armes et des mots", "max": 8,
     "note": "La Grande Guerre racontée par quatorze destins, à travers lettres et journaux intimes."},
    {"page": "/fr/videos/RC-017955/les-grands-mythes-l-iliade-et-l-odyssee/", "matiere": "Français et littérature", "niveaux": ["6e"],
     "type": "Documentaire", "serie": "Les grands mythes : L'Iliade et l'Odyssée", "max": 20,
     "note": "La guerre de Troie et le retour d'Ulysse en animation, d'après Homère."},
    {"page": "/fr/videos/RC-014034/karambolage/", "matiere": "Français et littérature", "niveaux": ["6e", "5e", "4e", "3e"],
     "type": "Magazine", "serie": "Karambolage", "max": 6,
     "note": "Mots, expressions et objets du quotidien, entre France et Allemagne."},
    {"page": "/fr/videos/RC-014036/le-dessous-des-cartes/", "matiere": "Géographie", "niveaux": ["4e", "3e"],
     "type": "Documentaire", "serie": "Le dessous des cartes", "max": 8,
     "note": "Le monde expliqué par les cartes, en 13 minutes."},
    {"page": "/fr/videos/RC-022259/le-dessous-des-cartes-l-essentiel/", "matiere": "EMC et actualité", "niveaux": ["4e", "3e"],
     "type": "Actualité", "serie": "Le dessous des cartes - L'essentiel", "max": 8,
     "note": "L'actualité géopolitique de la semaine en quatre minutes."},
    {"page": "/fr/videos/RC-014095/blow-up/", "matiere": "Blow Up", "niveaux": ["4e", "3e"],
     "type": "Magazine", "serie": "Blow up", "max": 24,
     "note": "L'émission de cinéma d'ARTE : un regard ludique et décalé sur le cinéma, épisode après épisode."},
]

# Films : cherchés sur ces pages ARTE ; seuls les titres de la liste ci-dessous sont gardés.
PAGES_FILMS = ["/fr/videos/cinema/", "/fr/videos/histoire/"]
FILMS = {
    "le dictateur": ("Histoire", ["3e"]), "les temps modernes": ("Histoire", ["4e"]),
    "au revoir les enfants": ("Histoire", ["3e"]), "joyeux noel": ("Histoire", ["3e"]),
    "persepolis": ("Histoire", ["3e"]), "la guerre des boutons": ("Français et littérature", ["6e", "5e"]),
    "kirikou et la sorciere": ("Français et littérature", ["6e"]), "le roi et l'oiseau": ("Français et littérature", ["6e", "5e"]),
    "cyrano de bergerac": ("Français et littérature", ["4e", "3e"]), "les miserables": ("Français et littérature", ["4e", "3e"]),
    "germinal": ("Histoire", ["4e", "3e"]), "le petit prince": ("Français et littérature", ["6e", "5e"]),
    "les quatre cents coups": ("Français et littérature", ["4e", "3e"]), "la vie est belle": ("Histoire", ["3e"]),
    "le voyage de chihiro": ("Français et littérature", ["6e", "5e"]), "ulysse": ("Français et littérature", ["6e"]),
    "flow": ("Français et littérature", ["6e", "5e"]), "la cite disparue": ("Français et littérature", ["6e", "5e"]),
    "histoires de fantomes chinois": ("Français et littérature", ["5e"]), "le gout des autres": ("Français et littérature", ["3e"]),
    "le vieil homme et l'enfant": ("Histoire", ["3e"]), "radioactive": ("Histoire", ["3e"]),
    "nu parmi les loups": ("Histoire", ["3e"]), "un cerveau d'un milliard de dollars": ("Histoire", ["3e"]),
    "dans la roseraie": ("EMC et actualité", ["3e"]),
}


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
    return r.content.decode("utf-8", errors="replace").replace("\\/", "/").replace("\\u002F", "/")


def _norm(s):
    import unicodedata
    s = unicodedata.normalize("NFD", (s or "").replace("’", "'").lower())
    return re.sub(r"\s+", " ", "".join(c for c in s if unicodedata.category(c) != "Mn")).strip()


def ids_dans_page(html):
    vus, out = set(), []
    for m in RE_ID.finditer(html):
        if m.group(1) not in vus:
            vus.add(m.group(1))
            out.append(m.group(1))
    return out


def embed_arte(pid):
    return ARTE + "/player/v5/index.php?json_url=" + quote(CONFIG + pid, safe="") + "&lang=fr_FR"


def lire_config(pid):
    """Renvoie les informations d'une vidéo ARTE, ou None si elle n'est plus disponible."""
    j = json.loads(_get(CONFIG + pid))
    a = (j.get("data") or {}).get("attributes") or {}
    md = a.get("metadata") or {}
    titre = (md.get("title") or "").strip()
    if not titre or not (a.get("streams") or a.get("rights") is not None or md):
        return None
    droits = a.get("rights") or {}
    fin = droits.get("end") or ""
    if fin and fin < datetime.now(timezone.utc).isoformat():
        return None
    image = ""
    imgs = md.get("images") or []
    if imgs and isinstance(imgs[0], dict):
        image = imgs[0].get("url") or ""
    image = re.sub(r"\{width\}x\{height\}", "400x225", image)
    image = re.sub(r"\{[^}]*\}|__[A-Z]+__", "400", image)
    if not image.startswith("https://"):
        image = ""
    dur = (md.get("duration") or {}).get("seconds") or 0
    sous = (md.get("subtitle") or "").strip()
    return {"id": pid, "titre": titre, "sous_titre": sous, "resume": (md.get("description") or "").strip()[:400],
            "duree": round(dur / 60) if dur else 0, "image": image, "fin": fin[:10],
            "embed": embed_arte(pid), "page": f"{ARTE}/fr/videos/{pid}/"}


def _config_cache(pid, cache, compteur):
    c = cache.get(pid)
    if c and time.time() - c.get("_ts", 0) < 20 * 3600:
        return c.get("v")
    if compteur[0] >= MAX_APPELS:
        return c.get("v") if c else None
    compteur[0] += 1
    time.sleep(0.3)
    try:
        v = lire_config(pid)
    except requests.HTTPError:
        v = None
    except Exception:
        return c.get("v") if c else None
    cache[pid] = {"_ts": time.time(), "v": v}
    return v


def mettre_a_jour(log=print):
    cache = _lire_json(CACHE, {})
    videos, erreurs, compteur, vus = [], [], [0], set()
    for col in COLLECTIONS:
        try:
            ids = ids_dans_page(_get(ARTE + col["page"]))
        except Exception as ex:
            erreurs.append(f"{col['serie']} : page illisible ({ex})")
            continue
        n = 0
        for pid in ids:
            if n >= col["max"]:
                break
            v = _config_cache(pid, cache, compteur)
            if not v or pid in vus:
                continue
            vus.add(pid)
            n += 1
            titre = v["titre"] if v["titre"].lower() != col["serie"].lower() else v["sous_titre"] or v["titre"]
            videos.append({**v, "titre": titre, "source": "ARTE", "matiere": col["matiere"], "niveaux": col["niveaux"],
                           "type": col["type"], "serie": col["serie"], "note": col["note"]})
        if n == 0:
            erreurs.append(f"{col['serie']} : aucune vidéo disponible repérée")
    films = 0
    for page in PAGES_FILMS:
        try:
            ids = ids_dans_page(_get(ARTE + page))
        except Exception as ex:
            erreurs.append(f"Films ({page}) : page illisible ({ex})")
            continue
        for pid in ids:
            if pid in vus:
                continue
            v = _config_cache(pid, cache, compteur)
            if not v or v["duree"] < 60:
                continue
            cle = _norm(v["titre"])
            for titre_film, (mat, niv) in FILMS.items():
                if titre_film in cle:
                    vus.add(pid)
                    films += 1
                    videos.append({**v, "source": "ARTE", "matiere": "Films", "niveaux": niv, "type": "Film",
                                   "serie": mat, "note": "Film en lien avec les programmes (" + mat.lower() + ")."})
                    break
    for e in _lire_json(PERSO, []):
        if isinstance(e, dict) and e.get("titre") and e.get("embed"):
            videos.append({"id": e.get("id") or re.sub(r"[^a-z0-9]+", "-", e["titre"].lower()).strip("-"),
                           "titre": e["titre"], "sous_titre": "", "resume": e.get("resume", ""), "duree": e.get("duree", 0),
                           "image": e.get("image", ""), "fin": e.get("fin", ""), "embed": e["embed"],
                           "page": e.get("page", ""), "source": e.get("source", "France TV"),
                           "matiere": e.get("matiere", "EMC et actualité"), "niveaux": e.get("niveaux", []),
                           "type": e.get("type", "Documentaire"), "serie": e.get("serie", ""), "note": e.get("note", "")})
    ordre = {m: i for i, m in enumerate(MATIERES)}
    videos.sort(key=lambda x: ordre.get(x["matiere"], 99))
    _ecrire_json(CACHE, cache)
    maj = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    _ecrire_json(SORTIE, {"maj": maj, "videos": videos, "erreurs": erreurs})
    log(f"Vidéos : {len(videos)} vidéo(s) disponibles dont {films} film(s), {len(erreurs)} remarque(s).")
    for er in erreurs:
        log("  - " + er)
    return videos, erreurs


_fil = None


def demarrer(log=print):
    global _fil
    if _fil is not None and _fil.is_alive():
        return

    def boucle():
        time.sleep(60)
        while True:
            try:
                mettre_a_jour(log)
            except Exception as ex:
                log(f"Vidéos : mise à jour impossible ({ex})")
            time.sleep(INTERVALLE)

    _fil = threading.Thread(target=boucle, daemon=True, name="videos")
    _fil.start()


if __name__ == "__main__":
    mettre_a_jour(print)
