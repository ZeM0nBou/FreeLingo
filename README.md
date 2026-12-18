# FreeLingo

PWA personnelle pour apprendre la grammaire roumaine en partant du français. Usage familial, hors ligne, sans compte ni serveur.

- Règles du projet : [`CLAUDE.md`](CLAUDE.md)
- Plan et architecture : [`docs/architecture.md`](docs/architecture.md)
- Cahier des charges : [`docs/cahier-des-charges.md`](docs/cahier-des-charges.md)

## Lancer l'appli en local

```bash
pip install -r pipeline/requirements.txt
cd app && npm install && npm run dev
```

`npm run dev`, `npm run build` et `npm test` reconstruisent d'abord le contenu (`content/` → `app/public/content/content.json`).

## Tests

```bash
python3 -m pytest pipeline/tests -q
cd app && npm test && npm run check
```

## Mise en ligne (GitHub Pages)

Le workflow `.github/workflows/deploy.yml` teste, construit et publie l'appli à chaque push sur la branche de travail. À faire une seule fois : dans le dépôt GitHub, **Settings → Pages → Source : GitHub Actions**. L'appli est alors à l'adresse `https://<compte>.github.io/FreeLingo/`. Le site demande aux moteurs de recherche de ne pas l'indexer.

## Contre-traduction (facultative)

Copier `.env.example` en `.env` et choisir un fournisseur (par exemple une instance LibreTranslate). Sans fournisseur, le pipeline fonctionne et signale que ce contrôle n'a pas été fait (`non_fait`).
