"""Conseils que Jauge ne peut pas appliquer lui-même, et réglages populaires volontairement écartés.

Les pilotes NVIDIA et AMD n'offrent pas de moyen officiel et sûr pour qu'une autre app change leurs réglages :
Jauge explique quoi régler et ouvre le bon panneau, sans faire semblant de l'avoir fait.
"""

GPU_GUIDES = {
    "nvidia": [
        {"name": "NVIDIA Reflex dans le jeu",
         "where": "Options graphiques du jeu (Valorant, Fortnite, CS2, Apex, Overwatch 2...)",
         "what": "Mettre « NVIDIA Reflex Low Latency » sur Activé (ou Activé + Boost si le processeur limite).",
         "benefit": "Supprime la file d'attente d'images entre processeur et carte graphique quand la carte est à fond. "
                    "NVIDIA et les tests indépendants mesurent une baisse nette de la latence du clic à l'écran.",
         "gains": ("Latence",), "impact": "Élevé", "proof": "Mesurable", "risk": "Faible",
         "downsides": "Seulement dans les jeux qui l'intègrent. Boost augmente un peu la consommation.",
         "sources": (("NVIDIA : présentation de Reflex", "https://www.nvidia.com/en-us/geforce/news/reflex-low-latency-platform/"),)},
        {"name": "Mode faible latence (jeux sans Reflex)",
         "where": "Panneau de configuration NVIDIA > Gérer les paramètres 3D (ou l'app NVIDIA > Graphiques)",
         "what": "« Mode faible latence » sur Activé ou Ultra. Inutile dans un jeu qui a Reflex : Reflex prend le dessus.",
         "benefit": "Limite le nombre d'images préparées à l'avance par le processeur : moins de latence quand la carte "
                    "graphique est le facteur limitant.",
         "gains": ("Latence",), "impact": "Variable", "proof": "Mesurable", "risk": "Faible",
         "downsides": "Peut baisser un peu les FPS quand c'est le processeur qui limite.",
         "sources": (("NVIDIA : référence des paramètres 3D", "https://www.nvidia.com/content/Control-Panel-Help/vLatest/en-us/mergedProjects/nv3D/Manage_3D_Settings_(reference).htm"),)},
        {"name": "G-SYNC + V-Sync du pilote + limite de FPS",
         "where": "Panneau NVIDIA > Configurer G-SYNC, puis Gérer les paramètres 3D",
         "what": "G-SYNC activé, « Synchronisation verticale » sur Activé dans le pilote (désactivée dans le jeu), et "
                 "une limite de FPS environ 3 images sous la fréquence de l'écran (ex. 141 pour 144 Hz).",
         "benefit": "Les tests de latence de Blur Busters montrent que c'est la combinaison qui supprime la déchirure "
                    "sans ajouter la latence du V-Sync classique. Reflex pose la limite tout seul.",
         "gains": ("Fluidité", "Latence"), "impact": "Élevé", "proof": "Mesurable", "risk": "Faible",
         "downsides": "Il faut un écran G-SYNC ou « compatible G-SYNC ».",
         "sources": (("Blur Busters : réglages G-SYNC optimaux", "https://blurbusters.com/gsync/gsync101-input-lag-tests-and-settings/14/"),)},
    ],
    "amd": [
        {"name": "Radeon Anti-Lag",
         "where": "AMD Software: Adrenalin > Jeux > Graphiques (ou réglage Anti-Lag 2 dans le jeu s'il le propose)",
         "what": "Activer Radeon Anti-Lag. Si le jeu propose « AMD Anti-Lag 2 », l'activer dans le jeu.",
         "benefit": "Réduit la latence quand la carte graphique est le facteur limitant, en évitant que le processeur "
                    "prenne trop d'avance. Anti-Lag 2, intégré au jeu, va plus loin.",
         "gains": ("Latence",), "impact": "Variable", "proof": "Mesurable", "risk": "Faible",
         "downsides": "Anti-Lag 2 seulement dans les jeux qui l'intègrent.",
         "sources": (("AMD : Radeon Anti-Lag", "https://www.amd.com/en/products/software/adrenalin/radeon-software-anti-lag.html"),
                     ("AMD : configurer Anti-Lag, Boost et Chill", "https://www.amd.com/en/resources/support-articles/faqs/DH3-033.html"))},
        {"name": "AMD FreeSync",
         "where": "Menu de l'écran (OSD) puis AMD Software > Affichage",
         "what": "Activer FreeSync dans le menu de l'écran, puis dans AMD Software. Limiter les FPS un peu sous la "
                 "fréquence de l'écran.",
         "benefit": "L'écran suit le rythme du jeu : plus de déchirure ni de saccades quand les FPS varient.",
         "gains": ("Fluidité",), "impact": "Élevé", "proof": "Mesurable", "risk": "Faible",
         "downsides": "Il faut un écran FreeSync. Rare scintillement aux FPS très bas.",
         "sources": (("AMD : activer FreeSync", "https://www.amd.com/en/resources/support-articles/faqs/DH-013.html"),)},
    ],
    "all": [
        {"name": "Pilote graphique à jour",
         "where": "App NVIDIA, AMD Software ou Intel Graphics Software",
         "what": "Installer le dernier pilote stable de la marque (pas celui de Windows Update).",
         "benefit": "Les pilotes apportent des corrections de performances jeu par jeu, parfois importantes sur les "
                    "nouveaux jeux.",
         "gains": ("FPS", "Stabilité"), "impact": "Variable", "proof": "Variable", "risk": "Faible",
         "downsides": "Un nouveau pilote peut rarement apporter un bug : on peut revenir à l'ancien.",
         "sources": ()},
    ],
}

