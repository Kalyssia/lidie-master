#!/usr/bin/env python3
"""Construit le site Lidie Master dans _site/.

Lit les réponses du formulaire Google (lien CSV « publié sur le Web », rangé dans
le secret FORMULAIRE_CSV), garde les cartes dont le jour est arrivé (et celles du
lendemain à partir de 23 h, heure de Bruxelles), télécharge les photos, retrouve
le titre, l'artiste et la pochette des musiques Spotify, et intègre le tout à la page. Les cartes à venir ne sont jamais écrites dans le site.
Les journaux d'exécution sont publics : on n'y affiche que des comptes.

Si le secret CODE_SITE est réglé, les cartes et les photos sont chiffrées avec ce
code (PBKDF2 puis AES-GCM) : sans lui, la page publiée ne montre qu'un écran fermé.

Construit aussi atelier.html, la page cachée où Zo, Nat et Aly écrivent les cartes :
elle ne contient aucune carte, elle les lit et les écrit dans la feuille Google par
son script (atelier/script-google.gs), dont le lien est rangé dans le secret ATELIER_URL.
"""
import base64, csv, datetime, hashlib, hmac, html, io, json, os, re, shutil, sys, unicodedata, urllib.parse, urllib.request
from zoneinfo import ZoneInfo

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, '_site')
TZ = ZoneInfo('Europe/Brussels')
HEURE_VEILLE = 23  # les cartes du lendemain partent à la publication de 23 h 30
MOIS = ['janvier', 'fevrier', 'mars', 'avril', 'mai', 'juin', 'juillet', 'aout', 'septembre', 'octobre', 'novembre', 'decembre']
CODE_ITER = 600000
CODE_SEL = hashlib.sha256(b'lidie-master|pochettes|v1').digest()[:16]  # fixe : la clé gardée par le cookie reste valable d'une publication à l'autre
MOIS_CODE = {m: i + 1 for i, noms in enumerate([('janvier', 'janv', 'jan'), ('fevrier', 'fevr', 'fev'), ('mars', 'mar'), ('avril', 'avr'), ('mai',), ('juin',),
             ('juillet', 'juil'), ('aout',), ('septembre', 'sept', 'sep'), ('octobre', 'oct'), ('novembre', 'nov'), ('decembre', 'dec')]) for m in noms}
LIEN_SCRIPT = re.compile(r'https://script\.google\.com/(?:a/macros/[\w.-]+/|macros/)s/[\w-]+/exec')
journal = []


def note(msg):
    print(msg)
    journal.append(msg)


def simple(t):
    t = unicodedata.normalize('NFD', str(t or ''))
    return ''.join(c for c in t if unicodedata.category(c) != 'Mn').lower().replace('’', "'").strip()


def mot_oeuf(v):
    """Mot secret d'une page cachée, simplifié comme dans la page (motOeuf) : sans accents, en minuscules, avec des tirets."""
    t = unicodedata.normalize('NFD', str(v or ''))
    t = ''.join(c for c in t if unicodedata.category(c) != 'Mn').lower().replace('œ', 'oe').replace('æ', 'ae')
    return re.sub(r'^-+|-+$', '', re.sub(r'[^a-z0-9]+', '-', t))[:40].rstrip('-')


def fichier_oeuf(mot):
    """Nom du fichier d'une page cachée : une empreinte du mot, impossible à deviner sans lui."""
    return hashlib.sha256(('lidie-master|oeuf|' + mot).encode('utf-8')).hexdigest()[:16]


