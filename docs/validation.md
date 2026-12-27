# Evidence and limits / Essais et limites

[English guide](../README.md) · [Guide français](../README.fr.md) · [Technical references](../THIRD_PARTY.md)

## Hardware evidence

One ET-2800 was tested with V3.9 after the main tray and pads were replaced. Its main counter initially rose again after a partial reset. A separate four-byte intervention was verified immediately and after restart. The two other counters were unchanged. These results cannot predict other firmware behaviour, and subsequent use can increase the counters. The exact physical location of the third counter is unconfirmed.

## Essai sur matériel réel

La V3.9 a été essayée sur une seule ET-2800 après remplacement du bac principal et des tampons. Le compteur principal était remonté après une remise à zéro partielle. Une intervention distincte sur quatre octets a ensuite été vérifiée immédiatement et après redémarrage. Les deux autres compteurs sont restés inchangés. Le comportement peut varier selon le micrologiciel et les compteurs peuvent progresser à l’usage. L’emplacement physique du troisième compteur reste incertain.

## Test matrix / Portée des essais

| Scenario / Scénario | Physical device / Imprimante | V4 |
| --- | --- | --- |
| Rebound after partial reset / Remontée après intervention partielle | V3.9, one ET-2800 / une ET-2800 | Simulation |
| Direct four-byte path from E-11 / Intervention directe depuis E-11 | Unverified / Non vérifié | Simulation |
| Conditional restore / Restauration conditionnelle | Unverified / Non vérifiée | Simulation |
| Interrupted write and lost reply / Réponse perdue pendant une écriture | No deliberate fault / Aucune panne provoquée | Simulation |
| PowerShell menus and embedded engine / Menus et moteur intégré | Windows PowerShell 5.1 + PowerShell 7 | Offline / Hors ligne |

## V4 profile / Profil V4

Addresses are decimal. Each pair starts with its low byte. Toutes les adresses sont décimales. L’octet de poids faible vient en premier.

| Field / Champ | Bytes / Octets | Interpretation / Interprétation |
| --- | --- | --- |
| Main / Principal | 48, 49, 47 | 6 346 units / unités = 100 % |
| Borderless / Sans bordure | 50, 51, 47 | 3 416 units / unités = 100 % |
| Third / Troisième | 252, 253, 254 | 1 300 units / unités = 100 % |
| Suspected cumulative value / Cumul présumé | 52, 53 | Working hypothesis / Hypothèse de travail |

The tool requires byte 47 to be zero, both other counters below their limits and `0 < main <= cumulative`. It checks for one of two additional patterns.

- **E-11** — Overflow status with error byte `0x10` and `main >= 6346`. The user must also check the display.
- **Rebound** — Ready with no error, `cumulative >= 6346`, `main < 6346` and `main == floor(cumulative × 51 / 100)`. The user must know a partial reset preceded the rebound. The formula is an empirical filter. Epson has not confirmed this field interpretation.

Reset attempts target only nonzero bytes in order 52, 53, 48, 49. They are separate writes. The restore path can put back only logged values in reverse order when the relevant checks pass. It does not replay the whole snapshot. Checksum files help detect accidental changes. They provide no protection against someone who can replace all local records.

Le programme exige que l’octet 47 soit nul, que les deux autres compteurs soient sous leurs seuils et que le compteur principal soit positif et inférieur ou égal au cumul présumé. Il recherche ensuite l’un des deux cas ci-dessus. Pour E-11, vérifie aussi l’écran. En cas de remontée, l’état doit être prêt, le cumul doit atteindre le seuil, et le compteur principal doit correspondre à 51 % du cumul arrondi à l’entier inférieur. Cette hypothèse empirique exige de connaître l’historique de l’entretien.

Seuls les octets non nuls parmi 52, 53, 48 et 49 peuvent être remis à zéro, dans cet ordre. Ces écritures sont distinctes. La restauration suit l’ordre inverse pour les valeurs journalisées et admissibles. Elle ne réécrit jamais la zone de 2 048 octets en entier. Les empreintes aident à détecter les modifications accidentelles. Une personne qui remplace l’ensemble des fichiers locaux peut aussi remplacer les empreintes.

## Before a stable release / Avant une version stable

- Verify V4 identification, read-only backup, comparison and clean D4 exit on real hardware. / Vérifier l’identification, la sauvegarde, la comparaison et la fermeture D4 sur une véritable ET-2800.
- Document immediate and post-restart readings separately during genuine service. Never induce overflow or interrupt a write to test recovery. / Distinguer les résultats immédiats et après redémarrage lors d’un entretien nécessaire. Ne jamais provoquer de saturation ni interrompre une écriture pour tester la récupération.
- Record only anonymized outcomes. / Conserver uniquement des résultats anonymisés dans le dépôt.
