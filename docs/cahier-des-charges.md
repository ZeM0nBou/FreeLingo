# Projet : appli d'apprentissage du roumain pour francophones

Crée une PWA personnelle de type Duolingo, centrée sur la grammaire. Usage familial, sans compte ni serveur. Interface en français.

## Méthode de travail

- Avance étape par étape (voir « Étapes »). À la fin de chaque étape, lance les tests, résume ce qui marche et attends ma validation.
- Commence par me proposer un plan court et l'arborescence, avant de coder.
- Crée un `CLAUDE.md` qui reprend les règles durables de ce document.
- N'invente jamais un résultat de vérification : si une source est indisponible, dis-le et marque les phrases concernées « à relire ».

## Architecture : deux parties séparées

1. `content/` et `pipeline/` : scripts Python qui valident le contenu et produisent des fichiers JSON.
2. `app/` : la PWA, qui lit uniquement ce JSON. Aucun appel à une IA ou à une API de traduction depuis l'appli.

### Technique
- App : Vite, TypeScript, Svelte, `vite-plugin-pwa`
- Stockage : IndexedDB via Dexie
- Révisions : `ts-fsrs`
- Tests : Vitest (app), pytest (pipeline)
- Utilisable entièrement hors ligne après la première ouverture, sur mobile et sur PC

## Modèle de données

**Règle** : `id`, titre, niveau, prérequis (ids de règles), explication en français, tableau de formes, exceptions, erreurs typiques des francophones, 5 exemples.

**Mot** : `id`, lemme roumain, traduction, catégorie, genre (m / f / n), formes fléchies utiles, règle à partir de laquelle il est disponible.

**Exercice** : `id`, `rule_id`, ids des mots utilisés, type, consigne, phrase roumaine, phrase française, liste des réponses acceptées, explication en cas d'erreur, statut (`valide`, `a_relire`, `rejete`).

**Réponse (historique)** : date, `exercise_id`, `rule_id`, réponse tapée, juste ou faux, type d'erreur, durée.

Contraintes :
- Les ids sont permanents : jamais modifiés ni réutilisés, même si la phrase est corrigée.
- La progression est stockée séparément du contenu. Une mise à jour du contenu ne doit jamais l'effacer.
- Prévois des migrations de schéma et un numéro de version.

## Programme initial (5 règles, environ 200 mots fréquents)

1. *a fi*, *a avea* et le présent des verbes courants
2. L'article défini enclitique : *băiat → băiatul*, *casă → casa*
3. Le neutre : *un scaun, două scaune*
4. Les pluriels et leurs alternances : *carte → cărți*
5. Le subjonctif avec *să* : *vreau să merg*

## Exercices

- Choix multiple
- Phrase à trou
- Mots à remettre dans l'ordre
- Transformation (singulier → pluriel, indéfini → défini…)
- Traduction roumain → français
- Traduction français → roumain, au clavier

Chaque leçon commence par la fiche de la règle, qui reste consultable pendant les exercices. Après une erreur, explique pourquoi en renvoyant à la règle, pas seulement la bonne réponse.

### Correction des réponses
- Ignore la casse, la ponctuation finale et les espaces en trop.
- Normalise ş/ţ (cédille) en ș/ț (virgule) avant de comparer.
- Diacritiques oubliés : réponse acceptée avec un avertissement, sauf si c'est justement ce qui distingue deux formes dans l'exercice (*casă* / *casa*).
- Accepte les variantes légitimes : pronom sujet omis ou présent, synonymes, ordre des mots, tu / vous selon le contexte.
- Affiche des boutons ă â î ș ț au-dessus du champ de saisie.
- Bouton « Ma réponse était correcte » et bouton « Signaler », enregistrés dans une liste exportable.

## Qualité du contenu

C'est la priorité du projet. Mieux vaut 100 phrases sûres que 1 000 douteuses.

1. Écris d'abord les fiches de règles. Je les relis avant toute génération de phrases.
2. Écris les phrases en roumain d'abord, puis traduis-les en français naturel.
3. N'utilise que les mots et les règles déjà introduits. Varie les thèmes, les personnes et les structures.
4. Validation automatique par script :
   - mots et formes présents dans le vocabulaire autorisé et dans un lexique de référence (Wiktionnaire via kaikki.org ; RoMorphoDict ou dexonline si disponibles) ;
   - genre, accord et conjugaison cohérents ;
   - règle visée réellement présente dans la phrase ;
   - ș/ț avec virgule partout, pas de doublons.
5. Contre-traduction roumain → français avec Google Cloud Translation, sans lui montrer notre traduction. Compare le sens ; en cas d'écart, statut `a_relire`. Clé API dans `.env`, jamais commitée. Mets les résultats en cache et arrête le script avant 400 000 caractères par mois.
6. Relecture par un sous-agent au contexte vierge : phrase naturelle ? traduction fidèle ? autre réponse possible ? Tout doute donne `a_relire`.
7. Seuls les exercices `valide` sont inclus dans l'appli.
8. Produis une page de relecture simple (roumain, français, règle, remarques) que je peux montrer à un roumanophone.

L'étape 5 doit être facultative : le pipeline fonctionne sans clé API et signale que ce contrôle n'a pas été fait.

## Progression

- Sauvegarde locale automatique après chaque réponse ; demande le stockage persistant (`navigator.storage.persist()`).
- Export et import de la progression en un fichier JSON, avec confirmation avant d'écraser des données.
- Rappel discret dans l'appli si le dernier export date de plus de 30 jours.
- Plusieurs profils locaux, sans mot de passe.
- FSRS planifie les révisions. Les règles au taux d'erreur élevé reviennent plus souvent.
- Écran de statistiques : réussite par règle, exercices à revoir aujourd'hui.
- Isole l'accès aux données derrière une interface, pour pouvoir ajouter une synchronisation plus tard.

## Hors périmètre pour l'instant

Notifications, comptes, synchronisation, audio, classements, publication sur un store.

## Étapes

1. Plan, arborescence, schémas JSON et `CLAUDE.md`
2. Appli minimale avec la règle 2 et 10 exercices écrits à la main : leçon, correction, sauvegarde
3. Pipeline de validation, testé avec des phrases volontairement fausses
4. Les 5 fiches de règles, pour relecture
5. Génération et validation d'environ 40 exercices par règle
6. Révisions FSRS, profils, statistiques, export et import
7. Mode hors ligne, installation sur mobile, déploiement

Commence par l'étape 1 uniquement.