def norm_code(v):
    """Même règle que la page : « 7/3/2004 », « 07.03.04 », « 7 mars 2004 » ou « 07032004 » donnent tous 07032004."""
    t = re.sub('[\u0300-\u036f]', '', unicodedata.normalize('NFD', str(v or ''))).lower().replace('\u2019', "'").strip()
    u = re.sub(r'([0-9])\s*(?:er|ere|e|eme)(?=[^a-z]|$)', r'\1', t)
    u = re.sub(r'[a-z]+', lambda m: ' %d ' % MOIS_CODE[m.group(0)] if m.group(0) in MOIS_CODE else m.group(0), u)
    if re.search('[a-z]', u) or not re.search('[0-9]', u):
        return re.sub(r'\s+', '', t)
    g = re.findall('[0-9]+', u)
    d2 = lambda x: x.zfill(2)
    an = lambda y: (('20' if int(y) <= 30 else '19') + y) if len(y) == 2 else y
    if len(g) == 3:
        return d2(g[2]) + d2(g[1]) + an(g[0]) if len(g[0]) == 4 else d2(g[0]) + d2(g[1]) + an(g[2])
    if len(g) == 2:
        return d2(g[0]) + d2(g[1])
    if len(g) == 1:
        x = g[0]
        ok = lambda d, m, y: 1 <= d <= 31 and 1 <= m <= 12 and 1900 <= y <= 2099
        if len(x) == 8:
            return x[6:] + x[4:6] + x[:4] if not ok(int(x[:2]), int(x[2:4]), int(x[4:])) and ok(int(x[6:]), int(x[4:6]), int(x[:4])) else x
        if len(x) == 6:
            return x[:4] + an(x[4:])
        return x
    return ''.join(g)


def lien_atelier():
    """Le lien du script Google (secret ATELIER_URL), ou '' s'il manque ou n'en est pas un."""
    url = os.environ.get('ATELIER_URL', '').strip()
    return url if LIEN_SCRIPT.fullmatch(url) else ''


def chiffrer(code, cartes, oeufs, r):
    """Chiffre les photos (images/*.jpg -> *.bin), la liste des cartes et chaque page cachée. Renvoie le bloc « verrou » de la page."""
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        sys.exit('Le secret CODE_SITE est réglé mais le module cryptography manque : rien n’est publié. Le site en ligne reste tel quel.')
    cle = hashlib.pbkdf2_hmac('sha256', norm_code(code).encode('utf-8'), CODE_SEL, CODE_ITER, 32)
    aes = AESGCM(cle)
    boite = lambda octets, a=aes: (lambda iv: iv + a.encrypt(iv, octets, None))(os.urandom(12))
    dossier = os.path.join(SORTIE, 'images')
    for nom in os.listdir(dossier):
        if nom.endswith('.jpg'):
            with open(os.path.join(dossier, nom), 'rb') as f:
                octets = f.read()
            with open(os.path.join(dossier, nom[:-4] + '.bin'), 'wb') as f:
                f.write(boite(octets))
            os.remove(os.path.join(dossier, nom))
    for c in cartes + [c for l in oeufs.values() for c in l]:
        if c.get('image', '').startswith('images/') and c['image'].endswith('.jpg'):
            c['image'] = c['image'][:-4] + '.bin'
    restes = [n for n in os.listdir(dossier) if not n.endswith('.bin')]
    if restes:
        sys.exit('Des photos ne sont pas chiffrées : rien n’est publié.')
    for mot, l in oeufs.items():  # chaque page cachée a sa propre clé, tirée du code et de son mot
        a = AESGCM(hmac.new(cle, ('oeuf|' + mot).encode('utf-8'), hashlib.sha256).digest())
        with open(os.path.join(SORTIE, 'oeufs', fichier_oeuf(mot) + '.bin'), 'wb') as f:
            f.write(boite(json.dumps(l, ensure_ascii=False).encode('utf-8'), a))
    donnees = boite(json.dumps(cartes, ensure_ascii=False).encode('utf-8'))
    verrou = {'sel': base64.b64encode(CODE_SEL).decode(), 'iter': CODE_ITER, 'donnees': base64.b64encode(donnees).decode(), 'indice': str(r.get('indice') or '')[:140]}
    url = lien_atelier()
    if url:  # la collection de Lidie est gardée dans la feuille, par le même script ; son lien n'est lisible qu'avec le code
        verrou['lien'] = base64.b64encode(boite(url.encode('utf-8'))).decode()
        note('Collection de Lidie : gardée dans la feuille Google (sur tous ses appareils).')
    return verrou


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
    m = re.match(r'page cachee\s*:?\s*(.*)$', s, re.S)
    if m:  # « Page cachée : mot » (atelier), avant « essai » : le mot pourrait le contenir
        mot = mot_oeuf(m.group(1))
        return 'oeuf:' + mot if mot else None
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
               ('motif', ('illustration', 'carnet')), ('texte', ('message', 'texte', 'mot')), ('image', ('photo', 'image', 'fichier', 'dessin')),
               ('musique', ('musique', 'spotify', 'chanson')), ('ident', ('identifiant',)), ('donnees', ('donnees atelier',))]
    pris, res = set(), {}
    for champ, mots in cherche:
        for i, e in enumerate(entetes):
            if i not in pris and any(m in simple(e) for m in mots):
                res[champ] = i
                pris.add(i)
                break
    # Formulaire en sections (une liste de jours par personne) : une colonne « Jour (Zo) », « Jour (Nat) »…
    # par section. On les garde toutes et on prendra, pour chaque réponse, celle qui est remplie.
    if 'jour' in res:
        res['jours'] = [res['jour']] + [i for i, e in enumerate(entetes)
                                        if i not in pris and simple(e).startswith('jour')]
        pris.update(res['jours'])
    return res


