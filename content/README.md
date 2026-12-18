# Contenu source

Fichiers écrits à la main et validés par `pipeline/validate.py` (étape 3) contre les schémas de `schemas/`.

- `rules/Rxx.yaml` : une fiche de règle par fichier (`schemas/rule.schema.json`).
- `words.yaml` : le vocabulaire autorisé (`schemas/word.schema.json`).
- `exercises/Rxx.yaml` : les exercices d'une règle (`schemas/exercise.schema.json`).
- `registre_ids.json` : tous les ids jamais émis. On n'en retire jamais aucun.

Rappels :
- Écrire ș et ț avec une virgule, jamais ş/ţ avec une cédille. Un hook le vérifie à chaque modification.
- Un id ne change jamais. Pour retirer un exercice, on passe son statut à `rejete`.
- Seuls les exercices `valide` sont publiés dans l'appli.
