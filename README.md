# Jauge

Optimisation gaming pour Windows 10 et 11, prudente et transparente : seulement des réglages dont l'intérêt est
documenté (Microsoft, NVIDIA, AMD, Blur Busters, tests indépendants), chacun réversible, avec une fiche complète.

- **Accueil** : grande jauge des FPS mesurés (échelle = fréquence de l'écran, jamais de score inventé), ce qu'il reste
  à faire, état du matériel (carte, écrans, mémoire XMP / EXPO, Resizable BAR, en lecture seule), point de restauration.
- **Optimisations** : réglages Windows en lignes, avec la valeur actuelle et une fiche à droite (maintenant / après,
  gain, risque, fonctionnement, sources). Activer = compatibilité, lecture, photo de l'état d'avant, écriture,
  relecture. Désactiver = remise de la photo d'avant, puis relecture.
- **Carte graphique** : 4 réglages du pilote NVIDIA par NVAPI (outil officiel de NVIDIA, MIT) et conseils à appliquer
  soi-même (Reflex dans le jeu, G-SYNC, pilote AMD : ADLX pas encore branché).
- **Mesure** : FPS moyen, 1 % low et 0,1 % low d'un jeu avec PresentMon (Intel, MIT, livré avec Jauge),
  comparaison avec la mesure précédente et liste des optimisations changées entre les deux.
- **Réseau** : mesure du ping vers la box et vers Internet ; aucun « tweak réseau » non prouvé.
- **Démarrage** : programmes lancés avec Windows (même mécanisme que le Gestionnaire des tâches).
- **Réglages** : mise à jour automatique, liste des réglages volontairement écartés et pourquoi.
- **Ctrl + K** : recherche dans toutes les pages.

L'app demande les droits administrateur au lancement. Les valeurs d'avant sont gardées dans `%APPDATA%\Jauge\etat.json`.

## Développement

    python -m venv .venv && .venv\Scripts\pip install PySide6-Essentials pytest
    .venv\Scripts\python main.py          # vrai PC (lancer en administrateur pour tout tester)
    set JAUGE_DEMO=1 & .venv\Scripts\python main.py   # faux PC en mémoire, rien n'est touché
    .venv\Scripts\python -m pytest -q tests
    .venv\Scripts\python tools\probe.py    # lecture seule de ce que Jauge voit
    python tools/shots.py DOSSIER          # captures de toutes les pages sur le faux PC

Installeur : `pwsh -File packaging\build.ps1` (PyInstaller puis Inno Setup, installe dans `D:\Apps\Jauge`).
Chaque envoi sur `main` fabrique et publie l'installeur sur GitHub (mise à jour automatique des apps installées).
