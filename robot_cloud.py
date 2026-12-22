"""Robot LestomacIA : met a jour podcasts et videos sur GitHub, meme PC eteint."""
import importlib
import json
import os
import runpy
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE)
sys.path.insert(0, BASE)
os.makedirs("static", exist_ok=True)

RETIRES = {"histoires-merveilleuses"}


def lire(chemin):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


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
with open(chemin, "w", encoding="utf-8") as f:
    json.dump(donnees, f, ensure_ascii=False, indent=1)
print(f"Robot : {len(donnees['emissions'])} emissions de podcasts")
