<script lang="ts">
  /** Retour après une réponse : bravo, avertissement ou erreur expliquée. */
  import { course } from '../lib/course.svelte';
  import type { Exercise } from '../lib/content/types';
  import type { GradeResult } from '../lib/grading/grade';
  import Speak from './Speak.svelte';
  import { speak } from '../lib/speech.svelte';
  import { settings } from '../lib/settings.svelte';

  let {
    exercise,
    result,
    overridden,
    flagged,
    onNext,
    onOverride,
    onFlag,
    onShowRule,
    last,
  }: {
    exercise: Exercise;
    result: GradeResult;
    overridden: boolean;
    flagged: boolean;
    onNext: () => void;
    onOverride: () => void;
    onFlag: (comment: string) => void;
    onShowRule: () => void;
    last: boolean;
  } = $props();

  const ERROR_LABELS: Record<string, string> = {
    diacritiques: 'Les signes sur les lettres (ă, â, î, ș, ț) ne sont pas les bons.',
    ordre_des_mots: 'Les mots sont bons, mais pas dans le bon ordre.',
  };

  let flagOpen = $state(false);
  let comment = $state('');
  const ok = $derived(result.correct || overridden);

  // La phrase correcte est lue dès que la correction s'affiche (réglable dans la séance).
  $effect(() => {
    if (settings.autoSpeak) speak(exercise.target, undefined, { auto: true });
  });

  // Sur ordinateur : « Entrée » passe à l'exercice suivant.
  let nextButton: HTMLButtonElement | undefined = $state();
  $effect(() => {
    nextButton?.focus({ preventScroll: true });
  });
  function onKeydown(e: KeyboardEvent) {
    if (e.key !== 'Enter' || e.repeat) return;
    const t = e.target as HTMLElement | null;
    // Laisser faire les champs et les boutons (un bouton réagit déjà à « Entrée »).
    if (t && (t.tagName === 'TEXTAREA' || t.tagName === 'INPUT' || t.tagName === 'BUTTON')) return;
    e.preventDefault();
    onNext();
  }
  // Réponse de référence à afficher : la phrase complète pour les exercices à trou ou à choix
  const fullSentence = $derived(
    exercise.type === 'traduction_cible_source' ? exercise.translation : exercise.target,
  );
</script>

<svelte:window onkeydown={onKeydown} />

<div class="retour carte" class:juste={ok} class:faux={!ok} role="status" aria-live="polite">
  {#if overridden}
    <p class="titre">C'est noté : ta réponse compte comme juste.</p>
    <p class="muted">L'exercice est ajouté à la liste des contestations, pour être revu.</p>
  {:else if result.correct && result.diacriticsWarning}
    <p class="titre">Accepté, mais attention aux signes !</p>
    <p>On écrit : <span class="ro" lang={course.language}>{result.expected}</span></p>
  {:else if result.correct}
    <p class="titre">Bravo !</p>
    {#if exercise.type === 'traduction_cible_source' && fullSentence !== result.expected}
      <p>{fullSentence}</p>
    {/if}
  {:else}
    <p class="titre">Pas tout à fait.</p>
    <p class="diff">
      <span class="etiq">Ta réponse :</span>
      {#each result.diff.answer as tok, i (i)}<span class:mauvais={!tok.ok}>{tok.text}</span>{' '}{/each}
    </p>
    <p class="diff">
      <span class="etiq">Attendu :</span>
      {#each result.diff.expected as tok, i (i)}<span class:manquant={!tok.ok}>{tok.text}</span>{' '}{/each}
    </p>
    {#if ERROR_LABELS[result.errorType]}
      <p>{ERROR_LABELS[result.errorType]}</p>
    {/if}
  {/if}

  {#if !ok || result.diacriticsWarning}
    <p class="pourquoi">{exercise.explanation}</p>
    <button type="button" class="lien" onclick={onShowRule}>Revoir la fiche</button>
  {/if}

  <p class="ecoute"><span class="ro" lang={course.language}>{exercise.target}</span><Speak text={exercise.target} label="Écouter la phrase" /></p>

  <button type="button" class="principal suivant" bind:this={nextButton} onclick={onNext}>{last ? 'Voir le bilan' : 'Continuer'}</button>

  <div class="ligne actions">
    {#if !ok}
      <button type="button" class="discret" onclick={onOverride}>Ma réponse était correcte</button>
    {/if}
    {#if flagged}
      <span class="muted">Signalement enregistré, merci.</span>
    {:else}
      <button type="button" class="discret" aria-expanded={flagOpen} onclick={() => (flagOpen = !flagOpen)}>Signaler</button>
    {/if}
  </div>
  {#if flagOpen && !flagged}
    <div class="pile">
      <textarea bind:value={comment} rows="2" placeholder="Qu'est-ce qui ne va pas ? (facultatif)"></textarea>
      <button
        type="button"
        class="secondaire"
        onclick={() => {
          onFlag(comment.trim());
          flagOpen = false;
        }}>Envoyer le signalement</button
      >
    </div>
  {/if}
</div>

<style>
  .retour { border-width: 2px; }
  .juste { background: var(--vert-clair); border-color: var(--vert); }
  .faux { background: var(--rouge-clair); border-color: var(--rouge); }
  .titre { font-size: 1.25rem; font-weight: 700; margin-top: 0; }
  .juste .titre { color: var(--vert); }
  .faux .titre { color: var(--rouge); }
  .diff { font-size: 1.15rem; margin: 6px 0; }
  .etiq { display: block; font-size: 0.85rem; color: var(--discret); }
  .mauvais { border: 2px solid var(--rouge); border-radius: 6px; padding: 0 4px; }
  .manquant { background: var(--vert); color: #fff; border-radius: 4px; padding: 0 4px; font-weight: 700; }
  @media (prefers-color-scheme: dark) { .manquant { color: #10141c; } }
  .pourquoi { margin-bottom: 4px; }
  .suivant { margin-top: 16px; }
  .ecoute { margin: 12px 0 0; }
  .actions { justify-content: center; margin-top: 6px; }
</style>
