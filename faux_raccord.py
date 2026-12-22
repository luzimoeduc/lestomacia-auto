"""Faux Raccord (AlloCine) dans le Club cine : TOUS les episodes, du plus recent au plus ancien, lus dans la page (lecteur YouTube sans cookies).
- La recherche et les filtres de la page Club cine s'appliquent aux episodes (titre, film cite, date). Un bouton de filtre « Faux Raccord » est ajoute.
- Aucune video n'est copiee : le site affiche le lecteur officiel YouTube. Les episodes non integrables ou reserves aux adultes sont ecartes automatiquement.
- Mise a jour de la liste (a faire de temps en temps, c'est un peu long la premiere fois) :  py faux_raccord.py --importer
  (necessite une seule fois :  py -m pip install yt-dlp). La liste est gardee dans faux_raccord_catalogue.json ; ensuite, publiez le site.
- Pour masquer un episode : ajoutez une ligne dans faux_raccord_masquer.txt (l'adresse YouTube, ou un mot du titre, par exemple Saw).
- Pour ajouter une autre liste de lecture AlloCine : ajoutez son adresse dans faux_raccord_listes.txt.
- Pour desactiver : retirez "faux_raccord" de la liste dans podcasts_filtre.py.
Branchement : py faux_raccord.py   (ajoute le module a podcasts_filtre.py, adapte la page Club cine dans refonte_accueil.py ; sauvegardes .avant-fauxraccord)
"""
import json
import os
import re
import shutil
import sys
import time
import unicodedata

BASE = os.path.dirname(os.path.abspath(__file__))
CATALOGUE = os.path.join(BASE, "faux_raccord_catalogue.json")
MASQUER = os.path.join(BASE, "faux_raccord_masquer.txt")
LISTES = os.path.join(BASE, "faux_raccord_listes.txt")
PLAYLIST = "https://www.youtube.com/playlist?list=PLAUaCoiUsxl5dhnCco7joRMFs1ydrqbXN"  # « Tous les FAUX RACCORDS » (chaine AlloCine)
MATIERE = "Faux Raccord"
NIVEAUX = ["6e", "5e", "4e", "3e"]
NOTE = "\u00c9mission d'AlloCin\u00e9 sur les erreurs de tournage. Certains films cit\u00e9s sont d\u00e9conseill\u00e9s aux plus jeunes : \u00e0 regarder avec l'avis du professeur."
MOIS = ["janvier", "f\u00e9vrier", "mars", "avril", "mai", "juin", "juillet", "ao\u00fbt", "septembre", "octobre", "novembre", "d\u00e9cembre"]
MASQUER_INITIAL = """# Episodes a masquer du site : une ligne par episode.
# Ecrivez l'adresse YouTube de l'episode, ou un mot du titre (ex. Saw, Breaking Bad). Les lignes qui commencent par # sont ignorees.
# Apres modification : publiez le site.
"""
LISTES_INITIAL = """# Autres listes de lecture AlloCine a ajouter (une adresse par ligne). La liste « Tous les FAUX RACCORDS » est deja prise en compte.
# Apres modification : py faux_raccord.py --importer, puis publiez le site.
"""


def _n(s):
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _lire_json(chemin, defaut):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return defaut


def _lignes(chemin):
    try:
        with open(chemin, encoding="utf-8-sig") as f:
            return [l.strip() for l in f.read().splitlines() if l.strip() and not l.strip().startswith("#")]
    except OSError:
        return []


def _titre_propre(t):
    t = re.sub(r"\s*[|\-\u2013]\s*Faux Raccords?\s*$", "", t or "", flags=re.I).strip()
    return t or "Faux Raccord"


def _date_fr(iso):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", iso or "")
    return f"{int(m.group(3))}{'er' if m.group(3) == '01' else ''} {MOIS[int(m.group(2)) - 1]} {m.group(1)}" if m else ""


