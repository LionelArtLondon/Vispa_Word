# Vispa Word

Traitement de texte simple, hors ligne, pour Windows et Android. Interface claire, en français.

Vispa Word ouvre un fichier `.docx`, permet de modifier le texte, l'alignement et la mise en forme de base, enregistre en `.docx` et exporte en PDF. Aucune connexion Internet n'est requise à l'exécution.

## Windows

Prérequis : Python 3.12 64 bits.

```powershell
cd Vispa_Word
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m vispa_word
```

Ou double-cliquez sur **Lancer Vispa Word.cmd**. L'icône de la fenêtre est `assets/icons/vispa_word.ico`.

Pour appliquer cette icône au raccourci du Bureau **Vispa Word.lnk** :

```powershell
powershell -ExecutionPolicy Bypass -File .\packaging\windows\Icone-Bureau.ps1
```

Si le raccourci n'existe pas encore, le script le crée. Pour ouvrir un document :

```powershell
.\.venv\Scripts\python.exe -m vispa_word "C:\chemin\document.docx"
```

### Ouvrir les .docx avec Vispa Word

Dans l'application : **Fichier > Associer les fichiers .docx**.

Ou :

```powershell
powershell -ExecutionPolicy Bypass -File .\packaging\windows\Associer-docx.ps1
```

L'association est faite pour l'utilisateur Windows courant. Windows 10/11 peut encore demander de confirmer l'application par défaut.

## Android

Le même produit est fourni dans `android/`. L'application ouvre les fichiers `.docx` partagés ou ouverts depuis l'appareil, permet l'édition de base, l'alignement, l'enregistrement `.docx` et l'export PDF, avec le correcteur hors ligne VISPA (dictionnaires Hunspell).

Prérequis : Android Studio ou SDK 34, JDK 17.

```powershell
cd android
.\gradlew.bat assembleDebug
```

L'APK de débogage est produit dans `android/app/build/outputs/apk/debug/app-debug.apk`. Depuis un gestionnaire de fichiers, ouvrez un `.docx` et choisissez Vispa Word.

Le correcteur Android utilise le moteur Hunspell **nspell** avec les mêmes dictionnaires VISPA (`fr_FR.aff` / `fr_FR.dic`). Il fonctionne hors ligne. Ce n'est pas le runtime Python **spylls** de Windows, mais ce sont les mêmes fichiers Hunspell.

## Correcteur

Le correcteur reprend l'approche VISPA Language Services : moteur Hunspell via **spylls**, dictionnaires de production **fr-FR** (Grammalecte / Dicollecte 7.7) et **en-GB** (SCOWL 2026.02.25), déjà utilisés par VISPA Dialog. Les fichiers sont dans `assets/language/`. Voir `assets/language/THIRD_PARTY_NOTICES.md`.

## Fonctions de cette version

- Nouveau, ouvrir, enregistrer, enregistrer sous `.docx`
- Export PDF
- Gras, italique, souligné, police, taille
- Alignement par liste déroulante : gauche, centre, droite, justifié
- Colonnes multiples, avec règles et poignées pour ajuster la largeur
- Listes à puces et listes numérotées
- Barre de titre VISPA, avec réduire, agrandir et fermer
- Conservation de la mise en page de section (format, marges) lors d'un aller-retour si elle n'est pas modifiée
- Lecture du texte placé dans les tableaux, les contrôles de contenu et les zones de texte
- Affichage des tableaux en colonnes, avec le nom à gauche et la réplique à droite
- Orthographe hors ligne avec suggestions
- Infobulles sur les boutons de la barre d'outils
- Interface claire classique
