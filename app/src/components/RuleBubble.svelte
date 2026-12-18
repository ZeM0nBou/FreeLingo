<script lang="ts">
  /** Pastille d'une règle : taille = nombre de réponses données, couleur = réussite récente (rouge → vert). */
  import { bubbleColor, bubbleSize } from '../lib/stats';

  let { total, rate }: { total: number; rate: number } = $props();

  const size = $derived(bubbleSize(total));
  const label = $derived(
    total === 0
      ? 'Pas encore commencée'
      : `${total} réponse${total > 1 ? 's' : ''}, ${Math.round(rate * 100)} % de réussite récente`,
  );
</script>

<span class="zone" role="img" aria-label={label} title={label}>
  <span
    class="pastille"
    class:vide={total === 0}
    style:width="{size}px"
    style:height="{size}px"
    style:background={total === 0 ? 'transparent' : bubbleColor(rate)}
  >
    {#if total > 0 && size >= 26}{total}{/if}
  </span>
</span>

<style>
  .zone { display: inline-flex; align-items: center; justify-content: center; width: 56px; height: 56px; flex: none; }
  .pastille {
    display: inline-flex; align-items: center; justify-content: center; border-radius: 50%;
    color: #fff; font-weight: 800; font-size: 0.8rem; text-shadow: 0 1px 1px rgb(0 0 0 / 0.35);
  }
  .vide { border: 2px dashed var(--bord); }
</style>