# ------------------------------------------------------------------ importation (a lancer a la main)
def importer(log=print):
    try:
        import yt_dlp
    except ImportError:
        log("yt-dlp n'est pas installe. Lancez d'abord :  py -m pip install yt-dlp   puis recommencez.")
        return False
    cat = _lire_json(CATALOGUE, {"episodes": {}})
    eps = cat.setdefault("episodes", {})
    listes = [PLAYLIST] + [l for l in _lignes(LISTES) if l.startswith("http")]
    ids = []
    flat = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "skip_download": True}
    for url in listes:
        try:
            with yt_dlp.YoutubeDL(flat) as y:
                info = y.extract_info(url, download=False)
        except Exception as ex:
            log(f"Liste illisible : {url} ({ex})")
            continue
        for e in (info or {}).get("entries") or []:
            if e and e.get("id") and e["id"] not in ids:
                ids.append(e["id"])
    log(f"{len(ids)} video(s) dans la ou les listes ; {len([i for i in ids if i in eps])} deja connue(s).")
    nouveaux = [i for i in ids if i not in eps]
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True}
    with yt_dlp.YoutubeDL(opts) as y:
        for k, vid in enumerate(nouveaux, 1):
            try:
                d = y.extract_info("https://www.youtube.com/watch?v=" + vid, download=False) or {}
            except Exception as ex:
                eps[vid] = {"ok": False, "raison": str(ex)[:120]}
                log(f"  [{k}/{len(nouveaux)}] {vid} : illisible")
                continue
            auteur = _n(d.get("channel") or d.get("uploader") or "")
            raison = ""
            if "allocine" not in auteur:
                raison = "autre chaine"
            elif d.get("playable_in_embed") is False:
                raison = "non integrable"
            elif (d.get("age_limit") or 0) >= 18:
                raison = "reserve aux adultes"
            ud = d.get("upload_date") or ""
            eps[vid] = {"ok": not raison, "raison": raison, "titre": d.get("title", ""),
                        "date": f"{ud[:4]}-{ud[4:6]}-{ud[6:8]}" if len(ud) == 8 else "",
                        "duree": int(round((d.get("duration") or 0) / 60.0))}
            log(f"  [{k}/{len(nouveaux)}] {eps[vid].get('titre', vid)[:70]}" + (f"  (ecartee : {raison})" if raison else ""))
            if k % 10 == 0:
                _ecrire(cat)
            time.sleep(0.7)
    cat["ordre"] = ids + [i for i in cat.get("ordre", []) if i not in ids]
    _ecrire(cat)
    bons = sum(1 for e in eps.values() if e.get("ok"))
    log(f"Termine : {bons} episode(s) utilisables dans {os.path.basename(CATALOGUE)}. Publiez le site pour les afficher.")
    return True


def _ecrire(cat):
    with open(CATALOGUE, "w", encoding="utf-8") as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)


# ------------------------------------------------------------------ ajout au site (a chaque publication, sans reseau)
def _masques():
    mots, ids = [], set()
    for l in _lignes(MASQUER):
        m = re.search(r"(?:v=|youtu\.be/|embed/|shorts/)([A-Za-z0-9_-]{11})|^([A-Za-z0-9_-]{11})$", l)
        if m:
            ids.add(m.group(1) or m.group(2))
        else:
            mots.append(_n(l))
    return ids, mots


def entrees(log=print):
    cat = _lire_json(CATALOGUE, {})
    eps = cat.get("episodes", {})
    if not eps:
        log("Faux Raccord : liste vide. Lancez  py faux_raccord.py --importer  (une fois, ~10 minutes), puis publiez.")
        return []
    ordre = {v: i for i, v in enumerate(cat.get("ordre", []))}
    ids_m, mots_m = _masques()
    out = []
    for vid, e in eps.items():
        if not e.get("ok") or vid in ids_m:
            continue
        titre = _titre_propre(e.get("titre"))
        if any(m in _n(titre) for m in mots_m):
            continue
        date = e.get("date", "")
        d = _date_fr(date)
        out.append((date or "0000-00-00", -ordre.get(vid, 10 ** 6), {
            "id": "fauxraccord-" + vid, "titre": titre, "sous_titre": "Faux Raccord", "serie": "Faux Raccord \u00b7 " + d if d else "Faux Raccord",
            "resume": "Michel et Michel traquent les gaffes, les erreurs et les faux raccords : \u00e0 regarder apr\u00e8s le film pour comprendre comment il est fabriqu\u00e9.",
            "duree": max(1, e.get("duree") or 1), "image": f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg",
            "embed": f"https://www.youtube-nocookie.com/embed/{vid}", "source": "AlloCin\u00e9 (YouTube)", "matiere": MATIERE,
            "niveaux": list(NIVEAUX), "type": "\u00c9mission", "note": NOTE, "date": date}))
    out.sort(key=lambda x: (x[0], x[1]), reverse=True)  # plus recent d'abord ; a date egale, ordre de la liste YouTube
    return [x[2] for x in out]


