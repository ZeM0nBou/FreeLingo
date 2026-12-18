# FreeLingo : règles du projet

PWA personnelle, de type Duolingo, pour apprendre la **grammaire roumaine** quand on est francophone. Usage familial, sans compte ni serveur. **Interface en français.**

Le plan détaillé, l'arborescence et les décisions techniques sont dans `docs/architecture.md`. Le cahier des charges d'origine est dans `docs/cahier-des-charges.md`.

## Public et usage

- Les apprenants sont des **adultes**, de niveau visé A1 à A2, qui veulent **parler avec leur famille**. On enseigne le roumain standard, en registre courant, avec quelques phrases d'autres registres signalées comme telles (`register`).
- Usage surtout sur un **téléphone Android**, parfois sur PC. Chacun a son appareil ; pas de synchronisation.
- **Séances courtes** de 5 à 10 minutes, qu'on peut enchaîner.
- **D'autres langues** viendront plus tard. Chaque bundle de contenu porte sa langue (`language`), et toute la progression est indexée par langue. Les ids sont uniques à l'intérieur d'une langue.
- À terme, l'appli sera partagée dans un cercle privé. Le dépôt est **public** : n'y committer aucune donnée personnelle.

## Méthode de travail

- Avancer **étape par étape** (liste en bas de ce fichier). À la fin de chaque étape : lancer les tests, résumer ce qui marche et ce qui ne marche pas, puis **attendre la validation** de l'utilisateur avant l'étape suivante.
- L'utilisateur **teste l'appli** plutôt que de lire le code. Chaque étape livre une version qu'il peut ouvrir sur son téléphone, et un résumé sans jargon.
- Pousser sur la branche de travail sans demander. Demander seulement en cas d'hésitation sur une fonctionnalité.
- **Ne jamais inventer un résultat de vérification.** Si une source (lexique, traducteur, relecteur) est indisponible, le dire et marquer les phrases concernées `a_relire`. Un contrôle non fait s'écrit `non_fait`, jamais `ok`.
- Répondre et documenter en français.

## Architecture : deux parties séparées

1. `content/` et `pipeline/` : la source du contenu, écrite à la main en YAML, et des scripts Python qui la valident et produisent du JSON.
2. `app/` : la PWA (Vite, TypeScript, Svelte, vite-plugin-pwa, Dexie, ts-fsrs). Elle ne lit **que** le JSON produit (`app/public/content/content.json`).
- **Aucun appel à une IA ou à une API de traduction depuis l'appli.**
- Le contrat entre les deux parties est fixé par `schemas/*.schema.json` (JSON Schema 2020-12). Tout changement de format passe d'abord par le schéma et ses tests.
- L'appli doit fonctionner **entièrement hors ligne** après la première ouverture, sur mobile comme sur PC.

## Données : règles intangibles

- **Les ids sont permanents** : `R01`, `W0001`, `E00001`. On ne les modifie jamais et on ne les réutilise jamais, même quand on corrige une phrase. Un exercice retiré passe en `rejete` et son id va dans `retired_exercise_ids`. Tous les ids émis sont listés dans `content/registre_ids.json`.
- **La progression est stockée à part du contenu** (base IndexedDB distincte). Une mise à jour du contenu ne doit **jamais** l'effacer. Un exercice disparu du contenu garde son historique.
- Les formats sont versionnés : `schema_version` dans le bundle et dans l'export, version Dexie avec des fonctions de migration. Toute évolution de format s'accompagne d'une migration et d'un test.
- L'accès aux données de progression passe par l'interface `ProgressStore` (pas de Dexie ailleurs), pour pouvoir ajouter une synchronisation plus tard.

## Qualité du contenu : la priorité du projet

Mieux vaut 100 phrases sûres que 1 000 douteuses.

1. Les fiches de règles sont écrites en premier et **relues par l'utilisateur** (`review_status: valide`) avant toute génération de phrases pour cette règle. L'utilisateur ne parle pas roumain : il juge la clarté de la fiche, et le roumain repose sur les contrôles automatiques et le relecteur.
2. Écrire la phrase **roumaine d'abord**, puis la traduire en français naturel.
3. N'utiliser que des mots (`available_from_rule`) et des règles déjà introduits. Varier les thèmes, les personnes et les structures. Thèmes privilégiés : la vie de famille et le quotidien.
4. Validation automatique (`pipeline/validate.py`) :
   - mots et formes présents dans le vocabulaire autorisé **et** dans un lexique de référence : le dictionnaire orthographique rospell (la forme existe) et la table de lemmes de spaCy (la forme se rattache au bon mot). Commande : `python3 pipeline/lexicon.py --fetch`, puis `python3 pipeline/validate.py` ;
   - genre, accord et conjugaison cohérents ;
   - règle visée réellement présente dans la phrase ;
   - ș et ț à virgule partout, jamais ş/ţ à cédille ; pas de doublons.
5. **Contre-traduction** roumain → français, sans montrer notre traduction au traducteur. En cas d'écart de sens, statut `a_relire`. Cette étape est **facultative** et le fournisseur est interchangeable. Google Cloud est écarté (pas de carte bancaire) ; une instance LibreTranslate sur le serveur de l'utilisateur est envisagée. Sans fournisseur, le pipeline fonctionne et indique `back_translation: non_fait`. Les résultats sont mis en cache (`pipeline/cache/`), et un plafond mensuel de caractères est configurable.
6. Relecture par le sous-agent `relecteur-roumain` (`.claude/agents/`), qui démarre avec un contexte vierge. Le moindre doute donne `a_relire`.
7. **Seuls les exercices `valide` entrent dans l'appli.** Un exercice devient `valide` quand tous les contrôles disponibles passent et que le relecteur ne signale aucun doute.
8. **Relecture humaine, occasionnelle et non bloquante** : le pipeline produit une page web de relecture (roumain, français, règle, remarques). Le relecteur roumanophone la remplit directement, et ses retours sont exportés dans un fichier que le pipeline relit. Un retour négatif fait repasser l'exercice en `a_relire`. Pas de version papier.

