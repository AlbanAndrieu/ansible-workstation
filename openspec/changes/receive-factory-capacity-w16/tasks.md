# Tâches — Capacité et isolement des workers Talos

## 1. Résidus W16/H11/SF-05

- [x] 1.1 Recevoir inventaire CPU/RAM/GPU/IOMMU sans sudo, préflight VM/pods et capacité ; vérifier GPU exclusif, pilotes/device plugin, absence accès hôte.
- [ ] 1.2 Coordonner arrêt/reprise, sauvegarde et retour Ollama hôte avec H11 ; aucun apply ni cloud de secours implicite.
- [x] 1.3 Rendre l'isolement du worker rejouable (`mise run check-worker-isolation`, 24/12).

## PT-01/R2 — delta de conformité (25/12/2026)

- [ ] 1.4 [CODE] Étendre les fixtures de capacité et d'isolement W16 pour les types de passe communs (CPU sans LLM, DOC/CODE vers worker via route reçue), refus HOME/USB/socket/sudo/GPU/réseau admin, capacité inconnue et budget absent. Réutiliser scripts d'inventaire/check et gates natives, pas de diagnostic hôte réel.
- [ ] 1.5 Après disponibilité du contrat PT-01/R2 et de H11, valider parité adaptateur/profil Workstation existant au SHA exact (W12 reste reçu historique), trois passes réelles sur ressources autorisées, preuve d'absence de second scheduler et rollback. Aucun apply ni demande opérateur, recette NOT_RUN hors accès.

Les statuts et preuves historiques résident dans la roadmap liée. Ne cocher qu'après preuve de la tâche ; conserver les limites et NOT_RUN. Aucun changement de priorité.

## Preuves du 24/12/2026 (poste, sans sudo)

| Contrôle | Résultat |
| --- | --- |
| CPU et RAM | 8 cœurs ; 62,7 Gio, dont 26,6 Gio disponibles ; **30 Gio déjà en swap**, dont 26,8 en zram |
| GPU | une seule carte (RTX 2060, 6 Gio), affichage de démarrage, pilote `nvidia`, 4,6 Gio utilisés dont 3,9 par Ollama |
| IOMMU | 11 groupes ; le GPU partage le sien avec un autre emplacement PCI |
| VM `taloswkws` | 4 vCPU, 8 Gio, aucun périphérique ni dossier hôte partagé, démarrage automatique |
| Nœud `taloswkws` | 3,95 CPU et 7,3 Gio allouables ; demandes 45 % et 48 %, limites 167 % et 150 % |
| Isolement du worker | PASS : sans root, sans capacité, racine en lecture seule, sans jeton Kubernetes, sans GPU |
| Réseau du worker | LiteLLM et GitHub joignables ; poste, TrueNAS, routeur et reste d'internet refusés, chaque cible répondant bien depuis le poste |

Le 24/12, l'isolement ne portait que sur `taloswkws`. Depuis le 28/12, le contrôle exige
les deux workers OpenHands et rend le pire des deux états : **PASS** pour `taloswkws` et
`taloswk02`. Il ne couvre ni `openhands-0`, ni les devbox OpenClaw, ni la VM Déception.

## Décision contestée, défaut retenu

`OWNER_REVIEW_REQUIRED` n'a plus lieu d'attendre : avec un seul GPU, qui porte
l'écran et Ollama, le passthrough couperait les deux. Le tableau du
[préflight](../../../docs/factory-worker-preflight.md#choix-après-inventaire)
donne alors la réponse.

- **Pas de passthrough ni de device plugin.** Workers CPU, modèles via LiteLLM,
  Ollama reste sur l'hôte. À rouvrir seulement si une seconde carte est installée.
- **Pas de deuxième VM ni de VM agrandie** tant que le poste garde 30 Gio en swap.
- Le retour d'Ollama sur l'hôte (1.2) est sans objet : il ne l'a jamais quitté.

## Recettes de reprise

### R1 — rejouer l'isolement

Après chaque changement de politique réseau, d'image ou de manifeste :

```bash
AGENT_EXECUTION_MODE=workstation mise run check-worker-isolation
```

Critère : `overall: PASS`. `FAIL` : lire `spec_findings` et `leaks`, corriger dans
nabla-compose (`kubernetes/openhands/`). `NOT_PROVEN` : une cible témoin est
arrêtée, relancer plus tard. Lecture seule. Reçu : PASS le 24/12.

### R2 — arrêt et reprise du worker (tâche 1.2)

Préconditions : aucune conversation OpenHands en cours sur ce worker, car son
espace de travail (`emptyDir`) est perdu ; accord de la session qui gère H11.

```bash
kubectl -n openhands rollout restart deployment/agent-server-taloswkws
kubectl -n openhands rollout status deployment/agent-server-taloswkws --timeout=5m
AGENT_EXECUTION_MODE=workstation mise run check-worker-isolation
```

Puis, une seule fois, la reprise de la VM entière :

```bash
virsh -c qemu:///system shutdown taloswkws
virsh -c qemu:///system domstate taloswkws
virsh -c qemu:///system start taloswkws
kubectl wait --for=condition=Ready node/taloswkws --timeout=10m
```

Attendre `shut off` avant `start`. Critères : nœud `Ready`, pod recréé, isolement
PASS, autres pods du nœud revenus. Retour arrière :
`kubectl -n openhands rollout undo deployment/agent-server-taloswkws`. Reçu : NOT_RUN.
