## ADDED Requirements

### Requirement: Isolement worker

Le worker SHALL rester séparé du HOME, hôte, clés et réseau admin.

#### Scenario: Capacité ou isolement absent
- **WHEN** une preuve d'allocation exclusive ou filtrage manque
- **THEN** le worker n'est pas activé.
