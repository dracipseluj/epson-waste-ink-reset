[English](README.md) · **Français** · [Essais et limites](docs/validation.md) · [Historique](CHANGELOG.md)

# Waste Ink Reset pour Epson ET-2800

**4.0.0-rc.2 · Windows x64 · USB · Version candidate expérimentale**

Lis les trois compteurs d’encre usée, conserve une sauvegarde privée et compare les valeurs après un entretien. Le seul compteur que le programme peut remettre à zéro est celui du bac principal.

> **Commence par la démo.** Tu peux aussi lire les compteurs sans les modifier. Une remise à zéro ne vide aucun réservoir. Si le bac principal et ses tampons n’ont pas été remplacés, arrête-toi à la lecture. Des tampons saturés peuvent laisser fuir de l’encre. Une écriture interrompue peut laisser l’imprimante dans un état impossible à restaurer avec cet outil.

Pour le code E-11, consulte [l’avis d’Epson Canada sur les codes de l’ET-2800](https://epson.ca/faq/SPT_C11CJ66202~faq-00007f1-et2800_2803?faq_cat=faq-8796127406156). Epson recommande de communiquer avec son service de soutien. Ce projet indépendant ne bénéficie d’aucune approbation d’Epson.

Les essais sur une ET-2800 concernent la V3.9 et un compteur remonté après une remise à zéro partielle. La V4 a été vérifiée en simulation. Le parcours direct depuis E-11 et la restauration restent à valider sur du matériel réel.

## Logiciel gratuit et réparations payantes

Waste Ink Reset — Dracip Seluj. Tu peux utiliser, modifier et partager gratuitement le logiciel selon la [licence du projet](LICENSE). La revente, les clés payantes et les abonnements donnant accès au logiciel sont interdits. Les droits des tiers restent distincts.

**Réparateurs** — Avant d’utiliser le logiciel pour chaque intervention payante, prévenez le client oralement ou par écrit, dans une langue qu’il comprend. Vous pouvez reprendre cet avis ou en communiquer clairement le sens.

> Waste Ink Reset est gratuit. Aucun frais ne vous est facturé pour le logiciel, sa licence ou son activation. Les frais éventuels couvrent les services rendus et les pièces fournies.

Vous pouvez facturer un diagnostic, le déplacement, la main-d’œuvre et les pièces. Si le logiciel figure sur le devis ou la facture, utilisez par exemple « Waste Ink Reset — gratuit (0,00 $) ». Le rappel sur l’écran du technicien ne remplace pas l’avis au client.

Le choix `A` affiche l’avis et `C` affiche la licence et les notices. Ces commandes fonctionnent aussi sans imprimante, sans Python et sans téléchargement.

```powershell
.\Epson-ET2800-E11.ps1 -Language fr -AvisClient
.\Epson-ET2800-E11.ps1 -Licence
```

## Essayer sans imprimante

Utilise Windows PowerShell 5.1 ou PowerShell 7 sous Windows x64. Ouvre PowerShell dans le dossier de ton choix.

- **Archive préparée** — Extrais le ZIP et ouvre le dossier `dist`. Le fichier `Epson-ET2800-E11.ps1` contient le programme complet.
- **Fichier autonome téléchargé séparément** — Adapte le nom dans les commandes si le fichier porte un numéro de version.
- **Code source** — Conserve à la racine le lanceur `Epson-ET2800-E11.ps1`, `entretien.py`, `LICENSE` et `THIRD_PARTY.md`. Le dossier `dist` est généré lors de la [construction](CONTRIBUTING.md).

Compare l’empreinte du script autonome à celle de la version reçue. L’empreinte de `dist/SHA256SUMS` porte uniquement sur le fichier autonome. Le lanceur à la racine a une empreinte différente.

```powershell
Get-FileHash .\Epson-ET2800-E11.ps1 -Algorithm SHA256
.\Epson-ET2800-E11.ps1 -Language fr -Demo
```

La démo utilise des données fictives sans ouvrir le port USB. Au besoin, le programme demande ton accord pour télécharger Python portable 3.13.14 depuis python.org, puis epson-usb 0.1.2 depuis PyPI pour les fonctions USB. Environ 11 Mo au total. Le lanceur vérifie les empreintes SHA-256 à chaque utilisation. Il conserve les archives dans `%LOCALAPPDATA%\Entretien-ET2800\Modules-v2`. Il ne remplace aucun pilote et ne demande aucun droit administrateur. Si Windows bloque le script, respecte la politique de ton appareil.

## Lire et sauvegarder

Branche **une seule ET-2800** directement par USB. Ferme les autres utilitaires Epson, attends la fin des travaux et garde l’alimentation et le câble branchés. Le Wi-Fi et les modèles voisins, y compris l’ET-2803, ne sont pas pris en charge.

```powershell
.\Epson-ET2800-E11.ps1 -Language fr
```

| Choix | Action |
| --- | --- |
| `A` / `C` | Afficher l’avis au client ou la licence et les sources |
| `D` | Simulation sans accès USB |
| `7` | Tester la liaison EPSON Utility et sa fermeture, sans lire les compteurs |
| `5` | Lire les trois compteurs et le cumul présumé |
| `1` | Sauvegarder 2 048 octets après deux lectures identiques |
| `2` | Comparer un dossier à deux nouvelles lectures |
| `6` | Ouvrir les dossiers privés dans l’Explorateur |
| `9` | Prévisualiser une remise à zéro du bac principal, puis demander confirmation |
| `4` | Prévisualiser une restauration ciblée, puis demander confirmation |
| `L` / `0` | Changer de langue ou quitter |

1. Choisis `5`. Si l’imprimante fonctionne déjà normalement après un entretien, n’effectue aucune nouvelle remise à zéro pour essayer la V4.
2. Choisis `1` et note le nom du dossier. Plusieurs minutes peuvent être nécessaires. Ne lance ni impression ni nettoyage.
3. Choisis `2` et le même dossier. Le numéro affiché peut changer selon l’action et les sauvegardes admissibles. Avant une remise à zéro, exige une copie identique, avec 2 048 octets comparés et aucune différence.

## Après remplacement du bac et de ses tampons

Le choix `9` affiche les valeurs avant intervention, la cible et les octets concernés. Appuie sur Entrée à la confirmation pour annuler. Poursuis uniquement si l’écran indique E-11 ou si tu as constaté une remontée après un ancien essai partiel suivi d’un redémarrage. Le programme applique aussi des [conditions techniques strictes](docs/validation.md). Il peut refuser une intervention.

Après confirmation, le programme se reconnecte, relit les 2 048 octets et vérifie chaque écriture. Il ouvre une troisième session pour la comparaison finale. Si le résultat immédiat est conforme, redémarre avec le bouton de l’imprimante. Avant d’imprimer, choisis `2` avec le même dossier. Vérifie l’écran, le compteur principal et les deux autres compteurs. La V4 ne détecte pas elle-même un redémarrage.

**En cas d’interruption ou de doute**, conserve tout le dossier. Ne répète pas l’écriture. Attends que l’appareil soit au repos et utilise `2` après reconnexion. Si la liaison est bloquée, ferme les autres utilitaires et teste `7`. Si E-11 persiste ou si les valeurs sont incohérentes, arrête les essais et demande de l’aide au service de soutien.

Le choix `4` peut rétablir uniquement les octets du bac principal pour lesquels il existe un journal concordant. L’activité de l’imprimante, un changement de micrologiciel ou des fichiers manquants peuvent empêcher le retour. Une restauration peut faire réapparaître E-11.

## Confidentialité et limites

Conserve le dossier complet `%LOCALAPPDATA%\Entretien-ET2800\Backups-v4` en lieu sûr. Les fichiers contiennent notamment le numéro de série et des données propres à l’appareil, en clair. **Ne joins jamais ces fichiers à un signalement.** Les sauvegardes V2 et V3 restent séparées. Les 2 048 octets lus représentent une zone mémoire précise. Ils ne permettent ni de restaurer toute l’imprimante ni d’annuler les impressions passées.

[Signaler un problème](CONTRIBUTING.md) · [Composants et références](THIRD_PARTY.md)

Version expérimentale. La [vérification des licences](docs/licensing-review.md) précise les questions encore ouvertes sur les droits associés au profil ET-2800.
