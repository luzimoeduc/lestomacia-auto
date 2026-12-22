"""Lecteur intégré pour les podcasts : complète static/podcasts.json avec un fichier audio (flux RSS Radio France)
ou, à défaut, le lecteur officiel Radio France, pour que le site puisse lire chaque épisode sans redirection.
S'utilise avec podcasts.py : podcasts_lecteur.demarrer() remplace podcasts.demarrer()."""
import os
import re
import threading
import time
import xml.etree.ElementTree as ET

import podcasts as P

CACHE_L = os.path.join(P.BASE, "podcasts_lecteur_cache.json")
RSS_CONNUS = {
    "cours-histoire": "https://radiofrance-podcast.net/podcast09/podcast_c951e8a9-6121-4400-a3ef-5f9c958d36c3.xml",
    "odyssees": "https://radiofrance-podcast.net/podcast09/podcast_c361798b-d6e3-4282-ba0a-ebb051b9e424.xml",
    "odyssees-ww2": "https://radiofrance-podcast.net/podcast09/podcast_c361798b-d6e3-4282-ba0a-ebb051b9e424.xml",
    "odyssees-versailles": "https://radiofrance-podcast.net/podcast09/podcast_c361798b-d6e3-4282-ba0a-ebb051b9e424.xml",
    "iliade-odyssee": "https://radiofrance-podcast.net/podcast09/podcast_c361798b-d6e3-4282-ba0a-ebb051b9e424.xml",
    "odyssees-verne": "https://radiofrance-podcast.net/podcast09/podcast_c361798b-d6e3-4282-ba0a-ebb051b9e424.xml",
}
EMBEDS = {
    "franceinter": "https://www.franceinter.fr/embed/player/aod/",
    "franceculture": "https://www.franceculture.fr/embed/player/aod/",
    "franceinfo": "https://www.franceinfo.fr/embed/player/aod/",
    "francemusique": "https://www.francemusique.fr/embed/player/aod/",
}
MAX_PAGES = 30


def _sans(u):
    return (u or "").split("?")[0].strip().rstrip("/")


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").replace("’", "'").lower()).strip()


def _flux_rss(page_html):
    m = re.search(r"https?://radiofrance-podcast\.net/podcast09/podcast_[0-9a-f\-]{36}\.xml", page_html)
    return m.group(0).replace("http://", "https://") if m else ""


def _duree_min(txt):
    """Durée « HH:MM:SS », « MM:SS » ou en secondes (balise itunes:duration) -> « N min » (vide si inconnue)."""
    try:
        parts = [int(x) for x in (txt or "").strip().split(":") if x != ""]
    except ValueError:
        return ""
    if not parts:
        return ""
    sec = parts[0] if len(parts) == 1 else sum(v * 60 ** i for i, v in enumerate(reversed(parts[-3:])))
    return f"{max(1, round(sec / 60))} min" if sec > 0 else ""


def _lire_rss(url):
    racine = ET.fromstring(P._get(url).encode("utf-8"))
    par_lien, par_titre = {}, {}
    for it in racine.iter("item"):
        enc = it.find("enclosure")
        info = {"audio": (enc.get("url") if enc is not None else "") or "", "guid": (it.findtext("guid") or "").strip(),
                "duree": _duree_min(it.findtext("{http://www.itunes.com/dtds/podcast-1.0.dtd}duration"))}
        if _sans(it.findtext("link")):
            par_lien[_sans(it.findtext("link"))] = info
        if _norm(it.findtext("title")):
            par_titre[_norm(it.findtext("title"))] = info
    return par_lien, par_titre


def _embed_depuis_guid(url_episode, guid):
    if not re.fullmatch(r"[0-9a-f\-]{36}", guid or ""):
        return ""
    parties = url_episode.split("/")
    return EMBEDS.get(parties[3], "") + guid if len(parties) > 3 and parties[3] in EMBEDS else ""


