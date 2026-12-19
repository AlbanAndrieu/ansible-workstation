## ADDED Requirements

### Requirement: Confinement indépendant

L'hyperviseur SHALL attester une absence de flux guest hors lab et garantir la restauration de snapshots.

#### Scenario: DNS, IPv6 ou accès host
- **WHEN** un scénario bénin teste une destination non autorisée
- **THEN** le capteur indépendant atteste le refus, et une preuve manquante bloque la réception.

### Requirement: Cycle de vie et capteurs

Le runner SHALL arrêter le lot avant export et préserver les preuves bornées.

#### Scenario: Interruption du run
- **WHEN** une erreur se produit pendant le cycle de vie ou la collecte
- **THEN** le lot s'arrête sans réactivation automatique et le reçu marque l'échec.

### Requirement: Inspection locale et export

L'instrumentation SHALL limiter l'analyse HTTP/DLP et capteurs aux fixtures locales sans upstream et à un export expurgé.

#### Scenario: Canari synthétique
- **WHEN** le capteur détecte un marqueur ou un événement non attribué
- **THEN** il produit uniquement un résumé attribué ou refuse la preuve ; aucun événement brut ne sort du lab.
