# Lidie Master

Des pochettes de cartes à déchirer chaque jour, du samedi 19 décembre au vendredi 22 janvier : une par personne (Zo, Nat, Aly), à sa couleur.

- **Le site** : https://kalyssia.github.io/lidie-master/
- **Les cartes** arrivent par un formulaire Google. GitHub publie tout seul les nouvelles cartes trois fois par jour (vers 18 h 10, 23 h 40 et 6 h 40, heure de Bruxelles). Les cartes d’un jour ne sont mises en ligne qu’à partir de 18 h la veille : rien ne se lit en avance.
- **Publier tout de suite** : onglet *Actions* → *Publier les pochettes* → *Run workflow*. Si une publication échoue, ouvre-la et clique *Re-run failed jobs* : en attendant, le site en ligne reste tel quel.
- **Une pochette par personne** : chaque envoi du formulaire fait une carte. Pour mettre plusieurs cartes dans ta pochette d’un jour, envoie le formulaire plusieurs fois avec le même jour. Un jour sans carte de personne, il reste la pochette du carnet.
- **Le code** : le secret `CODE_SITE` (Settings → Secrets and variables → Actions) ferme le site. Les cartes et les photos sont alors chiffrées avec ce code, et la page demande le code avant de s’ouvrir ; elle le retient ensuite sur l’appareil. Une date s’écrit comme on veut (07/03/2004, 7.3.04, 7 mars 2004…). Pour changer le code, change le secret puis relance la publication. Sans secret, le site est ouvert à tous.
- **Dates, prénoms, titre, indice du code et pochette d’essai** : fichier `reglages.json`. La pochette d’essai disparaît d’elle-même le premier jour.
- **Images** : chaque carte peut avoir une photo ou un dessin, ou une illustration du carnet choisie dans le formulaire. Tout est facultatif : sans image, la carte garde juste le texte.
- **Cartes d’exemple** : la pochette d’essai montre un exemple de Zo, Nat et Aly. Leurs images sont dans le dossier `exemples/`.
