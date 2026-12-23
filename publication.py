# Publication par classe et par seance.
# L'etat (sequences et seances visibles pour chaque classe) est dans publication_etat.json,
# au meme format que suivi_seances.json du site. Le workflow le fusionne avec la version
# d'OneDrive, valide eventuellement une seance, puis l'ecrit dans le projet avant l'export.
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
ETAT = os.path.join(ICI, 'publication_etat.json')
VIDE = {'sequences_publiees': [], 'seances_publiees': [], 'derniere_seance': None}


def lire(chemin):
    try:
        with open(chemin, encoding='utf-8-sig') as f:
            return json.load(f)
    except Exception:
        return None


def ecrire(chemin, etat):
    with open(chemin, 'w', encoding='utf-8') as f:
        json.dump(etat, f, ensure_ascii=False, indent=2, sort_keys=True)


def fusion(a, b):
    out = json.loads(json.dumps(a))
    for classe, s in b.items():
        c = out.setdefault(classe, json.loads(json.dumps(VIDE)))
        c['sequences_publiees'] = sorted(set(c.get('sequences_publiees', [])) | set(s.get('sequences_publiees', [])))
        for e in s.get('seances_publiees', []):
            if e not in c['seances_publiees']:
                c['seances_publiees'].append(e)
        if not c.get('derniere_seance'):
            c['derniere_seance'] = s.get('derniere_seance')
    return out


def valider(etat, classe, seq, seance):
    c = etat.setdefault(classe, json.loads(json.dumps(VIDE)))
    seq = int(seq)
    if seance.strip() == '*':
        if seq not in c['sequences_publiees']:
            c['sequences_publiees'] = sorted(c['sequences_publiees'] + [seq])
        print('Valide : %s, sequence %d entiere' % (classe, seq))
        return
    e = {'sequence': seq, 'seance': int(seance)}
    if e not in c['seances_publiees']:
        c['seances_publiees'].append(e)
    c['derniere_seance'] = e
    print('Valide : %s, sequence %d, seance %s' % (classe, seq, seance))


def appliquer(suivi_projet, ordre):
    depot = lire(ETAT) or {}
    onedrive = lire(suivi_projet) or {}
    etat = fusion(depot, onedrive)
    p = ordre.split('|') if ordre else []
    if len(p) == 3:
        valider(etat, p[0].strip().upper(), p[1], p[2])
    elif ordre:
        print('Ordre ignore (format classe|sequence|seance attendu) : %s' % ordre)
    ecrire(ETAT, etat)
    ecrire(suivi_projet, etat)
    print('Etat de publication ecrit pour : %s' % ', '.join(sorted(etat)))


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == 'appliquer':
        appliquer(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else '')
    else:
        print('usage : appliquer <suivi_seances.json du projet> [classe|sequence|seance]')
