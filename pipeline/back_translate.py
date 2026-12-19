"""Contre-traduction facultative : langue apprise → langue source (roumain → français pour le cours ro).

Seule la phrase dans la langue apprise est envoyée au traducteur, jamais notre traduction. On compare ensuite
le résultat à notre traduction : un gros écart de sens donne « ecart », donc l'exercice part en relecture.
La comparaison est volontairement simple (mots pleins en commun) : elle repère les contresens,
pas les nuances. Les mots vides ignorés sont ceux du français : pour une autre langue source,
la comparaison reste possible mais moins fine.

Configuration (variables d'environnement, ou fichier .env à la racine, jamais commité) :
  BACK_TRANSLATION_PROVIDER            aucun (défaut) | libretranslate
  LIBRETRANSLATE_URL                   adresse de l'instance, ex. https://traduction.example.org
  LIBRETRANSLATE_API_KEY               facultatif
  BACK_TRANSLATION_MONTHLY_CHAR_LIMIT  plafond mensuel de caractères envoyés (défaut 400000)

Résultats mis en cache dans pipeline/cache/back_translation.json (indexé par l'empreinte de la phrase).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import unicodedata
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE_DIR = ROOT / "pipeline" / "cache"
DEFAULT_LIMIT = 400_000
SIMILARITY_THRESHOLD = 0.5

STOPWORDS = set(
    "le la les l un une des du de d à au aux en et est sont a ai as ont il elle ils elles je j tu nous vous "
    "on ce cette c qu que qui ne n pas se s sur dans pour par avec mon ma mes ton ta tes son sa ses "
    "notre nos votre vos leur leurs y".split()
)


@dataclass
class Result:
    status: str  # ok | ecart | non_fait
    note: str | None = None
    translation: str | None = None


class Provider:
    name = "aucun"

    def translate(self, text: str, source: str = "ro", target: str = "fr") -> str:  # pragma: no cover - interface
        raise NotImplementedError


class LibreTranslate(Provider):
    name = "libretranslate"

    def __init__(self, url: str, api_key: str | None = None, timeout: int = 30):
        self.url = url.rstrip("/") + "/translate"
        self.api_key = api_key
        self.timeout = timeout

    def translate(self, text: str, source: str = "ro", target: str = "fr") -> str:
        payload = {"q": text, "source": source, "target": target, "format": "text"}
        if self.api_key:
            payload["api_key"] = self.api_key
        req = urllib.request.Request(
            self.url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as r:  # noqa: S310 (adresse configurée)
            return json.loads(r.read())["translatedText"]


def _strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def content_words(s: str) -> set[str]:
    words = re.findall(r"[a-z]+", _strip_accents(s.lower().replace("’", "'")))
    return {w for w in words if w not in STOPWORDS}


def similarity(ours: str, theirs: str) -> float:
    a, b = content_words(ours), content_words(theirs)
    if not a and not b:
        return 1.0
    return len(a & b) / max(len(a), 1)


def read_env_file(path: Path) -> dict[str, str]:
    out = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip().strip('"').strip("'")
    return out


class BackTranslator:
    def __init__(self, provider: Provider | None, cache_dir: Path = CACHE_DIR, monthly_limit: int = DEFAULT_LIMIT,
                 now=lambda: datetime.now(timezone.utc)):
        self.provider = provider
        self.cache_dir = cache_dir
        self.monthly_limit = monthly_limit
        self.now = now
        self.cache_file = cache_dir / "back_translation.json"
        self.usage_file = cache_dir / "back_translation_usage.json"
        self.cache = json.loads(self.cache_file.read_text(encoding="utf-8")) if self.cache_file.is_file() else {}
        self.usage = json.loads(self.usage_file.read_text(encoding="utf-8")) if self.usage_file.is_file() else {}

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None, cache_dir: Path = CACHE_DIR) -> "BackTranslator":
        if env is None:
            env = {**read_env_file(ROOT / ".env"), **os.environ}
        name = env.get("BACK_TRANSLATION_PROVIDER", "aucun").strip().lower() or "aucun"
        limit = int(env.get("BACK_TRANSLATION_MONTHLY_CHAR_LIMIT") or DEFAULT_LIMIT)
        provider = None
        if name == "libretranslate" and env.get("LIBRETRANSLATE_URL"):
            provider = LibreTranslate(env["LIBRETRANSLATE_URL"], env.get("LIBRETRANSLATE_API_KEY") or None)
        return cls(provider, cache_dir, limit)

    def _save(self):
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file.write_text(json.dumps(self.cache, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        self.usage_file.write_text(json.dumps(self.usage, indent=1) + "\n", encoding="utf-8")

    def check(self, text: str, ours: str, source: str = "ro", target: str = "fr") -> Result:
        """text : phrase dans la langue apprise (source de la traduction) ; ours : notre traduction (langue target)."""
        # le cache roumain → français garde ses anciennes clés ; les autres paires sont préfixées
        prefix = "" if (source, target) == ("ro", "fr") else f"{source}>{target}:"
        key = hashlib.sha256((prefix + text.strip()).encode()).hexdigest()
        cached = self.cache.get(key)
        if cached is None:
            if self.provider is None:
                return Result("non_fait")
            month = self.now().strftime("%Y-%m")
            used = self.usage.get(month, 0)
            if used + len(text) > self.monthly_limit:
                return Result("non_fait", "plafond mensuel de caractères atteint")
            try:
                translation = self.provider.translate(text, source, target)
            except Exception as e:  # réseau, service arrêté… : le contrôle n'est pas fait
                return Result("non_fait", f"traducteur indisponible ({type(e).__name__})")
            self.usage[month] = used + len(text)
            cached = {"provider": self.provider.name, "fr": translation, "date": self.now().strftime("%Y-%m-%d")}
            self.cache[key] = cached
            self._save()
        score = similarity(ours, cached["fr"])
        if score >= SIMILARITY_THRESHOLD:
            return Result("ok", translation=cached["fr"])
        return Result("ecart", f"le traducteur comprend « {cached['fr']} »", cached["fr"])
