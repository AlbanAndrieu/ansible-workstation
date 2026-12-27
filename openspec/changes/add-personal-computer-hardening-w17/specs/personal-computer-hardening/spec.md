## ADDED Requirements

### Requirement: Couverture traçable des contrôles de sécurité

Le système SHALL relier les 35 contrôles de la checklist à des IDs stables, une preuve ou une lacune, un responsable et un chantier existant ou nouveau, sans assimiler le code à un état déployé. Les preuves nouvelles SHALL être horodatées et expurgées, et distinguer un contrôle inconnu, un échec et un contrôle non applicable.

#### Scenario: Inventaire incomplet ou historique

- **WHEN** la collecte manque, est refusée ou ne fournit qu'une preuve historique
- **THEN** la recette courante reste NOT_RUN, sans conformité ni déploiement inventé
- **AND** les décisions opérateur reçues restent conservées sans rouvrir leur backlog.

#### Scenario: Contrôle déjà géré

- **WHEN** un contrôle possède un audit ou chantier W02, W04, W05, W15, W16 ou H13
- **THEN** son implémentation et sa recette existantes sont référencées, sans seconde orchestration.

### Requirement: Couverture du chiffrement et restauration indépendante

Le système SHALL distinguer chiffrement Restic côté client, chiffrement et disponibilité des datasets ZFS, confidentialité du transport, copie indépendante et restauration effective, y compris les documents directement stockés sur TrueNAS. L'extension d'un périmètre ou migration SHALL conserver la source jusqu'à une preuve de reprise et une décision explicite.

#### Scenario: Dépôt Restic sans preuve de chiffrement ZFS

- **WHEN** le dépôt Restic est chiffré mais les propriétés du dataset ou des copies sont inconnues
- **THEN** la protection du dépôt client est distinguée de l'état ZFS NOT_RUN
- **AND** le delta NAS est transmis à Compose sans modifier les datasets.

#### Scenario: Perte totale ou copie modifiable

- **WHEN** une classe de données n'a pas de copie indépendante restaurable, que ses clés sont perdues avec le poste/NAS, ou que le poste peut effacer la seule copie indépendante
- **THEN** la protection de récupération de cette classe n'est pas reçue
- **AND** W02 reste ouvert selon ses critères propres.

### Requirement: Intégrité du démarrage et récupération

Le système SHALL compléter l'audit W05 avec l'inventaire de firmware, configuration de démarrage et couverture LUKS/swap/hibernation lorsque ces signaux sont disponibles, et conserver les gates NVIDIA, console et récupération. Toute écriture firmware, TPM, clé, GRUB ou disque SHALL rester opt-in avec rollback revu.

#### Scenario: Chaîne de confiance ou secours incomplet

- **WHEN** le noyau/PCR/firmware, le module GPU ou les volumes de récupération ne sont pas qualifiés
- **THEN** aucun changement de démarrage n'est effectué, et le résultat inconnu est déclaré.

### Requirement: Contrôle des périphériques USB

Le système SHALL proposer un inventaire passif et une politique USBGuard candidate privée avec contrôle des interfaces, désactivation ciblée de montage automatique et activation distincte de l'installation. Il SHALL préserver les périphériques de confiance, notamment YubiKey composite et accès console de secours.

#### Scenario: Périphérique inconnu ou approbation absente

- **WHEN** un périphérique hors politique est présenté au pilote ou l'approbation requise manque
- **THEN** les fixtures prouvent le refus de l'interface non autorisée, ou l'activation est refusée
- **AND** aucun identifiant sensible ni événement clavier n'est publié.

#### Scenario: Régression YubiKey ou console

- **WHEN** un accès indispensable ne fonctionne plus après la recette autorisée
- **THEN** le pilote échoue et le rollback local précédemment testé permet la récupération
- **AND** le résultat n'est pas ACCEPTED.

### Requirement: Sas documentaire isolé et maintenu

Le système SHALL traiter les médias non fiables dans un sas matériel dédié sans accès au réseau, clés ou données de production, après qualification de la provenance et de la maintenance de l'image; la conversion de documents ne SHALL pas être présentée comme une protection USB matérielle complète. Les originaux probatoires SHALL être préservés, horodatés et distingués des dérivés, sans transfert externe automatique.

#### Scenario: Image obsolète ou format non pris en charge

- **WHEN** CIRCLean ne dispose pas d'une image qualifiée ou le document ne peut être assaini dans les limites fixées
- **THEN** le flux refuse le traitement ou l'export et reste bloqué, sans exécuter sur le poste de travail
- **AND** un équivalent maintenu ne peut être reçu qu'après les mêmes preuves d'isolation et provenance.

### Requirement: Durcissement proportionné et réutilisation des protections

Le système SHALL inventorier avant installation, réutiliser les scanners, journaux et politiques existants, mesurer les régressions et maintenir les exceptions voulues. Les outils facultatifs SHALL être sélectionnés selon les besoins et installés uniquement via une phase opt-in versionnée; aucune mutation PAM, USB, firmware, stockage, réseau ou secret implicite.

#### Scenario: Risque déjà accepté ou service nécessaire

- **WHEN** une règle générique contredit une décision W03/W13 ou un usage légitime documenté
- **THEN** l'écart est documenté et n'entraîne pas de changement automatique ni de reclassification des tâches reçues.
