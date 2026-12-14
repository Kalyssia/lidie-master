#!/usr/bin/env python3
"""Construit le site Lidie Master dans _site/.

Lit les réponses du formulaire Google (lien CSV « publié sur le Web », rangé dans
le secret FORMULAIRE_CSV), garde les cartes dont le jour est arrivé (et celles du
lendemain à partir de 18 h, heure de Bruxelles), télécharge les photos et les
intègre à la page. Les cartes à venir ne sont jamais écrites dans le site.
Les journaux d'exécution sont publics : on n'y affiche que des comptes.
"""
import csv, datetime, hashlib, io, json, os, re, shutil, sys, unicodedata, urllib.request
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, '_site')
TZ = ZoneInfo('Europe/Brussels')
HEURE_VEILLE = 18
MOIS = ['janvier', 'fevrier', 'mars', 'avril', 'mai', 'juin', 'juillet', 'aout', 'septembre', 'octobre', 'novembre', 'decembre']
journal = []


def note(msg):
    print(msg)
    journal.append(msg)


def simple(t):
    t = unicodedata.normalize('NFD', str(t or ''))
    return ''.join(c for c in t if unicodedata.category(c) != 'Mn').lower().replace('’', "'").strip()


def lire_reglages():
    with open(os.path.join(ICI, 'reglages.json'), encoding='utf-8') as f:
        r = json.load(f)
    for k in ('debut', 'fin'):
        datetime.date.fromisoformat(r[k])
    return r


def jours_possibles(r):
    d, fin, l = datetime.date.fromisoformat(r['debut']), datetime.date.fromisoformat(r['fin']), []
    while d <= fin:
        l.append(d)
        d += datetime.timedelta(days=1)
    return l


def lire_jour(v, r, possibles):
    s = simple(v)
    if not s:
        return None
    if 'essai' in s:
        return r.get('essai') or None
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})', s)
    if m:
        return '-'.join(m.groups())
    ok = {d.isoformat() for d in possibles}
    m = re.search(r'(\d{1,2})[/.](\d{1,2})(?:[/.](\d{2,4}))?', s)
    if m:
        a, b = int(m.group(1)), int(m.group(2))
        for jj, mm in ((a, b), (b, a)):  # jour/mois d'abord, sinon mois/jour
            for d in possibles:
                if d.day == jj and d.month == mm:
                    return d.isoformat()
    m = re.search(r'(\d{1,2})(?:er)?\s+([a-z]+)', s)
    if m:
        jj, nom = int(m.group(1)), m.group(2)
        for d in possibles:
            if d.day == jj and MOIS[d.month - 1].startswith(nom[:4]):
                return d.isoformat()
    return None


def colonnes(entetes):
    """Associe chaque champ à une colonne, d'après le titre des questions."""
    cherche = [('cree', ('horodateur', 'timestamp', 'horodatage')), ('jour', ('jour',)), ('auteur', ('qui', 'auteur', 'de la part')),
               ('type', ('type',)), ('rarete', ('rarete',)), ('titre', ('titre',)), ('latin', ('savant', 'latin')),
               ('motif', ('illustration', 'carnet')), ('texte', ('message', 'texte', 'mot')), ('image', ('photo', 'image', 'fichier', 'dessin'))]
    pris, res = set(), {}
    for champ, mots in cherche:
        for i, e in enumerate(entetes):
            if i not in pris and any(m in simple(e) for m in mots):
                res[champ] = i
                pris.add(i)
                break
    return res


def lire_heure(v):
    s = simple(v)
    for f in ('%d/%m/%Y %H:%M:%S', '%m/%d/%Y %H:%M:%S', '%Y-%m-%d %H:%M:%S', '%d/%m/%Y %H:%M'):
        try:
            return int(datetime.datetime.strptime(s, f).timestamp() * 1000)
        except ValueError:
            pass
    return 0


def ids_drive(v):
    return re.findall(r'(?:[?&]id=|/d/)([\w-]{20,})', v or '')


def telecharger(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'lidie-master-publication'})
    with urllib.request.urlopen(req, timeout=60) as rep:
        return rep.headers.get('Content-Type', ''), rep.read()


def photo(v, dossier):
    """Télécharge la photo (lien Drive partagé ou lien direct), la réduit et renvoie (images/xxx.jpg, souci, largeur/hauteur)."""
    v = (v or '').strip()
    if not v:
        return '', None, 0
    ids = ids_drive(v)
    urls = ['https://drive.google.com/uc?export=download&id=' + ids[0], 'https://drive.usercontent.google.com/download?id=' + ids[0] + '&export=download'] if ids else [v.split(',')[0].strip()]
    nom = hashlib.sha1((ids[0] if ids else urls[0]).encode()).hexdigest()[:12] + '.jpg'
    for url in urls:
        try:
            typ, data = telecharger(url)
        except Exception:
            continue
        if 'text/html' in typ or len(data) < 200:
            continue
        try:
            from PIL import Image, ImageOps
            try:
                import pillow_heif
                pillow_heif.register_heif_opener()
            except ImportError:
                pass
            im = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
            if im.mode not in ('RGB', 'L'):
                fond = Image.new('RGB', im.size, (255, 255, 255))
                fond.paste(im.convert('RGBA'), mask=im.convert('RGBA').split()[-1])
                im = fond
            im.thumbnail((1400, 1400))
            im.convert('RGB').save(os.path.join(dossier, nom), 'JPEG', quality=85, optimize=True, progressive=True)
        except Exception:
            return '', 'photo illisible', 0
        return 'images/' + nom, None, round(im.width / im.height, 4)
    return '', 'photo inaccessible (le dossier Drive est-il partagé « tous les utilisateurs disposant du lien » ?)', 0


