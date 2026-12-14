# Lidie Master

Des pochettes de cartes à déchirer chaque jour, du samedi 19 décembre au vendredi 22 janvier : une par jour, préparée à tour de rôle par Zo, Nat et Aly, à la couleur de la personne du jour.

- **Le site** : https://kalyssia.github.io/lidie-master/
- **Les cartes** arrivent par un formulaire Google. GitHub publie tout seul les nouvelles cartes trois fois par jour (vers 18 h 10, 23 h 40 et 6 h 40, heure de Bruxelles). Les cartes d’un jour ne sont mises en ligne qu’à partir de 18 h la veille : rien ne se lit en avance.
- **Publier tout de suite** : onglet *Actions* → *Publier les pochettes* → *Run workflow*. Si une publication échoue, ouvre-la et clique *Re-run failed jobs* : en attendant, le site en ligne reste tel quel.
- **À tour de rôle** : Zo le samedi 19 décembre, Nat le 20, Aly le 21, puis on recommence (dans l’ordre de `auteurs` de `reglages.json`). Chaque envoi du formulaire fait une carte : pour en mettre plusieurs dans ta pochette, envoie le formulaire plusieurs fois avec le même jour. Un jour sans carte, la pochette garde la note du carnet.
- **Le formulaire** commence par « Qui écrit ? », puis envoie chacune vers sa section, où la question « Jour (Zo) », « Jour (Nat) » ou « Jour (Aly) » ne propose que ses jours. La publication prend la question « Jour… » qui a été remplie (un formulaire avec une seule question « Jour » marche aussi).
- **Raretés** : commune, rare (reflets nacrés), très rare (bord doré et paillettes) et légendaire : la carte tremble, puis explose en paillettes quand on la retourne. Une légendaire passe toujours en dernier dans sa pochette.
- **Le code** : le secret `CODE_SITE` (Settings → Secrets and variables → Actions) ferme le site. Les cartes et les photos sont alors chiffrées avec ce code, et la page demande le code avant de s’ouvrir ; elle le retient ensuite sur l’appareil. Une date s’écrit comme on veut (07/03/2004, 7.3.04, 7 mars 2004…). Pour changer le code, change le secret puis relance la publication. Sans secret, le site est ouvert à tous.
- **Dates, prénoms, titre, indice du code et pochette d’essai** : fichier `reglages.json`. La pochette d’essai disparaît d’elle-même le premier jour.
- **Images** : chaque carte peut avoir une photo ou un dessin, ou une illustration du carnet choisie dans le formulaire. Tout est facultatif : sans image, la carte garde juste le texte.
- **Musique** : question facultative « Musique (lien Spotify, facultatif) » dans le formulaire. On y colle le lien d’un titre, d’un album ou d’une playlist (dans Spotify : Partager → Copier le lien). À la publication, le titre, l’artiste et la pochette sont retrouvés tout seuls. La carte montre un disque et deux boutons : un extrait à écouter sur place (parfois 30 secondes seulement) et l’ouverture dans Spotify.
- **Cartes d’exemple** : la pochette d’essai montre un exemple de Zo, Nat et Aly, une carte avec une musique et une légendaire. Leurs images sont dans le dossier `exemples/`.
- **Icônes** : le trèfle de l’onglet et de l’écran d’accueil du téléphone est dans le dossier `icones/`.
