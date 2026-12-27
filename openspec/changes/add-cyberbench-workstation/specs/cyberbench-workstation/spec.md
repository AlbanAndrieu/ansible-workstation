## ADDED Requirements

### Requirement: Préflight de capacité et provenance

La workstation SHALL mesurer la capacité et contrôler origine, licence, empreinte, quantification et compatibilité de chaque modèle avant un chargement autorisé, sans mutation de l'OS.

#### Scenario: Mémoire insuffisante ou modèle non fiable

- **WHEN** la mémoire disponible, la provenance, la licence ou la compatibilité n'est pas attestée
- **THEN** le modèle reste NOT_RUN/BLOCKED ; aucun chargement, fallback TrueNAS/cloud ou téléchargement automatique n'est exécuté.

### Requirement: Qualification séquentielle

Le runner FastAPI SHALL être exécuté avec un modèle local à la fois, contexte et limites bornés, mesures à froid et à chaud et révision exacte.

#### Scenario: OOM ou modèle indisponible

- **WHEN** le modèle dépasse la limite, le GPU échoue ou une mesure est absente
- **THEN** le lot est arrêté ou marqué incomplet et le reçu indique l'erreur ou null, sans score fictif.

### Requirement: Isolation et rollback

Le profil synthétique SHALL rester dans un environnement de confiance séparé du guest H04 ; il SHALL restaurer les ressources du poste après le lot et ne pas modifier la production.

#### Scenario: Réception du lab manquante

- **WHEN** un scénario requiert une VM Deception ou un outil réel non reçu
- **THEN** seul un mock hors ligne est admissible et H04 demeure NOT_RUN/BLOCKED.