def completer(videos, log=print):
    sortie = videos._lire_json(videos.SORTIE, {})
    liste = [x for x in sortie.get("videos", []) if x.get("matiere") != MATIERE]
    nouvelles = entrees(log)
    liste.extend(nouvelles)
    if MATIERE not in videos.MATIERES:
        videos.MATIERES.append(MATIERE)
    sortie["videos"] = liste
    videos._ecrire_json(videos.SORTIE, sortie)
    log(f"Faux Raccord : {len(nouvelles)} \u00e9pisode(s) ajout\u00e9(s) au Club cin\u00e9.")
    return len(nouvelles)


def installer(app):
    try:
        import videos
    except Exception as ex:
        print(f"Faux Raccord : videos.py introuvable ({ex})")
        return
    if getattr(videos, "_faux_raccord", False):
        return
    orig = videos.mettre_a_jour

    def mettre_a_jour(log=print):
        res = orig(log)
        try:
            completer(videos, log)
        except Exception as ex:
            log(f"Faux Raccord : ajout impossible ({ex})")
        return res

    videos.mettre_a_jour = mettre_a_jour
    videos._faux_raccord = True
    print("Faux Raccord : actif.")


# ------------------------------------------------------------------ branchement
def _modifier(nom, remplacements, deja, suffixe=".avant-fauxraccord"):
    """remplacements : liste de (ancien, nouveau, obligatoire)."""
    f = os.path.join(BASE, nom)
    try:
        with open(f, encoding="utf-8", newline="") as fh:
            brut = fh.read()
    except OSError:
        print(f"ERREUR : {nom} introuvable. Rien n'a ete modifie.")
        return False
    if deja in brut:
        print(f"{nom} : deja a jour.")
        return True
    t = brut.replace("\r\n", "\n")
    for ancien, nouveau, obligatoire in remplacements:
        if t.count(ancien) == 1:
            t = t.replace(ancien, nouveau, 1)
        elif obligatoire:
            print(f"ERREUR : emplacement introuvable dans {nom} ({ancien[:50]}...). Rien n'a ete modifie dans ce fichier.")
            return False
    compile(t, f, "exec")
    shutil.copy2(f, f + suffixe)
    with open(f, "w", encoding="utf-8", newline="") as fh:
        fh.write(t.replace("\n", "\r\n") if "\r\n" in brut else t)
    print(f"OK : {nom} mis a jour (sauvegarde : {nom}{suffixe}).")
    return True


def brancher_site():
    for chemin, texte in ((MASQUER, MASQUER_INITIAL), (LISTES, LISTES_INITIAL)):
        if not os.path.exists(chemin):
            with open(chemin, "w", encoding="utf-8") as f:
                f.write(texte)
    a = _modifier("podcasts_filtre.py", [('"filtre_age")', '"faux_raccord", "filtre_age")', True)], '"faux_raccord"')
    b = _modifier("refonte_accueil.py", [
        ("x.type==='Film'||x.matiere==='Blow Up'}", "x.type==='Film'||x.matiere==='Blow Up'||x.matiere==='Faux Raccord'}", True),
        ("x.matiere!=='Blow Up'&&x.matiere!=='Musique'}", "x.matiere!=='Blow Up'&&x.matiere!=='Musique'&&x.matiere!=='Faux Raccord'}", True),
        ("if(RF.mode==='club')doc.style.display='none';else row.style.display='none';",
         "if(RF.mode==='club')doc.textContent='Faux Raccord';else row.style.display='none';", True),
        (r"Films d\u2019ARTE et \u00e9mission Blow Up", r"Films d\u2019ARTE, \u00e9missions Blow Up et Faux Raccord", False),
        (r"t:'Films et \u00e9mission Blow Up'", r"t:'Films, Blow Up et Faux Raccord'", False)], "Faux Raccord")
    return a and b


if __name__ == "__main__":
    if "--importer" in sys.argv:
        importer()
        input("Appuyez sur Entree pour fermer...")
    elif brancher_site():
        print("Etape suivante : py -m pip install yt-dlp   (une seule fois), puis   py faux_raccord.py --importer   puis publiez le site.")
