<script lang="ts">
  /**
   * Progression d'une règle : d'abord le nombre d'exercices faits (3 séances), puis la réussite
   * sur les 2 dernières séances, avec un repère à 80 %.
   */
  import { MASTERY_MIN_ANSWERS, MASTERY_SESSIONS, MASTERY_THRESHOLD, MASTERY_WINDOW, type RuleMastery } from '../lib/progress';

  let { m }: { m: RuleMastery } = $props();

  const SEANCES = MASTERY_SESSIONS;
  const parSeance = MASTERY_MIN_ANSWERS / SEANCES;
  const done = $derived(Math.min(m.total, MASTERY_MIN_ANSWERS));
  const pct = (x: number) => `${Math.round(x * 100)} %`;
</script>

<div class="bloc">
  <p class="libelle">
    <span>Exercices faits</span>
    <span>{m.total >= MASTERY_MIN_ANSWERS ? `${m.total} ✓` : `${m.total} / ${MASTERY_MIN_ANSWERS}`}</span>
  </p>
  <div class="segments" aria-hidden="true">
    {#each Array.from({ length: SEANCES }) as _, i}
      <div class="segment"><div style:width="{Math.max(0, Math.min(1, (done - i * parSeance) / parSeance)) * 100}%"></div></div>
    {/each}
  </div>

  <p class="libelle">
    <span>Réussite sur tes {m.count} dernière{m.count > 1 ? 's' : ''} réponse{m.count > 1 ? 's' : ''}</span>
    <span class:ok={m.rate >= MASTERY_THRESHOLD}>{pct(m.rate)}</span>
  </p>
  <div class="jauge" aria-hidden="true">
    <div class="rempli" class:ok={m.rate >= MASTERY_THRESHOLD} style:width="{m.rate * 100}%"></div>
    <div class="repere" style:left="{MASTERY_THRESHOLD * 100}%"></div>
  </div>
  {#if !m.acquired}
    <p class="muted petit">
      {#if m.total < MASTERY_MIN_ANSWERS}
        Pour acquérir la règle : {MASTERY_MIN_ANSWERS} exercices ({SEANCES} séances), puis au moins {pct(MASTERY_THRESHOLD)} de
        réussite sur les 2 dernières séances (le trait sur la barre).
      {:else if m.rate >= MASTERY_THRESHOLD}
        Encore quelques réponses sans l'aide pour acquérir la règle.
      {:else}
        Il faut au moins {pct(MASTERY_THRESHOLD)} sur les 2 dernières séances (le trait sur la barre).
      {/if}
    </p>
  {/if}
</div>

<style>
  .bloc { margin: 8px 0 4px; }
  .libelle { display: flex; justify-content: space-between; gap: 8px; font-size: 0.9rem; margin: 6px 0 3px; }
  .segments { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; gap: 4px; }
  .segment { height: 8px; border-radius: 999px; background: var(--bord); overflow: hidden; }
  .segment div { height: 100%; background: var(--bleu); }
  .jauge { position: relative; height: 10px; border-radius: 999px; background: var(--bord); }
  .rempli { height: 100%; border-radius: 999px; background: #d98b2b; }
  .rempli.ok { background: var(--vert); }
  .repere { position: absolute; top: -3px; bottom: -3px; width: 2px; background: var(--texte, #222); }
  span.ok { color: var(--vert); font-weight: 700; }
  .petit { font-size: 0.85rem; margin: 4px 0 0; }
</style>
