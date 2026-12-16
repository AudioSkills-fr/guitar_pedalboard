# Guitar Pedalboard

Un pedalboard pour guitare, écrit en Python : le son de ta guitare (ou d'un fichier audio) passe dans une chaîne de pédales, et tu entends le résultat en direct.

Cette version est faite pour débuter. Elle contient deux pédales :

- **Accordeur** : affiche la note que tu joues, sans toucher au son ;
- **Mon gain** : monte ou baisse le volume. C'est la première pédale de la série AudioSkills, celle de la vidéo sur le gain.

Ensuite, c'est à toi d'écrire tes propres pédales.

## 1. Installer Python

Il te faut **Python 3.9 ou plus récent**.

- **Windows** : télécharge Python sur [python.org](https://www.python.org/downloads/) (bouton *Download Python install manager*), ouvre le fichier téléchargé et suis ce qu'il propose ; s'il demande d'ajouter Python au PATH, réponds oui. Si tu prends plutôt l'ancien installeur (*standalone installer*), **coche « Add python.exe to PATH »** en bas de la première fenêtre avant de cliquer sur *Install Now*.
- **macOS** : télécharge Python sur [python.org](https://www.python.org/downloads/) et lance l'installeur, même si ton Mac a déjà un Python : celui fourni par Apple (il répond `Python 3.9.6`) ne peut pas afficher la fenêtre du pedalboard. Ferme ensuite le Terminal et rouvre-le.
- **Linux (Ubuntu / Debian)** : la commande `apt` est donnée plus bas, avec l'installation.

Pour vérifier, tape dans un terminal `python --version` (Windows) ou `python3 --version` (macOS, Linux) : le numéro de version s'affiche.

Sous Windows, si `python` n'est pas reconnu : ferme le terminal et rouvre-le. Si ça ne suffit pas, tape `py` à la place de `python` (`py --version`, `py -m venv .venv`).

## 2. Télécharger le pedalboard

Sur la page GitHub du projet, clique sur le bouton vert **Code**, puis :

- **Download ZIP** : dézippe le fichier (sous Windows : clic droit, *Extraire tout*), range le dossier dans *Documents* et renomme-le `guitar_pedalboard` ;
- ou, si tu as git, copie l'adresse et tape dans un terminal, depuis *Documents* :

```
git clone https://github.com/AudioSkills-fr/guitar_pedalboard.git
```

Dans le bon dossier, tu vois directement `main.py` et `requirements.txt`. Si tu ne vois qu'un autre dossier, c'est lui le vrai : remonte-le d'un cran.

## 3. Installer les bibliothèques et lancer

Les commandes se tapent dans un terminal ouvert **dans le dossier du projet**, celui qui contient `main.py`.

### Windows

Dans l'Explorateur de fichiers, ouvre le dossier `guitar_pedalboard`, clique dans la barre d'adresse, tape `cmd` puis Entrée : une fenêtre noire (l'Invite de commandes) s'ouvre directement dans le dossier. Tape ensuite :

```
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

### macOS

Ouvre le Terminal et va dans le dossier : tape `cd Documents/guitar_pedalboard` (ou tape `cd` suivi d'un espace, fais glisser le dossier dans la fenêtre du Terminal, puis Entrée). Ensuite :

```
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

### Linux (Ubuntu / Debian)

Ouvre un terminal et va dans le dossier (`cd Documents/guitar_pedalboard`), puis :

```
sudo apt update
sudo apt install python3 python3-venv python3-tk libportaudio2
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

### Ce que tu dois voir

- après la ligne avec `activate` : `(.venv)` apparaît au début de la ligne ;
- après `pip install` : une ligne qui commence par `Successfully installed` ;
- après `python main.py` : la fenêtre « Guitar Pedalboard » s'ouvre.

Les fois suivantes, rouvre le terminal dans le dossier du projet, active l'environnement (la ligne avec `activate`), puis lance `python main.py`. Ne double-clique pas sur `main.py` : la fenêtre se refermerait tout de suite.

### Avec PyCharm

1. *File › Open…*, puis choisis le dossier `guitar_pedalboard`.
2. En bas à droite de la fenêtre, vérifie que l'interpréteur Python est celui du dossier `.venv`. Sinon, clique dessus, puis *Add New Interpreter › Add Local Interpreter*, et choisis le Python du dossier `.venv`.
3. Clic droit sur `main.py`, puis *Run 'main'*.

## Utiliser le pedalboard

Le son va de gauche à droite :

1. **Entrée** (à gauche) : choisis ta guitare (la carte son où elle est branchée) ou un fichier audio ;
2. **les pédales** (au centre) : clique sur la pédale en pointillés « + Ajouter un effet » ;
3. **Sortie** (à droite) : la carte son où tu écoutes, et le volume.

Clique sur **▶ Jouer**, puis tourne les boutons des pédales (clique et glisse vers le haut ou le bas). Tu peux changer l'ordre des pédales en faisant glisser « ⠿ Étape », ou avec ◀ ▶. Le bouton rond rouge enregistre ce que tu entends dans un fichier WAV.

Sans carte son, le pedalboard prend le micro de l'ordinateur : mets un casque avant de cliquer sur ▶ Jouer, sinon le son tourne en boucle et siffle (c'est le larsen). Tu peux aussi essayer sans guitare, avec un fichier audio.

## Les fichiers du projet

```
guitar_pedalboard/
├── main.py              lance l'application
├── model/               là où tu travailles
│   ├── mon_gain.py      la pédale « Mon gain » (le modèle à copier)
│   ├── registry.py      la liste des pédales du menu
│   ├── tuner.py         la pédale « Accordeur »
│   ├── base_effect.py   ce que toute pédale sait faire (réglages, presets)
│   ├── pedalboard.py    la chaîne de pédales
│   └── board_presets.py les presets de pedalboard (toute la chaîne)
├── view/                ce qu'on voit à l'écran
│   ├── main_view.py     le pedalboard
│   ├── base_view.py     le dessin d'une pédale
│   ├── effect_views.py  l'écran de l'accordeur
│   └── widgets.py       boutons, LED, footswitch, VU-mètres
├── controller/          relie l'écran aux pédales
│   ├── stack_controller.py   ajouter, retirer, déplacer une pédale
│   └── effect_controller.py  régler une pédale
├── theme.py             les couleurs (thèmes Clair et Sombre)
├── audio_io.py          le moteur audio (carte son, niveaux, enregistrement)
├── audio_file.py        la lecture des fichiers audio
├── app_settings.py      les réglages mémorisés
├── macos_audio.py       l'autorisation micro de macOS (vérifiée au démarrage)
├── requirements.txt     les bibliothèques à installer
└── LICENSE              la licence (MIT)
```

## Ajouter ta propre pédale

1. Copie `model/mon_gain.py` dans `model/`, sous un nouveau nom, par exemple `model/ma_pedale.py`.
2. Dans ce nouveau fichier, change le nom de la classe (`MonGain` devient `MaPedale`) et le nom affiché (`name = "Ma pédale"`), puis écris ton traitement dans `process`, sans oublier le `return` à la fin.
3. Dans `model/registry.py`, ajoute l'import en haut et une ligne dans `EFFECT_REGISTRY`, avec exactement le même nom que dans `name` :

```python
from .ma_pedale import MaPedale

EFFECT_REGISTRY = {
    "Accordeur": TunerEffect,
    "Mon gain": MonGain,
    "Ma pédale": MaPedale,
}
```

Relance `python main.py` : ta pédale apparaît dans le menu « + Ajouter un effet ».

Deux choses à savoir quand tu changes les réglages de ta pédale :

- si tu changes `parameters`, adapte aussi `presets` : chaque nom utilisé dans un preset doit exister dans `parameters` (sinon la pédale ne s'ajoute pas, et l'erreur s'affiche dans le terminal) ;
- le premier preset est celui qui est chargé quand on ajoute la pédale (pour « Mon gain » : « Boost », gain 2.0).

## Les thèmes

Deux thèmes sont fournis :

- **Clair** (par défaut) : le look des vidéos ;
- **Sombre** : fond bleu nuit.

Pour changer, clique sur **⚙ Réglages** (en bas à droite) puis choisis le thème. L'application redémarre pour l'appliquer.

## Les erreurs les plus courantes

**`ModuleNotFoundError: No module named 'numpy'`**
L'environnement `.venv` n'est pas activé, ou ton éditeur (PyCharm, VS Code) utilise un autre Python. Active l'environnement (voir plus haut) avant `python main.py`, ou choisis le Python du dossier `.venv` comme interpréteur dans ton éditeur.

**`No module named 'tkinter'` (ou `'_tkinter'`)**
Ce Python n'a pas Tkinter, qui dessine la fenêtre. Sous Linux : `sudo apt install python3-tk`. Sur macOS : installe Python depuis python.org (ou, avec Homebrew, `brew install python-tk`). Supprime ensuite le dossier `.venv` et refais l'étape 3.

**« l'exécution de scripts est désactivée sur ce système » (Windows)**
Tu es dans PowerShell. Ferme cette fenêtre et ouvre l'Invite de commandes comme à l'étape 3 (tape `cmd` dans la barre d'adresse du dossier).

**`can't open file '…main.py'`**
Le terminal n'est pas dans le bon dossier. Rouvre-le dans le dossier qui contient `main.py` (voir l'étape 3).

**`macOS … or later required, have instead …` ou « Ce Python utilise un Tk trop ancien »**
Tu utilises le Python fourni par Apple. Installe Python depuis python.org, ouvre un nouveau Terminal, supprime le dossier `.venv` (`rm -rf .venv`) et refais l'étape 3.

**« L'audio n'est pas disponible sur cet ordinateur »**
La bibliothèque audio n'a pas pu se charger. Sous Linux, il manque souvent PortAudio : `sudo apt install libportaudio2`, puis relance. Sinon, vérifie que l'environnement `.venv` est activé et que `python -m pip install -r requirements.txt` s'est bien passé.

**Des lignes `ALSA lib …` ou `jack server is not running` dans le terminal (Linux)**
C'est normal : le système audio de Linux écrit ces messages quand le pedalboard cherche les cartes son. Tu peux les ignorer.

**Pas de son**
Vérifie la carte son choisie dans le panneau **Entrée** (à gauche) et dans le panneau **Sortie** (à droite), puis clique sur ▶ Jouer. La guitare peut être branchée sur l'entrée 1 ou sur l'entrée 2 de la carte son. Si le son hache, choisis un buffer plus grand dans ⚙ Réglages.
Sur macOS : au premier ▶ Jouer, le système demande si le Terminal (ou PyCharm, VS Code) peut utiliser le micro : accepte. Si tu as refusé, ou si le niveau d'entrée reste vide : *Réglages Système › Confidentialité et sécurité › Microphone*, active le Terminal (ou ton éditeur), puis relance le pedalboard.

**« Le pedalboard n'entend pas l'entrée audio » (macOS)**
Le pedalboard pose la question à macOS à chaque démarrage et ouvre cette fenêtre si la réponse est non, en nommant l'application à autoriser. Il n'y a donc rien à deviner : suis les étapes affichées.

Ce qui se passe : macOS sert du silence parfait à une application qui n'a pas l'autorisation « Microphone », sans afficher la moindre erreur. Les diodes de la carte son réagissent (elle reçoit bien la guitare), mais le VU-mètre **Niveau d'entrée** ne bouge pas. Et un refus est définitif : la question n'est plus jamais reposée.

Le piège : cette autorisation appartient à l'application **qui lance** le pedalboard, pas à Python. Si tu tapes `python main.py` dans le Terminal, c'est le **Terminal** qu'il faut autoriser — chercher « Python » dans les Réglages Système ne donne rien.

Va dans *Réglages Système › Confidentialité et sécurité › Microphone*, active le Terminal (ou PyCharm, VS Code…), **quitte-le complètement** (⌘Q, sinon le changement ne prend pas), rouvre-le et relance `python main.py`. En attendant, la source **Fichier audio** fonctionne : elle ne passe pas par l'entrée de la carte son.

**Le son de la guitare arrive en retard (Windows)**
Sous Windows, il y a un léger retard entre la corde et le son : c'est normal avec les pilotes audio standard de Windows, et le réglage « Buffer » n'y change presque rien. Avec un fichier audio, ça ne gêne pas.

**Le son s'arrête tout seul**
Le message « Le son s'est arrêté » apparaît en bas de la fenêtre : ta pédale a provoqué une erreur (le détail est dans le terminal, avec le numéro de la ligne), ou la carte son a été débranchée. Corrige ton fichier, relance `python main.py`, puis clique sur ▶ Jouer.

**La fenêtre est un peu floue, ou les textes débordent**
Sous Windows, avec un écran réglé à 125 % ou 150 %, la fenêtre est un peu floue : c'est normal. Sous Linux, avec un écran réglé à 200 %, les textes peuvent déborder : repasse l'affichage à 100 % le temps d'utiliser le pedalboard.

## AudioSkills

Les vidéos qui vont avec ce projet sont sur AudioSkills (audioskills.fr) : https://audioskills.fr

## Licence

Ce projet est sous licence MIT (fichier `LICENSE`) : tu peux l'utiliser, le modifier et le partager librement, à condition de garder la mention « Copyright (c) 2026 AudioSkills ».
