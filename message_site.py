# Message de la classe : prepare l'affichage sur le site exporte.
# Ecrit static/message.js et ajoute sa balise dans l'accueil et les pages de classe.
# Le message lui-meme est lu par le navigateur dans message.json (depot GitHub public) :
# il n'est donc pas copie dans le site, et un nouveau message n'exige aucune remise en ligne.
import glob
import os
import sys

TAG = '<script src="/static/message.js" defer></script>'
JS = r"""(function(){try{
var P=location.pathname.replace(/\/index\.html$/,'').replace(/\/+$/,'')||'/';
var m=/^\/classe\/([0-9][A-Z])$/.exec(P),cl=m?m[1]:null;
if(!cl&&P!=='/')return;
function p2(n){return(n<10?'0':'')+n}
function ferme(id){try{return localStorage.getItem('msg_ferme_'+id)==='1'}catch(e){return false}}
var U='https://raw.githubusercontent.com/luzimoeduc/lestomacia-auto/main/message.json?t='+Math.floor(Date.now()/60000);
fetch(U,{cache:'no-store'}).then(function(r){return r.ok?r.json():null}).then(function(d){
if(!d||!d.messages||document.getElementById('msg-classe'))return;
var n=new Date(),T=n.getFullYear()+'-'+p2(n.getMonth()+1)+'-'+p2(n.getDate());
var L=d.messages.filter(function(x){return x&&x.texte&&String(x.jusqua)>=T&&(!cl||!x.classes||!x.classes.length||x.classes.indexOf(cl)>=0)&&!ferme(x.id)});
if(!L.length)return;
var box=document.createElement('div');box.id='msg-classe';
box.style.cssText='box-sizing:border-box;width:100%;padding:10px 12px 0;margin:0;position:relative;z-index:100;font-family:system-ui,-apple-system,Segoe UI,Arial,sans-serif';
L.forEach(function(x){
var c=document.createElement('div');
c.style.cssText='box-sizing:border-box;max-width:760px;margin:0 auto 10px;background:linear-gradient(135deg,#2a1260,#4c1d95);border:1px solid #a78bfa;border-radius:16px;padding:14px 46px 14px 16px;color:#fff;box-shadow:0 8px 24px rgba(0,0,0,.45);position:relative;text-align:left';
var h=document.createElement('div');h.style.cssText='font-size:.72rem;letter-spacing:.14em;text-transform:uppercase;color:#ddd6fe;font-weight:700';
h.textContent='\uD83D\uDCE2 Message de M. MANON'+((!cl&&x.classes&&x.classes.length)?' \u00b7 '+x.classes.join(' \u00b7 '):'');
var t=document.createElement('div');t.style.cssText='white-space:pre-line;font-size:1.02rem;line-height:1.45;margin-top:4px;word-break:break-word';t.textContent=x.texte;
var j=String(x.jusqua).split('-'),f=document.createElement('div');f.style.cssText='font-size:.78rem;color:#c4b5fd;margin-top:6px';f.textContent='\u00c0 lire jusqu\u2019au '+j[2]+'/'+j[1];
var b=document.createElement('button');b.type='button';b.setAttribute('aria-label','Masquer ce message');b.textContent='\u00d7';
b.style.cssText='position:absolute;top:8px;right:8px;width:34px;height:34px;border-radius:50%;border:0;background:rgba(255,255,255,.16);color:#fff;font-size:20px;line-height:1;cursor:pointer;padding:0';
b.onclick=function(){try{localStorage.setItem('msg_ferme_'+x.id,'1')}catch(e){}c.remove();if(!box.children.length)box.remove()};
c.appendChild(h);c.appendChild(t);c.appendChild(f);c.appendChild(b);box.appendChild(c)});
document.body.insertBefore(box,document.body.firstChild)}).catch(function(){})
}catch(e){}})();
"""


def dossier_site():
    base = os.environ.get('LOCALAPPDATA', '')
    candidats = [os.path.join(base, 'lestomacia_site_statique')] if base else []
    candidats += ['/home/runner/local/lestomacia_site_statique', os.path.expanduser('~/projet/site_statique')]
    for d in candidats:
        if os.path.isdir(os.path.join(d, 'classe')):
            return d
    return None


def main():
    site = dossier_site()
    if not site:
        print('Dossier du site exporte introuvable : message non prepare.')
        return 1
    os.makedirs(os.path.join(site, 'static'), exist_ok=True)
    with open(os.path.join(site, 'static', 'message.js'), 'w', encoding='utf-8') as f:
        f.write(JS)
    cibles = [os.path.join(site, 'index.html')] + sorted(glob.glob(os.path.join(site, 'classe', '*', 'index.html')))
    n = 0
    for c in cibles:
        if not os.path.isfile(c):
            continue
        with open(c, encoding='utf-8') as f:
            h = f.read()
        if TAG in h:
            continue
        i = h.rfind('</body>')
        h = (h[:i] + TAG + chr(10) + h[i:]) if i >= 0 else (h + chr(10) + TAG)
        with open(c, 'w', encoding='utf-8') as f:
            f.write(h)
        n += 1
    print('Message de la classe : balise ajoutee dans %d page(s).' % n)
    return 0


if __name__ == '__main__':
    sys.exit(main())
