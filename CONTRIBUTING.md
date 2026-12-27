# Reporting and testing / Signalements et essais

## Report a problem / Signaler un problème

Use the issue template. Include only the tool and Windows versions, language, menu option, last completed stage and a short redacted error. Say whether a write might have started. Never send backups, binary data, JSON, serial numbers, USB paths, screenshots or full logs. A failed write should be followed by a read-only comparison with the original folder. Never reproduce a problem by writing again.

Utilise le modèle de signalement et indique la version du programme, celle de Windows, la langue, le choix du menu, la dernière étape terminée et un court message d’erreur anonymisé. Précise si une écriture a pu commencer. Ne partage ni sauvegardes, ni fichiers binaires ou JSON, ni numéros de série, ni chemins USB, ni captures ou journaux complets. Après une écriture incertaine, compare en lecture seule avec le dossier d’origine. Ne refais jamais une écriture pour reproduire un problème.

## Build and test / Générer et tester

From the source root on Windows x64 with Python 3.13 and pip installed, run the following in PowerShell. Only the dependency download needs network access. The launcher itself uses a separate portable Python.

Depuis la racine du code source sous Windows x64, avec Python 3.13 et pip installés, exécute les commandes suivantes dans PowerShell. Seul le téléchargement de la dépendance demande une connexion. Le lanceur utilise son propre Python portable.

```powershell
python -m pip download --disable-pip-version-check --no-deps --only-binary=:all: --dest .deps epson-usb==0.1.2
python -I -S -B -X utf8 tools/build.py
python -I -S -B -X utf8 tools/test.py .deps/epson_usb-0.1.2-py3-none-any.whl
.\tests\launcher.ps1
```

`tools/test.py` checks the pinned wheel before import. No local printer is required. Run the last command in both Windows PowerShell 5.1 and PowerShell 7. The two build outputs are `dist/Epson-ET2800-E11.ps1` and `dist/SHA256SUMS`. Rebuild them after source changes. The repository intentionally ignores generated files and any new path outside its allowlist.

Le lanceur de tests vérifie l’empreinte du module avant de l’importer. Aucune imprimante n’est nécessaire. Exécute la dernière commande sous Windows PowerShell 5.1 et PowerShell 7. Après une modification, régénère le script et son empreinte dans `dist`. Le dépôt ignore par défaut les fichiers générés et les nouveaux chemins non autorisés.

## Release review / Revue avant publication

1. Review the complete history, commit author information and staged file list for personal data. / Vérifier l’historique, l’identité des auteurs et la liste des fichiers pour repérer toute donnée personnelle.
2. Review [upstream rights](docs/licensing-review.md), check permission for the device profile and keep both licence texts and notices in the standalone file. / Vérifier les droits sur le profil de l’appareil et conserver les deux versions de la licence et les avis dans le fichier autonome.
3. Build from a clean checkout and run offline tests. Keep hardware evidence separate from simulated outcomes. / Générer depuis une copie propre et exécuter les tests hors ligne. Distinguer les observations réelles des simulations.
4. Select the reviewed V4 revision for publication. The historical V3.9 launcher is a different build. / Sélectionner la révision V4 examinée pour publication. Le lanceur historique V3.9 est une version distincte.