def lire_ordre(v):
    """Place choisie dans l'atelier (flèches ↑ ↓) : colonne « Données atelier », en JSON. 1, 2, 3… ou 0 (ordre d'envoi)."""
    try:
        o = json.loads(v or '{}').get('ordre')
    except (ValueError, AttributeError):
        return 0
    return o if isinstance(o, int) and not isinstance(o, bool) and 0 < o < 1000 else 0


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


SPOTIFY = 'track|album|playlist|episode|show|artist'
_musiques = {}


def metas(page):
    """Balises <meta> d'une page HTML : {property ou name: content}."""
    res = {}
    for balise in re.findall(r'<meta\b[^>]*>', page, re.I):
        cle = re.search(r'\b(?:property|name)\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', balise, re.I)
        val = re.search(r'\bcontent\s*=\s*(?:"([^"]*)"|\'([^\']*)\')', balise, re.I)
        if cle and val:
            res.setdefault((cle.group(1) or cle.group(2) or '').lower(), html.unescape(val.group(1) if val.group(1) is not None else val.group(2)).strip())
    return res


def musique(v):
    """Lien Spotify -> ({type, id, titre, artiste, pochette}, souci). Une musique introuvable ne bloque jamais la publication."""
    v = (v or '').strip()
    if not v:
        return None, None
    if v not in _musiques:
        _musiques[v] = _musique(v)
    return _musiques[v]