GPU_APPS = {
    "nvidia": [("Ouvrir l'app NVIDIA", [r"%ProgramFiles%\NVIDIA Corporation\NVIDIA app\CEF\NVIDIA app.exe"]),
               ("Ouvrir le panneau NVIDIA", [r"shell:AppsFolder\NVIDIACorp.NVIDIAControlPanel_56jybvy8sckqj!NVIDIACorp.NVIDIAControlPanel",
                                            r"%ProgramFiles%\NVIDIA Corporation\Control Panel Client\nvcplui.exe"])],
    "amd": [("Ouvrir AMD Software", [r"%ProgramFiles%\AMD\CNext\CNext\RadeonSoftware.exe"])],
    "intel": [],
}

REJECTED = [
    ("Désactiver l'algorithme de Nagle (TCPNoDelay, TcpAckFrequency)",
     "Les jeux en ligne récents passent par UDP, que ce réglage ne touche pas, et les jeux en TCP le désactivent "
     "déjà eux-mêmes. Aucun gain mesuré de façon fiable."),
    ("NetworkThrottlingIndex et SystemResponsiveness",
     "Ces valeurs règlent le service multimédia de Windows (MMCSS), pas la connexion des jeux. Je n'ai trouvé aucune "
     "mesure sérieuse montrant un gain en jeu."),
    ("HPET, « useplatformclock », « disabledynamictick » (bcdedit)",
     "Modifie le démarrage de Windows. Les tests trouvent un effet nul ou négatif selon le PC."),
    ("Plan « Performances ultimes »",
     "Pensé pour les stations de travail. Sur un PC de jeu, l'effet est quasi le même que le mode « Performances "
     "optimales », que Jauge règle déjà."),
    ("Couper des services (SysMain, Windows Search, Spouleur...)",
     "Ce sont des services utiles à Windows, sans gain démontré sur un SSD. Risque de fonctions cassées."),
    ("Couper Windows Defender ou Windows Update",
     "Risque de sécurité élevé pour un gain non démontré. Le mode Jeu évite déjà les installations pendant une partie."),
    ("« Nettoyeurs de RAM » et outils de résolution de minuterie",
     "Windows gère déjà la mémoire, et les jeux demandent eux-mêmes la précision de minuterie dont ils ont besoin."),
    ("Priorité « Haute » forcée, Win32PrioritySeparation",
     "Aucun gain mesuré de façon fiable ; peut priver le son ou les pilotes de temps processeur."),
    ("Supprimer le fichier d'échange",
     "Peut faire planter les jeux qui manquent de mémoire. Aucun gain de FPS."),
    ("Scripts de « debloat » qui suppriment des applis Windows",
     "Souvent irréversible, sans effet sur les FPS une fois les applis inactives."),
]
