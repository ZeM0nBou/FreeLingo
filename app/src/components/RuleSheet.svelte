<script lang="ts">
  /** Fiche d'une règle : explication, tableau, exceptions, erreurs, exemples, prononciation, glossaire. */
  import { course } from '../lib/course.svelte';
  import type { GlossaryEntry, Rule } from '../lib/content/types';
  import { inline, renderMarkdown } from '../lib/markdown';
  import Speak from './Speak.svelte';

  let { rule, glossary }: { rule: Rule; glossary: GlossaryEntry[] } = $props();

  const terms = $derived(
    (rule.glossary_terms ?? []).map((id) => glossary.find((g) => g.id === id)).filter((g): g is GlossaryEntry => !!g),
  );
</script>

<article class="fiche">
  <p class="ligne"><span class="badge">{rule.level}</span>
    {#if rule.review_status !== 'valide'}<span class="muted petit">Fiche en cours de relecture</span>{/if}
  </p>
  <h1>{rule.title}</h1>

  <div class="carte">{@html renderMarkdown(rule.explanation)}</div>

  {#if terms.length}
    <div class="carte">
      <h3>Les mots techniques, simplement</h3>
      {#each terms as g (g.id)}
        <details>
          <summary>{g.term}</summary>
          <p>{g.simple}</p>
          {#if g.example}<p class="muted">{@html inline(g.example)}</p>{/if}
        </details>
      {/each}
    </div>
  {/if}

  {#each [rule.forms_table, ...(rule.more_tables ?? [])] as table, t (t)}
    <div class="carte">
      {#if table.caption}<h3>{table.caption}</h3>{/if}
      <div class="tableau">
        <table>
          <thead><tr>{#each table.headers as h, i (i)}<th>{h}</th>{/each}</tr></thead>
          <tbody>
            {#each table.rows as row, r (r)}
              <tr>
                {#each row as cell, c (c)}
                  {#if table.target_columns?.includes(c)}
                    <td lang={course.language} class:nowrap={cell.length <= 24}>{@html inline(cell)}<Speak text={cell} compact /></td>
                  {:else}
                    <td>{@html inline(cell)}</td>
                  {/if}
                {/each}
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </div>
  {/each}

  <div class="carte">
    <h3>Exemples</h3>
    <ul class="exemples">
      {#each rule.examples as ex, i (i)}
        <li>
          <span class="ro" lang={course.language}>{ex.target}</span><Speak text={ex.target} /><br />
          <span class="muted">{ex.translation}</span>
          {#if ex.note}<br /><span class="petit">{@html inline(ex.note)}</span>{/if}
        </li>
      {/each}
    </ul>
  </div>

  {#if rule.exceptions.length}
    <div class="carte">
      <h3>À retenir aussi</h3>
      <ul>{#each rule.exceptions as e, i (i)}<li>{@html inline(e)}</li>{/each}</ul>
    </div>
  {/if}

  {#if rule.typical_errors.length}
    <div class="carte">
      <h3>Erreurs fréquentes</h3>
      <ul class="erreurs">
        {#each rule.typical_errors as e, i (i)}
          <li>
            <span class="barre" lang={course.language}>{e.wrong}</span> → <span class="ro" lang={course.language}>{e.right}</span><Speak text={e.right} /><br />
            <span class="petit">{@html inline(e.why)}</span>
          </li>
        {/each}
      </ul>
    </div>
  {/if}

  {#if rule.pronunciation?.length}
    <div class="carte">
      <h3>Prononciation</h3>
      <div class="tableau">
        <table>
          <thead><tr><th>Lettre</th><th>Se dit comme…</th><th>API</th><th>Exemple</th></tr></thead>
          <tbody>
            {#each rule.pronunciation as p, i (i)}
              <tr>
                <td class="ro" lang={course.language}>{p.grapheme}</td>
                <td>{@html inline(p.simple)}</td>
                <td class="api">[{p.ipa}]</td>
                <td lang={course.language}>{@html inline(p.example)}<Speak text={p.example} compact /></td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </div>
  {/if}
</article>

<style>
  .petit { font-size: 0.9rem; }
  /* mot court et icône sur la même ligne ; les cellules longues passent à la ligne */
  .nowrap { white-space: nowrap; }
  .exemples li, .erreurs li { margin-bottom: 10px; }
  .barre { border: 2px solid var(--rouge); border-radius: 6px; padding: 0 4px; }
  .api { font-family: 'Noto Sans', 'DejaVu Sans', sans-serif; white-space: nowrap; }
  details { border-bottom: 1px solid var(--bord); padding: 8px 0; }
  summary { cursor: pointer; font-weight: 600; color: var(--bleu); min-height: 32px; }
  :global(.fiche ul) { padding-left: 1.2em; }
</style>
