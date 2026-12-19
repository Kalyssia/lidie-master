/**
 * Lidie Master : le script de la feuille Google, pour l'atelier (atelier.html).
 *
 * À coller dans la feuille : Extensions → Apps Script (remplace tout le contenu de Code.gs).
 * 1. Change le code ci-dessous, puis enregistre.
 * 2. Clique sur « Exécuter » (fonction installer) et autorise le script : l'onglet « Cartes » apparaît.
 * 3. Déployer → Nouveau déploiement → Application Web,
 *    « Exécuter en tant que : moi » et « Qui a accès : Tout le monde ».
 *
 * Le script vérifie le code de l'atelier, écrit les cartes dans l'onglet « Cartes »
 * et range les photos dans un dossier de ton Drive, partagées « tous avec le lien »
 * pour que la publication puisse les copier sur le site.
 * Il garde aussi la collection de Lidie (pochettes ouvertes, cartes vues, pages cachées trouvées)
 * dans l'onglet « Collection de Lidie », pour qu'elle la retrouve sur n'importe quel appareil.
 * Si tu modifies le script plus tard : Déployer → Gérer les déploiements → crayon →
 * Version : Nouvelle version → Déployer (le lien ne change pas).
 */

// Le code de l'atelier, à donner à Zo et Nat. Pas celui de Lidie ! Change-le avant de déployer.
const CODE = 'à changer';

const ONGLET = 'Cartes';
const DOSSIER_PHOTOS = 'Lidie Master — photos';
const ONGLET_COLLECTION = 'Collection de Lidie';
const ENTETES_COLLECTION = ['Empreinte', 'Pochettes ouvertes', 'Cartes vues', 'Pages cachées', 'Mise à jour'];
const ENTETES = ['Horodateur', 'Qui écrit ?', 'Jour', 'Rareté', 'Titre', 'Nom savant', 'Ton message', 'Photo', 'Musique', 'Identifiant', 'Données atelier'];

/* À lancer une fois depuis l'éditeur (bouton « Exécuter ») : crée l'onglet et le dossier des photos,
   et fait demander par Google les autorisations dont le script a besoin. */
function installer() {
  feuille();
  feuilleCollection();
  dossierPhotos();
  UrlFetchApp.fetch('https://open.spotify.com/oembed?url=' + encodeURIComponent('https://open.spotify.com/track/6dGnYIeXmHdcikdzNNDMm2'), { muteHttpExceptions: true });
  Logger.log(codeRegle() ? 'Tout est prêt. Tu peux déployer le script.' : 'Pense à choisir un code (ligne CODE), puis enregistre.');
}

/* Ouvrir le lien du script dans un navigateur dit seulement s'il répond (aucune carte sans le code). */
function doGet() {
  return sortie(codeRegle()
    ? { ok: true, message: 'Le script de l’atelier Lidie Master répond.' }
    : { ok: false, erreur: 'reglage', message: 'Choisis d’abord un code dans le script (ligne CODE), puis déploie une nouvelle version.' });
}

function doPost(e) {
  let d = {};
  try {
    d = JSON.parse((e && e.postData && e.postData.contents) || '{}') || {};
  } catch (err) {
    d = {};
  }
  return sortie(repondre(d));
}

function codeRegle() {
  return !!simple(CODE) && simple(CODE) !== simple('à changer');
}

function repondre(d) {
  try {
    if (d.action === 'collection') {
      return collection(d);
    }
    if (!codeRegle()) {
      return { ok: false, erreur: 'reglage', message: 'Choisis d’abord un code dans le script (ligne CODE), puis déploie une nouvelle version.' };
    }
    if (simple(d.code) !== simple(CODE)) {
      Utilities.sleep(800);  // ralentit ceux qui essaieraient de deviner le code
      return { ok: false, erreur: 'code' };
    }
    if (d.action === 'photo') {
      return { ok: true, photo: photo(d) };
    }
    if (d.action === 'musique') {
      return { ok: true, musique: musique(d.lien) };
    }
    const verrou = LockService.getScriptLock();
    verrou.waitLock(20000);
    try {
      const f = feuille();
      let id = '';
      if (d.action === 'enregistrer') id = enregistrer(f, d.carte || {});
      if (d.action === 'supprimer') supprimer(f, String(d.id || ''));
      return { ok: true, id: id, cartes: lire(f) };
    } finally {
      verrou.releaseLock();
    }
  } catch (err) {
    return { ok: false, erreur: 'script', message: String((err && err.message) || err) };
  }
}

