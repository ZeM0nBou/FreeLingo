<script lang="ts">
  /** Champ de saisie, avec les lettres spéciales du cours si la réponse est dans la langue apprise. */
  import { course } from '../lib/course.svelte';
  import DiacriticKeys from './DiacriticKeys.svelte';

  let {
    value = $bindable(''),
    target = true,
    placeholder = '',
    disabled = false,
    onEnter,
  }: { value?: string; target?: boolean; placeholder?: string; disabled?: boolean; onEnter: () => void } = $props();

  let input: HTMLInputElement | undefined = $state();

  function insert(ch: string) {
    if (!input) return;
    const start = input.selectionStart ?? value.length;
    const end = input.selectionEnd ?? value.length;
    value = value.slice(0, start) + ch + value.slice(end);
    const pos = start + ch.length;
    requestAnimationFrame(() => {
      input?.focus();
      input?.setSelectionRange(pos, pos);
    });
  }
</script>

{#if target && !disabled && (course.keyboard ?? []).length}
  <DiacriticKeys onKey={insert} />
{/if}
<input
  bind:this={input}
  bind:value
  type="text"
  {placeholder}
  {disabled}
  lang={target ? course.language : course.source_language}
  autocomplete="off"
  autocapitalize="off"
  spellcheck="false"
  aria-label="Ta réponse"
  onkeydown={(e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      onEnter();
    }
  }}
/>