def main():
    r = lire_reglages()
    possibles = jours_possibles(r)
    maintenant = datetime.datetime.now(TZ)
    limite = maintenant.date() + datetime.timedelta(days=1 if maintenant.hour >= HEURE_VEILLE else 0)
    if os.environ.get('PUBLIER_JUSQUA'):
        limite = datetime.date.fromisoformat(os.environ['PUBLIER_JUSQUA'])
    if os.path.isdir(SORTIE):
        shutil.rmtree(SORTIE)
    os.makedirs(os.path.join(SORTIE, 'images'))
    if os.path.isdir(os.path.join(ICI, 'exemples')):  # images des cartes d'exemple de la pochette d'essai
        shutil.copytree(os.path.join(ICI, 'exemples'), os.path.join(SORTIE, 'exemples'))
    cartes, attente, nphotos, soucis = [], 0, 0, 0
    url = os.environ.get('FORMULAIRE_CSV', '').strip()
    if not url:
        note('Pas encore de formulaire relié (secret FORMULAIRE_CSV) : le site est publié sans cartes.')
    else:
        try:
            typ, data = telecharger(url)
        except Exception as e:
            sys.exit('Impossible de lire le formulaire (%s). Le site en ligne reste tel quel.' % type(e).__name__)
        texte = data.decode('utf-8-sig', errors='replace')
        if 'text/html' in typ or texte.lstrip().startswith('<'):
            sys.exit('Le lien FORMULAIRE_CSV ne renvoie pas un CSV : vérifie « Publier sur le Web » au format .csv. Le site en ligne reste tel quel.')
        lignes = list(csv.reader(io.StringIO(texte)))
        if not lignes:
            sys.exit('Le CSV du formulaire est vide.')
        col = colonnes(lignes[0])
        manque = [c for c in ('jour', 'auteur', 'titre') if c not in col]
        if manque:
            sys.exit('Questions introuvables dans le formulaire : ' + ', '.join(manque) + '.')
        auteurs = [simple(a) for a in r['auteurs']]
        val = lambda l, c: l[col[c]].strip() if c in col and col[c] < len(l) else ''
        for n, l in enumerate(lignes[1:], start=2):
            if not any(x.strip() for x in l):
                continue
            jour = lire_jour(val(l, 'jour'), r, possibles)
            if not jour:
                note('Ligne %d : jour illisible, carte ignorée.' % n)
                soucis += 1
                continue
            qui = simple(val(l, 'auteur'))
            auteur = next((i for i, a in enumerate(auteurs) if qui and (qui.startswith(a[:4]) or a.startswith(qui[:4]))), None)
            if auteur is None:
                note('Ligne %d : auteur·e inconnu·e, carte ignorée.' % n)
                soucis += 1
                continue
            if datetime.date.fromisoformat(jour) > limite:
                attente += 1
                continue
            t, rar = simple(val(l, 'type')), simple(val(l, 'rarete'))
            image, souci, ratio = photo(val(l, 'image'), os.path.join(SORTIE, 'images'))
            if souci:
                note('Ligne %d : %s' % (n, souci))
                soucis += 1
            if image:
                nphotos += 1
            motif = val(l, 'motif')[:60]  # nom d'une illustration du carnet, retrouvée par la page
            typ_carte = 'photo' if image else 'dessin' if (motif or 'dessin' in t) else 'mot'
            cree = lire_heure(val(l, 'cree')) or n
            cartes.append({
                'id': 'f' + hashlib.sha1(('%s|%s|%s|%d' % (val(l, 'cree'), auteur, val(l, 'titre'), n)).encode()).hexdigest()[:10],
                'jour': jour, 'auteur': auteur, 'type': typ_carte,
                'rarete': 'tres-rare' if 'tres' in rar else 'rare' if 'rare' in rar else 'commune',
                'titre': val(l, 'titre')[:60], 'latin': val(l, 'latin')[:60], 'texte': val(l, 'texte')[:1000],
                'motif': motif, 'image': image, 'ratio': ratio, 'cree': cree})
    with open(os.path.join(ICI, 'index.html'), encoding='utf-8') as f:
        page = f.read()
    vide = '<script type="application/json" id="recolte">{"reglages":null,"cartes":[]}</script>'
    if page.count(vide) != 1:
        sys.exit('index.html : bloc de données introuvable.')
    donnees = json.dumps({'reglages': r, 'cartes': cartes}, ensure_ascii=False).replace('</', '<\\/')
    with open(os.path.join(SORTIE, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(page.replace(vide, '<script type="application/json" id="recolte">' + donnees + '</script>'))
    bilan = '%d carte(s) en ligne jusqu’au %s, %d à venir (gardées hors du site), %d photo(s), %d souci(s).' % (len(cartes), limite.isoformat(), attente, nphotos, soucis)
    note(bilan)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write('\n'.join('- ' + m for m in journal) + '\n')


if __name__ == '__main__':
    main()
