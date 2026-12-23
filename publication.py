# Publication par classe et par seance, et vie de classe.
# Etat des cours : publication_etat.json (meme format que suivi_seances.json du site).
# Etat de la vie de classe : vdc_etat.json (meme format que vdc_publie.json du site : {classe: [fichiers]}).
# Le workflow copie ces etats dans le projet avant l'export, apres avoir applique l'ordre eventuel.
# Ordres :
#   classe|sequence|seance      valider ; seance * = sequence entiere
#   -classe|sequence|seance     retirer
#   vdc|classe|fichier          publier un fichier de la vie de classe
#   -vdc|classe|fichier         retirer un fichier de la vie de classe
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
ETAT = os.path.join(ICI, 'publication_etat.json')
ETAT_VDC = os.path.join(ICI, 'vdc_etat.json')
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


def vide():
    return json.loads(json.dumps(VIDE))


def valider(etat, classe, seq, seance):
    c = etat.setdefault(classe, vide())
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


def retirer(etat, classe, seq, seance):
    c = etat.get(classe)
    if not c:
        print('Classe inconnue : %s' % classe)
        return
    seq = int(seq)
    if seance.strip() == '*':
        c['sequences_publiees'] = [x for x in c['sequences_publiees'] if x != seq]
        c['seances_publiees'] = [e for e in c['seances_publiees'] if e['sequence'] != seq]
        print('Retire : %s, sequence %d entiere' % (classe, seq))
    elif seq in c['sequences_publiees']:
        print('Sequence %d publiee en entier : retirez la sequence entiere, pas une seance.' % seq)
        return
    else:
        k = int(seance)
        c['seances_publiees'] = [e for e in c['seances_publiees'] if not (e['sequence'] == seq and e['seance'] == k)]
        print('Retire : %s, sequence %d, seance %d' % (classe, seq, k))
    d = c.get('derniere_seance')
    if d and d not in c['seances_publiees']:
        c['derniere_seance'] = c['seances_publiees'][-1] if c['seances_publiees'] else None


def vdc_valider(vdc, classe, rel):
    liste = vdc.setdefault(classe, [])
    if rel in liste:
        print('Vie de classe %s : deja publie : %s' % (classe, rel))
        return
    liste.append(rel)
    print('Vie de classe %s : publie : %s' % (classe, rel))


def vdc_retirer(vdc, classe, rel):
    liste = vdc.get(classe, [])
    if rel not in liste:
        print('Vie de classe %s : pas publie : %s' % (classe, rel))
        return
    vdc[classe] = [x for x in liste if x != rel]
    print('Vie de classe %s : retire : %s' % (classe, rel))


def appliquer(suivi_projet, ordre, vdc_projet=''):
    etat = lire(ETAT)
    if etat is None:
        etat = lire(suivi_projet) or {}
        print('Etat des cours repris de suivi_seances.json (OneDrive)')
    vdc = lire(ETAT_VDC)
    if vdc is None:
        vdc = (lire(vdc_projet) if vdc_projet else None) or {}
        print('Etat de la vie de classe repris de vdc_publie.json (OneDrive) ou vide')
    ordre = (ordre or '').strip()
    retrait = ordre.startswith('-')
    o = ordre.lstrip('-')
    if o.lower().startswith('vdc|'):
        p = o.split('|', 2)
        if len(p) == 3:
            (vdc_retirer if retrait else vdc_valider)(vdc, p[1].strip().upper(), p[2].strip())
        else:
            print('Ordre ignore (format [-]vdc|classe|fichier attendu) : %s' % ordre)
    else:
        p = o.split('|') if o else []
        if len(p) == 3:
            (retirer if retrait else valider)(etat, p[0].strip().upper(), p[1], p[2])
        elif ordre:
            print('Ordre ignore (format [-]classe|sequence|seance attendu) : %s' % ordre)
    ecrire(ETAT, etat)
    ecrire(suivi_projet, etat)
    ecrire(ETAT_VDC, vdc)
    if vdc_projet:
        ecrire(vdc_projet, vdc)
    print('Etat ecrit : cours pour %s ; vie de classe pour %s' % (', '.join(sorted(etat)), ', '.join(sorted(vdc)) or 'aucune classe'))


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[1] == 'appliquer':
        appliquer(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else '', sys.argv[4] if len(sys.argv) > 4 else '')
    else:
        print('usage : appliquer <suivi_seances.json> [ordre] [vdc_publie.json]')
