# Jauge

Optimisation gaming pour Windows 10 et 11, prudente et transparente : seulement des réglages dont l'intérêt est
documenté (Microsoft, NVIDIA, AMD, Blur Busters, tests indépendants), chacun réversible, avec une fiche complète.

- **Tableau de bord** : carte graphique, processeur, écran (fréquence actuelle et maximale), optimisations actives,
  ce qu'il faut regarder en premier, point de restauration, « Tout remettre comme avant ».
- **Optimisations** : 14 réglages réels, dont 4 du pilote NVIDIA par NVAPI (outil officiel de NVIDIA, MIT). Chaque interrupteur affiche l'état relu dans Windows. Activer = compatibilité,
  lecture, photo de l'état d'avant, écriture, relecture. Désactiver = remise de la photo d'avant, puis relecture.
- **Mesure** : FPS moyen, 1 % low et 0,1 % low d'un jeu avec PresentMon (Intel, MIT, livré avec Jauge),
  comparaison avec la mesure précédente et liste des optimisations changées entre les deux.
- **Carte graphique** : conseils à régler soi-même (Reflex dans le jeu, G-SYNC, pilote AMD : ADLX pas encore branché).
- **Matériel** (tableau de bord) : vitesse de la mémoire (XMP / EXPO) et Resizable BAR, en lecture seule.
- **Démarrage** : programmes lancés avec Windows (même mécanisme que le Gestionnaire des tâches).
- **Réseau** : mesure du ping vers la box et vers Internet ; aucun « tweak réseau » non prouvé.
- **Réglages** : mise à jour automatique, liste des réglages volontairement écartés et pourquoi.

L'app demande les droits administrateur au lancement. Les valeurs d'avant sont gardées dans `%APPDATA%\Jauge\etat.json`.

## Développement

    python -m venv .venv && .venv\Scripts\pip install PySide6-Essentials pytest
    .venv\Scripts\python main.py          # vrai PC (lancer en administrateur pour tout tester)
    set JAUGE_DEMO=1 & .venv\Scripts\python main.py   # faux PC en mémoire, rien n'est touché
    .venv\Scripts\python -m pytest -q tests
    .venv\Scripts\python tools\probe.py    # lecture seule de ce que Jauge voit

Installeur : `pwsh -File packaging\build.ps1` (PyInstaller puis Inno Setup, installe dans `D:\Apps\Jauge`).
Chaque envoi sur `main` fabrique et publie l'installeur sur GitHub (mise à jour automatique des apps installées).
