# Contrôle du paquet public / Public package check

Le contrôle porte sur les fichiers publics du projet, le contenu décompressé de
l’exécutable et l’archive `SkelloMoney-GitHub.zip`.

- Les véritables `.env`, sessions et ajouts manuels ont été déplacés vers le dossier privé de l’application.
- L’environnement Python, les caches et les journaux de compilation sont hors du projet.
- Les sources et ressources publiques ne contiennent pas le lien personnel Skello, le chemin du profil utilisateur ni les adresses d’auteur Git recherchées.
- L’exécutable a été inspecté, y compris ses archives Python internes : les mêmes données privées n’y ont pas été détectées.
- L’archive suit une liste explicite de fichiers ; un manifeste SHA-256 en décrit le contenu.
- L’archive ne contient ni `.git`, ni historique, ni métadonnées d’auteur Git. Le dépôt local d’origine conserve son historique : utiliser l’archive pour créer un nouveau dépôt public.

Le contrôle n’est valable que pour les fichiers préparés ici. Toute nouvelle
sauvegarde, capture, pièce jointe ou modification doit être contrôlée avant partage.
`prepare_release.py` vérifie les sources et reconstruit le paquet public à partir
de la liste autorisée ; il ne remplace pas l’inspection approfondie des nouveaux
exécutables. Les captures de vrais plannings ne doivent pas être ajoutées au dépôt.

The public source, executable contents and release archive were checked for the
known private calendar link, local profile paths and Git author email addresses.
None were detected in the prepared package. Personal data and development files
remain outside the project. Git history is excluded from the ZIP; the original
local repository keeps its history. Use the ZIP to create a fresh public repository.
Recheck any future changes before sharing.
