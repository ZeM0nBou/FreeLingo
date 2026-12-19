<script lang="ts">
  /** Affiche un exercice et recueille la réponse. */
  import { course, courseNameLower } from '../lib/course.svelte';
  import type { Exercise, Word } from '../lib/content/types';
  import { shuffle } from '../lib/session';
  import Speak from './Speak.svelte';
  import TextAnswer from './TextAnswer.svelte';

  let {
    exercise,
    words,
    locked,
    onSubmit,
  }: {
    exercise: Exercise;
    words: Word[];
    locked: boolean;
    onSubmit: (answer: string, hintUsed: boolean) => void;
  } = $props();

  let text = $state('');
  let hintUsed = $state(false);
  let showHelp = $state(false);
  let chosen = $state<string | null>(null);

  // remise en ordre : indices des étiquettes posées, dans l'ordre
  const pool = $derived(shuffle((exercise.tokens ?? []).map((t, i) => ({ t, i }))));
  let placed = $state<number[]>([]);

  const helpWords = $derived(
    exercise.word_ids.map((id) => words.find((w) => w.id === id)).filter((w): w is Word => !!w),
  );
  const gapParts = $derived((exercise.prompt ?? '').split('___'));
  const isText = $derived(exercise.type !== 'choix_multiple' && exercise.type !== 'remise_en_ordre');

  function submit(answer: string) {
    if (locked || answer.trim() === '') return;
    onSubmit(answer, hintUsed);
  }

  function orderAnswer() {
    return placed.map((i) => exercise.tokens![i]).join(' ');
  }

  function toggleHelp() {
    showHelp = !showHelp;
    if (showHelp) hintUsed = true;
  }
</script>

<div class="carte exercice">
  <p class="consigne">{exercise.instruction}</p>

  {#if exercise.type === 'phrase_a_trou' || exercise.type === 'choix_multiple'}
    <p class="phrase ro" lang={course.language}>
      {gapParts[0]}<span class="trou">{exercise.type === 'choix_multiple' ? (chosen ?? '…') : text || '…'}</span>{gapParts.slice(1).join('___')}
    </p>
    <!-- la traduction lève l'ambiguïté (« Vreau să ___ » : qui fait l'action ?) -->
    <p class="sens muted">{exercise.translation}</p>
  {:else if exercise.type === 'transformation'}
    <p class="phrase ro" lang={course.language}>{exercise.prompt}<Speak text={exercise.prompt ?? ''} /> <span class="fleche">→</span> …</p>
  {:else if exercise.type === 'traduction_cible_source'}
    <p class="phrase ro" lang={course.language}>{exercise.target}<Speak text={exercise.target} /></p>
  {:else if exercise.type === 'traduction_source_cible'}
    <p class="phrase">{exercise.translation}</p>
  {/if}

  {#if exercise.type === 'choix_multiple'}
    <div class="pile">
      {#each exercise.choices ?? [] as c (c)}
        <button
          type="button"
          class="choix"
          class:choisi={chosen === c}
          lang={course.language}
          disabled={locked}
          onclick={() => {
            chosen = c;
            submit(c);
          }}>{c}</button
        >
      {/each}
    </div>
  {:else if exercise.type === 'remise_en_ordre'}
    <div class="ligne-reponse" aria-label="Ta phrase">
      {#each placed as i, pos (i)}
        <button
          type="button"
          class="etiquette posee"
          lang={course.language}
          disabled={locked}
          onclick={() => (placed = placed.filter((_, p) => p !== pos))}>{exercise.tokens![i]}</button
        >
      {:else}
        <span class="muted">Touche les mots dans le bon ordre.</span>
      {/each}
    </div>
    <div class="ligne">
      {#each pool as { t, i } (i)}
        <button
          type="button"
          class="etiquette"
          lang={course.language}
          disabled={locked || placed.includes(i)}
          onclick={() => (placed = [...placed, i])}>{t}</button
        >
      {/each}
    </div>
    {#if !locked}
      <button
        type="button"
        class="principal verifier"
        disabled={placed.length !== (exercise.tokens ?? []).length}
        onclick={() => submit(orderAnswer())}>Vérifier</button
      >
    {/if}
  {:else if isText}
    <TextAnswer
      bind:value={text}
      target={exercise.type !== 'traduction_cible_source'}
      disabled={locked}
      placeholder={exercise.type === 'traduction_cible_source' ? 'Ta traduction…' : `En ${courseNameLower()}…`}
      onEnter={() => submit(text)}
    />
    {#if !locked}
      <button type="button" class="principal verifier" disabled={text.trim() === ''} onclick={() => submit(text)}
        >Vérifier</button
      >
    {/if}
  {/if}

  {#if helpWords.length && !locked}
    <div class="aide">
      <button type="button" class="discret" aria-expanded={showHelp} onclick={toggleHelp}>
        {showHelp ? 'Cacher l’aide' : 'Aide : traduction des mots'}
      </button>
      {#if showHelp}
        <ul>
          {#each helpWords as w (w.id)}
            <li><span class="ro" lang={course.language}>{w.lemma}</span><Speak text={w.lemma} /> : {w.translations.join(', ')}</li>
          {/each}
        </ul>
        <p class="muted petit">Cette réponse comptera comme aidée.</p>
      {/if}
    </div>
  {/if}
</div>

<style>
  .consigne { font-weight: 600; margin-top: 0; }
  .phrase { font-size: 1.35rem; margin: 12px 0 18px; }
  .trou {
    display: inline-block;
    min-width: 3.5em;
    border-bottom: 3px solid var(--bleu);
    color: var(--bleu);
    text-align: center;
    padding: 0 4px;
  }
  .fleche { color: var(--discret); }
  .sens { margin: -10px 0 18px; font-style: italic; }
  .choix {
    background: var(--bleu-clair);
    color: var(--texte);
    border-color: var(--bord);
    font-size: 1.15rem;
    text-align: left;
  }
  .choix.choisi { border-color: var(--bleu); }
  .ligne-reponse {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    min-height: 64px;
    padding: 6px 0 10px;
    margin-bottom: 10px;
    border-bottom: 2px dashed var(--bord);
    align-items: center;
  }
  .etiquette {
    background: var(--carte);
    color: var(--texte);
    border-color: var(--bord);
    font-size: 1.1rem;
    min-height: 48px;
  }
  .etiquette:disabled { opacity: 0.25; }
  .posee { background: var(--bleu-clair); border-color: var(--bleu); }
  .posee:disabled { opacity: 1; }
  .verifier { margin-top: 14px; }
  .aide { margin-top: 12px; }
  .aide ul { margin: 6px 0; }
  .petit { font-size: 0.9rem; margin: 0; }
</style>
