# Contenu source

Un dossier par cours (langue apprise) : `content/<langue>/`. Le roumain est dans `content/ro/`.
Pour créer un cours, suivre `docs/ajouter-une-langue.md`.

Dans chaque dossier de cours, des fichiers écrits à la main et validés par `pipeline/validate.py` contre les schémas de `schemas/` :

- `langue.yaml` : la description du cours (`schemas/course.schema.json`) : langue source, nom, voix, clavier, caractères interdits.
- `CLAUDE.md` : les règles propres à ce cours.
- `rules/Rxx.yaml` : une fiche de règle par fichier (`schemas/rule.schema.json`).
- `words.yaml` : le vocabulaire autorisé (`schemas/word.schema.json`).
- `glossaire.yaml` : les termes techniques et leur explication simple.
- `exercises/Rxx.yaml` : les exercices d'une règle (`schemas/exercise.schema.json`). `target` est la phrase dans la langue apprise, `translation` sa traduction.
- `registre_ids.json` : tous les ids jamais émis pour ce cours. On n'en retire jamais aucun.

Rappels :
- Un id ne change jamais. Pour retirer un exercice, on passe son statut à `rejete`.
- Seuls les exercices `valide` sont publiés dans l'appli.
- Les caractères interdits du cours (roumain : s et t à cédille) sont refusés par un hook à chaque modification.
