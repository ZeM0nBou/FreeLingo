# FreeLingo : règles du projet

PWA personnelle, de type Duolingo, pour apprendre la **grammaire d'une langue étrangère**. Le premier cours est le roumain pour francophones ; d'autres cours (d'autres langues, éventuellement depuis une autre langue que le français) partagent la même base et la même interface. Usage familial, sans compte ni serveur. **Interface en français.**

Le plan détaillé, l'arborescence et les décisions techniques sont dans `docs/architecture.md`. Le cahier des charges d'origine est dans `docs/cahier-des-charges.md`. Pour créer un nouveau cours, suivre `docs/ajouter-une-langue.md`.

**Règles propres à un cours** : chaque dossier `content/<langue>/` a son propre `CLAUDE.md` (ex. `content/ro/CLAUDE.md` pour le roumain). Le lire avant de travailler sur ce cours.

## Public et usage

- Les apprenants sont des **adultes**, de niveau visé A1 à A2. On enseigne la langue standard, en registre courant, avec quelques phrases d'autres registres signalées comme telles (`register`).
- Usage surtout sur un **téléphone Android**, parfois sur PC. Chacun a son appareil ; pas de synchronisation.
- **Séances courtes** de 5 à 10 minutes, qu'on peut enchaîner.
- **Plusieurs cours.** Un cours = une langue apprise (`language`), enseignée depuis une langue source (`source_language`), dans `content/<langue>/`. Toute la progression est indexée par langue. Les ids sont uniques à l'intérieur d'un cours.
- À terme, l'appli sera partagée dans un cercle privé. Le dépôt est **public** : n'y committer aucune donnée personnelle.

## Méthode de travail

- Avancer **étape par étape**. À la fin de chaque étape : lancer les tests, résumer ce qui marche et ce qui ne marche pas, puis **attendre la validation** de l'utilisateur avant l'étape suivante.
- L'utilisateur **teste l'appli** plutôt que de lire le code. Chaque étape livre une version qu'il peut ouvrir sur son téléphone, et un résumé sans jargon.
- Pousser sur la branche de travail de la session sans demander. Demander seulement en cas d'hésitation sur une fonctionnalité.
- **Ne jamais inventer un résultat de vérification.** Si une source (lexique, traducteur, relecteur) est indisponible, le dire et marquer les phrases concernées `a_relire`. Un contrôle non fait s'écrit `non_fait`, jamais `ok`.
- Répondre et documenter en français.

## Travail à plusieurs : ne pas casser le travail des autres

Plusieurs personnes font avancer le projet, chacune avec son propre compte Claude.

- **`main` est la branche publiée** (GitHub Pages). On n'y pousse jamais directement : chaque session travaille sur sa propre branche.
- **À la fin d'une étape validée**, la session ouvre une **demande de fusion (pull request) vers `main`**, avec un résumé sans jargon. Les tests se lancent automatiquement dessus ; on ne fusionne que s'ils passent. C'est la personne qui a demandé le travail qui fusionne (un clic sur GitHub).
- **Avant de commencer**, partir de la dernière version de `main` (`git fetch origin main` puis travailler à partir de `origin/main`). Si `main` a avancé pendant le travail, intégrer ses changements dans sa branche (`git merge origin/main`) et relancer les tests avant la demande de fusion.
- **Chacun son cours** : on ne modifie que le dossier `content/<langue>/` de son cours (et `pipeline/langs/<langue>/`, `.claude/agents/relecteur-<langue>.md`). Les ids, le vocabulaire et le registre sont propres à chaque cours, donc il n'y a pas de collision.
- **Parties communes** (`app/`, `pipeline/` hors `langs/<langue>/`, `schemas/`, `CLAUDE.md`, `docs/`) : un changement doit garder **tous** les cours fonctionnels. Tous les tests (pipeline et appli) doivent passer. Un changement de format passe par le schéma, une version (`schema_version`), une migration et des tests. En cas de doute sur un changement commun qui touche l'autre cours, demander d'abord.
- Ne jamais réécrire l'historique de `main` ni d'une branche d'une autre personne (pas de `push --force`).

## Architecture : deux parties séparées

1. `content/` et `pipeline/` : la source du contenu, écrite à la main en YAML (un dossier par cours), et des scripts Python qui la valident et produisent du JSON.
2. `app/` : la PWA (Vite, TypeScript, Svelte, vite-plugin-pwa, Dexie, ts-fsrs). Elle ne lit **que** le JSON produit (`app/public/content/index.json` et un `<langue>.json` par cours).
- **Aucun appel à une IA ou à une API de traduction depuis l'appli.**
- Le contrat entre les deux parties est fixé par `schemas/*.schema.json` (JSON Schema 2020-12). Tout changement de format passe d'abord par le schéma et ses tests.
- Champs neutres : `target` = phrase dans la langue apprise, `translation` = sa traduction dans la langue source.
- Les contrôles communs sont dans `pipeline/validate.py` ; les contrôles propres à une langue dans `pipeline/langs/<langue>/`.
- L'appli doit fonctionner **entièrement hors ligne** après la première ouverture, sur mobile comme sur PC.

## Données : règles intangibles

- **Les ids sont permanents** : `R01`, `W0001`, `E00001`. On ne les modifie jamais et on ne les réutilise jamais, même quand on corrige une phrase. Un exercice retiré passe en `rejete` et son id va dans `retired_exercise_ids`. Tous les ids émis sont listés dans `content/<langue>/registre_ids.json`.
- **La progression est stockée à part du contenu** (base IndexedDB distincte). Une mise à jour du contenu ne doit **jamais** l'effacer. Un exercice disparu du contenu garde son historique.
- Les formats sont versionnés : `schema_version` dans le bundle et dans l'export, version Dexie avec des fonctions de migration. Toute évolution de format s'accompagne d'une migration et d'un test.
- L'accès aux données de progression passe par l'interface `ProgressStore` (pas de Dexie ailleurs), pour pouvoir ajouter une synchronisation plus tard.

## Qualité du contenu : la priorité du projet

Mieux vaut 100 phrases sûres que 1 000 douteuses.

1. Les fiches de règles sont écrites en premier et **relues par l'utilisateur** (`review_status: valide`) avant toute génération de phrases pour cette règle. Si l'utilisateur ne parle pas la langue apprise, il juge la clarté de la fiche, et la langue repose sur les contrôles automatiques et le relecteur.
2. Écrire la phrase **dans la langue apprise d'abord** (`target`), puis la traduire en langue source naturelle (`translation`).
3. N'utiliser que des mots (`available_from_rule`) et des règles déjà introduits. Varier les thèmes, les personnes et les structures. Thèmes privilégiés : la vie de famille et le quotidien.
4. Validation automatique (`pipeline/validate.py`) :
   - contrôles communs : schémas, ids, mots et formes présents dans le vocabulaire autorisé, cohérence de l'exercice, doublons, diacritiques, caractères interdits du cours ;
   - contrôles propres à la langue (`pipeline/langs/<langue>/`) : lexique de référence, genre, accord et conjugaison, règle visée réellement présente. Une langue sans module n'a pas ces contrôles : ils sont annoncés « non faits », jamais comptés comme réussis.
5. **Contre-traduction** langue apprise → langue source, sans montrer notre traduction au traducteur. En cas d'écart de sens, statut `a_relire`. Cette étape est **facultative** et le fournisseur est interchangeable (une instance LibreTranslate est envisagée ; Google Cloud est écarté). Sans fournisseur, le pipeline fonctionne et indique `back_translation: non_fait`. Les résultats sont mis en cache (`pipeline/cache/`), et un plafond mensuel de caractères est configurable.
6. Relecture par le sous-agent relecteur du cours (`.claude/agents/relecteur-<langue>.md`), qui démarre avec un contexte vierge. Le moindre doute donne `a_relire`.
7. **Seuls les exercices `valide` entrent dans l'appli.** Un exercice devient `valide` quand tous les contrôles disponibles passent et que le relecteur ne signale aucun doute.
8. **Relecture humaine, occasionnelle et non bloquante** : le pipeline produit une page web de relecture par cours (phrase, traduction, règle, remarques). Un relecteur qui parle la langue la remplit directement, et ses retours sont exportés dans un fichier que le pipeline relit. Un retour négatif fait repasser l'exercice en `a_relire`. Pas de version papier.

## Secrets

- Les clés éventuelles sont dans `.env`, qui n'est **jamais commité** et que Claude ne lit pas. Un hook bloque `.env` ; `.env.example` documente les variables.

## Leçons, exercices et correction

Types d'exercice : choix multiple, phrase à trou, mots à remettre dans l'ordre, transformation, traduction langue apprise → langue source (`traduction_cible_source`), traduction langue source → langue apprise au clavier (`traduction_source_cible`).

- Chaque leçon commence par la fiche de la règle, qui reste consultable pendant les exercices.
- Dans les fiches, les termes techniques (« enclitique », « neutre »…) sont gardés, avec une **explication simple à portée de main** (glossaire).
- Chaque fiche indique, pour les sons nouveaux, une comparaison simple avec la langue source et la transcription phonétique.
- Les pluriels et les déclinaisons sont un point faible signalé par l'utilisateur : les expliquer avec beaucoup d'exemples et de tableaux.
- Pas de traduction des mots par défaut. Un bouton « Aide » permet de voir la traduction d'un mot ; la réponse compte alors comme aidée (`hint_used`).
- Après une erreur, expliquer **pourquoi** en renvoyant à la règle, et montrer **précisément la partie fausse** de la réponse.
- Avant de comparer une réponse :
  - ignorer la casse, la ponctuation finale et les espaces en trop ;
  - remplacer les caractères interdits du cours (`forbidden_characters` ; roumain : ş/ţ à cédille → ș/ț à virgule).
- Diacritiques oubliés : la réponse est acceptée avec un avertissement, **sauf** si les diacritiques distinguent deux formes visées par l'exercice (`diacritics_strict`, ex. *casă* / *casa*).
- Accepter les variantes légitimes : pronom sujet omis ou présent, synonymes, ordre des mots, tu ou vous selon le contexte. Elles figurent dans `accepted_answers`, ou sont dérivées par des règles de correction testées.
- Afficher les lettres spéciales du cours (`keyboard`, ex. ă â î ș ț) au-dessus du champ de saisie.
- Bouton 🔊 pour écouter la langue apprise (fiches, exercices, correction) avec la synthèse vocale de l'appareil (`speech_lang`), sans service externe. Dans les tableaux des fiches, `target_columns` indique les colonnes dans la langue apprise. Pas de lecture qui donnerait la réponse avant qu'elle soit tapée.
- Proposer les boutons « Ma réponse était correcte » et « Signaler ». Ils sont enregistrés dans une liste exportable.

## Progression

- Sauvegarde locale automatique après chaque réponse, et demande de stockage persistant (`navigator.storage.persist()`).
- Export et import de la progression en un fichier JSON (`schemas/progress-export.schema.json`), avec une simple confirmation avant d'écraser des données ou de supprimer un profil.
- Rappel discret si le dernier export date de plus de 30 jours.
- Plusieurs profils locaux, sans mot de passe. Un profil peut suivre plusieurs cours ; s'il y a plusieurs cours, l'accueil propose le choix de la langue.
- Toutes les règles sont accessibles. Une règle dont les prérequis ne sont pas acquis est signalée comme « pas encore de ton niveau », sans être bloquée.
- Une règle est **acquise** après au moins 24 réponses (3 séances de 8) avec au moins 80 % de réussite sur les 16 dernières (les 2 dernières séances). Une règle acquise depuis longtemps est revérifiée de temps en temps par quelques exercices rapides.
- FSRS planifie les révisions. Une révision sert **un autre exercice de la même règle**, pour éviter l'apprentissage par cœur. Les règles au taux d'erreur élevé reviennent plus souvent. Pas de plafond quotidien.
- Écran de statistiques : réussite par règle, exercices à revoir aujourd'hui, et une **progression globale rapportée aux niveaux européens** (A1, A2…). Elle indique la part du programme de grammaire couverte à chaque niveau, sans prétendre certifier un niveau.

## Mise en ligne

- Hébergement sur **GitHub Pages**, déployé par GitHub Actions depuis `main`. Site discret : `noindex`, pas de lien public.

## Hors périmètre (pour l'instant)

Notifications, comptes, synchronisation, classements, publication sur un store, audio enregistré, traduction de l'interface.
Plus tard, en option : sauvegarde automatique vers le serveur de l'utilisateur.

## Commandes

- Tests du pipeline : `python3 -m pytest pipeline/tests -q`
- Lexiques de référence : `python3 pipeline/lexicon.py --fetch` (tous les cours, ou `--lang ro`)
- Validation du contenu : `python3 pipeline/validate.py` (tous les cours, ou `--lang ro` ; `--write` pour enregistrer les résultats et les statuts)
- Ajout d'exercices depuis un brouillon : `python3 pipeline/add_exercises.py brouillon.yaml --lang ro`
- Retours du relecteur humain : `python3 pipeline/apply_review.py retours.json` (le cours est lu dans le fichier)
- Tests de l'appli : `cd app && npm test` et `npm run check`

## Étapes du cours de roumain

1. Plan, arborescence, schémas JSON et `CLAUDE.md`
2. Appli minimale avec la règle 2 et 10 exercices écrits à la main : leçon, correction, sauvegarde, et première mise en ligne de test sur GitHub Pages
3. Pipeline de validation, testé avec des phrases volontairement fausses
4. Les 5 fiches de règles, pour relecture
5. Génération et validation d'environ 40 exercices par règle
6. Révisions FSRS, profils, statistiques, export et import
7. Mode hors ligne, installation sur mobile, déploiement définitif

Pour un nouveau cours, les étapes sont dans `docs/ajouter-une-langue.md`.
