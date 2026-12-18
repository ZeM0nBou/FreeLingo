<script lang="ts">
  /**
   * Les 3 dernières séances d'une règle (blocs de 8 réponses) : chaque barre se remplit avec les réponses
   * et prend la couleur de sa réussite : du rouge au jaune sous 80 %, vert à partir de 80 %.
   */
  import { sessionHue, type RuleMastery } from '../lib/progress';

  let { m }: { m: RuleMastery } = $props();

  const pct = (b: { count: number; correct: number }) => Math.round((b.correct / b.count) * 100);
  const label = (b: { count: number; correct: number }) =>
    b.count === 0 ? 'séance pas encore faite' : `${b.correct} sur ${b.count} justes (${pct(b)} %)`;
</script>

<div class="seances" role="img" aria-label={`3 dernières séances : ${m.sessions.map(label).join(' ; ')}`}>
  {#each m.sessions as b, i (i)}
    <div class="seance" title={label(b)}>
      <div class="barre">
        {#if b.count > 0}
          <div style:width="{(b.count / 8) * 100}%" style:background="hsl({sessionHue(b.correct / b.count)} 65% 42%)"></div>
        {/if}
      </div>
      <span class="pct">{b.count > 0 ? `${pct(b)} %` : ''}</span>
    </div>
  {/each}
</div>

<style>
  .seances { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin: 10px 0 4px; }
  .barre { height: 12px; border-radius: 999px; background: var(--bord); overflow: hidden; }
  .barre div { height: 100%; border-radius: 999px; }
  .pct { display: block; text-align: center; font-size: 0.8rem; color: var(--muted, #667); min-height: 1em; margin-top: 2px; }
</style>
