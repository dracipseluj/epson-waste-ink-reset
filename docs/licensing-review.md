# Vérification des licences / Licensing review

27 décembre 2026 · Version 4.0.0-rc.2 · [Licence](../LICENSE) · [Sources et révisions](../THIRD_PARTY.md)

## Conclusion pour le projet

La licence personnalisée s’applique aux éléments originaux que leurs titulaires peuvent proposer sous ces conditions. Elle autorise la prestation de réparation et impose un avis au client. Elle interdit la revente du logiciel couvert. Le code est consultable et son usage est soumis à conditions. Ce régime ne correspond pas à la [définition de l’open source](https://opensource.org/osd).

La vérification technique n’a révélé aucun bloc de code substantiel repris tel quel des applications sous AGPL ou EUPL dans les fichiers examinés. Des valeurs et paramètres de fonctionnement sont communs. L’examen ne permet pas de garantir juridiquement que la sélection ou la disposition de ces données est libre de droits. Une simple exclusion des tiers dans la licence ne résoudrait pas un éventuel conflit avec une obligation de partage à l’identique.

## Ce qui accompagne le logiciel

| Élément | Constat | Effet pour la licence personnalisée |
| --- | --- | --- |
| Code du projet, lanceur, guides, simulations | Les éléments originaux sont visés dans la limite des droits détenus. | Gratuité et avis au client pour chaque intervention payante. |
| Python portable 3.13.14 | Archive séparée, sans modification. [PSF et notices associées](https://docs.python.org/3.13/license.html). | Conserver les licences Python. Pas de restriction de revente sur Python. |
| epson-usb 0.1.2 | La roue téléchargée contient deux exemplaires concordants de la licence MIT. Le texte sous `epson_usb/LICENSE` correspond à la révision citée dans les notices. | La licence MIT autorise l’utilisation dans ce projet. La notice est reproduite avec ses attributions et le lien vers l’autorisation. |
| Application Epson L3251, ReInkPy et Pad Zero | Références sous AGPL. Le logiciel L3251 et la bibliothèque epson-usb ont des licences distinctes. | Aucune restriction de revente sur ces projets. L’AGPL, art. 7 et 10, exclut les restrictions supplémentaires incompatibles. |
| epson_print_conf | Référence EUPL 1.2 pour les données de l’ET-2800. Pad Zero reprend les données de ce projet. | L’article 5 interdit d’ajouter des restrictions incompatibles. La licence de Waste Ink Reset ne figure pas parmi les licences compatibles de l’annexe. |

Les archives des dépendances sont téléchargées séparément à la demande. La version autonome intègre le moteur du projet et les notices. La roue contient une voie facultative de décodage d’état si `epson_print_conf` est présent. Le lanceur utilise le Python portable isolé, sans installer ce module ni l’option PyUSB.

## Comparaison effectuée

- Versions de référence internes examinées — moteur et lanceur de la V4.0 RC1, tests Python, outils de construction et script historique V3.9. Vérification des révisions externes indiquées dans les [notices](../THIRD_PARTY.md).
- Profil de l’ET-2800 — comparaison d’`epson_print_conf.py`, du modèle dans `models.json` de Pad Zero, de son générateur et de la section correspondante d’`epson.toml`. Les adresses, les diviseurs et des paramètres de communication coïncident. La V4 sélectionne quatre octets pour une intervention ciblée, protège les autres et contrôle l’activité. Elle n’embarque pas ces bases de modèles.
- Transport — revue de `reinkpy/d4.py`, `reinkpy/epson.py` et `epson_l3251_usb_reset.py`. Les échanges partagent des identifiants et des formats D4. Le moteur V4 s’appuie sur les interfaces de la bibliothèque MIT. Il ajoute sa gestion des réponses en attente, de la fermeture, des sauvegardes et des confirmations.
- Un contrôle de similitude sur les fichiers examinés n’a relevé que des lignes de programmation courantes parmi les correspondances longues. Cela ne tranche ni la reprise non littérale, ni l’originalité d’une sélection, ni la titularité des droits. Le résultat sur une seule imprimante ne valide pas indépendamment tous les champs ni tous les coefficients.

## Avant diffusion publique

1. Conserver séparément licences, attributions et références. Pour toute diffusion de l’historique, examiner aussi la V3.9 et son profil plus étendu.
2. Faire confirmer que les valeurs communes sont des faits d’interopérabilité utilisables indépendamment de leur présentation ou documenter une source indépendante autorisée. Si une partie protégée est nécessaire, obtenir une autorisation écrite adaptée ou la remplacer par une implémentation indépendante autorisée avant diffusion.
3. En présence de code couvert par l’AGPL ou l’EUPL imposant ses conditions à l’ensemble, suspendre la diffusion sous la licence personnalisée et résoudre le conflit. Ne pas appliquer l’interdiction de revente ou l’avis obligatoire au programme tiers.
4. Vérifier les droits sur les contributions nouvelles. Conserver la licence, les notices et l’attribution lors de la génération du script.

## English summary

The no-resale and repair disclosure terms cover only original material the rights holders can license. Python and the MIT USB library retain their own terms. The separate L3251 application, ReInkPy, Pad Zero and epson_print_conf are technical references. No substantial verbatim code reuse was identified in the comparisons described above. The shared device parameters still require a review of provenance and any protected selection or arrangement before public distribution. If third-party copyleft applies to the combined work, a carve-out alone cannot override it. Obtain adequate permission or use an independently authorized replacement before releasing under these terms.

## Références juridiques / Legal references

- [AGPL v3, art. 4 à 7 et 10](https://spdx.org/licenses/AGPL-3.0-or-later.html)
- [EUPL 1.2, art. 5 et annexe](https://eur-lex.europa.eu/eli/dec_impl/2017/863/oj/eng)
- [Licence MIT](https://opensource.org/license/mit)
- [Cour suprême du Canada, Cinar Corporation c. Robinson, 2013 CSC 73, par. 24 à 27](https://decisions.scc-csc.ca/scc-csc/scc-csc/en/13390/1/document.do#page=20)

Examen technique de provenance, sans avis juridique. / Technical provenance review only. This is not a legal opinion.
