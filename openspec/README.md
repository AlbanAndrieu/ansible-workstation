# OpenSpec — mode d'emploi du dépôt

Le CLI est épinglé à **2.4.1** dans `tooling/package-lock.json`. Node.js
22.20+ (Node 24 recommandé, conformément au toolchain Nabla). Les commandes
s'exécutent depuis la racine du checkout isolé, sans installation globale :

```bash
npm ci --prefix openspec/tooling --ignore-scripts --no-audit --no-fund
export OPENSPEC_TELEMETRY=0
./openspec/tooling/node_modules/.bin/openspec --version
./openspec/tooling/node_modules/.bin/openspec init --tools none --scope project --no-animation
./openspec/tooling/node_modules/.bin/openspec list
./openspec/tooling/node_modules/.bin/openspec validate --all --strict
```

`init` conserve le config existant ; aucune installation de skills globaux.
Les agents suivent `AGENTS.md` et les skills déjà revus. Ne pas exécuter
`archive` tant que les tâches et la preuve de réception du changement ne
sont pas terminées. Une spec dans `changes/` est une cible, non l'état
déployé. Les specs acceptées rejoignent `specs/` lors de l'archivage revu.

Les roadmaps restent les index des priorités, identifiants historiques,
responsabilités, blocages et reçus. Pour tous les lots migrés,
`changes/<id>/tasks.md` est le seul backlog détaillé ; conserver les IDs
TP/HP/W15/AISEC/A9 et les preuves historiques sans recréer de tâches.
Écrire les propositions, décisions et scénarios en français ; seuls les
mots clés syntaxiques OpenSpec restent en anglais. Le CLI valide la
structure, pas la sécurité ni la réalité du runtime.

Aucune modification de service, d'identité, de réseau, d'OS ou activation
issue de cette initialisation. Appliquer les gates locales et les PR Draft.

## Correspondance des chantiers restants — 19 décembre 2026

La [roadmap canonique](../docs/roadmap-workstation.md) conserve l'ordre, les preuves historiques et les blocages. Les liens suivants sont le backlog détaillé, pas un nouveau plan de déploiement.

| Chantiers | Changement OpenSpec |
| --- | --- |
| W02 | [receive-independent-backup-w02](changes/receive-independent-backup-w02/tasks.md) |
| W04/CRYPTO-01/03 | [receive-network-crypto-w04](changes/receive-network-crypto-w04/tasks.md) |
| W05 | [receive-secure-boot-w05](changes/receive-secure-boot-w05/tasks.md) |
| W11 | [receive-capacity-cleanup-w11](changes/receive-capacity-cleanup-w11/tasks.md) |
| W16/H11/SF-05 | [receive-factory-capacity-w16](changes/receive-factory-capacity-w16/tasks.md) |
| H13/SAST-01 | [receive-source-audit-h13](changes/receive-source-audit-h13/tasks.md) |
| W15/HP-02/03/06/10/11 | [complete-isolated-deception-lab](changes/complete-isolated-deception-lab/tasks.md) |
| CB-03 — CyberBench GPU (P0) | [add-cyberbench-workstation](changes/add-cyberbench-workstation/tasks.md) |
| W15/AISEC | [add-ai-security-benchmarks](changes/add-ai-security-benchmarks/tasks.md) |

W01/W03/W06/W07/W08/W09/W10/W12/W13 : acquis ou reçus historiques, ne pas les rejouer ; WARN W09 renvoyés aux portes correspondantes. W14 APT/npm/pip reçus ; N4 Docker/restore/upgrade et décision admin appartiennent à Compose H08, N5 conditionnel. W02 : S3/HTTPS codé/testé sur S3 local le 24/12 ; réception fournisseur réel et restauration indépendante restant. W04/W05/W11 et W16 selon priorités existantes. W15 repris dans ses deux changements existants.

## DAST agentique — décision du 20/12/2026

DAST-02 : [tâches OpenSpec](changes/add-isolated-dast-worker/tasks.md). Préparation documentaire, runtime NOT_RUN. Extension H13/AISEC, PentAGI conditionné à H10/H04; ordre global inchangé. Ne pas rejouer les acquis ni dupliquer les tâches existantes. Strix prioritaire, ZAP/Nuclei conservés. Référence transverse : [portefeuille Compose](https://github.com/AlbanAndrieu/nabla-compose/blob/docs/agentic-dast-openspec/docs/roadmap-portfolio.md).

## W17 — durcissement Personal Computers (27 décembre 2026)

[Revue des 35 contrôles](../docs/personal-computers-security-review.md) et [changement OpenSpec W17](changes/add-personal-computer-hardening-w17/tasks.md) : P1 pour le delta USB/boot, P0 pour la couverture des sauvegardes en coordination avec W02, P2 pour les options de confidentialité et détection. Les tâches W02/04/05/11/15/16/H13 et PT-01/R2 existantes restent canoniques et les risques W03/W13 reçus ne sont pas rouverts. Le NAS relève de Compose ; runtime NOT_RUN.