function sortie(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

function simple(t) {
  return String(t == null ? '' : t).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();
}

/* L'onglet « Cartes », avec sa ligne de titres. Dans une feuille neuve, le premier onglet (vide) est renommé. */
function feuille() {
  const classeur = SpreadsheetApp.getActiveSpreadsheet();
  let f = classeur.getSheetByName(ONGLET);
  if (!f) {
    const premier = classeur.getSheets()[0];
    if (premier && premier.getLastRow() === 0) {
      premier.setName(ONGLET);
      f = premier;
    } else {
      f = classeur.insertSheet(ONGLET);
    }
  }
  if (f.getLastRow() === 0) f.appendRow(ENTETES);
  return f;
}

function dossierPhotos() {
  const dossiers = DriveApp.getFoldersByName(DOSSIER_PHOTOS);
  return dossiers.hasNext() ? dossiers.next() : DriveApp.createFolder(DOSSIER_PHOTOS);
}

/* Numéro de colonne (à partir de 0) de chaque titre ; les titres qui manquent sont ajoutés au bout. */
function colonnes(f) {
  const n = Math.max(1, f.getLastColumn());
  const titres = f.getRange(1, 1, 1, n).getDisplayValues()[0].map(simple);
  let fin = titres.length;
  while (fin > 0 && !titres[fin - 1]) fin--;
  const c = {};
  ENTETES.forEach(function (h) {
    let i = titres.indexOf(simple(h));
    if (i < 0) {
      f.getRange(1, fin + 1).setValue(h);
      titres[fin] = simple(h);
      i = fin;
      fin++;
    }
    c[h] = i;
  });
  return c;
}

function lire(f) {
  const c = colonnes(f);
  const n = f.getLastRow();
  if (n < 2) return [];
  const v = f.getRange(2, 1, n - 1, f.getLastColumn()).getDisplayValues();
  const val = function (r, h) { return c[h] >= 0 && c[h] < r.length ? String(r[c[h]]).trim() : ''; };
  const cartes = [];
  v.forEach(function (r, i) {
    if (!r.some(function (x) { return String(x).trim(); })) return;
    let id = val(r, 'Identifiant');
    if (!id) {  // ligne ajoutée à la main : on lui donne un identifiant pour pouvoir la modifier depuis l'atelier
      id = nouvelId();
      f.getRange(i + 2, c['Identifiant'] + 1).setNumberFormat('@').setValue(id);
    }
    cartes.push({
      id: id, ligne: i + 2, cree: val(r, 'Horodateur'), qui: val(r, 'Qui écrit ?'), jour: val(r, 'Jour'), rarete: val(r, 'Rareté'),
      titre: val(r, 'Titre'), latin: val(r, 'Nom savant'), texte: val(r, 'Ton message'), photo: val(r, 'Photo'),
      musique: val(r, 'Musique'), donnees: val(r, 'Données atelier')
    });
  });
  return cartes;
}

function nouvelId() {
  return 'c' + Utilities.getUuid().replace(/-/g, '').slice(0, 11);
}

function trouver(f, c, id) {
  const n = f.getLastRow();
  if (!id || n < 2) return 0;
  const ids = f.getRange(2, c['Identifiant'] + 1, n - 1, 1).getDisplayValues();
  for (let i = 0; i < ids.length; i++) {
    if (String(ids[i][0]).trim() === id) return i + 2;
  }
  return 0;
}

/* Les cases sont au format texte : « 3/4 » reste « 3/4 » (et pas une date), « =… » n'est pas une formule. */
function texte(v, max) {
  return String(v == null ? '' : v).slice(0, max || 2000);
}

function enregistrer(f, k) {
  const c = colonnes(f);
  const id = /^[\w-]{4,40}$/.test(String(k.id || '')) ? String(k.id) : nouvelId();
  const ligne = trouver(f, c, id);
  const valeurs = {
    'Qui écrit ?': texte(k.qui, 40), 'Jour': texte(k.jour, 80), 'Rareté': texte(k.rarete, 30), 'Titre': texte(k.titre, 60),
    'Nom savant': texte(k.latin, 60), 'Ton message': texte(k.texte, 1000), 'Photo': texte(k.photo, 300),
    'Musique': texte(k.musique, 300), 'Identifiant': id, 'Données atelier': JSON.stringify(k.donnees || {}).slice(0, 2000)
  };
  const r = ligne || f.getLastRow() + 1;
  if (!ligne) f.getRange(r, c['Horodateur'] + 1).setValue(new Date());
  Object.keys(valeurs).forEach(function (h) {
    f.getRange(r, c[h] + 1).setNumberFormat('@').setValue(valeurs[h]);
  });
  return id;
}

function supprimer(f, id) {
  const ligne = trouver(f, colonnes(f), id);
  if (ligne) f.deleteRow(ligne);
}

/* Une photo envoyée par l'atelier (déjà réduite par la page) : rangée dans le Drive, lisible par lien. */
function photo(d) {
  const b64 = String(d.base64 || '');
  if (!b64 || b64.length > 15000000) throw new Error('photo trop lourde ou vide');
  const type = /^image\/(jpeg|png|webp|gif|heic|heif)$/.test(String(d.type)) ? String(d.type) : 'image/jpeg';
  const nom = String(d.nom || 'photo').replace(/[^\w.-]+/g, '_').slice(0, 60) || 'photo';
  const fichier = dossierPhotos().createFile(Utilities.newBlob(Utilities.base64Decode(b64), type, nom));
  fichier.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
  return { id: fichier.getId(), lien: 'https://drive.google.com/open?id=' + fichier.getId() };
}

/* Lien Spotify -> { type, id, titre, artiste, pochette } pour l'aperçu (même règle que publier.py). */
function musique(v) {
  v = String(v || '').trim();
  if (!v) return null;
  const SORTES = 'track|album|playlist|episode|show|artist';
  let url = '';
  let m = v.match(new RegExp('spotify:(' + SORTES + '):([A-Za-z0-9]{22})'));
  if (m) {
    url = 'https://open.spotify.com/' + m[1] + '/' + m[2];
  } else {
    m = v.match(/https?:\/\/(?:open\.spotify\.com|spotify\.link|spotify\.app\.link)\/[^\s"'<>]+/);
    if (!m) return null;
    url = m[0];
  }
  let typ = '', id = '';
  m = url.match(new RegExp('open\\.spotify\\.com/(?:intl-[a-z-]+/|embed/)?(' + SORTES + ')/([A-Za-z0-9]{22})'));
  if (m) { typ = m[1]; id = m[2]; }
  let info = {};
  try {
    const r = UrlFetchApp.fetch('https://open.spotify.com/oembed?url=' + encodeURIComponent(url), { muteHttpExceptions: true });
    if (r.getResponseCode() === 200) info = JSON.parse(r.getContentText()) || {};
  } catch (err) {
    info = {};
  }
  if (!id) {
    m = String((info.iframe_url || '') + ' ' + (info.html || '')).match(new RegExp('open\\.spotify\\.com/embed/(' + SORTES + ')/([A-Za-z0-9]{22})'));
    if (m) { typ = m[1]; id = m[2]; }
  }
  if (!id) return null;
  let titre = String(info.title || '').trim(), pochette = String(info.thumbnail_url || ''), artiste = '';
  try {
    const page = UrlFetchApp.fetch('https://open.spotify.com/' + typ + '/' + id, { muteHttpExceptions: true }).getContentText();
    const mt = metas(page);
    titre = titre || mt['og:title'] || '';
    pochette = pochette || mt['og:image'] || '';
    if (typ === 'track') artiste = mt['music:musician_description'] || '';
    if (!artiste && (typ === 'track' || typ === 'album')) artiste = String(mt['og:description'] || '').split(' · ')[0];
  } catch (err) {
    // pas grave : la publication réessaiera
  }
  if (typ === 'playlist') artiste = 'Playlist';
  else if (typ === 'episode' || typ === 'show') artiste = 'Podcast';
  if (!/^https:\/\/[\w.-]+\.(scdn\.co|spotifycdn\.com)\//.test(pochette)) pochette = '';
  return { type: typ, id: id, titre: titre.slice(0, 80), artiste: String(artiste).trim().slice(0, 80), pochette: pochette };
}

function metas(page) {
  const res = {};
  (String(page).match(/<meta\b[^>]*>/gi) || []).forEach(function (b) {
    const k = b.match(/\b(?:property|name)\s*=\s*(?:"([^"]*)"|'([^']*)')/i);
    const v = b.match(/\bcontent\s*=\s*(?:"([^"]*)"|'([^']*)')/i);
    if (!k || !v) return;
    const cle = (k[1] || k[2] || '').toLowerCase();
    if (!(cle in res)) res[cle] = entites(v[1] != null ? v[1] : v[2]).trim();
  });
  return res;
}

function entites(t) {
  return String(t)
    .replace(/&#(\d+);/g, function (_, n) { return String.fromCharCode(+n); })
    .replace(/&#x([0-9a-f]+);/gi, function (_, n) { return String.fromCharCode(parseInt(n, 16)); })
    .replace(/&quot;/g, '"').replace(/&#39;|&apos;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
}

/* ---------- Collection de Lidie ----------
   Le site de Lidie envoie ce qu'elle a ouvert sur un appareil, avec un jeton tiré de son code
   (sans le code, impossible de le fabriquer) ; le script l'ajoute à ce qui est déjà gardé et
   renvoie le tout. On n'enlève jamais rien : une pochette ouverte sur un appareil l'est partout.
   La feuille ne garde qu'une empreinte du jeton. Pour tout remettre à zéro : supprimer l'onglet. */
function feuilleCollection() {
  const classeur = SpreadsheetApp.getActiveSpreadsheet();
  let f = classeur.getSheetByName(ONGLET_COLLECTION);
  if (!f) f = classeur.insertSheet(ONGLET_COLLECTION);
  if (f.getLastRow() === 0) f.appendRow(ENTETES_COLLECTION);
  return f;
}

function liste(v) {
  let l = v;
  if (typeof v === 'string') {
    try { l = JSON.parse(v || '[]'); } catch (err) { l = []; }
  }
  if (!Array.isArray(l)) return [];
  return l.filter(function (x) { return typeof x === 'string' && x && x.length <= 120; }).slice(0, 3000);
}

function unir(a, b) {
  const vu = {};
  const res = [];
  a.concat(b).forEach(function (x) {
    if (!vu[x]) { vu[x] = true; res.push(x); }
  });
  return res;
}

function collection(d) {
  const jeton = String(d.jeton || '');
  if (!/^[0-9a-f]{64}$/.test(jeton)) return { ok: false, erreur: 'jeton' };
  const empreinte = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, 'lidie-master|' + jeton)
    .map(function (o) { return ('0' + (o & 255).toString(16)).slice(-2); }).join('').slice(0, 24);
  const verrou = LockService.getScriptLock();
  verrou.waitLock(20000);
  try {
    const f = feuilleCollection();
    const n = f.getLastRow();
    const lignes = n > 1 ? f.getRange(2, 1, n - 1, 5).getDisplayValues() : [];
    let r = 0;
    for (let i = 0; i < lignes.length; i++) {
      if (String(lignes[i][0]).trim() === empreinte) { r = i + 2; break; }
    }
    if (!r && lignes.length >= 10) return { ok: false, erreur: 'plein' };  // garde-fou : une ligne par code
    const avant = r ? lignes[r - 2] : ['', '[]', '[]', '[]', ''];
    const c = {
      ouvertes: unir(liste(avant[1]), liste(d.ouvertes)),
      vues: unir(liste(avant[2]), liste(d.vues)),
      oeufs: unir(liste(avant[3]), liste(d.oeufs))
    };
    const neuf = !r || c.ouvertes.length !== liste(avant[1]).length || c.vues.length !== liste(avant[2]).length || c.oeufs.length !== liste(avant[3]).length;
    if (neuf) {
      const ligne = r || n + 1;
      f.getRange(ligne, 1, 1, 4).setNumberFormat('@')
        .setValues([[empreinte, JSON.stringify(c.ouvertes), JSON.stringify(c.vues), JSON.stringify(c.oeufs)]]);
      f.getRange(ligne, 5).setValue(new Date());
    }
    return { ok: true, collection: c };
  } finally {
    verrou.releaseLock();
  }
}
