<script lang="ts">
  /** Lettres spéciales du cours (roumain : ă â î ș ț) au-dessus du champ de saisie. */
  import { course } from '../lib/course.svelte';

  let { onKey }: { onKey: (ch: string) => void } = $props();
  const keys = $derived(course.keyboard ?? []);
  let upper = $state(false);
</script>

<div class="touches" role="group" aria-label={`Lettres spéciales (${course.name})`}>
  {#each keys as k (k)}
    {@const ch = upper ? k.toUpperCase() : k}
    <!-- mousedown empêché : le champ garde le focus et la position du curseur -->
    <button type="button" class="touche" onmousedown={(e) => e.preventDefault()} onclick={() => onKey(ch)}>{ch}</button>
  {/each}
  <button
    type="button"
    class="touche maj"
    aria-pressed={upper}
    title="Majuscules"
    onmousedown={(e) => e.preventDefault()}
    onclick={() => (upper = !upper)}>⇧</button
  >
</div>

<style>
  .touches { display: flex; gap: 6px; margin-bottom: 8px; }
  .touche {
    flex: 1;
    min-height: 48px;
    padding: 0;
    font-size: 1.3rem;
    background: var(--jaune-clair);
    color: var(--texte);
    border: 2px solid var(--jaune);
  }
  .maj { flex: 0.8; font-size: 1.1rem; }
  .maj[aria-pressed='true'] { background: var(--jaune); color: #2b2100; }
</style>
