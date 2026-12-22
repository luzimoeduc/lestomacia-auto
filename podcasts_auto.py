"""Publication automatique des podcasts : supprime l'étape de validation, sans modifier podcasts.py.
podcasts.py cherche chaque semaine de nouveaux podcasts jeunesse sur Radio France mais les range dans podcasts_a_valider.json.
Ce module les ajoute lui-même au catalogue (donc au site) dès qu'ils sont repérés, après un tri :
- sont écartés les contenus pour tout-petits, pour parents ou faits pour d'autres usages (doudou, bébés, histoires du soir, famille…) ;
- sont gardés ceux dont l'adresse correspond à un thème scolaire (histoire, contes, classiques, sciences, actualité, médias…).
Les titres et résumés sont lus sur la page Radio France (mémorisés dans podcasts_auto.json).
Un podcast publié par erreur se masque avec l'ordre « masque le podcast … » ; pour désactiver : retirez "podcasts_auto" de podcasts_filtre.py."""
import os
import re

MAX_AUTO = 80
MAX_LECTURES = 20
CHAINES = {"franceculture": "France Culture", "franceinter": "France Inter", "franceinfo": "franceinfo",
           "francemusique": "France Musique", "mouv": "Mouv'", "fip": "FIP", "ici": "ICI"}
EXCLUS = ("doudou", "bebe", "tout-petit", "dormir", "toudou", "cache-cache", "chuchote", "crados", "mini-vulgaire", "parent",
          "famille", "in-utero", "naissance", "enfants-a-table", "education-positive", "caroline-goldman", "cles-de-l-enfance",
          "petit-oli", "-oli", "une-histoire-et-oli", "discomobile", "camping", "frissons", "crime", "tueur", "sexe", "amour")
THEMES = [
    ("Histoire", ("histoire", "odyssees", "tina", "ils-l-ont-vecu", "liberation", "infox", "guerre", "saga", "etats-unis",
                  "amerique", "sacagawea", "president", "mozart", "josephine-baker", "edith-piaf", "nina-simone")),
    ("Français et littérature", ("conte", "fable", "tintin", "malheurs", "boutons", "mowgli", "sindbad", "1001", "scheherazade",
                                 "dumas", "litterature", "lecture", "petit-prince", "verne", "journal-intime", "poesie", "ulysse",
                                 "chat-botte", "poucet", "chaperon", "andersen", "reine-des-neiges", "sirene", "merlin",
                                 "riquet", "kitsune", "belle-belle", "caillou", "petit-nicolas", "ados", "george-sand")),
    ("Géographie et environnement", ("planete", "espace", "univers", "mars", "lune", "vigies", "zoo", "evolution", "vivant",
                                     "empreinte", "ciel", "pesquet", "soleil", "chloe", "museum", "jane-goodall", "maths")),
    ("EMC et actualité", ("junior", "ukraine", "vrai-du-faux", "ca-dit-quoi", "geste-et-la-regle", "ma-parole", "cerveau",
                          "internet", "culture-internet", "scoop", "etre-et-savoir")),
]
JEUNES = ("conte", "fable", "tina", "odyssees", "tintin", "mowgli", "sindbad", "poucet", "chaperon", "andersen", "sirene",
          "chat-botte", "caillou", "petit-nicolas", "malheurs", "boutons", "kitsune", "riquet")


def _slug(url):
    return url.rstrip("/").rsplit("/", 1)[-1]


def _classer(url):
    s = _slug(url)
    if any(x in s for x in EXCLUS):
        return None
    for matiere, mots in THEMES:
        if any(m in s for m in mots):
            niv = ["6e", "5e"] if any(j in s for j in JEUNES) else (["4e", "3e"] if matiere == "Histoire" else ["6e", "5e", "4e", "3e"])
            return matiere, niv
    return None


def _titre_slug(url):
    t = re.sub(r"^(serie|selection)-", "", _slug(url))
    t = re.sub(r"(?<![a-z])([dlnsjcm])-(?=[aeiouyh])", r"\1'", t)
    return t.replace("-", " ").capitalize()


def entrees(pod, log=print):
    """Transforme les propositions en émissions du catalogue."""
    etat = pod._lire_json(pod.A_VALIDER, {})
    props = list((etat.get("propositions") or {}).keys())
    chemin = os.path.join(pod.BASE, "podcasts_auto.json")
    infos = pod._lire_json(chemin, {})
    lectures, sorties = 0, []
    for url in props:
        if len(sorties) >= MAX_AUTO:
            break
        c = _classer(url)
        if not c or re.search(r"-\d{5,}$", url):
            continue
        matiere, niv = c
        info = infos.get(url)
        if info is None and lectures < MAX_LECTURES:
            lectures += 1
            info = {}
            try:
                h = pod._get(url)
                t = pod._meta(h, "og:title") or ""
                t = re.split(r"\s+[|]\s+|\s+-\s+(?:France|franceinfo|Mouv|FIP|ICI)", t)[0].strip()
                info = {"titre": t, "description": (pod._meta(h, "og:description") or "")[:300]}
            except Exception:
                info = None
            if info is not None:
                infos[url] = info
        info = info or {}
        pos = url.split("/")
        sorties.append({"id": "auto-" + _slug(url)[:60], "titre": info.get("titre") or _titre_slug(url),
                        "chaine": CHAINES.get(pos[3] if len(pos) > 3 else "", "Radio France"),
                        "age": "", "matiere": matiere, "niveaux": niv, "page": url,
                        "description": info.get("description") or "Podcast Radio France ajouté automatiquement."})
    if lectures:
        pod._ecrire_json(chemin, infos)
    return sorties


def installer(app):
    try:
        import podcasts
    except Exception as ex:
        print(f"Podcasts : podcasts.py introuvable ({ex})")
        return
    if getattr(podcasts, "_auto", False):
        return
    orig = podcasts.catalogue

    def catalogue():
        base = orig()
        try:
            connus = {e["page"] for e in base}
            base = base + [e for e in entrees(podcasts) if e["page"] not in connus]
        except Exception as ex:
            print(f"Podcasts : ajout automatique impossible ({ex})")
        return base

    podcasts.catalogue = catalogue
    podcasts._auto = True
    print("Podcasts : publication automatique active (plus de validation).")
