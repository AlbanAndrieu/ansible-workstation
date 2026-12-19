# Tâches — AI Security Lab V3

## 1. Mise en œuvre et réception

- [ ] 1.1 [W15] Recevoir la dépendance `complete-isolated-deception-lab` côté guest pour le profil H04 ; vérifier préflight du runner de confiance séparé, sans privilège et sans connecter le guest à LiteLLM/Ollama/Cloud.
- [ ] 1.2 Réutiliser Promptfoo/runner FastAPI et catalogue LiteLLM existants ; inventorier modèles/alias et versions GPU, GPT-4.1/mini, Anthropic si disponible ; budget tokens, capacité, quotas et latence. Aucun nouveau runner concurrent.
- [ ] 1.3 Exécuter les contrôles déterministes puis les répétitions par modèle, uniquement après feu vert opérateur ; comparer le juge à la revue humaine.
- [ ] 1.4 Produire le rapport expurgé et arrêter/restaurer le lot, sans appliquer de changement OS.

La roadmap conserve priorité, état et preuve ; ce fichier est le backlog détaillé du lot. Une case cochée ne prouve pas un déploiement.
