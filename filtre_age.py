"""Filtre d'âge : empêche la publication automatique de contenus qui ne conviennent pas à des collégiens.
Il agit en dernier, après films_plus.py, musique_culture.py et podcasts_auto.py, sur ce que ces modules ont choisi seuls :
- tout contenu automatique dont le titre ou le résumé évoque la sexualité, l'érotisme, la violence extrême, la drogue, le suicide,
  le terrorisme, etc. (ou qui porte une mention « moins de 12/16/18 ans ») est retiré ;
- un film choisi automatiquement n'est gardé que s'il relève de l'animation, du conte, de la jeunesse, du manga ou d'un grand auteur ;
- vous pouvez toujours autoriser un film précis en écrivant son titre (une ligne par titre) dans films_autorises.txt.
Les contenus que vous avez choisis vous-même (listes de videos.py et de podcasts.py, videos_perso.json) ne sont jamais touchés.
Le filtre n'est pas infaillible : il lit des résumés, pas les vidéos. Pour désactiver : retirez "filtre_age" de podcasts_filtre.py."""
import os
import re
import unicodedata

ADULTE = re.compile(
    r"\b(sade|empire des sens|erotiqu\w*|erotis\w*|sensuel\w*|sexe|sexes|sexuel\w*|sexualit\w*|sex|porno\w*|pornograph\w*|prostitu\w*|"
    r"viol|viols|viole|violee|inceste\w*|incestueu\w*|pedophil\w*|pedocrimin\w*|adultere\w*|amants?|libertin\w*|orgie\w*|charnel\w*|"
    r"nudite|nu integral|sado\w*|sadique\w*|sadisme|masochi\w*|torture\w*|tortionnaire\w*|meurtre\w*|assassin\w*|tueur\w*|"
    r"serial killer|gore|horreur|epouvante|drogue\w*|heroine|cocaine|overdose|suicid\w*|daech|terroris\w*|jihad\w*|genocide\w*|"
    r"trafic d'etres humains|escort\w*|stripteas\w*)\b"
    r"|(?:interdit|deconseille)\w* aux moins de 1[0-8]|(?<![\w])-\s?1[2-8](?!\d)")
POSITIF = re.compile(r"\b(animation|dessin anime|contes?|fables?|jeunesse|manga|moliere|victor hugo|jules verne|stevenson|perrault|"
                     r"la fontaine|rostand|dumas|homere|shakespeare)\b")


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "").replace("’", "'").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def adulte(texte):
    return bool(ADULTE.search(norm(texte)))


def _texte(v):
    return " ".join(str(v.get(k, "")) for k in ("titre", "sous_titre", "resume", "serie"))


def _auto(v):
    return str(v.get("note", "")).startswith("Sélection automatique")


def _autorises(base):
    try:
        with open(os.path.join(base, "films_autorises.txt"), encoding="utf-8-sig") as f:
            return [norm(l).strip() for l in f if l.strip() and not l.lstrip().startswith("#")]
    except Exception:
        return []


def nettoyer(videos, log=print):
    autorises = _autorises(videos.BASE)
    sortie = videos._lire_json(videos.SORTIE, {})
    avant = sortie.get("videos", [])
    gardes = []
    for v in avant:
        if _auto(v) and not any(a and a in norm(v.get("titre", "")) for a in autorises):
            t = norm(_texte(v))
            if ADULTE.search(t) or (v.get("type") == "Film" and not POSITIF.search(t)):
                continue
        gardes.append(v)
    chemin = os.path.join(videos.BASE, "static", "culture.json")
    cul = videos._lire_json(chemin, {})
    cul_avant = cul.get("videos", [])
    cul_gardes = [v for v in cul_avant if not ADULTE.search(norm(_texte(v)))]
    if len(gardes) != len(avant):
        sortie["videos"] = gardes
        videos._ecrire_json(videos.SORTIE, sortie)
    if len(cul_gardes) != len(cul_avant):
        cul["videos"] = cul_gardes
        videos._ecrire_json(chemin, cul)
    n = len(avant) - len(gardes) + len(cul_avant) - len(cul_gardes)
    if n:
        log(f"Filtre d'âge : {n} vidéo(s) retirée(s) de la sélection automatique.")
    return n


def installer(app):
    try:
        import videos
        if not getattr(videos, "_filtre_age", False):
            orig = videos.mettre_a_jour

            def mettre_a_jour(log=print):
                res = orig(log)
                try:
                    nettoyer(videos, log)
                except Exception as ex:
                    log(f"Filtre d'âge : nettoyage impossible ({ex})")
                return res

            videos.mettre_a_jour = mettre_a_jour
            videos._filtre_age = True
    except Exception as ex:
        print(f"Filtre d'âge : videos.py introuvable ({ex})")
    try:
        import podcasts
        if not getattr(podcasts, "_filtre_age", False):
            orig_cat = podcasts.catalogue

            def catalogue():
                return [e for e in orig_cat()
                        if not (str(e.get("id", "")).startswith("auto-") and adulte(str(e.get("titre", "")) + " " + str(e.get("description", ""))))]

            podcasts.catalogue = catalogue
            podcasts._filtre_age = True
    except Exception as ex:
        print(f"Filtre d'âge : podcasts.py introuvable ({ex})")
    print("Filtre d'âge actif : la sélection automatique écarte les contenus pour adultes.")
