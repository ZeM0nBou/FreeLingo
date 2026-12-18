#!/usr/bin/env python3
"""Hook PreToolUse : empêche Claude de lire ou d'écrire .env (clé API).

Code de sortie 2 = action bloquée, le message sur stderr est renvoyé à Claude.
.env.example reste autorisé.
"""
import json
import re
import sys
from pathlib import PurePath

# .env, .env.local… mais pas .env.example ; précédé d'un début, d'un espace, / ' " = < > :
BASH_PATTERN = re.compile(r"(?:^|[\s/'\"=<>:])\.env(?:\.(?!example\b)\w+)?(?![\w.])")


def is_env_path(path: str) -> bool:
    name = PurePath(path).name
    return name == ".env" or (name.startswith(".env.") and name != ".env.example")


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    tool = payload.get("tool_name", "")
    tool_input = payload.get("tool_input") or {}

    if tool == "Bash":
        command = tool_input.get("command", "")
        if BASH_PATTERN.search(command):
            print(
                "Bloqué : cette commande touche au fichier .env, qui contient la clé API. "
                "Le pipeline lit la clé lui-même ; ne l'affichez, ne la copiez et ne la commitez jamais.",
                file=sys.stderr,
            )
            return 2
        return 0

    path = tool_input.get("file_path") or tool_input.get("path") or ""
    if path and is_env_path(path):
        print(
            f"Bloqué : {PurePath(path).name} contient des secrets ; Claude ne le lit ni ne l'écrit. "
            "Modifiez .env.example pour documenter une nouvelle variable.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
