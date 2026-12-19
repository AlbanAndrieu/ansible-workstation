# Proposition — Réception de la VM et des capteurs DECEPTION

## Why

Réception de la VM et des capteurs DECEPTION. Ce changement migre uniquement les résidus nécessaires à H04 et à la démonstration IA, sans modifier l'ordre du portefeuille.

## What Changes

Migration W15 et HP-02/03/06/10/11 côté workstation, en réutilisant libvirt, nftables, INetSim et Suricata, lectures et scripts déjà codés.

## Capabilities

### New Capabilities

- `isolated-deception-lab` : Réception de la VM et des capteurs DECEPTION.

### Modified Capabilities

Aucune capacité acceptée n'est modifiée dans cette migration documentaire.

## Impact

Le PASS HP-02 du 05/12 est historique ; nouvelle révision du 11/12 et signatures/projection 12/12 non reçues runtime. Aucun GPU passthrough, périphérique, HOME/NFS, secret ou API de production dans le guest. Le benchmark avec modèles existants se fait côté runner de confiance séparé. Aucun apply système dans cette PR.
