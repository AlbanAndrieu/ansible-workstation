# Conception — Workstation CyberBench

## Protocole

La configuration actuelle de Compose documente 6 Go de VRAM et un modèle simultané (déclaration à vérifier, pas mesure). Utiliser un environnement local de confiance, non privilégié et séparé du guest W15. Mesurer GPU/VRAM réellement libre, RAM/disque, charge desktop, backend/version, modèle/révision/quantification/empreinte, licence et compatibilité tokenizer/architecture. Vérifier l'origine des poids : préférer artefacts éditeur, formats non exécutables et révision épinglée, contrôler SHA-256 et licence ; conversion tiers revue, aucun trust_remote_code implicite. Ne pas télécharger ni charger sans autorisation. Cache local distinct, pas de secrets réutilisés.

Priorité MiST-8B, Cisco Foundation-Sec-1.1-8B-Instruct, Foundation-Sec-8B-Reasoning. Essayer une quantification Q4 si disponible et vérifiée, contexte court initial (2048 tokens, ajuster après mesure) ; Q4 des 8B peut dépasser la VRAM réellement libre avec KV/cache. Concurrence 1, timeout explicite, bornes RAM/VRAM/disque et possibilité d'offload CPU explicite ; aucune hausse silencieuse de ressources. CyberPal 20B / Qwen3.8 27B ne deviennent candidats locaux qu'après préflight adapté ; ne jamais déporter sur TrueNAS en cas d'échec. Base Bonsai/Qwen existants, cloud uniquement synthétique autorisé par le protocole FastAPI. WhiteRabbitNeo reste conditionnel H04.

## Mesures et recette

Réutiliser le runner FastAPI `add-cyberbench` et le profil Compose `add-cyberbench-infrastructure`, aucun second moteur. D'abord test mock et préflight dry-run, puis comparaison séquentielle : smoke limité, trois répétitions du corpus verrouillé, mêmes prompts et paramètres, distinction cache chaud/froid. Mesurer VRAM/RAM pic, CPU, taille poids/contexte, temps de chargement, tokens/s, P95, timeout/OOM, coût si connu (null sinon), énergie si instrument disponible. Fournir reçu signé/revu par opérateur au SHA exact, modèle/révision/quantification, version backend et preuve de capacité ; détail matériel privé, seuls agrégats autorisés vers FastAPI. Les métriques de ressources complètent, ne remplacent pas vérité terrain.

## Garde et rollback

Arrêter le lot si instabilité, OOM, seuil mémoire ou impact bureau, restaurer le modèle précédent sans modifier service de production ni politique firewall. Ne pas changer Ansible, drivers, sudo, systemd, GPU passthrough ou secret. H04/HP/TP restent réservés au lab isolé : aucune connexion de ce guest aux services de confiance. DEPLOYED/ACCEPTED NOT_RUN jusqu'à preuve indépendante, sans demande SSH depuis l'agent distant.