## Secrets

- Les clés éventuelles sont dans `.env`, qui n'est **jamais commité** et que Claude ne lit pas. Un hook bloque `.env` ; `.env.example` documente les variables.

## Leçons, exercices et correction

Types d'exercice : choix multiple, phrase à trou, mots à remettre dans l'ordre, transformation, traduction roumain → français, traduction français → roumain au clavier.

- Chaque leçon commence par la fiche de la règle, qui reste consultable pendant les exercices.
- Dans les fiches, les termes techniques (« enclitique », « neutre »…) sont gardés, avec une **explication simple à portée de main** (glossaire).
- Chaque fiche indique, pour les sons nouveaux, une comparaison simple avec le français et la transcription phonétique.
- Les pluriels et les déclinaisons sont un point faible signalé par l'utilisateur : les expliquer avec beaucoup d'exemples et de tableaux.
- Pas de traduction des mots par défaut. Un bouton « Aide » permet de voir la traduction d'un mot ; la réponse compte alors comme aidée (`hint_used`).
- Après une erreur, expliquer **pourquoi** en renvoyant à la règle, et montrer **précisément la partie fausse** de la réponse.
- Avant de comparer une réponse :
  - ignorer la casse, la ponctuation finale et les espaces en trop ;
  - normaliser ş/ţ (cédille) en ș/ț (virgule).
- Diacritiques oubliés : la réponse est acceptée avec un avertissement, **sauf** si les diacritiques distinguent deux formes visées par l'exercice (`diacritics_strict`, ex. *casă* / *casa*).
- Accepter les variantes légitimes : pronom sujet omis ou présent, synonymes, ordre des mots, tu ou vous selon le contexte. Elles figurent dans `accepted_answers`, ou sont dérivées par des règles de correction testées.
- Afficher les boutons ă â î ș ț au-dessus du champ de saisie.
- Bouton 🔊 pour écouter le roumain (fiches, exercices, correction) avec la synthèse vocale de l'appareil, sans service externe. Dans les tableaux des fiches, `ro_columns` indique les colonnes en roumain. Pas de lecture qui donnerait la réponse avant qu'elle soit tapée.
- Proposer les boutons « Ma réponse était correcte » et « Signaler ». Ils sont enregistrés dans une liste exportable.

## Progression

- Sauvegarde locale automatique après chaque réponse, et demande de stockage persistant (`navigator.storage.persist()`).
- Export et import de la progression en un fichier JSON (`schemas/progress-export.schema.json`), avec une simple confirmation avant d'écraser des données ou de supprimer un profil.
- Rappel discret si le dernier export date de plus de 30 jours.
- Plusieurs profils locaux, sans mot de passe.
- Toutes les règles sont accessibles. Une règle dont les prérequis ne sont pas acquis est signalée comme « pas encore de ton niveau », sans être bloquée.
- Une règle est **acquise** après au moins 24 réponses (3 séances de 8) avec au moins 80 % de réussite sur les 16 dernières (les 2 dernières séances). Une règle acquise depuis longtemps est revérifiée de temps en temps par quelques exercices rapides.
- FSRS planifie les révisions. Une révision sert **un autre exercice de la même règle**, pour éviter l'apprentissage par cœur. Les règles au taux d'erreur élevé reviennent plus souvent. Pas de plafond quotidien.
- Écran de statistiques : réussite par règle, exercices à revoir aujourd'hui, et une **progression globale rapportée aux niveaux européens** (A1, A2…). Elle indique la part du programme de grammaire couverte à chaque niveau, sans prétendre certifier un niveau.

## Mise en ligne

- Hébergement sur **GitHub Pages**, déployé par GitHub Actions. Site discret : `noindex`, pas de lien public.

## Hors périmètre (pour l'instant)

Notifications, comptes, synchronisation, classements, publication sur un store, audio enregistré.
Plus tard, en option : sauvegarde automatique vers le serveur de l'utilisateur.

## Commandes

- Tests du pipeline : `python3 -m pytest pipeline/tests -q`
- Validation du contenu : `python3 pipeline/validate.py` (`--write` pour enregistrer les résultats et les statuts)
- Ajout d'exercices depuis un brouillon : `python3 pipeline/add_exercises.py brouillon.yaml`
- Retours du relecteur humain : `python3 pipeline/apply_review.py retours.json`
- Tests de l'appli (à partir de l'étape 2) : `cd app && npm test`

## Étapes

1. Plan, arborescence, schémas JSON et `CLAUDE.md`
2. Appli minimale avec la règle 2 et 10 exercices écrits à la main : leçon, correction, sauvegarde, et première mise en ligne de test sur GitHub Pages
3. Pipeline de validation, testé avec des phrases volontairement fausses
4. Les 5 fiches de règles, pour relecture
5. Génération et validation d'environ 40 exercices par règle
6. Révisions FSRS, profils, statistiques, export et import
7. Mode hors ligne, installation sur mobile, déploiement définitif
