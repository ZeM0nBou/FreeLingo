# FreeLingo

PWA personnelle pour apprendre la grammaire roumaine en partant du français. Usage familial, hors ligne, sans compte ni serveur.

- Règles du projet : [`CLAUDE.md`](CLAUDE.md)
- Plan et architecture : [`docs/architecture.md`](docs/architecture.md)
- Cahier des charges : [`docs/cahier-des-charges.md`](docs/cahier-des-charges.md)

## Tests

```bash
pip install -r pipeline/requirements.txt
python3 -m pytest pipeline/tests -q
```

## Contre-traduction (facultative)

Copier `.env.example` en `.env` et y mettre une clé Google Cloud Translation. Sans clé, le pipeline fonctionne et signale que ce contrôle n'a pas été fait.
