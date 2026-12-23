"""Robot LestomacIA : met a jour podcasts, videos et « Quoi de neuf ? » sur GitHub, meme PC eteint."""
import datetime
import importlib
import json
import os
import re
import runpy
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE)
sys.path.insert(0, BASE)
os.makedirs("static", exist_ok=True)

RETIRES = {"histoires-merveilleuses"}
CLE_TITRE = ("titre", "title", "nom", "name")
CLE_IDENT = ("id", "url", "audio", "mp3", "embed", "page")
CLE_DATE = ("date", "pubdate", "published", "publie", "pub", "created", "date_pub", "timestamp", "ts", "_ts")
PAGES = {"videos": "/#videos", "podcasts": "/#podcast"}


def lire(chemin, defaut=None):
    try:
        with open(chemin, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return {} if defaut is None else defaut


def ecrire(chemin, data, indent=None):
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=indent)


def aujourdhui():
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo("Europe/Paris")).date().isoformat()
    except Exception:
        return datetime.date.today().isoformat()


def txt(v):
    return v.strip() if isinstance(v, str) else ""


def feuilles(data, sortie):
    if isinstance(data, list):
        for x in data:
            feuilles(x, sortie)
    elif isinstance(data, dict):
        avant = len(sortie)
        for v in data.values():
            if isinstance(v, (list, dict)):
                feuilles(v, sortie)
        if len(sortie) == avant:
            minus = {str(k).lower(): v for k, v in data.items()}
            titre = next((txt(minus[k]) for k in CLE_TITRE if txt(minus.get(k))), "")
            lien = next((minus[k] for k in ("audio", "mp3", "url", "enclosure", "lien", "href", "page", "embed", "src", "id") if minus.get(k)), None)
            if titre and lien:
                sortie.append(data)
    return sortie


def vraie_date(d):
    for cle in d:
        if str(cle).lower() in CLE_DATE:
            v = d[cle]
            if isinstance(v, (int, float)) and v > 1e9:
                try:
                    return datetime.date.fromtimestamp(v / 1000 if v > 1e11 else v).isoformat()
                except Exception:
                    continue
            if isinstance(v, str):
                m = re.match(r"(\d{4})-(\d{2})-(\d{2})", v)
                if m:
                    return m.group(0)
    return None


def titre_url(d):
    minus = {str(k).lower(): v for k, v in d.items()}
    titre = next((txt(minus[k]) for k in CLE_TITRE if txt(minus.get(k))), "")
    sous = txt(minus.get("sous_titre") or minus.get("soustitre") or "")
    if sous and sous.lower() not in titre.lower():
        titre = f"{titre} \u2014 {sous}"
    lien = ""
    for k in ("page", "url", "lien", "href"):
        v = minus.get(k)
        if isinstance(v, str) and v.startswith("/"):
            lien = v
            break
    ident = str(next((minus[k] for k in CLE_IDENT if minus.get(k)), titre))
    media, genre = "", ""
    emb = minus.get("embed")
    aud = minus.get("audio")
    if isinstance(emb, str) and emb.startswith("https://"):
        media, genre = emb, "video"
    elif isinstance(aud, str) and aud.startswith("http"):
        media, genre = aud, "audio"
    ext = next((minus[k] for k in ("page", "url", "lien", "href") if isinstance(minus.get(k), str) and minus[k].startswith("http")), "")
    return titre, lien, ident, media, genre, ext


def nouveautes():
    journal = lire("nouveautes_cache.json")
    today = aujourdhui()
    sortie = {"genere": today}
    for rub, fichier in (("videos", "videos.json"), ("podcasts", "podcasts.json")):
        out = []
        for i, d in enumerate(feuilles(lire(os.path.join("static", fichier)), [])):
            titre, lien, ident, media, genre, ext = titre_url(d)
            if titre.lower().startswith("\u00e9couter les derniers"):
                continue
            cle = f"{rub}|{ident}"
            if cle not in journal:
                journal[cle] = today
            it = {"t": titre, "d": vraie_date(d) or journal[cle], "i": i}
            if genre == "video":
                it["e"] = media
                it["v"] = 1
            elif genre == "audio":
                it["a"] = media
            if lien:
                it["u"] = lien
            if ext:
                it["x"] = ext
            if not any(k in it for k in ("e", "a", "u", "x")):
                it["u"] = PAGES[rub]
            out.append(it)
        out.sort(key=lambda x: (x["d"], -x["i"]), reverse=True)
        sortie[rub] = [{k: v for k, v in x.items() if k != "i"} for x in out[:8]]
    ecrire("nouveautes_cache.json", journal)
    ecrire(os.path.join("static", "nouveautes_auto.json"), sortie, indent=1)
    print(f"Robot : nouveautes ({len(sortie['videos'])} videos, {len(sortie['podcasts'])} podcasts)")


from flask import Flask

app = Flask("robot")
for nom in ("films_plus", "podcasts_auto", "musique_culture", "faux_raccord", "filtre_age"):
    try:
        importlib.import_module(nom).installer(app)
    except Exception as ex:
        print(f"Robot : {nom} non installe ({ex})")

import videos

videos.mettre_a_jour(print)
nb_videos = len(lire(os.path.join("static", "videos.json")).get("videos", []))
print(f"Robot : {nb_videos} videos")
if nb_videos == 0:
    sys.exit("Robot : aucune video, rien n'est enregistre.")

for _ in range(3):
    try:
        runpy.run_module("podcasts_lecteur", run_name="__main__")
    except SystemExit:
        pass

chemin = os.path.join("static", "podcasts.json")
donnees = lire(chemin)
emissions = donnees.get("emissions", [])
if not emissions:
    sys.exit("Robot : aucun podcast, rien n'est enregistre.")
donnees["emissions"] = [e for e in emissions if e.get("id") not in RETIRES]
ecrire(chemin, donnees, indent=1)
print(f"Robot : {len(donnees['emissions'])} emissions de podcasts")

nouveautes()