def _musique(v):
    m = re.search(r'spotify:(%s):([A-Za-z0-9]{22})' % SPOTIFY, v)
    url = 'https://open.spotify.com/%s/%s' % m.groups() if m else ''
    if not url:
        m = re.search(r'https?://(?:open\.spotify\.com|spotify\.link|spotify\.app\.link)/[^\s"\'<>]+', v)
        if not m:
            return None, 'musique ignorée : il faut un lien Spotify (Partager → Copier le lien)'
        url = m.group(0)
    typ = ident = None
    m = re.search(r'open\.spotify\.com/(?:intl-[a-z-]+/|embed/)?(%s)/([A-Za-z0-9]{22})' % SPOTIFY, url)
    if m:
        typ, ident = m.groups()
    info = {}
    try:  # API oEmbed de Spotify : titre, pochette et lecteur, sans clé
        _, data = telecharger('https://open.spotify.com/oembed?url=' + urllib.parse.quote(url, safe=''))
        info = json.loads(data.decode('utf-8'))
        if not isinstance(info, dict):
            info = {}
    except Exception:
        info = {}
    if not ident:  # lien court spotify.link : le lecteur donné par oEmbed dit de quoi il s'agit
        m = re.search(r'open\.spotify\.com/embed/(%s)/([A-Za-z0-9]{22})' % SPOTIFY, '%s %s' % (info.get('iframe_url') or '', info.get('html') or ''))
        if m:
            typ, ident = m.groups()
    if not ident:
        return None, 'musique ignorée : lien Spotify illisible'
    titre, pochette, artiste = str(info.get('title') or '').strip(), str(info.get('thumbnail_url') or ''), ''
    try:  # l'artiste n'est pas dans oEmbed : on le lit dans les balises de la page Spotify
        _, data = telecharger('https://open.spotify.com/%s/%s' % (typ, ident))
        mt = metas(data.decode('utf-8', 'replace'))
        titre = titre or mt.get('og:title', '')
        pochette = pochette or mt.get('og:image', '')
        if typ == 'track':
            artiste = mt.get('music:musician_description', '')
        if not artiste and typ in ('track', 'album'):
            artiste = mt.get('og:description', '').split(' · ')[0]
    except Exception:
        pass
    if typ == 'playlist':
        artiste = 'Playlist'
    elif typ in ('episode', 'show'):
        artiste = 'Podcast'
    if not re.match(r'https://[\w.-]+\.(?:scdn\.co|spotifycdn\.com)/', pochette):
        pochette = ''
    souci = None if titre else 'titre de la musique introuvable (Spotify n’a pas répondu) : la carte garde ses boutons'
    return {'type': typ, 'id': ident, 'titre': titre[:80], 'artiste': artiste[:80], 'pochette': pochette}, souci


