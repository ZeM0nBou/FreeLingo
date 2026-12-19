# FreeLingo

PWA personnelle pour apprendre la grammaire d'une langue étrangère : un cours de roumain pour francophones, et d'autres cours qui partagent la même base. Usage familial, hors ligne, sans compte ni serveur.

- Règles du projet : [`CLAUDE.md`](CLAUDE.md)
- Plan et architecture : [`docs/architecture.md`](docs/architecture.md)
- Cahier des charges : [`docs/cahier-des-charges.md`](docs/cahier-des-charges.md)
- Créer un nouveau cours : [`docs/ajouter-une-langue.md`](docs/ajouter-une-langue.md)

## Lancer l'appli en local

```bash
pip install -r pipeline/requirements.txt
cd app && npm install && npm run dev
```

`npm run dev`, `npm run build` et `npm test` reconstruisent d'abord le contenu (`content/<langue>/` → `app/public/content/<langue>.json` et `index.json`).

## Tests

```bash
python3 -m pytest pipeline/tests -q
cd app && npm test && npm run check
```

## Mise en ligne (GitHub Pages)

Le workflow `.github/workflows/deploy.yml` teste, construit et publie l'appli à chaque mise à jour de la branche `main`. Le workflow `.github/workflows/tests.yml` lance tous les tests sur chaque demande de fusion (pull request) vers `main`. À faire une seule fois : dans le dépôt GitHub, **Settings → Pages → Source : GitHub Actions**. L'appli est alors à l'adresse `https://<compte>.github.io/FreeLingo/`. Le site demande aux moteurs de recherche de ne pas l'indexer.

## Contre-traduction (facultative)

Copier `.env.example` en `.env` et choisir un fournisseur (par exemple une instance LibreTranslate). Sans fournisseur, le pipeline fonctionne et signale que ce contrôle n'a pas été fait (`non_fait`).

## Travailler à plusieurs

Chaque personne travaille avec son propre compte Claude, sur sa propre branche, et propose son travail par une demande de fusion vers `main`. Les tests se lancent automatiquement ; on fusionne quand ils passent. Les règles sont dans [`CLAUDE.md`](CLAUDE.md) (« Travail à plusieurs »).
