# Message a la classe : ajoute ou retire un message dans message.json.
# Ordre (variable ORDRE, envoyee par l'application Connexions en direct) :
#   ajout|identifiant|classes|AAAA-MM-JJ|texte
#       classes : * (toutes) ou liste separee par des virgules (3A,4C)
#       texte   : encode (encodeURIComponent)
#   retrait|identifiant
# Les messages dont la date est depassee sont supprimes a chaque passage.
import datetime
import json
import os
import re
import sys
from urllib.parse import unquote

try:
    from zoneinfo import ZoneInfo
    AUJOURDHUI = datetime.datetime.now(ZoneInfo('Europe/Paris')).strftime('%Y-%m-%d')
except Exception:
    AUJOURDHUI = datetime.date.today().strftime('%Y-%m-%d')

FICHIER = 'message.json'
RE_ID = re.compile('^[a-z0-9]{3,24}$')
RE_CLASSE = re.compile('^[0-9][A-Z]$')
RE_DATE = re.compile('^[0-9]{4}-[0-9]{2}-[0-9]{2}$')
CLASSES = ['3A', '3B', '4B', '4C', '6C']


def lire():
    try:
        with open(FICHIER, encoding='utf-8-sig') as f:
            d = json.load(f)
    except Exception:
        return []
    if isinstance(d, dict):
        d = d.get('messages', [])
    return [m for m in d if isinstance(m, dict) and m.get('id') and m.get('texte')]


def ecrire(messages):
    with open(FICHIER, 'w', encoding='utf-8') as f:
        json.dump({'messages': messages}, f, ensure_ascii=False, indent=1)
        f.write(chr(10))


def main():
    ordre = (os.environ.get('ORDRE') or '').strip()
    messages = lire()
    avant = len(messages)
    messages = [m for m in messages if str(m.get('jusqua', '')) >= AUJOURDHUI]
    if len(messages) < avant:
        print('%d message(s) expire(s) supprime(s).' % (avant - len(messages)))
    code = 0
    if not ordre:
        print('Aucun ordre : nettoyage seulement.')
    else:
        p = ordre.split('|', 4)
        if p[0] == 'ajout' and len(p) == 5:
            _, ident, classes, date, texte = p
            texte = unquote(texte).replace(chr(13), '').strip()
            lignes = [l.rstrip() for l in texte.split(chr(10))]
            texte = chr(10).join(lignes)[:600].strip()
            if classes.strip() in ('*', ''):
                liste = []
            else:
                liste = [c.strip().upper() for c in classes.split(',') if c.strip()]
            ok = (RE_ID.match(ident) and RE_DATE.match(date) and date >= AUJOURDHUI and texte
                  and all(RE_CLASSE.match(c) and c in CLASSES for c in liste))
            if not ok:
                print('Ordre refuse : donnees invalides (identifiant, classes, date non passee, texte).')
                code = 1
            else:
                messages = [m for m in messages if m.get('id') != ident]
                messages.append({'id': ident, 'texte': texte, 'jusqua': date, 'classes': liste,
                                 'cree': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')})
                print('Message ajoute (%s, jusqu au %s, classes : %s).' % (ident, date, ','.join(liste) or 'toutes'))
        elif p[0] == 'retrait' and len(p) >= 2:
            ident = p[1].strip()
            n = len(messages)
            messages = [m for m in messages if m.get('id') != ident]
            print('Message retire.' if len(messages) < n else 'Message introuvable.')
        else:
            print('Ordre non reconnu.')
            code = 1
    ecrire(messages)
    return code


if __name__ == '__main__':
    sys.exit(main())
