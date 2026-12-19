<script lang="ts">
  /** Une séance courte : quelques exercices (nouveautés et révisions), puis un bilan. */
  import type { Rule, Word } from '../lib/content/types';
  import { grade, type GradeResult } from '../lib/grading/grade';
  import type { SessionItem } from '../lib/session';
  import { newId } from '../lib/storage/dexieStore';
  import type { ProgressStore } from '../lib/storage/types';
  import ExerciseView from './ExerciseView.svelte';
  import Feedback from './Feedback.svelte';
  import { saveSettings, settings } from '../lib/settings.svelte';
  import { speechSupported } from '../lib/speech.svelte';

  const canSpeak = speechSupported();

  let {
    build,
    rules,
    singleRule,
    emptyMessage = "Pas encore d'exercice validé pour cette leçon.",
    words,
    language,
    store,
    profileId,
    onShowRule,
    onExit,
    onAnswered,
  }: {
    /** Compose la séance (appelé au début et à chaque « Encore une »). */
    build: () => SessionItem[];
    rules: ReadonlyMap<string, Rule>;
    /** Séance consacrée à une seule règle (sinon : révisions mêlant plusieurs règles). */
    singleRule?: Rule;
    emptyMessage?: string;
    words: Word[];
    language: string;
    store: ProgressStore;
    profileId: string;
    onShowRule: (ruleId: string) => void;
    onExit: () => void;
    onAnswered: () => void;
  } = $props();

  let queue = $state<SessionItem[]>([]);
  let index = $state(0);
  let result = $state<GradeResult | null>(null);
  let answerId = $state<string | null>(null);
  let overridden = $state(false);
  let flagged = $state(false);
  let lastAnswer = $state('');
  let startedAt = $state(Date.now());
  let score = $state({ correct: 0, total: 0 });
  let saveError = $state(false);
  let done = $state(false);
  /** Numéro de séance : change à chaque « Encore une », pour redessiner l'exercice. */
  let round = $state(0);

  function start() {
    round += 1;
    queue = build();
    index = 0;
    score = { correct: 0, total: 0 };
    done = false;
    resetExercise();
  }

  function resetExercise() {
    result = null;
    answerId = null;
    overridden = false;
    flagged = false;
    startedAt = Date.now();
  }

  start();

  const item = $derived(queue[index]);
  const current = $derived(item?.exercise);
  const currentRule = $derived(current ? rules.get(current.rule_id) : undefined);

  async function submit(answer: string, hintUsed: boolean) {
    const ex = current;
    const r = grade(ex, answer);
    result = r;
    lastAnswer = answer;
    score = { correct: score.correct + (r.correct ? 1 : 0), total: score.total + 1 };
    const id = newId();
    answerId = id;
    try {
      await store.recordAnswer({
        id,
        profile_id: profileId,
        language,
        date: new Date().toISOString(),
        exercise_id: ex.id,
        rule_id: ex.rule_id,
        answer,
        correct: r.correct,
        error_type: r.errorType,
        diacritics_warning: r.diacriticsWarning,
        hint_used: hintUsed,
        ...(item.reviewOf ? { review_of: item.reviewOf } : {}),
        duration_ms: Date.now() - startedAt,
      });
      onAnswered();
    } catch {
      saveError = true;
    }
  }

  async function override() {
    if (!answerId) return;
    overridden = true;
    score = { ...score, correct: score.correct + 1 };
    await store.overrideAnswer(answerId);
    onAnswered();
  }

  async function flag(comment: string) {
    flagged = true;
    await store.addFlag({
      id: newId(),
      profile_id: profileId,
      language,
      date: new Date().toISOString(),
      exercise_id: current.id,
      kind: 'signalement',
      answer: lastAnswer,
      ...(comment ? { comment } : {}),
    });
  }

  function next() {
    if (index + 1 >= queue.length) {
      done = true;
      return;
    }
    index += 1;
    resetExercise();
    window.scrollTo({ top: 0 });
  }
</script>

<header class="barre">
  <button type="button" class="discret" onclick={onExit} aria-label="Quitter la séance">✕</button>
  <div class="progression" role="progressbar" aria-valuemin={0} aria-valuemax={queue.length} aria-valuenow={index + (result ? 1 : 0)}>
    <div style:width="{((index + (result || done ? 1 : 0)) / Math.max(queue.length, 1)) * 100}%"></div>
  </div>
  {#if canSpeak}
    <button
      type="button"
      class="discret"
      aria-pressed={settings.autoSpeak}
      aria-label={settings.autoSpeak ? 'Lecture automatique activée' : 'Lecture automatique coupée'}
      title="Lire la phrase après chaque exercice"
      onclick={() => {
        settings.autoSpeak = !settings.autoSpeak;
        saveSettings();
      }}>{settings.autoSpeak ? '🔊' : '🔇'}</button
    >
  {/if}
  {#if current}
    <button type="button" class="discret" onclick={() => onShowRule(current.rule_id)}>Fiche</button>
  {/if}
</header>

{#if saveError}
  <p class="carte alerte">La réponse n'a pas pu être enregistrée sur cet appareil. La séance continue, mais pense à vérifier l'espace disponible.</p>
{/if}

{#if queue.length === 0}
  <div class="carte">
    <p>{emptyMessage}</p>
    <button type="button" class="principal" onclick={onExit}>Retour</button>
  </div>
{:else if done}
  <div class="carte bilan">
    <h2>Séance terminée</h2>
    <p class="score">{score.correct} / {score.total}</p>
    <p>
      {#if score.correct === score.total}Parfait, rien à redire !
      {:else if score.correct / score.total >= 0.8}Très bien, continue comme ça.
      {:else if score.correct / score.total >= 0.5}C'est en bonne voie. Relire la fiche peut aider.
      {:else}Pas de souci : relis la fiche et refais une séance.{/if}
    </p>
    <div class="pile">
      <button type="button" class="principal" onclick={start}>Encore une</button>
      {#if singleRule}
        <button type="button" class="secondaire" onclick={() => onShowRule(singleRule.id)}>Revoir la fiche « {singleRule.title} »</button>
      {/if}
      <button type="button" class="secondaire" onclick={onExit}>Retour à l'accueil</button>
    </div>
  </div>
{:else if current}
  <p class="muted compteur">
    {[`Exercice ${index + 1} sur ${queue.length}`, item.reviewOf ? 'révision' : '', !singleRule ? (currentRule?.title ?? '') : '']
      .filter(Boolean)
      .join(' · ')}
  </p>
  {#key `${round}:${index}`}
    <ExerciseView exercise={current} {words} locked={result !== null} onSubmit={submit} />
  {/key}
  {#if result}
    <Feedback
      exercise={current}
      {result}
      {overridden}
      {flagged}
      last={index + 1 >= queue.length}
      onNext={next}
      onOverride={override}
      onFlag={flag}
      onShowRule={() => onShowRule(current.rule_id)}
    />
  {/if}
{/if}

<style>
  .barre { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; }
  .progression { flex: 1; height: 12px; border-radius: 999px; background: var(--bord); overflow: hidden; }
  .progression div { height: 100%; background: var(--vert); transition: width 0.3s; }
  .compteur { margin: 0 0 8px; font-size: 0.9rem; }
  .bilan { text-align: center; }
  .score { font-size: 2.5rem; font-weight: 800; color: var(--bleu); margin: 8px 0; }
  .alerte { background: var(--rouge-clair); border-color: var(--rouge); }
</style>
