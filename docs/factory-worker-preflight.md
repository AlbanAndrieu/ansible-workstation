# W16 — Réception préalable d'un worker OpenHands

OpenHands et son ordonnanceur unique restent sur Talos. La Workstation
fournit des capacités CPU isolées et, après recette, l'inférence GPU.
Voir [H11/lot Helm](https://github.com/AlbanAndrieu/nabla-compose/pull/529)
et [SF-05](https://github.com/AlbanAndrieu/nabla-openclaw/pull/58).

## Inventaire local, sans changement

Sur la Workstation autorisée, à partir de la racine du clone :

```bash
AGENT_EXECUTION_MODE=workstation python3 scripts/audit-factory-worker.py
```

Le script ne lance aucune commande externe, ne demande pas sudo,
ne lit ni secrets ni HOME, et refuse le mode offline avant toute lecture
matérielle. Il rapporte les CPU en ligne, la mémoire disponible, les GPU
PCI (identifiant matériel non unique), le pilote, le VGA de démarrage et
les membres du groupe IOMMU. Il ne vérifie pas l'usage des GPU par Ollama
ou le bureau, les droits VFIO, la compatibilité des pilotes invités, ni
l'allocation Kubernetes : ces résultats restent NOT_RUN. Un inventaire
sans contrainte détectée n'accorde aucune permission de réaffectation.

La [configuration VM
actuelle](https://github.com/AlbanAndrieu/nabla-compose/blob/a5a7878/terraform/workstation/talos-worker.tofu)
exclut explicitement le PCI passthrough : elle indique que le RTX 2060
sert à la fois au bureau et à Ollama. C'est un fait **déclaré dans le
code**, pas une preuve matérielle actualisée. Ne pas arrêter Ollama,
décharger NVIDIA, modifier le pilote, les paramètres IOMMU, Secure Boot,
libvirt ou le réseau sans validation distincte. Ne pas supposer qu'un GPU
supplémentaire est déjà installé.

## Choix après inventaire

| Cas observé | Suite à préparer |
| --- | --- |
| GPU unique/de démarrage ou groupe partagé | Pas de passthrough automatique ; conserver Ollama hôte via LiteLLM et workers CPU isolés. |
| GPU dédié supplémentaire et groupe compatible | Revue des fonctions PCI et du GPU de démarrage, capacité, support VFIO, extensions Talos, image et device plugin. Plan/rollback après revue du propriétaire. |
| Inventaire absent, refus ou données incomplètes | NOT_RUN ; aucune mutation. |

Conserver le service Ollama hôte jusqu'à la recette de son équivalent
invité (modèle de fixture, mémoire, allocation et arrêt/redémarrage).
Copier les mesures non sensibles uniquement ; conserver les adresses PCI
et les détails hôte dans la recette privée.

## Workers CPU

- Mesurer la mémoire/CPU/disque disponibles au repos et en charge ; ne pas
  confondre MemAvailable instantané avec capacité réservée.
- Utiliser une VM dédiée ou des pods isolés sur un nœud Workstation
  explicitement réservé à la factory ; conserver le taint test du nœud
  existant et ne pas réutiliser le laboratoire H04/W15. Aucun HOME, Job,
  socket Docker, kubeconfig, USB, YubiKey, sudo ou réseau d'administration.
- Le tag autonome Agent Server 1.66.0 attendu par la révision OpenHands
  4788dd6 a renvoyé MANIFEST_UNKNOWN au registre durant le préflight
  Compose. Chercher une image compatible attestée ; pas de tag latest.
- Le worker se limite à un Agent Server et un clone éphémère. Vérifier
  l'authentification, les restrictions de flux, la suppression d'état entre
  tâches et la réception d'un résultat depuis **un seul** Automation Server.
  Ne pas installer un second scheduler, ne pas donner de jeton GitHub
  d'écriture. La voie de publication Draft indépendante reste SF-04.

Le script et ses tests sont des preuves de code uniquement ; aucune
émulation/observation du matériel par un runner distant. Déploiement et
réception W16 NOT_RUN.

Mesure du 24/12/2026 : GPU unique et partagé avec le bureau, donc workers CPU sans
passthrough. `mise run check-worker-isolation` contrôle l'isolement réel des
deux workers OpenHands ([preuves W16](../openspec/changes/receive-factory-capacity-w16/tasks.md)).

## W15 / DAST-02 — capacité Strix

Le pilote Strix utilise le modèle distant `pentest` routé vers `gpt-5.6` via LiteLLM, pas de GPU dédié ni de passthrough requis. Le même inventaire local peut produire un reçu JSON minimal et versionné (sans identifiants PCI) sur la Workstation autorisée :

```bash
AGENT_EXECUTION_MODE=workstation python3 scripts/audit-factory-worker.py \
  --dast-capacity --revision "$(git rev-parse HEAD)" \
  --min-cpus 4 --min-ram-mib 8192
```

Les seuils sont un exemple de budget de capacité à valider par l'opérateur (4 CPU, 8 Gio), et non une réservation effective. La révision est déclarée par l'appelant. Le reçu indique uniquement la capacité disponible à l'instant de l'échantillon; l'absence de GPU est acceptable pour le modèle distant. Aucun accès au runtime Docker, aucun lancement de scanner et aucune autorisation implicite. VRAM, runtime, egress, isolation, clés, budget, limites, arrêt et nettoyage restent NOT_RUN. Le reçu ne peut jamais autoriser le scan. Recette indépendante et périmètre synthétique requis avant lancement.
