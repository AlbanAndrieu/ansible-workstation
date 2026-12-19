## ADDED Requirements

### Requirement: Preuves de frontière

Le contrôle SHALL différencier couverture et absence d'observation.

#### Scenario: Vantage incomplet
- **WHEN** une preuve du second LAN ou NAT manque
- **THEN** la frontière reste non vérifiée.

### Requirement: Crypto compatible

Le durcissement SHALL conserver l'accès de secours et vérifier la négociation effective avant application.

#### Scenario: Canari en échec
- **WHEN** un KEX ou certificat ne se négocie pas
- **THEN** la politique précédente reste en place.
