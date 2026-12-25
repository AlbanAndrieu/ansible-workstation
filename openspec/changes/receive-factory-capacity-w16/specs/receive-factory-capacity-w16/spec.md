## ADDED Requirements

### Requirement: Isolement worker

Le worker SHALL rester séparé du HOME, hôte, clés et réseau admin.

#### Scenario: Capacité ou isolement absent
- **WHEN** une preuve d'allocation exclusive ou filtrage manque
- **THEN** le worker n'est pas activé.

### Requirement: Admission du worker CPU et absence de privilèges hôte

Le profil Workstation SHALL n'admettre que des tâches offline et des outils hermétiques dans la factory, avec capacité CPU prouvée, réseau limité et gates natives ; aucun modèle de secours ou second scheduler local.

#### Scenario: Ressource interdite ou capacité inconnue
- **WHEN** une tâche requiert HOME, USB/YubiKey, socket Docker, sudo, GPU, LAN/SSH, ou que la capacité n'est pas démontrée
- **THEN** la passe est parquée NOT_RUN/BLOCKED sans accès ni fallback, et une tâche offline indépendante peut être retenue.

#### Scenario: Code ou docs sans accès au poste
- **WHEN** une tâche hors ligne est éligible et le worker isolé disponible
- **THEN** le profil fournit ses faits et gates au moteur commun, ne choisit pas de modèle et n'active aucun cron local ; la preuve hôte reste distincte.
