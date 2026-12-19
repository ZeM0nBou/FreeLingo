# Ajouter une langue (un nouveau cours)

Ce guide sert à créer un nouveau cours dans FreeLingo, avec la même base et la même interface que le roumain. Il est écrit pour être suivi par une session Claude : il suffit de lui dire « Lis `docs/ajouter-une-langue.md` et crée le cours de <langue> depuis <langue source> ».

Un **cours** = une langue apprise (ex. `es`, espagnol), enseignée depuis une langue source (ex. `fr`, français ; ou `en`, `ro`…). Il y a au plus un cours par langue apprise.

## 0. Avant de commencer

- Lire `CLAUDE.md` (règles communes) et `docs/architecture.md`.
- Partir de la dernière version de `main` et travailler sur sa propre branche (voir « Travail à plusieurs » dans `CLAUDE.md`).
- Ne toucher qu'à son cours : `content/<langue>/`, `pipeline/langs/<langue>/`, `.claude/agents/relecteur-<langue>.md`. Un changement des parties communes (`app/`, `pipeline/`, `schemas/`) doit garder le roumain fonctionnel : tous les tests doivent passer.
- Codes de langue : ISO 639 en minuscules (`es`, `it`, `de`, `en`, `fr`…).

## 1. Décrire le cours

Créer `content/<langue>/langue.yaml` (format : `schemas/course.schema.json`). Exemple pour l'espagnol depuis le français :

```yaml
language: es              # langue apprise = nom du dossier
source_language: fr       # langue de l'apprenant (traductions, consignes, fiches)
name: Espagnol            # nom affiché dans l'appli
speech_lang: es-ES        # voix de synthèse
keyboard: [á, é, í, ó, ú, ñ, ü, ¿, ¡]   # lettres proposées au-dessus du champ de saisie
# forbidden_characters: {}               # caractères interdits → remplacement (roumain : cédilles)
default_instructions:
  traduction_source_cible: Traduis en espagnol.
  traduction_cible_source: Traduis en français.
  remise_en_ordre: Remets les mots dans l'ordre pour dire « {translation} ».
```

Créer aussi :
- `content/<langue>/registre_ids.json` : `{"rules": [], "words": [], "exercises": [], "retired_exercise_ids": []}` ;
- `content/<langue>/CLAUDE.md` : public visé, orthographe, pièges propres à la langue, contrôles disponibles (prendre `content/ro/CLAUDE.md` comme modèle) ;
- `content/<langue>/glossaire.yaml` : termes techniques et explications simples (peut commencer vide : `[]`).

Un cours sans aucun exercice publié est construit mais **n'apparaît pas dans l'appli** : on peut donc avancer sans rien montrer aux autres.

## 2. Le programme et les fiches

- Choisir 5 à 10 règles de grammaire de niveau A1–A2, dans un ordre progressif (`order`), avec leurs prérequis.
- Écrire une fiche par règle dans `content/<langue>/rules/Rxx.yaml` (format : `schemas/rule.schema.json` ; modèle : `content/ro/rules/R02.yaml`). Dans les tableaux, `target_columns` indique les colonnes dans la langue apprise (lues à voix haute).
- Les fiches sont **relues par la personne qui suit le cours** (`review_status: valide`) avant d'écrire les exercices de la règle.
- Ajouter chaque nouvel id (`R01`…) dans `registre_ids.json`.

## 3. Le vocabulaire

- `content/<langue>/words.yaml` (format : `schemas/word.schema.json`) : chaque mot avec ses formes (`forms`) et la règle à partir de laquelle il est disponible (`available_from_rule`).
- Les clés de formes sont libres pour chaque langue, mais doivent rester cohérentes (voir « Clés des formes fléchies » dans `docs/architecture.md`). Garder `sg.def`, `pres.3sg`, `m.pl`… quand ils ont un sens.
- Ajouter chaque id (`W0001`…) dans `registre_ids.json`.

## 4. Les contrôles automatiques de la langue (recommandé)

Sans rien faire, le cours a les **contrôles communs** : schémas, ids, mots du vocabulaire autorisé, cohérence des exercices, doublons, diacritiques, caractères interdits. Les contrôles linguistiques sont alors annoncés « non faits » dans le rapport, et seul le relecteur garantit la langue.

Pour faire mieux, créer `pipeline/langs/<langue>/__init__.py` (modèle : `pipeline/langs/ro/__init__.py`, liste des points d'entrée dans `pipeline/langs/__init__.py`) :
- `detect_rule` : la règle visée est-elle dans la phrase ? (un détecteur par règle, alors mettre `HAS_RULE_DETECTORS = True`) ;
- `check_agreement` : accords et conjugaison simples ;
- `load_lexicon` / `fetch_lexicon` : un lexique de référence libre (dictionnaire Hunspell, table de lemmes…), téléchargé dans `pipeline/cache/lexicon/<langue>/`, jamais commité, avec vérification de l'empreinte ;
- `derived_variants` : réponses toujours justes dérivées d'une phrase (pronom sujet omis…) ;
- `FORM_MIN_RULE` : formes qui supposent une règle déjà vue.

Chaque contrôle s'accompagne de tests dans `pipeline/tests/` (phrases justes sans fausse alerte, phrases volontairement fausses repérées).

## 5. Le relecteur

Créer `.claude/agents/relecteur-<langue>.md` en copiant `.claude/agents/relecteur-roumain.md` et en adaptant la langue (le format de sortie reste le même).

## 6. Les exercices

- Écrire un brouillon (format dans `pipeline/add_exercises.py`) : phrase dans la langue apprise (`target`) écrite d'abord, puis sa traduction (`tr`).
- `python3 pipeline/add_exercises.py brouillon.yaml --lang <langue>` : ids, mots, trous, réponses acceptées.
- `python3 pipeline/validate.py --lang <langue> --write` : contrôles et statuts.
- Relecture par le sous-agent relecteur ; corriger, puis passer `review.reviewer: ok` sur les exercices sans doute, et relancer `validate.py --write`. Seuls les exercices `valide` entrent dans l'appli.

## 7. Vérifier et publier

- `python3 -m pytest pipeline/tests -q`, puis `cd app && npm test && npm run check`.
- `cd app && npm run dev` : le choix de la langue apparaît sur l'accueil dès que deux cours ont des exercices publiés.
- Ouvrir une demande de fusion vers `main` avec un résumé sans jargon. Une fois fusionnée, le site est mis à jour automatiquement.

## Limites actuelles

- L'interface de l'appli (boutons, messages) est en français. Un cours depuis une autre langue source fonctionne, mais l'interface reste en français tant qu'elle n'est pas traduite (changement commun à prévoir ensemble).
- La page de relecture humaine est en français.
- La contre-traduction compare les phrases avec une liste de mots vides français : pour une autre langue source, la comparaison est moins fine.
