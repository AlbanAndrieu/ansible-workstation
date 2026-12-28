# Proposition — Qualification GPU CyberBench (CB-03)

## Why

Comparer des modèles cyber sur la capacité réelle de la workstation existante, avant de choisir un modèle ou de déplacer des ressources vers TrueNAS.

## What Changes

P0 : qualification 8B quantifiés, préflight, mesures à froid/chaud et séquentielles ; P1 : modèles 20B/27B seulement si capacité démontrée. Réutiliser Ollama/llama.cpp et gateway Workstation si compatibles, runner Promptfoo FastAPI. Épreuve distincte du lab H04, sans guest ni échantillon réel.

## Capabilities

### New Capabilities

- `cyberbench-workstation` : préflight de capacité et reçus de performance local CyberBench.

### Modified Capabilities

Aucune. W11/W16 et `add-ai-security-benchmarks` (W15/AISEC/H04) conservent leurs réceptions ; ce profil synthétique de confiance ne débloque pas H04.

## Impact

Workstation fournit capacité et reçu local, Compose possède routes/clefs, FastAPI corpus et scoring. Aucun paquet, driver, poids, service, changement OS, GPU, TrueNAS ni appel cloud installé ou activé.