def atelier(modele, vide, r):
    """Page cachée atelier.html : aucune carte dedans ; elle lit et écrit la feuille Google par son script (secret ATELIER_URL)."""
    url = lien_atelier()
    if os.environ.get('ATELIER_URL', '').strip() and not url:
        note('Le secret ATELIER_URL n’est pas le lien d’un script Google (il finit par /exec) : atelier pas encore relié.')
    if modele.count('<body>') != 1 or modele.count('<title>') != 1:
        sys.exit('index.html : balise <body> ou <title> introuvable.')
    reglages = {k: v for k, v in r.items() if k != 'indice'}
    reglages['atelier'] = url
    bloc = json.dumps({'reglages': reglages, 'cartes': [], 'atelier': True}, ensure_ascii=False).replace('</', '<\\/')
    page = modele.replace('<body>', '<body class="ferme">').replace('<title>', '<title>Atelier · ')
    for nom in ('favicon.ico', 'trefle.svg', 'apple-touch-icon.png'):  # l'atelier garde le trèfle vert
        page = page.replace('href="icones/' + nom + '"', 'href="icones/atelier-' + nom + '"')
    with open(os.path.join(SORTIE, 'atelier.html'), 'w', encoding='utf-8') as f:
        f.write(page.replace(vide, '<script type="application/json" id="recolte">' + bloc + '</script>'))
    note('Atelier (atelier.html) : ' + ('relié à la feuille Google.' if url else 'pas encore relié (secret ATELIER_URL).'))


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
    os.makedirs(os.path.join(SORTIE, 'oeufs'))
    for dossier in ('exemples', 'icones'):  # images des cartes d'exemple, icônes de l'onglet et de l'écran d'accueil
        if os.path.isdir(os.path.join(ICI, dossier)):
            shutil.copytree(os.path.join(ICI, dossier), os.path.join(SORTIE, dossier))
    cartes, attente, nphotos, nmusiques, soucis = [], 0, 0, 0, 0
    oeufs = {}  # pages cachées : mot -> cartes, jamais dans la liste du site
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
            vj = next((l[i].strip() for i in col['jours'] if i < len(l) and l[i].strip()), '')
            jour = lire_jour(vj, r, possibles)
            if not jour:
                note('Ligne %d : %s, carte ignorée.' % (n, 'jour illisible' if vj else 'aucun jour choisi'))
                soucis += 1
                continue
            qui = simple(val(l, 'auteur'))
            auteur = next((i for i, a in enumerate(auteurs) if qui and (qui.startswith(a[:4]) or a.startswith(qui[:4]))), None)
            if auteur is None:
                note('Ligne %d : autrice inconnue, carte ignorée.' % n)
                soucis += 1
                continue
            oeuf = jour.startswith('oeuf:')
            if not oeuf and datetime.date.fromisoformat(jour) > limite:
                attente += 1
                continue
            t, rar = simple(val(l, 'type')), simple(val(l, 'rarete'))
            image, souci, ratio = photo(val(l, 'image'), os.path.join(SORTIE, 'images'))
            if souci:
                note('Ligne %d : %s' % (n, souci))
                soucis += 1
            if image:
                nphotos += 1
            mus, souci = musique(val(l, 'musique'))
            if souci:
                note('Ligne %d : %s' % (n, souci))
                soucis += 1
            if mus:
                nmusiques += 1
            motif = val(l, 'motif')[:60]  # nom d'une illustration du carnet, retrouvée par la page
            typ_carte = 'photo' if image else 'dessin' if (motif or 'dessin' in t) else 'mot'
            cree = lire_heure(val(l, 'cree')) or n
            ident = val(l, 'ident') or '%s|%s|%s|%d' % (val(l, 'cree'), auteur, val(l, 'titre'), n)  # l'atelier donne un identifiant stable
            (oeufs.setdefault(jour[5:], []) if oeuf else cartes).append({
                'id': 'f' + hashlib.sha1(ident.encode()).hexdigest()[:10],
                'jour': jour, 'auteur': auteur, 'type': typ_carte,
                'rarete': 'legendaire' if 'legend' in rar else 'tres-rare' if 'tres' in rar else 'rare' if 'rare' in rar else 'commune',
                'titre': val(l, 'titre')[:60], 'latin': val(l, 'latin')[:60], 'texte': val(l, 'texte')[:1000],
                'motif': motif, 'image': image, 'ratio': ratio, 'musique': mus, 'cree': cree, 'ordre': lire_ordre(val(l, 'donnees'))})
    with open(os.path.join(ICI, 'index.html'), encoding='utf-8') as f:
        page = f.read()
    vide = '<script type="application/json" id="recolte">{"reglages":null,"cartes":[]}</script>'
    if page.count(vide) != 1:
        sys.exit('index.html : bloc de données introuvable.')
    atelier(page, vide, r)
    r = {k: v for k, v in r.items() if k != 'prenoms'}  # vos vrais prénoms ne servent qu'à l'atelier
    code = os.environ.get('CODE_SITE', '').strip()
    if code:
        if not norm_code(code):
            sys.exit('Le secret CODE_SITE ne contient pas de code utilisable. Le site en ligne reste tel quel.')
        if page.count('<body>') != 1:
            sys.exit('index.html : balise <body> introuvable.')
        bloc = {'reglages': r, 'cartes': [], 'verrou': chiffrer(code, cartes, oeufs, r)}
        page = page.replace('<body>', '<body class="ferme">')
        note('Site fermé par le code (secret CODE_SITE) : cartes et photos chiffrées.')
    else:
        bloc = {'reglages': r, 'cartes': cartes}
        for mot, l in oeufs.items():
            with open(os.path.join(SORTIE, 'oeufs', fichier_oeuf(mot) + '.json'), 'w', encoding='utf-8') as f:
                json.dump(l, f, ensure_ascii=False)
        note('Pas de code (secret CODE_SITE) : le site est ouvert à tous.')
    donnees = json.dumps(bloc, ensure_ascii=False).replace('</', '<\\/')
    with open(os.path.join(SORTIE, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(page.replace(vide, '<script type="application/json" id="recolte">' + donnees + '</script>'))
    bilan = '%d carte(s) en ligne jusqu’au %s, %d à venir (gardées hors du site), %d page(s) cachée(s), %d photo(s), %d musique(s), %d souci(s).' % (len(cartes), limite.isoformat(), attente, len(oeufs), nphotos, nmusiques, soucis)
    note(bilan)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write('\n'.join('- ' + m for m in journal) + '\n')


if __name__ == '__main__':
    main()