def enrichir(log=print):
    donnees = P._lire_json(P.SORTIE, {})
    if not donnees.get("emissions"):
        return
    cache = P._lire_json(CACHE_L, {})
    flux = cache.setdefault("_flux", {})
    rss_cache, pages = {}, 0
    for e in donnees["emissions"]:
        url_rss = RSS_CONNUS.get(e["id"]) or flux.get(e["id"], "")
        if not url_rss and e["id"] not in flux:
            try:
                flux[e["id"]] = url_rss = _flux_rss(P._get(e["page"]))
            except Exception:
                pass
        rss_lien, rss_titre = {}, {}
        if url_rss:
            try:
                if url_rss not in rss_cache:
                    rss_cache[url_rss] = _lire_rss(url_rss)
                rss_lien, rss_titre = rss_cache[url_rss]
            except Exception as ex:
                log(f"Lecteur : flux RSS illisible pour {e['titre']} ({ex})")
        for ep in e["episodes"]:
            if not ep.get("duree"):
                info_d = rss_lien.get(_sans(ep["url"])) or rss_titre.get(_norm(ep["titre"]))
                if info_d and info_d.get("duree"):
                    ep["duree"] = info_d["duree"]
            if ep.get("audio") or ep.get("embed") or _sans(ep["url"]) == _sans(e["page"]):
                continue
            c = cache.get(ep["url"])
            if not c:
                c = {"audio": "", "embed": ""}
                info = rss_lien.get(_sans(ep["url"])) or rss_titre.get(_norm(ep["titre"]))
                if info:
                    c["audio"] = info["audio"]
                    c["embed"] = _embed_depuis_guid(ep["url"], info["guid"])
                if not c["audio"] and not c["embed"] and pages < MAX_PAGES:
                    pages += 1
                    time.sleep(0.4)
                    try:
                        h = P._get(ep["url"])
                        c["embed"] = P._chercher(r'(https://www\.[a-z]+\.fr/(?:[a-z]+/)?embed/player/aod/[0-9a-f\-]{36})', h)
                        c["audio"] = P._chercher(r'(https://[^"\'\s<>\\]+?\.mp3[^"\'\s<>\\]*)', h)
                    except Exception:
                        pass
                if c["audio"] or c["embed"]:
                    cache[ep["url"]] = c
            ep["audio"] = ep.get("audio") or c.get("audio", "")
            ep["embed"] = ep.get("embed") or c.get("embed", "")
    total = sum(len(e["episodes"]) for e in donnees["emissions"])
    avec = sum(1 for e in donnees["emissions"] for x in e["episodes"] if x.get("audio") or x.get("embed"))
    sans = [f"{e['titre']} : {x['titre'][:50]}" for e in donnees["emissions"] for x in e["episodes"]
            if not x.get("audio") and not x.get("embed") and _sans(x["url"]) != _sans(e["page"])]
    donnees["lecteur"] = {"avec": avec, "total": total}
    P._ecrire_json(P.SORTIE, donnees)
    P._ecrire_json(CACHE_L, cache)
    log(f"Lecteur intégré : {avec} épisode(s) sur {total} peuvent être écoutés dans le site.")
    for s in sans[:15]:
        log("  - sans lecteur : " + s)


_fil = None


def demarrer(log=print):
    global _fil
    if _fil is not None and _fil.is_alive():
        return

    def boucle():
        time.sleep(20)
        while True:
            try:
                P.mettre_a_jour(log)
                enrichir(log)
            except Exception as ex:
                log(f"Podcasts : mise à jour impossible ({ex})")
            try:
                P.veille(log)
            except Exception:
                pass
            time.sleep(P.INTERVALLE)

    _fil = threading.Thread(target=boucle, daemon=True, name="podcasts")
    _fil.start()


if __name__ == "__main__":
    P.mettre_a_jour(print)
    enrichir(print)
    P.veille(print)
