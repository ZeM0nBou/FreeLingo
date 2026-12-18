<script lang="ts">
  /** Accueil : la liste des règles, avec la maîtrise de chacune. */
  import type { Rule } from '../lib/content/types';
  import type { RuleMastery } from '../lib/progress';
  import { MASTERY_WINDOW } from '../lib/progress';

  let {
    rules,
    mastery,
    exerciseCounts,
    onOpen,
    onPractice,
  }: {
    rules: Rule[];
    mastery: Map<string, RuleMastery>;
    exerciseCounts: Map<string, number>;
    onOpen: (id: string) => void;
    onPractice: (id: string) => void;
  } = $props();

  const known = $derived(new Set(rules.map((r) => r.id)));

  /** Prérequis présents dans le contenu et pas encore acquis (les règles absentes sont ignorées). */
  function missing(rule: Rule): Rule[] {
    return rule.prerequisites
      .filter((id) => known.has(id) && !mastery.get(id)?.acquired)
      .map((id) => rules.find((r) => r.id === id)!);
  }
</script>

<h1 class="titre">Grammaire roumaine</h1>

{#each rules as rule (rule.id)}
  {@const m = mastery.get(rule.id)}
  {@const manque = missing(rule)}
  {@const n = exerciseCounts.get(rule.id) ?? 0}
  <section class="carte regle">
    <p class="ligne entete">
      <span class="badge">{rule.level}</span>
      {#if m?.acquired}<span class="acquise">Acquise</span>{/if}
    </p>
    <h2>{rule.title}</h2>
    {#if manque.length}
      <p class="niveau">Pas encore de ton niveau : il vaut mieux voir d'abord {manque.map((r) => `« ${r.title} »`).join(', ')}.</p>
    {/if}
    {#if m && m.count > 0}
      <div class="jauge" aria-hidden="true"><div style:width="{m.rate * 100}%"></div></div>
      <p class="muted petit">
        {Math.round(m.rate * 100)} % de réussite sur tes {m.count} dernière{m.count > 1 ? 's' : ''} réponse{m.count > 1 ? 's' : ''}
        {#if !m.acquired && m.count < MASTERY_WINDOW}(il en faut {MASTERY_WINDOW} pour juger){/if}
      </p>
    {/if}
    {#if n === 0}
      <p class="muted petit">Exercices en préparation.</p>
    {/if}
    <div class="pile">
      <button type="button" class="principal" onclick={() => onOpen(rule.id)}>
        {m && m.count > 0 ? 'Relire la fiche' : 'Commencer la leçon'}
      </button>
      {#if m && m.count > 0 && n > 0}
        <button type="button" class="secondaire" onclick={() => onPractice(rule.id)}>S'entraîner directement</button>
      {/if}
    </div>
  </section>
{/each}

<style>
  .titre { color: var(--bleu); }
  .entete { margin: 0 0 6px; }
  .acquise { font-size: 0.85rem; font-weight: 700; color: var(--vert); }
  .niveau { background: var(--jaune-clair); border-radius: 10px; padding: 8px 10px; font-size: 0.95rem; }
  .jauge { height: 10px; border-radius: 999px; background: var(--bord); overflow: hidden; margin: 8px 0 4px; }
  .jauge div { height: 100%; background: var(--vert); }
  .petit { font-size: 0.9rem; }
</style>
