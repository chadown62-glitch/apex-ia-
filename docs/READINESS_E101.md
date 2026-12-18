# E101 — Mesures d'inférence locales

18/12/2026. APEX-RD-040 (partiel, non qualifié).

Le rapport de recette contient désormais le nombre d'appels terminés, leur durée cumulée mesurée côté CLI avec horloge monotone, les compteurs d'entrée/sortie déclarés par le fournisseur et le débit de sortie par seconde d'appel fournisseur. Le débit englobe le surcoût de l'appel, y compris la détection du fournisseur ; ce n'est pas le débit de décodage pur. Les appels échoués sont exclus de ce sous-rapport (les échecs restent visibles dans les cas de recette). Compteurs invalides, manquants ou simulés : UNKNOWN, jamais un 0 inventé. Un compteur déclaré par le fournisseur n'est pas une vérification indépendante ; la simulation de tests n'est pas une mesure d'un modèle réel.

CPU, RAM et VRAM restent UNKNOWN : aucune télémétrie de ces ressources n'a été exécutée. Ne pas choisir la taille du modèle ni promettre une capacité d'entraînement à partir de ces seuls résultats.

Tests : 8 nouveaux tests et cas CLI étendu, compilation Python réussie. Suite locale combinée : 151 exécutés, 150 réussis, 1 ignoré (Ollama réel indisponible). Le test historique de timeout Ollama peut émettre un BrokenPipe du serveur de test. Aucune recette réelle Qwen/GPT-OSS, ni CI complète du dépôt, effectuée ici.
