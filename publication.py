# Publication par seance : l'etat est dans publication_etat.json ;
# les seances non validees sont masquees via masques.txt (mecanisme existant du site).
import json
import os
import re
import sys
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
ETAT = os.path.join(ICI, 'publication_etat.json')
CATALOGUE = os.path.join(ICI, 'static', 'catalogue_cours.json')
SEANCE = re.compile(r'^s[ée]ance\s*0*(\d+)', re.I)
EXT = {'.pdf', '.docx', '.doc', '.pptx', '.ppt', '.odt', '.odp', '.xlsx', '.txt', '.mp4', '.mp3'}
NIVEAUX = {'3e': '3e/3e 2026-2027', '4e': '4e/4e 2026-2027', '6e': '6e/6e 2026-2027'}


def sa(t):
    t = unicodedata.normalize('NFD', str(t).lower())
    return ''.join(c for c in t if unicodedata.category(c) != 'Mn')


def groupe(parts):
    for p in parts:
        m = SEANCE.match(p)
        if m:
            return 'S' + m.group(1)
    return 'G'


def cle(rel):
    parts = rel.split('/')
    return parts[0] + '|' + groupe(parts[1:])


def lire_etat():
    if not os.path.exists(ETAT):
        return None
    with open(ETAT, encoding='utf-8') as f:
        return json.load(f)


def ecrire_etat(e):
    with open(ETAT, 'w', encoding='utf-8') as f:
        json.dump(e, f, ensure_ascii=False, indent=1, sort_keys=True)


def depuis_chemins(chemins):
    return {'publie': {n: sorted({cle(r) for r in L}) for n, L in chemins.items()}}


def chemins_catalogue():
    with open(CATALOGUE, encoding='utf-8') as f:
        cat = json.load(f)
    out = {}
    for niv, seqs in cat['niveaux'].items():
        for s in seqs:
            if s['nom'].startswith('(a la racine)'):
                continue
            for fic in s['fichiers']:
                out.setdefault(niv, []).append(s['nom'] + '/' + fic['n'])
    return out


def chemins_dossier(racine):
    out = {}
    for niv, rel in NIVEAUX.items():
        base = os.path.join(racine, rel)
        for dp, dn, fn in os.walk(base):
            dn[:] = [d for d in dn if sa(d) not in ('prive', 'anciens cours') and not d.startswith(('.', '~'))]
            for f in fn:
                if f.startswith(('.', '~')) or os.path.splitext(f)[1].lower() not in EXT:
                    continue
                r = os.path.relpath(os.path.join(dp, f), base).replace(os.sep, '/')
                if '/' in r:
                    out.setdefault(niv, []).append(r)
    return out


def baseline():
    if lire_etat() is not None:
        print('Etat de publication deja present : rien a faire.')
        return
    ecrire_etat(depuis_chemins(chemins_catalogue()))
    print('Etat initial cree : tout ce qui existe est considere comme publie.')


def appliquer(racine, masques, valider):
    chemins = chemins_dossier(racine)
    etat = lire_etat()
    if etat is None:
        etat = depuis_chemins(chemins)
    parts = valider.split('|', 2) if valider else []
    if len(parts) == 3:
        niv, seq, grp = parts
        pub = set(etat['publie'].get(niv, []))
        if grp == '*':
            pub |= {cle(r) for r in chemins.get(niv, []) if r.split('/')[0] == seq}
        else:
            pub.add(seq + '|' + grp)
        etat['publie'][niv] = sorted(pub)
        print('Valide : %s / %s / %s' % (niv, seq, grp))
    ecrire_etat(etat)
    lignes = set()
    for niv, liste in chemins.items():
        pub = set(etat['publie'].get(niv, []))
        lignes |= {r for r in liste if cle(r) not in pub}
    ancien = ''
    if os.path.exists(masques):
        with open(masques, encoding='utf-8-sig') as f:
            ancien = f.read()
    with open(masques, 'w', encoding='utf-8') as f:
        if ancien.strip():
            f.write(ancien.rstrip('\n') + '\n')
        f.write(''.join('document: %s\n' % r for r in sorted(lignes)))
    print('Fichiers masques (seances non validees) : %d' % len(lignes))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'baseline':
        baseline()
    elif cmd == 'appliquer' and len(sys.argv) > 3:
        appliquer(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else '')
    else:
        print('usage : baseline | appliquer <dossier cours> <masques.txt> [niveau|sequence|groupe]')
