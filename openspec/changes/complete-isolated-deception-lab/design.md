# Conception — Réception de la VM et des capteurs DECEPTION

## Décision

Le PASS HP-02 du 05/12 est historique ; nouvelle révision du 11/12 et signatures/projection 12/12 non reçues runtime. Aucun GPU passthrough, périphérique, HOME/NFS, secret ou API de production dans le guest. Le benchmark avec modèles existants se fait côté runner de confiance séparé. Aucun apply système dans cette PR.

## Contraintes

Réutiliser les composants et les contrats natifs ; aucune nouvelle instance permanente sans justification de capacité. Échantillons et marqueurs strictement synthétiques. Ne pas présumer qu'un code fusionné est déployé. Les actions connectées et les transitions nécessitent une autorisation opérateur distincte, un périmètre et un rollback approuvés. Pas d'accès guest au SI, aux clés ni au réseau de production.

## Réception et retour arrière

Preuve privée par contrôle : SHA/code et version installée, date UTC, environnement et provenance, résultat attendu/réel, refus négatifs et restauration. Référencer l'ID d'origine dans le reçu. En cas d'échec ou information manquante, rester NOT_RUN/BLOCKED ; ne pas réactiver automatiquement un service.
