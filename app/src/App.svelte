<script lang="ts">
  import { onMount } from 'svelte';
  import Home from './components/Home.svelte';
  import RuleSheet from './components/RuleSheet.svelte';
  import Session from './components/Session.svelte';
  import type { ContentBundle } from './lib/content/types';
  import { loadContent } from './lib/content/load';
  import { speechNotice } from './lib/speech.svelte';
  import { ruleMastery, type RuleMastery } from './lib/progress';
  import { DexieProgressStore, requestPersistentStorage } from './lib/storage/dexieStore';
  import type { AnswerRecord, Profile } from './lib/storage/types';

  type View = { name: 'accueil' } | { name: 'fiche'; ruleId: string } | { name: 'seance'; ruleId: string };

  const store = new DexieProgressStore();
  let content = $state<ContentBundle | null>(null);
  let profile = $state<Profile | null>(null);
  let answers = $state<AnswerRecord[]>([]);
  let error = $state<string | null>(null);
  let view = $state<View>({ name: 'accueil' });
  /** Fiche ouverte par-dessus une séance en cours. */
  let sheetOverlay = $state(false);

  const rules = $derived(content ? [...content.rules].sort((a, b) => a.order - b.order) : []);
  const mastery = $derived(new Map<string, RuleMastery>(rules.map((r) => [r.id, ruleMastery(r.id, answers)])));
  const exerciseCounts = $derived(
    new Map(rules.map((r) => [r.id, content!.exercises.filter((e) => e.rule_id === r.id).length])),
  );
  const currentRule = $derived.by(() => {
    const v = view;
    return v.name === 'accueil' ? null : (rules.find((r) => r.id === v.ruleId) ?? null);
  });

  async function refreshAnswers() {
    if (profile && content) answers = await store.listAnswers(profile.id, content.language);
  }

  onMount(async () => {
    try {
      content = await loadContent();
      profile = await store.ensureProfile('Moi');
      await refreshAnswers();
      void requestPersistentStorage();
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  });

  // Message bref (voix roumaine absente…), masqué au bout de quelques secondes.
  $effect(() => {
    if (!speechNotice.text) return;
    const t = setTimeout(() => (speechNotice.text = ''), 9000);
    return () => clearTimeout(t);
  });

  function go(v: View) {
    view = v;
    sheetOverlay = false;
    window.scrollTo({ top: 0 });
  }
</script>

<svelte:head><title>FreeLingo{currentRule ? ` · ${currentRule.title}` : ''}</title></svelte:head>

{#if error}
  <div class="carte">
    <h1>Oups</h1>
    <p>Le contenu n'a pas pu être chargé.</p>
    <p class="muted">{error}</p>
    <button type="button" class="principal" onclick={() => location.reload()}>Réessayer</button>
  </div>
{:else if !content || !profile}
  <p class="muted chargement">Chargement…</p>
{:else if view.name === 'accueil'}
  <Home
    {rules}
    {mastery}
    {exerciseCounts}
    onOpen={(id) => go({ name: 'fiche', ruleId: id })}
    onPractice={(id) => go({ name: 'seance', ruleId: id })}
  />
  <footer class="muted pied">FreeLingo · contenu {content.content_version}</footer>
{:else if view.name === 'fiche' && currentRule}
  <button type="button" class="discret" onclick={() => go({ name: 'accueil' })}>← Accueil</button>
  <RuleSheet rule={currentRule} glossary={content.glossary} />
  <div class="bas">
    {#if (exerciseCounts.get(currentRule.id) ?? 0) > 0}
      <button type="button" class="principal" onclick={() => go({ name: 'seance', ruleId: currentRule.id })}>Passer aux exercices</button>
    {:else}
      <p class="muted">Les exercices de cette règle arrivent bientôt.</p>
    {/if}
  </div>
  <button type="button" class="secondaire accueil" onclick={() => go({ name: 'accueil' })}>Retour à l'accueil</button>
{:else if view.name === 'seance' && currentRule}
  <div hidden={sheetOverlay}>
    <Session
      rule={currentRule}
      exercises={content.exercises.filter((e) => e.rule_id === currentRule.id)}
      words={content.words}
      language={content.language}
      {store}
      profileId={profile.id}
      onShowRule={() => {
        sheetOverlay = true;
        window.scrollTo({ top: 0 });
      }}
      onExit={() => go({ name: 'accueil' })}
      onAnswered={refreshAnswers}
    />
  </div>
  {#if sheetOverlay}
    <button type="button" class="discret" onclick={() => (sheetOverlay = false)}>← Retour à l'exercice</button>
    <RuleSheet rule={currentRule} glossary={content.glossary} />
    <div class="bas">
      <button type="button" class="principal" onclick={() => (sheetOverlay = false)}>Retour à l'exercice</button>
    </div>
  {/if}
{/if}

{#if speechNotice.text}
  <div class="avis" role="status">
    <span>{speechNotice.text}</span>
    <button type="button" class="discret" aria-label="Fermer" onclick={() => (speechNotice.text = '')}>✕</button>
  </div>
{/if}

<style>
  .accueil { width: 100%; margin-top: 10px; }
  .avis {
    position: fixed;
    left: 12px;
    right: 12px;
    bottom: calc(12px + env(safe-area-inset-bottom));
    max-width: 616px;
    margin: 0 auto;
    display: flex;
    gap: 8px;
    align-items: center;
    background: var(--texte);
    color: var(--fond);
    border-radius: 12px;
    padding: 10px 12px;
    font-size: 0.95rem;
    z-index: 10;
  }
  .avis .discret { color: var(--fond); }
  .chargement { text-align: center; margin-top: 40vh; }
  .pied { text-align: center; font-size: 0.8rem; margin-top: 24px; }
  .bas {
    position: sticky;
    bottom: 0;
    padding: 12px 0 calc(12px + env(safe-area-inset-bottom));
    background: linear-gradient(transparent, var(--fond) 30%);
  }
</style>
