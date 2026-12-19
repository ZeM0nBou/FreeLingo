#!/usr/bin/env python3
"""Pages web de relecture humaine (relecteur qui parle la langue apprise, occasionnel et non bloquant).

Produit, pour chaque cours, une page autonome qui liste les exercices (phrase, traduction, règle,
réponses acceptées, explication), et une page d'accueil qui renvoie vers chaque cours. Le relecteur coche « Correct » ou « À corriger », ajoute une remarque, puis télécharge
ses retours en JSON (schemas/review-feedback.schema.json). Ses réponses restent dans le navigateur
tant qu'il ne les a pas envoyées.

Les retours se relisent avec : python3 pipeline/apply_review.py retours.json

Usage : python3 pipeline/review_page.py [--out app/public/relecture]
  → app/public/relecture/index.html (liste des cours) et app/public/relecture/<langue>/index.html
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import CONTENT_ROOT, course_dirs, load_content  # noqa: E402
from schemas_util import ROOT  # noqa: E402

TYPE_LABELS = {
    "choix_multiple": "Choix multiple",
    "phrase_a_trou": "Phrase à trou",
    "remise_en_ordre": "Mots à remettre dans l'ordre",
    "transformation": "Transformation",
    "traduction_cible_source": "Traduction vers la langue de l'apprenant",
    "traduction_source_cible": "Traduction vers la langue apprise",
}


def page_data(content: dict) -> dict:
    course = content.get("course") or {"language": "ro", "name": "Roumain", "source_language": "fr"}
    rules = {r["id"]: r for r in content["rules"]}
    items = []
    for ex in content["exercises"]:
        if ex["status"] == "rejete":
            continue
        rule = rules.get(ex["rule_id"], {})
        items.append({
            "id": ex["id"],
            "rule": f"{ex['rule_id']} · {rule.get('title', '?')}",
            "type": TYPE_LABELS.get(ex["type"], ex["type"]),
            "instruction": ex["instruction"],
            "prompt": ex.get("prompt"),
            "choices": ex.get("choices"),
            "target": ex["target"],
            "translation": ex["translation"],
            "accepted": ex["accepted_answers"],
            "explanation": ex["explanation"],
            "register": ex.get("register", "courant"),
            "status": ex["status"],
            "human": (ex.get("review") or {}).get("human", "non_fait"),
        })
    version = hashlib.sha256(json.dumps(items, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]
    return {"language": course["language"], "source_language": course["source_language"], "name": course["name"],
            "content_version": version, "items": items}


def render(data: dict) -> str:
    # Les données sont insérées en JSON ; « </ » est neutralisé pour ne pas fermer la balise script.
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return (TEMPLATE.replace("__DATA__", payload).replace("__COUNT__", html.escape(str(len(data["items"]))))
            .replace("__NAME__", html.escape(data["name"])))


def render_index(datas: list[dict]) -> str:
    links = "\n".join(f'  <li><a href="{html.escape(d["language"])}/">{html.escape(d["name"])}</a> '
                       f'({len(d["items"])} exercice(s))</li>' for d in datas)
    return INDEX_TEMPLATE.replace("__LINKS__", links)


def main() -> int:
    parser = argparse.ArgumentParser(description="Page de relecture humaine")
    parser.add_argument("--content", type=Path, default=CONTENT_ROOT, help="dossier qui contient un sous-dossier par langue")
    parser.add_argument("--out", type=Path, default=ROOT / "app" / "public" / "relecture", help="dossier de sortie")
    args = parser.parse_args()
    datas = []
    for d in course_dirs(args.content):
        data = page_data(load_content(d))
        out = args.out / data["language"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(data), encoding="utf-8")
        datas.append(data)
        print(f"Page de relecture : {out} ({len(data['items'])} exercice(s))")
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "index.html").write_text(render_index(datas), encoding="utf-8")
    return 0


TEMPLATE = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>FreeLingo · relecture</title>
<style>
  :root { color-scheme: light dark; font-family: system-ui, sans-serif; font-size: 17px; line-height: 1.45;
    --bleu:#1f4e8c; --vert:#24855a; --rouge:#c8323c; --fond:#f6f7fb; --carte:#fff; --bord:#d9dee8; --discret:#5b6478; }
  @media (prefers-color-scheme: dark) { :root { --bleu:#7aa7e6; --vert:#5cc995; --rouge:#f07a82; --fond:#11151d;
    --carte:#1a202b; --bord:#2e3647; --discret:#a3abbd; } }
  body { margin: 0; background: var(--fond); }
  main { max-width: 680px; margin: 0 auto; padding: 16px 16px 120px; }
  h1 { color: var(--bleu); font-size: 1.4rem; }
  .carte { background: var(--carte); border: 2px solid var(--bord); border-radius: 14px; padding: 14px; margin: 14px 0; }
  .carte.ok { border-color: var(--vert); } .carte.a_corriger { border-color: var(--rouge); }
  .meta { color: var(--discret); font-size: .85rem; }
  .cible { font-size: 1.25rem; font-weight: 700; margin: 8px 0 2px; }
  .fr { margin: 0 0 8px; }
  ul { margin: 4px 0; padding-left: 1.2em; }
  button { font: inherit; font-weight: 600; min-height: 48px; border-radius: 12px; border: 2px solid var(--bord);
    background: var(--carte); color: inherit; padding: 8px 14px; cursor: pointer; }
  .choix { display: flex; gap: 8px; margin-top: 10px; }
  .choix button { flex: 1; }
  button.on-ok { background: var(--vert); border-color: var(--vert); color: #fff; }
  button.on-ko { background: var(--rouge); border-color: var(--rouge); color: #fff; }
  textarea { font: inherit; width: 100%; box-sizing: border-box; margin-top: 8px; padding: 8px; border-radius: 10px;
    border: 2px solid var(--bord); background: var(--carte); color: inherit; }
  .barre { position: fixed; left: 0; right: 0; bottom: 0; background: var(--carte); border-top: 1px solid var(--bord);
    padding: 10px 16px; display: flex; gap: 10px; justify-content: center; align-items: center; flex-wrap: wrap; }
  .barre .principal { background: var(--bleu); border-color: var(--bleu); color: #fff; }
  label { display: inline-flex; gap: 6px; align-items: center; }
</style>
</head>
<body>
<main>
  <h1>Relecture des exercices : __NAME__</h1>
  <p>Merci ! Pour chaque exercice, dites si la phrase (en gros) est naturelle et correcte, et si la traduction
  correspond. Une remarque courte suffit (« on dirait plutôt… »). Vos réponses sont gardées sur cet appareil :
  vous pouvez vous arrêter et reprendre plus tard. À la fin, touchez « Télécharger mes retours » et envoyez le fichier.</p>
  <p class="meta">__COUNT__ exercice(s). <label><input type="checkbox" id="filtre"> seulement ceux pas encore relus</label></p>
  <div id="liste"></div>
</main>
<div class="barre">
  <span id="compte" class="meta"></span>
  <button type="button" class="principal" id="export">Télécharger mes retours</button>
</div>
<script type="application/json" id="donnees">__DATA__</script>
<script>
(function () {
  var data = JSON.parse(document.getElementById('donnees').textContent);
  var KEY = 'freelingo-relecture-' + data.language;
  // phrase relue : « target » (ou « ro » dans les réponses gardées avant le passage à plusieurs langues)
  function seen(s) { return s.target || s.ro; }
  var saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { saved = {}; }
  function save() { localStorage.setItem(KEY, JSON.stringify(saved)); count(); }
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function count() {
    var n = data.items.filter(function (it) { var s = saved[it.id]; return s && seen(s) === it.target && s.verdict; }).length;
    document.getElementById('compte').textContent = n + ' / ' + data.items.length + ' relu(s)';
  }
  function draw() {
    var only = document.getElementById('filtre').checked;
    var list = document.getElementById('liste'); list.textContent = '';
    data.items.forEach(function (it) {
      var s = saved[it.id] && seen(saved[it.id]) === it.target ? saved[it.id] : null;
      if (only && s && s.verdict) return;
      var card = el('section', 'carte' + (s && s.verdict ? ' ' + s.verdict : ''));
      card.appendChild(el('div', 'meta', it.id + ' · ' + it.rule + ' · ' + it.type + (it.register !== 'courant' ? ' · registre ' + it.register : '')));
      card.appendChild(el('p', 'cible', it.target)); card.lastChild.lang = data.language;
      card.appendChild(el('p', 'fr', it.translation)); card.lastChild.lang = data.source_language;
      card.appendChild(el('div', 'meta', 'Consigne : ' + it.instruction + (it.prompt ? ' — « ' + it.prompt + ' »' : '')));
      if (it.choices) card.appendChild(el('div', 'meta', 'Choix proposés : ' + it.choices.join(' / ')));
      card.appendChild(el('div', 'meta', 'Réponses acceptées :'));
      var ul = el('ul'); it.accepted.forEach(function (a) { ul.appendChild(el('li', null, a)); }); card.appendChild(ul);
      card.appendChild(el('div', 'meta', 'Explication montrée après une erreur : ' + it.explanation));
      var row = el('div', 'choix');
      var ok = el('button', s && s.verdict === 'ok' ? 'on-ok' : '', '✓ Correct');
      var ko = el('button', s && s.verdict === 'a_corriger' ? 'on-ko' : '', '✗ À corriger');
      ok.type = ko.type = 'button';
      var ta = el('textarea'); ta.rows = 2; ta.placeholder = 'Remarque (facultatif)'; ta.value = (s && s.comment) || '';
      function set(v) { saved[it.id] = { verdict: v, comment: ta.value, target: it.target }; save(); draw(); }
      ok.onclick = function () { set('ok'); }; ko.onclick = function () { set('a_corriger'); };
      ta.onchange = function () { var c = saved[it.id] || {}; c.comment = ta.value; c.target = it.target; delete c.ro; saved[it.id] = c; save(); };
      row.appendChild(ok); row.appendChild(ko); card.appendChild(row); card.appendChild(ta);
      list.appendChild(card);
    });
    count();
  }
  document.getElementById('filtre').onchange = draw;
  document.getElementById('export').onclick = function () {
    var items = data.items.filter(function (it) { var s = saved[it.id]; return s && seen(s) === it.target && s.verdict; })
      .map(function (it) { var s = saved[it.id]; var o = { exercise_id: it.id, verdict: s.verdict, target: it.target };
        if (s.comment) o.comment = s.comment; return o; });
    var out = { format: 'freelingo-relecture', schema_version: 2, language: data.language,
      exported_at: new Date().toISOString(), content_version: data.content_version, items: items };
    var blob = new Blob([JSON.stringify(out, null, 1)], { type: 'application/json' });
    var a = document.createElement('a'); a.href = URL.createObjectURL(blob);
    a.download = 'relecture-' + new Date().toISOString().slice(0, 10) + '.json';
    document.body.appendChild(a); a.click(); a.remove();
  };
  draw();
})();
</script>
</body>
</html>
"""

INDEX_TEMPLATE = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>Relecture FreeLingo</title>
<style>body { font-family: system-ui, sans-serif; max-width: 40rem; margin: 2rem auto; padding: 0 1rem; font-size: 1.1rem; }</style>
</head>
<body>
<h1>Relecture FreeLingo</h1>
<p>Choisissez le cours à relire :</p>
<ul>
__LINKS__
</ul>
</body>
</html>
"""

if __name__ == "__main__":
    sys.exit(main())
