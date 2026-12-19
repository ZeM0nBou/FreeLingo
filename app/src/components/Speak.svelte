<script lang="ts">
  /** Petit bouton « écouter » pour un texte dans la langue apprise. Caché si l'appareil ne sait pas lire. */
  import { speak, speechSupported } from '../lib/speech.svelte';

  let { text, label = 'Écouter', compact = false }: { text: string; label?: string; compact?: boolean } = $props();
  const supported = speechSupported();
</script>

{#if supported}
  <button type="button" class="ecouter" class:compact aria-label="{label} : {text}" title={label} onclick={(e) => { e.stopPropagation(); speak(text); }}>🔊</button>
{/if}

<style>
  .ecouter {
    min-height: 36px;
    min-width: 36px;
    padding: 0 6px;
    margin-left: 4px;
    border: none;
    background: var(--bleu-clair);
    border-radius: 999px;
    font-size: 1rem;
    line-height: 1;
    vertical-align: middle;
  }
  /* dans les tableaux : petite icône collée au mot */
  .compact {
    min-height: 28px;
    min-width: 28px;
    padding: 0 2px;
    margin-left: 2px;
    background: none;
    font-size: 0.85rem;
  }
</style>
