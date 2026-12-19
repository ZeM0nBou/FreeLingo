# Cours de roumain (depuis le français) : règles propres

Complète le `CLAUDE.md` de la racine, qui reste la référence pour tout ce qui est commun.

## Public

- Des adultes francophones qui veulent **parler avec leur famille** en roumain. Roumain standard, registre courant.
- La personne qui suit ce cours ne parle pas roumain : elle juge la clarté des fiches, et le roumain repose sur les contrôles automatiques, le relecteur `relecteur-roumain` et la relecture humaine occasionnelle.

## Orthographe

- ș et ț **à virgule** partout, jamais s ou t à cédille (`forbidden_characters` dans `langue.yaml` ; le hook et `build.py` le vérifient).
- Lettres proposées au clavier : ă â î ș ț.

## Contrôles automatiques propres au roumain (`pipeline/langs/ro/`)

- Lexique de référence : dictionnaire orthographique **rospell** (la forme existe) et **table de lemmes de spaCy** (la forme se rattache au bon mot). Commande : `python3 pipeline/lexicon.py --fetch --lang ro`. Les homographes connus et justifiés sont dans `lexique_homographes.yaml`.
- Accords : un/o et genre du nom, doi/două, adjectif et nom, sujet et verbe, verbe après « să », place des possessifs et des pronoms compléments.
- Règle visée : un détecteur par règle (R01 à R09). Une nouvelle règle doit avoir son détecteur, sinon ses exercices restent « à relire ».
- Formes qui supposent une règle déjà vue (`FORM_MIN_RULE`) : article défini à partir de R02, pluriel à partir de R03, subjonctif à partir de R05, passé composé R07, futur R08.
- Réponses dérivées automatiquement (`derived_variants`) : pronom sujet omis (sauf « voi » auxiliaire du futur), « e » pour « este », formes contractées et pleines (n-am / nu am, nu-l / nu îl, să-l / să îl).

## Relecture

- Sous-agent : `relecteur-roumain` (`.claude/agents/relecteur-roumain.md`).
- Page de relecture humaine : `app/public/relecture/ro/` (générée), pour un relecteur roumanophone.

## Fiches

- Pour les sons nouveaux, comparaison simple avec le français et transcription phonétique.
- Les pluriels et les déclinaisons sont un point faible signalé : beaucoup d'exemples et de tableaux.
