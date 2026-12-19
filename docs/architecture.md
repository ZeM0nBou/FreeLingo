# Architecture et plan

## Plan court

| Étape | Livrable | Vérification |
|---|---|---|
| 1 | Schémas JSON, `CLAUDE.md`, hooks, relecteur, ce document | `pytest` : schémas, cas faux rejetés, hooks |
| 2 | Appli Svelte minimale : fiche R02, 10 exercices écrits à la main, correction, sauvegarde Dexie, mise en ligne de test sur GitHub Pages | Vitest (normalisation, diacritiques, variantes, stockage), essai sur téléphone |
| 3 | `validate.py` + `build.py` + contre-traduction facultative + page de relecture remplissable | `pytest` avec des phrases volontairement fausses |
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
├── .github/workflows/deploy.yml  (ét. 2) publication sur GitHub Pages
├── .claude/
│   ├── settings.json             ✅ hooks
│   ├── hooks/                    ✅ protect_env.py, check_content.py
│   └── agents/relecteur-roumain.md ✅ relecteur au contexte vierge
├── schemas/                      ✅ contrat pipeline ↔ appli (JSON Schema 2020-12)
│   ├── common / rule / word / exercise
│   ├── course                    description d'un cours (content/<langue>/langue.yaml)
│   ├── content-bundle            ce que l'appli lit (un par cours)
│   ├── courses-index             liste des cours publiés (app/public/content/index.json)
│   ├── glossary                  termes techniques expliqués simplement
│   └── answer / progress-export  historique et sauvegarde
├── docs/
│   ├── architecture.md           ✅ ce document
│   ├── cahier-des-charges.md     ✅
│   └── relecture/                (ét. 3) pages HTML de relecture générées
├── content/                      source écrite à la main, en YAML, un dossier par langue apprise
│   ├── README.md                 ✅
│   └── ro/                       cours de roumain (depuis le français)
│       ├── langue.yaml           description du cours : langue source, nom, voix, clavier, caractères interdits
│       ├── CLAUDE.md             règles propres au roumain (lues par Claude quand il travaille dans ce dossier)
│       ├── rules/R01.yaml … R09.yaml
│       ├── words.yaml            vocabulaire autorisé
│       ├── glossaire.yaml        termes techniques et explications simples
│       ├── lexique_homographes.yaml  exceptions justifiées du lexique de référence
│       ├── exercises/R01.yaml …
│       └── registre_ids.json     tous les ids jamais émis pour cette langue
├── pipeline/
│   ├── requirements.txt          ✅
│   ├── tests/                    ✅ pytest
│   ├── core.py                   outils communs : découpage des phrases, vocabulaire, rapports
│   ├── validate.py               contrôles communs (schémas, ids, vocabulaire, cohérence, doublons, diacritiques)
│   ├── langs/                    contrôles propres à chaque langue (voir « Plusieurs langues »)
│   │   ├── generic.py            valeurs par défaut d'une langue sans module
│   │   └── ro/                   roumain : règle visée, accords, lexique rospell + spaCy, réponses dérivées
│   ├── back_translate.py         contre-traduction facultative (LibreTranslate), cache, plafond mensuel
│   ├── build.py                  → app/public/content/<langue>.json + index.json, exercices `valide` seulement
│   ├── review_page.py            → pages de relecture remplissables (une par cours), retours exportés en JSON
│   ├── lexicon.py                téléchargement des lexiques de référence (cache non commité)
│   ├── add_exercises.py          brouillon compact → exercices complets
│   ├── apply_review.py           relit les retours de la page de relecture humaine
│   └── cache/                    ignoré par git
└── app/                          (ét. 2)
    ├── package.json, vite.config.ts, index.html
    ├── public/content/*.json     générés par le pipeline (index.json + un fichier par cours), jamais édités à la main
    └── src/
        ├── lib/content/          chargement du bundle, types TS issus des schémas
        ├── lib/grading/          normalisation, diacritiques, variantes, type d'erreur
        ├── lib/storage/          interface ProgressStore, implémentation Dexie, migrations
        ├── lib/srs/              (ét. 6) ts-fsrs et pondération par taux d'erreur
        ├── lib/course.svelte.ts  cours ouvert : langue, voix, clavier, caractères à remplacer
        ├── components/           fiche de règle, un composant par type d'exercice, clavier de lettres spéciales
        └── routes/               accueil, leçon, révisions, statistiques, profils, réglages
```

## Décisions

### Contenu source en YAML, sortie en JSON
Le YAML est plus lisible et plus facile à relire en diff pour des phrases. Le pipeline le valide contre les mêmes schémas que le JSON, puis produit un bundle JSON par cours pour l'appli.

### Ids
- Formats : `R01` (règle), `W0001` (mot), `E00001` (exercice).
- Le registre `content/<langue>/registre_ids.json` liste tous les ids jamais émis pour cette langue. `validate.py` échoue si un id disparaît du registre ou si un nouvel id en réutilise un ancien.
- Corriger une phrase garde le même id. Si le sens de l'exercice change, on crée plutôt un nouvel id et on passe l'ancien en `rejete`.

### Séparation contenu et progression
- Le contenu est fait de fichiers statiques (`index.json` et un `<langue>.json` par cours) mis en cache par le service worker. Il n'est jamais copié dans la base de progression.
- La progression vit dans sa propre base IndexedDB (`freelingo-progress`), indexée par `profile_id`, `exercise_id` et `rule_id`. Charger un nouveau contenu n'y touche pas.
- Les exercices de `retired_exercise_ids` ne sont plus proposés, mais leur historique reste.

### Versions et migrations
- `content-bundle.schema_version` : format du bundle. L'appli refuse un bundle d'une version plus récente que celle qu'elle connaît. Version 2 : champs `target` / `translation` (au lieu de `ro` / `fr`), types `traduction_cible_source` / `traduction_source_cible`, description du cours (`course`).
- Base Dexie : `db.version(n).stores(...).upgrade(...)`. Chaque nouvelle version a sa migration et un test.
- `progress-export.schema_version` : l'import migre les fichiers anciens vers la version courante avant de les écrire.

### Clés des formes fléchies (`word.forms`)
Les clés sont en minuscules et séparées par des points :
- **noms** : `sg.indef`, `sg.def`, `pl.indef`, `pl.def` (et `sg.gen`, `pl.gen` plus tard) ;
- **verbes** : `inf`, `pres.1sg`, `pres.2sg`, `pres.3sg`, `pres.1pl`, `pres.2pl`, `pres.3pl`, `subj.3` (forme de 3ᵉ personne après *să*) ;
- **adjectifs** : `m.sg`, `f.sg`, `m.pl`, `f.pl`.

### Correction des réponses (dans l'appli, `lib/grading`)
1. Normalisation : NFC, caractères interdits du cours remplacés (roumain : ş/ţ → ș/ț), minuscules, espaces réduits, ponctuation finale retirée.
2. Comparaison exacte avec chaque réponse de `accepted_answers`, puis avec les variantes dérivées : pronom sujet omis ou présent, tu/vous pour les traductions vers le français.
3. Sinon, comparaison sans diacritiques :
   - si `diacritics_strict` vaut `false`, la réponse est juste avec un avertissement ;
   - sinon elle est fausse, avec le type d'erreur `diacritiques`.
   Le pipeline met `diacritics_strict` à `true` automatiquement quand une réponse sans diacritiques se confond avec une autre forme des mots de l'exercice (*casă* / *casa*).
4. Type d'erreur : détection simple (diacritiques, ordre des mots, terminaison d'article ou de pluriel), sinon `autre`.

### Contre-traduction (facultative, fournisseur interchangeable)
- `back_translate.py` passe par une petite interface. Fournisseurs prévus :
  - `aucun` : c'est le défaut. Le statut est `back_translation: non_fait` et le rapport le signale ;
  - `libretranslate` : une instance auto-hébergée sur le serveur de l'utilisateur, gratuite et sans carte bancaire. La qualité roumain → français y est moyenne, souvent avec un passage par l'anglais. Elle sert à repérer de gros écarts de sens, pas à juger la finesse d'une phrase ;
  - `google` : écarté pour l'instant, car il exige une carte bancaire.
- L'adresse et la clé éventuelle sont lues dans `.env`.
- Le cache est indexé par l'empreinte de la phrase (et la paire de langues, hors roumain → français), et un compteur mensuel est persisté, avec un plafond configurable.
- Seule la phrase dans la langue apprise est envoyée, jamais notre traduction.

### Plusieurs langues
Le guide pas à pas est dans `docs/ajouter-une-langue.md`.
- **Un cours = une langue apprise**, enseignée depuis une langue source (`source_language`). Il y a au plus un cours par langue apprise : son code (`ro`, `es`…) est le nom du dossier `content/<langue>/` et la clé de la progression.
- Les ids `R01`, `W0001` et `E00001` sont uniques dans un cours. Les réponses, cartes FSRS et signalements portent tous `language`, donc deux cours ne se mélangent jamais. Un profil peut suivre plusieurs cours.
- Champs neutres : `target` est la phrase dans la langue apprise (écrite en premier), `translation` sa traduction dans la langue source.
- `content/<langue>/langue.yaml` décrit le cours : nom affiché, langue source, voix de synthèse (`speech_lang`), lettres du clavier (`keyboard`), caractères interdits et leur remplacement (`forbidden_characters`), consignes par défaut.
- **Pipeline** : les contrôles communs (`validate.py`) valent pour toutes les langues. Les contrôles linguistiques (règle visée, accords, lexique de référence, réponses dérivées) sont dans `pipeline/langs/<langue>/`. Une langue sans module n'a que les contrôles communs : le rapport annonce les contrôles non faits, et le relecteur (sous-agent) reste obligatoire pour qu'un exercice soit `valide`.
- **Appli** : `index.json` liste les cours qui ont au moins un exercice publié. S'il y en a plusieurs, l'accueil propose le choix de la langue ; le choix est gardé sur l'appareil. La voix, le clavier et la comparaison des réponses suivent le cours ouvert.
- L'interface de l'appli reste en français. Un cours depuis une autre langue source fonctionne (consignes, fiches et traductions sont dans le contenu), mais les boutons et messages sont en français tant que l'interface n'est pas traduite.

### Maîtrise d'une règle et niveaux européens
- Une règle est **acquise** après au moins 24 réponses (3 séances de 8), avec au moins 80 % de réussite sur les 16 dernières (les 2 dernières séances), dont au moins 8 justes sans aide.
- Affichage : 3 barres, une par séance (les réponses de la règle sont découpées depuis le début en blocs fixes de 8 ; on montre les 3 derniers, le dernier peut être en cours). Chaque barre se remplit avec les réponses et prend la couleur de sa réussite : vert à partir de 80 %, du rouge (40 % ou moins) au jaune en dessous. Le pourcentage est écrit sous la barre.
- **Fraîcheur** : la mémoire FSRS des exercices de la règle sert d'indicateur. Quand la probabilité moyenne de rappel d'une règle acquise passe sous 85 %, l'accueil la marque « À rafraîchir ». Ses exercices dus reviennent dans les révisions du jour.
- **Niveau d'une règle** : `level` (A1, A2…). Si les prérequis ne sont pas acquis, l'appli l'indique sans bloquer.
- **Progression globale** : pour chaque niveau, le nombre de règles acquises sur le nombre de règles de ce niveau dans le programme. C'est une mesure de la grammaire couverte, pas un niveau officiel, et l'écran le dit.

### Accueil : leçons, filtres et menu
- Dans l'interface, les règles s'appellent des **leçons**. Elles sont toujours triées par niveau (A1, A2…), puis dans l'ordre du programme (`lib/lessons.ts`).
- Filtres par niveau en haut de l'accueil (plusieurs choix possibles ; aucun choix = toutes les leçons). Le choix est mémorisé dans `localStorage` (`freelingo-niveaux`).
- Statistiques, Sauvegarde et Profils sont des icônes en haut de l'accueil.
- Une séance quittée avant la première réponse ne laisse aucune trace : seules les réponses sont enregistrées.
- Bouton « retour » du téléphone : chaque écran ouvert (et la fiche ouverte pendant un exercice) ajoute une entrée à l'historique du navigateur ; « retour » ramène à l'écran précédent. Depuis l'accueil, il quitte l'appli.

### Séances
- Une séance dure environ 5 minutes, soit 8 exercices, mélange de nouveautés et de révisions. À la fin, l'appli propose « Encore une ».
- Une révision sert un autre exercice de la même règle que celui qui est dû, de préférence d'un autre type.

### Révisions FSRS (étape 6)
- `ts-fsrs`, sans étapes courtes (`enable_short_term: false`) ni aléa : une erreur revient le lendemain, une bonne réponse dans 3 jours, puis de plus en plus loin. Notes : erreur → *Again* ; aide ou diacritiques oubliés → *Hard* ; sinon *Good*.
- Une carte par exercice. Quand une révision sert un exercice de remplacement, la réponse porte `review_of` (l'exercice dû), et c'est la carte de cet exercice-là qui avance.
- Règles difficiles : si plus de 20 % des 20 dernières réponses de la règle sont fausses, l'intervalle des cartes en révision est raccourci (facteur `1 − taux`, au moins 0,4).
- Les cartes sont recalculées à partir des réponses (rejeu), dans la même transaction que l'enregistrement. Elles sont donc toujours cohérentes avec l'historique, y compris après « Ma réponse était correcte » ou un import.
- Séance d'une règle : jusqu'à 4 révisions dues, puis des exercices jamais vus, puis les moins récents. Séance « Révisions du jour » : tous les exercices dus jusqu'à la fin de la journée, sans plafond.
- Base Dexie version 2 : table `cards` ; la migration construit les cartes à partir des réponses existantes.

### Profils, statistiques et sauvegarde (étape 6)
- Le profil courant est mémorisé dans `localStorage` (`freelingo-profil`). Supprimer un profil efface ses réponses, cartes et signalements, après confirmation ; le dernier profil ne peut pas être supprimé.
- Export : format `schema_version: 2` (`schemas/progress-export.schema.json`), fichier `freelingo-sauvegarde-AAAA-MM-JJ.json`. Les fichiers en version 1 sont migrés à l'import ; une version plus récente est refusée.
- Import : fusion par id (rien n'est perdu, réimporter le même fichier ne change rien), puis recalcul des cartes. La date de dernière sauvegarde la plus récente l'emporte.
- Rappel discret sur l'accueil si le dernier export date de plus de 30 jours (ou, sans export, si la première réponse date de plus de 30 jours).

### Aide et glossaire
- Bouton « Aide » sur un exercice : il affiche la traduction des mots déjà introduits. La réponse est enregistrée avec `hint_used` ; FSRS la note au plus « difficile ».
- Le glossaire (`content/glossaire.yaml`) donne une explication simple de chaque terme technique. Dans une fiche, un terme souligné ouvre son explication.

### Sauvegarde de la progression
- Un navigateur ne peut pas enregistrer un fichier sur le téléphone sans une action de l'utilisateur. Un « export automatique après chaque exercice » sous forme de fichier n'est donc pas possible.
- Ce qui protège réellement les données :
  1. la sauvegarde dans IndexedDB après chaque réponse ;
  2. `navigator.storage.persist()`, que Chrome accorde en général à une PWA installée sur Android, ce qui la protège du nettoyage automatique ;
  3. l'export manuel, avec un rappel au-delà de 30 jours.
- Plus tard, en option : un envoi automatique vers le serveur de l'utilisateur, branché sur l'interface `ProgressStore`. Il est hors périmètre pour l'instant.

### Hors ligne et installation (étape 7)
- `vite-plugin-pwa` (mode `generateSW`) : le service worker met en cache l'appli, les icônes et les fichiers de contenu. Après la première ouverture, tout fonctionne sans réseau. La page de relecture n'est pas mise en cache.
- Mise à jour : `registerType: 'prompt'`. Quand une nouvelle version (code ou contenu) est prête, l'accueil affiche « Mettre à jour » ; rien ne se recharge en pleine séance. L'appli vérifie les mises à jour toutes les heures si elle reste ouverte.
- Installation : manifeste (`display: standalone`, icônes 192, 512 et « maskable »). Sur Android, Chrome propose l'installation ; l'accueil affiche aussi un bouton « Installer » quand le navigateur le permet. Icônes générées par `node app/scripts/icons.cjs`.
- `navigator.storage.persist()` est demandé au démarrage.

### Mise en ligne de test
- Un workflow GitHub Actions construit l'appli et la publie sur GitHub Pages. Le dépôt étant public, Pages est gratuit.
- Une action unique est nécessaire de la part de l'utilisateur : dans le dépôt, *Settings → Pages → Source : GitHub Actions*.
- `noindex` dans les pages et un `robots.txt` qui refuse l'indexation.

### Réseau (environnement cloud de Claude Code)
### Lexique de référence (étape 3)
`kaikki.org` et `dexonline.ro` ne sont pas joignables depuis la session cloud. On utilise donc deux sources libres, servies par npm et PyPI, qui le sont :
- **rospell** (paquet npm `dictionary-ro`, dictionnaire Hunspell de LibreOffice et Firefox) : la forme existe-t-elle en roumain ?
- **table de lemmes de spaCy** (paquet PyPI `spacy-lookups-data`, MIT, 300 000 formes) : à quel mot de base se rattache la forme (*băieții* → *băiat*) ?

`pipeline/lexicon.py --fetch` les télécharge dans `pipeline/cache/lexicon/ro/` en vérifiant leur empreinte SHA-256, et note la date et la source. Rien n'est commité (licences et taille). Limites connues : rospell ne connaît pas certains mots familiers (*tati*), et la table de lemmes se trompe sur quelques mots courts ambigus (*o*, *să*). On ne vérifie donc le rattachement que pour les noms, verbes et adjectifs. Une forme absente donne `lexicon: echec`, et l'exercice part en relecture.

La table de lemmes ne garde qu'un mot de base par forme : *fete* (filles) y est rattaché à *a făta*, *mâncați* (vous mangez) au participe *mâncat*. Ces homographes sont listés, avec leur justification, dans `content/ro/lexique_homographes.yaml`, relu par le sous-agent. L'exception ne vaut que si la table donne exactement le mot noté : si elle change, la forme repart en relecture.

### Ordre des formes et diacritiques (étape 5)

Un nom est disponible dès R01 sous sa forme simple ; l'article défini n'est permis qu'à partir de R02, le pluriel à partir de R03, le subjonctif à partir de R05 (`FORM_MIN_RULE` dans `pipeline/langs/ro/`). `diacritics_strict` n'est exigé que si l'oubli d'un signe donne une autre forme **déjà enseignée** à cette règle (en R01, *masina* pour *mașină* reste toléré, car *mașina* n'est vue qu'en R02).

### Écrire des exercices (étape 5)

`python3 pipeline/add_exercises.py brouillon.yaml` développe un brouillon compact (type, roumain, français, trou, mauvais choix, variantes, explication) en exercices complets : ids suivants du registre, mots utilisés, trou, étiquettes, réponses acceptées. Pour une traduction vers le roumain, il ajoute les variantes toujours justes (pronom sujet omis, *e* pour *este*). Les nouveaux exercices sont `a_relire` jusqu'au passage de `validate.py --write` et du relecteur.

Dans l'appli, les phrases à trou et les choix multiples affichent leur sens en français : sans lui, *Vreau să ___* accepterait plusieurs personnes.

### Leçons R06 à R09 dans le pipeline
- Mots à trait d'union (*n-am*, *l-am*, *văzut-o*, *nu-l*, *să-l*) : le dictionnaire rospell contrôle le mot entier, puis chaque partie est rattachée à son mot de base. Les formes élidées sont des formes du vocabulaire (`elid` : *n* pour *nu*, *l* pour *îl*, *m*, *v*, *i*).
- Nouvelles clés de formes : `part` (participe, R07), `aux.3sg` / `aux.1pl` / `aux.2pl` (*a*, *am*, *ați*, R07), `fut.*` (*voi, vei, va…*, formes de *a vrea*, R08), `acc` et `elid` pour les pronoms compléments (R09), `gen` pour *lui* et *lor*.
- Détecteurs : possessif après un nom à l'article défini (R06), auxiliaire + participe (R07), *o să* + verbe ou *voi…* + infinitif (R08), pronom complément devant le verbe ou *o* après le participe (R09).
- Contrôles ajoutés : possessif mal placé (*mea mama*, *mamă mea*), *o* avant l'auxiliaire (*o am văzut*), *casa ei* n'est pas un sujet, *voi merge* (futur) n'est pas « vous ». Les accords ne tiennent compte que des mots déjà enseignés, et chaque phrase d'un exercice est contrôlée à part.
- `add_exercises.py` ajoute d'office les formes pleines et contractées (*n-am* / *nu am*, *nu-l* / *nu îl*, *să-l* / *să îl*).

### Ce que vérifie `validate.py`
Structure (schémas, ids, registre, ș/ț), vocabulaire autorisé et disponible à la règle, cohérence de l'exercice (trou, étiquettes, bon choix unique), règle visée présente, accords simples (*un*/*o* et genre, adjectif et nom, sujet et verbe, verbe après *să*), doublons, `diacritics_strict`, lexique, contre-traduction. Les accords sont contrôlés par des règles simples : ils repèrent les erreurs grossières, pas toutes les fautes. La relecture (sous-agent puis humaine) reste nécessaire.

### Lecture à voix haute
- `app/src/lib/speech.svelte.ts` utilise la synthèse vocale de l'appareil (Web Speech API), dans la langue du cours (`speech_lang`, `ro-RO` pour le roumain), un peu ralentie. Aucun service externe : sur Android, c'est le moteur Google du téléphone, qui marche hors ligne une fois la voix roumaine installée.
- S'il existe des voix mais aucune roumaine, l'appli ne lit pas avec une voix française : elle explique comment installer la voix roumaine.
- On ne lit jamais la phrase roumaine attendue avant la réponse (traduction français → roumain, trous) : seulement après la correction.
