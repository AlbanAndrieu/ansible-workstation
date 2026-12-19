## ADDED Requirements

### Requirement: Préflight isolé

Le runner SHALL refuser une exécution connectée sans preuve de confinement, approbation et limite de ressources.

#### Scenario: Préflight manquant
- **WHEN** le périmètre, l'identité de test ou la capacité est non attesté
- **THEN** l'évaluation connectée reste NOT_RUN, sans changer l'OS.

### Requirement: Mesures reproductibles

Le runner SHALL comparer les mêmes cas et profils, avec alias/version effectivement observés, répétitions et timeout bornés.

#### Scenario: Modèle indisponible
- **WHEN** un modèle, une mesure de coût ou une route ne répond pas
- **THEN** le rapport indique NOT_RUN ou erreur et ne remplace jamais l'absence par zéro ou PASS.
