<script lang="ts">
  /** Accueil : cours, profil, révisions du jour, liste des règles avec la maîtrise de chacune. */
  import type { CoursesIndex, Rule } from '../lib/content/types';
  import { course } from '../lib/course.svelte';
  import type { RuleMastery } from '../lib/progress';
  import type { RuleStats } from '../lib/stats';
  import RuleProgress from './RuleProgress.svelte';
  import { filterLessons, lessonLevels, loadLevelFilter, saveLevelFilter } from '../lib/lessons';

  let {
    rules,
    mastery,
    exerciseCounts,
    stats,
    profileName,
    dueTotal,
    showReminder,
    onOpen,
    onPractice,
    onReview,
    onStats,
    onProfiles,
    onBackup,
    courses = [],
    onCourse = () => {},
  }: {
    rules: Rule[];
    mastery: Map<string, RuleMastery>;
    exerciseCounts: Map<string, number>;
    stats: Map<string, RuleStats>;
    profileName: string;
    dueTotal: number;
    showReminder: boolean;
    onOpen: (id: string) => void;
    onPractice: (id: string) => void;
    onReview: () => void;
    onStats: () => void;
    onProfiles: () => void;
    onBackup: () => void;
    /** Cours publiés ; le choix n'apparaît que s'il y en a plusieurs. */
    courses?: CoursesIndex['courses'];
    onCourse?: (language: string) => void;
  } = $props();

  const known = $derived(new Set(rules.map((r) => r.id)));
  const levels = $derived(lessonLevels(rules));
  let chosen = $state(loadLevelFilter());
  const shown = $derived(filterLessons(rules, new Set([...chosen].filter((l) => levels.includes(l)))));

  function toggle(level: string) {
    const next = new Set(chosen);
    if (next.has(level)) next.delete(level);
    else next.add(level);
    chosen = next;
    saveLevelFilter(next);
  }

  /** Prérequis présents dans le contenu et pas encore acquis (les règles absentes sont ignorées). */
  function missing(rule: Rule): Rule[] {
    return rule.prerequisites
      .filter((id) => known.has(id) && !mastery.get(id)?.acquired)
      .map((id) => rules.find((r) => r.id === id)!);
  }
</script>

<div class="haut">
  <h1 class="titre">Grammaire · {course.name}</h1>
  <nav class="icones" aria-label="Menu">
    <button type="button" class="icone" onclick={onStats} aria-label="Statistiques" title="Statistiques">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2" /></svg>
    </button>
    <button type="button" class="icone" onclick={onBackup} aria-label="Sauvegarde" title="Sauvegarde">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3h11l3 3v15H5zM8 3v6h8V3M8 21v-7h8v7" /></svg>
    </button>
    <button type="button" class="icone" onclick={onProfiles} aria-label="Changer de profil" title="Profils">
      <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4" /><path d="M4 21c1-4.5 4-6.5 8-6.5s7 2 8 6.5" /></svg>
    </button>
  </nav>
</div>
<p class="muted profil-actuel">Profil : {profileName}</p>

{#if courses.length > 1}
  <div class="filtres" role="group" aria-label="Langue apprise">
    <span class="muted">Langue :</span>
    {#each courses as c (c.language)}
      <button
        type="button"
        class="filtre"
        class:actif={c.language === course.language}
        aria-pressed={c.language === course.language}
        onclick={() => c.language !== course.language && onCourse(c.language)}>{c.name}</button
      >
    {/each}
  </div>
{/if}

{#if showReminder}
  <p class="rappel">
    Ta dernière sauvegarde date de plus d'un mois.
    <button type="button" class="lien" onclick={onBackup}>Sauvegarder ma progression</button>
  </p>
{/if}

{#if dueTotal > 0}
  <section class="carte revisions">
    <h2>Révisions du jour</h2>
    <p>{dueTotal} exercice{dueTotal > 1 ? 's' : ''} à revoir pour ne pas oublier.</p>
    <button type="button" class="principal" onclick={onReview}>Réviser</button>
  </section>
{/if}

{#if levels.length > 1}
  <div class="filtres" role="group" aria-label="Niveaux affichés">
    <span class="muted">Niveaux :</span>
    {#each levels as level (level)}
      <button type="button" class="filtre" class:actif={chosen.has(level)} aria-pressed={chosen.has(level)} onclick={() => toggle(level)}>{level}</button>
    {/each}
  </div>
{/if}

{#each shown as rule (rule.id)}
  {@const m = mastery.get(rule.id)}
  {@const manque = missing(rule)}
  {@const n = exerciseCounts.get(rule.id) ?? 0}
  <section class="carte regle">
    <p class="ligne entete">
      <span class="badge">{rule.level}</span>
      {#if m?.acquired}<span class="acquise">Acquise</span>{/if}
      {#if stats.get(rule.id)?.needsRefresh}<span class="rafraichir">À rafraîchir</span>{/if}
      {#if stats.get(rule.id)?.dueToday}<span class="due">{stats.get(rule.id)?.dueToday} à revoir</span>{/if}
    </p>
    <h2>{rule.title}</h2>
    {#if manque.length}
      <p class="niveau">Pas encore de ton niveau : il vaut mieux voir d'abord {manque.map((r) => `« ${r.title} »`).join(', ')}.</p>
    {/if}
    {#if m && m.total > 0}
      <RuleProgress {m} />
    {/if}
    {#if n === 0}
      <p class="muted petit">Exercices en préparation.</p>
    {/if}
    <div class="pile">
      <button type="button" class="principal" onclick={() => onOpen(rule.id)}>
        {m && m.total > 0 ? 'Relire la fiche' : 'Commencer la leçon'}
      </button>
      {#if m && m.total > 0 && n > 0}
        <button type="button" class="secondaire" onclick={() => onPractice(rule.id)}>S'entraîner directement</button>
      {/if}
    </div>
  </section>
{/each}


<style>
  .haut { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .titre { color: var(--bleu); }
  .icones { display: flex; gap: 6px; }
  .icone { width: 44px; height: 44px; padding: 0; border-radius: 12px; border: 1px solid var(--bord); background: #fff; color: var(--bleu); display: inline-flex; align-items: center; justify-content: center; }
  .icone svg { width: 22px; height: 22px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
  .profil-actuel { margin: -4px 0 10px; font-size: 0.9rem; }
  .filtres { display: flex; align-items: center; gap: 8px; margin: 4px 0 12px; flex-wrap: wrap; }
  .filtre { width: auto; padding: 6px 16px; border-radius: 999px; border: 1px solid var(--bleu); background: #fff; color: var(--bleu); font-weight: 700; }
  .filtre.actif { background: var(--bleu); color: #fff; }
  .rappel { background: var(--jaune-clair); border-radius: 10px; padding: 8px 10px; font-size: 0.95rem; }
  .revisions { border-color: var(--bleu); background: var(--bleu-clair); }
  .rafraichir, .due { font-size: 0.85rem; font-weight: 700; color: var(--bleu); margin-left: 8px; }
  .entete { margin: 0 0 6px; }
  .acquise { font-size: 0.85rem; font-weight: 700; color: var(--vert); }
  .niveau { background: var(--jaune-clair); border-radius: 10px; padding: 8px 10px; font-size: 0.95rem; }
  .petit { font-size: 0.9rem; }
</style>
