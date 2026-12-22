"""Films ARTE adaptés aux classes : complète videos.py sans le modifier.
videos.py ne garde que les films dont le titre figure dans sa liste FILMS (titres de classiques rarement en ligne) : d'où « 0 film ».
Ce module ajoute, après chaque mise à jour, les films ARTE disponibles dont le résumé correspond à un thème scolaire
(animation, conte, grands auteurs, histoire, aventure) et écarte ceux au contenu adulte. Aucun appel hors ARTE.
Les films retenus portent la mention « sélection automatique » : à vérifier avant de les proposer à une classe.
France Télévisions : référencement automatique interdit par ses conditions d'utilisation, donc non fait ici (voir videos_perso.json).
Pour désactiver : retirez "films_plus" de la liste dans podcasts_filtre.py."""
import unicodedata

PAGES = ["/fr/videos/cinema/films/", "/fr/videos/cinema/", "/fr/videos/histoire/", "/fr/videos/cinema/courts-metrages/"]
MAX_APPELS = 80
EXCLUS = ("erotique", "sexuel", "sexualit", "viol ", "meurtre", "inceste", "avort", "prostitu", "drogue", "daech", "terroris",
          "pornograph", "gore", "tueur", "serial")
REGLES = [
    (("animation", "conte", "fable", "jeunesse", "dessin anime"), ["6e", "5e"], "Français et littérature"),
    (("moliere", "victor hugo", "zola", "balzac", "maupassant", "flaubert", "stevenson", "jules verne", "dumas", "homere",
      "shakespeare", "rostand", "la fontaine", "perrault"), ["4e", "3e"], "Français et littérature"),
    (("guerre mondiale", "grande guerre", "resistance", "occupation", "colonial", "esclavage", "revolution", "moyen age",
      "antiquite", "deportation", "vichy", "algerie", "1789", "empire romain"), ["4e", "3e"], "Histoire"),
    (("aventure", "exploration", "expedition"), ["5e", "4e"], "Français et littérature"),
    (("manga",), ["4e", "3e"], "Français et littérature"),
]


def _n(s):
    s = unicodedata.normalize("NFD", (s or "").replace("’", "'").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def classer(v):
    """Renvoie (niveaux, thème, mot-clé) si le film convient, sinon None."""
    if v.get("duree", 0) < 60:
        return None
    t = _n(v.get("titre", "") + " " + v.get("resume", "") + " " + v.get("sous_titre", ""))
    if any(x in t for x in EXCLUS):
        return None
    for mots, niv, theme in REGLES:
        for m in mots:
            if m in t:
                return niv, theme, m
    return None


def completer(videos, log=print):
    """Ajoute les films adaptés à la sortie de videos.py (static/videos.json)."""
    cache = videos._lire_json(videos.CACHE, {})
    sortie = videos._lire_json(videos.SORTIE, {})
    liste = sortie.get("videos", [])
    deja = {x.get("id") for x in liste}
    compteur, ajoutes, erreurs = [0], 0, []
    for page in PAGES:
        try:
            ids = videos.ids_dans_page(videos._get(videos.ARTE + page))
        except Exception as ex:
            erreurs.append(f"Films ({page}) : page illisible ({ex})")
            continue
        for pid in ids:
            if pid in deja or compteur[0] >= MAX_APPELS:
                continue
            v = videos._config_cache(pid, cache, compteur)
            if not v:
                continue
            c = classer(v)
            if not c:
                continue
            niv, theme, mot = c
            deja.add(pid)
            ajoutes += 1
            liste.append({**v, "source": "ARTE", "matiere": "Films", "niveaux": niv, "type": "Film", "serie": theme,
                          "note": f"Sélection automatique (thème : {mot}). À vérifier avant de le proposer à une classe."})
    if ajoutes:
        ordre = {m: i for i, m in enumerate(videos.MATIERES)}
        liste.sort(key=lambda x: ordre.get(x.get("matiere"), 99))
        sortie["videos"] = liste
        sortie["erreurs"] = list(sortie.get("erreurs", [])) + erreurs
        videos._ecrire_json(videos.CACHE, cache)
        videos._ecrire_json(videos.SORTIE, sortie)
    log(f"Films : {ajoutes} film(s) ajouté(s) en plus de la liste de videos.py.")
    return ajoutes


def installer(app):
    try:
        import videos
    except Exception as ex:
        print(f"Films : videos.py introuvable ({ex})")
        return
    if getattr(videos, "_films_plus", False):
        return
    orig = videos.mettre_a_jour

    def mettre_a_jour(log=print):
        res = orig(log)
        try:
            completer(videos, log)
        except Exception as ex:
            log(f"Films : ajout impossible ({ex})")
        return res

    videos.mettre_a_jour = mettre_a_jour
    videos._films_plus = True
    print("Films : sélection élargie active (première mise à jour dans la minute qui suit le démarrage).")
