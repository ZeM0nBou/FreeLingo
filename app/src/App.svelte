<script lang="ts">
  import { onMount } from 'svelte';
  import Backup from './components/Backup.svelte';
  import Home from './components/Home.svelte';
  import Profiles from './components/Profiles.svelte';
  import RuleSheet from './components/RuleSheet.svelte';
  import Session from './components/Session.svelte';
  import Stats from './components/Stats.svelte';
  import type { ContentBundle, Rule } from './lib/content/types';
  import { loadContent } from './lib/content/load';
  import { downloadExport, needsExportReminder } from './lib/backup';
  import { buildReviewSession, buildRuleSession } from './lib/session';
  import { speechNotice } from './lib/speech.svelte';
  import { applyUpdate, install, promptInstall, pwa, startPwa } from './lib/pwa.svelte';
  import { ruleMastery, type RuleMastery } from './lib/progress';
  import { dueCards } from './lib/srs/srs';
  import { sortLessons } from './lib/lessons';
  import { lastSeenMap, levelStats, ruleStats, type RuleStats } from './lib/stats';
  import { DexieProgressStore, requestPersistentStorage } from './lib/storage/dexieStore';
  import type { AnswerRecord, Profile, ProgressExport, StoredCard } from './lib/storage/types';

  type View =
    | { name: 'accueil' }
    | { name: 'fiche'; ruleId: string }
    | { name: 'seance'; ruleId: string }
    | { name: 'revisions' }
    | { name: 'stats' }
    | { name: 'profils' }
    | { name: 'sauvegarde' };

  /** Profil choisi sur cet appareil (simple préférence d'affichage, pas une donnée de progression). */
  const CURRENT_PROFILE_KEY = 'freelingo-profil';

  const store = new DexieProgressStore();
  let content = $state<ContentBundle | null>(null);
  let profiles = $state<Profile[]>([]);
  let profile = $state<Profile | null>(null);
  let answers = $state<AnswerRecord[]>([]);
  let cards = $state<StoredCard[]>([]);
  let error = $state<string | null>(null);
  let view = $state<View>({ name: 'accueil' });
  /** Fiche ouverte par-dessus une séance en cours. */
  let sheetOverlay = $state<string | null>(null);
  /** Heure de référence pour les révisions, rafraîchie à chaque changement d'écran. */
  let now = $state(new Date());

  const rules = $derived(content ? sortLessons(content.rules) : []);
  const rulesById = $derived(new Map<string, Rule>(rules.map((r) => [r.id, r])));
  const mastery = $derived(new Map<string, RuleMastery>(rules.map((r) => [r.id, ruleMastery(r.id, answers)])));
  const stats = $derived(new Map<string, RuleStats>(rules.map((r) => [r.id, ruleStats(r, answers, cards, now)])));
  const exerciseCounts = $derived(
    new Map(rules.map((r) => [r.id, content!.exercises.filter((e) => e.rule_id === r.id).length])),
  );
  /** Révisions servables : cartes dues d'une règle encore au programme. */
  const due = $derived(dueCards(cards, now).filter((c) => (exerciseCounts.get(c.rule_id) ?? 0) > 0));
  const currentRule = $derived.by(() => {
    const v = view;
    return v.name === 'fiche' || v.name === 'seance' ? (rulesById.get(v.ruleId) ?? null) : null;
  });

  async function refreshProgress() {
    if (!profile || !content) return;
    [answers, cards] = await Promise.all([
      store.listAnswers(profile.id, content.language),
      store.listCards(profile.id, content.language),
    ]);
  }

  async function loadProfiles(preferredId?: string | null) {
    profiles = await store.listProfiles();
    if (!profiles.length) profiles = [await store.ensureProfile('Moi')];
    profile = profiles.find((p) => p.id === preferredId) ?? profiles[0];
    localStorage.setItem(CURRENT_PROFILE_KEY, profile.id);
    await refreshProgress();
  }

  onMount(async () => {
    try {
      content = await loadContent();
      await loadProfiles(localStorage.getItem(CURRENT_PROFILE_KEY));
      void requestPersistentStorage();
      startPwa();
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
    now = new Date();
    sheetOverlay = null;
    window.scrollTo({ top: 0 });
  }

  function buildFor(ruleId: string) {
    return () => {
      const t = new Date();
      const own = content!.exercises.filter((e) => e.rule_id === ruleId);
      const seen = new Set(answers.map((a) => a.exercise_id));
      return buildRuleSession(
        own,
        dueCards(cards, t).filter((c) => c.rule_id === ruleId),
        seen,
        lastSeenMap(answers),
      );
    };
  }

  function buildReviews() {
    const t = new Date();
    const live = new Set(rules.filter((r) => (exerciseCounts.get(r.id) ?? 0) > 0).map((r) => r.id));
    return buildReviewSession(
      content!.exercises,
      dueCards(cards, t).filter((c) => live.has(c.rule_id)),
      lastSeenMap(answers),
    );
  }

  async function exportProgress() {
    const data = await store.exportAll({ content_version: content?.content_version });
    // le fichier porte lui-même la date de cette sauvegarde
    data.profiles = data.profiles.map((p) => ({ ...p, last_export_at: data.exported_at }));
    downloadExport(data);
    await store.markExported(
      data.profiles.map((p) => p.id),
      data.exported_at,
    );
    await loadProfiles(profile?.id);
  }

  async function importProgress(data: ProgressExport) {
    const summary = await store.importAll(data);
    await loadProfiles(profile?.id);
    return summary;
  }

  function showSheet(ruleId: string) {
    sheetOverlay = ruleId;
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
  {#if pwa.updateReady}
    <p class="bandeau">
      Une nouvelle version de l'appli (ou de nouveaux exercices) est prête.
      <button type="button" class="principal petit-bouton" onclick={applyUpdate}>Mettre à jour</button>
    </p>
  {/if}
  {#if install.available}
    <p class="bandeau">
      Installe FreeLingo sur ton écran d'accueil pour l'ouvrir comme une appli, même sans réseau.
      <button type="button" class="secondaire petit-bouton" onclick={promptInstall}>Installer</button>
    </p>
  {/if}
  <Home
    {rules}
    {mastery}
    {exerciseCounts}
    {stats}
    profileName={profile.name}
    dueTotal={due.length}
    showReminder={needsExportReminder(profile, answers, now)}
    onOpen={(id) => go({ name: 'fiche', ruleId: id })}
    onPractice={(id) => go({ name: 'seance', ruleId: id })}
    onReview={() => go({ name: 'revisions' })}
    onStats={() => go({ name: 'stats' })}
    onProfiles={() => go({ name: 'profils' })}
    onBackup={() => go({ name: 'sauvegarde' })}
  />
  <footer class="muted pied">FreeLingo · contenu {content.content_version}</footer>
{:else if view.name === 'fiche' && currentRule}
  <button type="button" class="discret" onclick={() => go({ name: 'accueil' })}>← Accueil</button>
  <RuleSheet rule={currentRule} glossary={content.glossary} />
  <div class="bas">
    {#if (exerciseCounts.get(currentRule.id) ?? 0) > 0}
      <button type="button" class="principal" onclick={() => go({ name: 'seance', ruleId: currentRule.id })}>Passer aux exercices</button>
    {:else}
      <p class="muted">Les exercices de cette leçon arrivent bientôt.</p>
    {/if}
  </div>
  <button type="button" class="secondaire accueil" onclick={() => go({ name: 'accueil' })}>Retour à l'accueil</button>
{:else if (view.name === 'seance' && currentRule) || view.name === 'revisions'}
  {#key `${view.name}:${currentRule?.id ?? ''}:${profile.id}`}
    <div hidden={sheetOverlay !== null}>
      <Session
        build={currentRule ? buildFor(currentRule.id) : buildReviews}
        rules={rulesById}
        singleRule={currentRule ?? undefined}
        emptyMessage={currentRule ? "Pas encore d'exercice validé pour cette leçon." : "Rien à réviser pour l'instant : reviens plus tard !"}
        words={content.words}
        language={content.language}
        {store}
        profileId={profile.id}
        onShowRule={showSheet}
        onExit={() => go({ name: 'accueil' })}
        onAnswered={refreshProgress}
      />
    </div>
  {/key}
  {#if sheetOverlay}
    {@const overlayRule = rulesById.get(sheetOverlay)}
    <button type="button" class="discret" onclick={() => (sheetOverlay = null)}>← Retour à l'exercice</button>
    {#if overlayRule}<RuleSheet rule={overlayRule} glossary={content.glossary} />{/if}
    <div class="bas">
      <button type="button" class="principal" onclick={() => (sheetOverlay = null)}>Retour à l'exercice</button>
    </div>
  {/if}
{:else if view.name === 'stats'}
  <Stats
    levels={levelStats(rules, mastery)}
    rules={rules.map((r) => stats.get(r.id)!)}
    dueTotal={due.length}
    onBack={() => go({ name: 'accueil' })}
  />
{:else if view.name === 'profils'}
  <Profiles
    {profiles}
    currentId={profile.id}
    onSelect={async (id) => {
      await loadProfiles(id);
      go({ name: 'accueil' });
    }}
    onCreate={async (name) => {
      const p = await store.createProfile(name);
      await loadProfiles(p.id);
    }}
    onRename={async (id, name) => {
      await store.renameProfile(id, name);
      await loadProfiles(profile?.id);
    }}
    onDelete={async (id) => {
      await store.deleteProfile(id);
      await loadProfiles(profile?.id === id ? null : profile?.id);
    }}
    onBack={() => go({ name: 'accueil' })}
  />
{:else if view.name === 'sauvegarde'}
  <Backup {profiles} onExport={exportProgress} onImport={importProgress} onBack={() => go({ name: 'accueil' })} />
{/if}

{#if speechNotice.text}
  <div class="avis" role="status">
    <span>{speechNotice.text}</span>
    <button type="button" class="discret" aria-label="Fermer" onclick={() => (speechNotice.text = '')}>✕</button>
  </div>
{/if}

<style>
  .bandeau { background: var(--bleu-clair); border: 1px solid var(--bleu); border-radius: 12px; padding: 10px 12px; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; justify-content: space-between; }
  .petit-bouton { width: auto; padding: 8px 14px; }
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
