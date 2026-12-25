# Vispa Word pour Android

Application Android du même produit. Elle ouvre les fichiers `.docx` reçus par partage ou depuis le gestionnaire de fichiers, fonctionne hors ligne, et réutilise les dictionnaires Hunspell VISPA.

## Construction

1. Installer le SDK Android 34 et JDK 17.
2. Depuis ce dossier :

```text
gradlew.bat assembleDebug
```

3. Installer `app/build/outputs/apk/debug/app-debug.apk`.

Le correcteur hors ligne charge `assets/language/fr-FR/fr_FR.aff` et `fr_FR.dic` avec nspell, un moteur compatible Hunspell.

## Ouverture d'un document

Dans le gestionnaire de fichiers, ouvrir un `.docx` et choisir **Vispa Word**. Le filtre d'intention `VIEW` et `SEND` est déclaré dans `AndroidManifest.xml`.
