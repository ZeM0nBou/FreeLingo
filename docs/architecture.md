# Architecture et plan

## Plan court

| Étape | Livrable | Vérification |
|---|---|---|
| 1 | Schémas JSON, `CLAUDE.md`, hooks, relecteur, ce document | `pytest` : schémas, cas faux rejetés, hooks |
| 2 | Appli Svelte minimale : fiche R02, 10 exercices écrits à la main, correction, sauvegarde Dexie | Vitest (normalisation, diacritiques, variantes, stockage), essai dans un navigateur |
| 3 | `validate.py` + `build.py` + contre-traduction facultative + page de relecture | `pytest` avec des phrases volontairement fausses |
| 4 | Fiches R01 à R05 en `brouillon` | Relecture par l'utilisateur |
| 5 | Environ 40 exercices par règle validée | Pipeline + relecteur + page de relecture |
| 6 | FSRS, profils, statistiques, export et import | Vitest (planification, migrations, aller-retour export/import) |
| 7 | Service worker, manifeste, installation, déploiement statique | Lighthouse PWA, test hors ligne |

## Arborescence cible

Les éléments marqués ✅ existent déjà. Les autres arrivent aux étapes indiquées.

```
FreeLingo/
├── CLAUDE.md                     ✅ règles durables
├── README.md                     ✅
├── .env.example                  ✅ (le vrai .env n'est jamais commité)
├── .claude/
│   ├── settings.json             ✅ hooks
│   ├── hooks/                    ✅ protect_env.py, check_content.py
│   └── agents/relecteur-roumain.md ✅ relecteur au contexte vierge
├── schemas/                      ✅ contrat pipeline ↔ appli (JSON Schema 2020-12)
│   ├── common / rule / word / exercise
│   ├── content-bundle            ce que l'appli lit
│   └── answer / progress-export  historique et sauvegarde
├── docs/
│   ├── architecture.md           ✅ ce document
│   ├── cahier-des-charges.md     ✅
│   └── relecture/                (ét. 3) pages HTML de relecture générées
├── content/                      source écrite à la main, en YAML
│   ├── README.md                 ✅
│   ├── rules/R01.yaml … R05.yaml (ét. 2 pour R02, ét. 4 pour les autres)
│   ├── words.yaml                (ét. 2) vocabulaire autorisé, environ 200 mots
│   ├── exercises/R02.yaml …      (ét. 2 puis 5)
│   └── registre_ids.json         (ét. 3) tous les ids jamais émis
├── pipeline/
│   ├── requirements.txt          ✅
│   ├── tests/                    ✅ pytest
│   ├── validate.py               (ét. 3) schémas, lexique, accords, règle visée, ș/ț, doublons
│   ├── back_translate.py         (ét. 3) Google Translation : facultatif, cache, plafond mensuel
│   ├── build.py                  (ét. 3) → app/public/content/content.json, exercices `valide` seulement
│   ├── review_page.py            (ét. 3) → docs/relecture/*.html
│   ├── lexicon/                  (ét. 3) extrait du lexique de référence, avec la date et la source
│   └── cache/                    ignoré par git
└── app/                          (ét. 2)
    ├── package.json, vite.config.ts, index.html
    ├── public/content/content.json  généré par le pipeline, jamais édité à la main
    └── src/
        ├── lib/content/          chargement du bundle, types TS issus des schémas
        ├── lib/grading/          normalisation, diacritiques, variantes, type d'erreur
        ├── lib/storage/          interface ProgressStore, implémentation Dexie, migrations
        ├── lib/srs/              (ét. 6) ts-fsrs et pondération par taux d'erreur
        ├── components/           fiche de règle, un composant par type d'exercice, clavier ă â î ș ț
        └── routes/               accueil, leçon, révisions, statistiques, profils, réglages
```

## Décisions

### Contenu source en YAML, sortie en JSON
Le YAML est plus lisible et plus facile à relire en diff pour des phrases. Le pipeline le valide contre les mêmes schémas que le JSON, puis produit un bundle JSON unique pour l'appli.

### Ids
- Formats : `R01` (règle), `W0001` (mot), `E00001` (exercice).
- Le registre `content/registre_ids.json` liste tous les ids jamais émis. `validate.py` échoue si un id disparaît du registre ou si un nouvel id en réutilise un ancien.
- Corriger une phrase garde le même id. Si le sens de l'exercice change, on crée plutôt un nouvel id et on passe l'ancien en `rejete`.

### Séparation contenu et progression
- Le contenu est un fichier statique (`content.json`) mis en cache par le service worker. Il n'est jamais copié dans la base de progression.
- La progression vit dans sa propre base IndexedDB (`freelingo-progress`), indexée par `profile_id`, `exercise_id` et `rule_id`. Charger un nouveau contenu n'y touche pas.
- Les exercices de `retired_exercise_ids` ne sont plus proposés, mais leur historique reste.

### Versions et migrations
- `content-bundle.schema_version` : format du bundle. L'appli refuse un bundle d'une version plus récente que celle qu'elle connaît.
- Base Dexie : `db.version(n).stores(...).upgrade(...)`. Chaque nouvelle version a sa migration et un test.
- `progress-export.schema_version` : l'import migre les fichiers anciens vers la version courante avant de les écrire.

### Clés des formes fléchies (`word.forms`)
Les clés sont en minuscules et séparées par des points :
- **noms** : `sg.indef`, `sg.def`, `pl.indef`, `pl.def` (et `sg.gen`, `pl.gen` plus tard) ;
- **verbes** : `inf`, `pres.1sg`, `pres.2sg`, `pres.3sg`, `pres.1pl`, `pres.2pl`, `pres.3pl`, `subj.3` (forme de 3ᵉ personne après *să*) ;
- **adjectifs** : `m.sg`, `f.sg`, `m.pl`, `f.pl`.

### Correction des réponses (dans l'appli, `lib/grading`)
1. Normalisation : NFC, ş/ţ → ș/ț, minuscules, espaces réduits, ponctuation finale retirée.
2. Comparaison exacte avec chaque réponse de `accepted_answers`, puis avec les variantes dérivées : pronom sujet omis ou présent, tu/vous pour les traductions vers le français.
3. Sinon, comparaison sans diacritiques :
   - si `diacritics_strict` vaut `false`, la réponse est juste avec un avertissement ;
   - sinon elle est fausse, avec le type d'erreur `diacritiques`.
   Le pipeline met `diacritics_strict` à `true` automatiquement quand une réponse sans diacritiques se confond avec une autre forme des mots de l'exercice (*casă* / *casa*).
4. Type d'erreur : détection simple (diacritiques, ordre des mots, terminaison d'article ou de pluriel), sinon `autre`.

### Contre-traduction (facultative)
- La clé est lue dans `.env` par `back_translate.py`. Sans clé, le statut est `back_translation: non_fait` et le rapport le signale.
- Le cache est indexé par l'empreinte de la phrase roumaine, et un compteur mensuel est persisté. Le script s'arrête avant 400 000 caractères par mois.
- Seule la phrase roumaine est envoyée, jamais notre traduction.

### Réseau (environnement cloud de Claude Code)
`kaikki.org` et `dexonline.ro` ne sont pas autorisés par défaut dans la session cloud. `translation.googleapis.com` l'est. À l'étape 3, il faudra soit autoriser ces hôtes, soit déposer l'extrait de lexique dans `pipeline/lexicon/`. En attendant, aucun mot n'est considéré comme vérifié dans le lexique.
