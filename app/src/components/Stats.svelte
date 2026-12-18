<script lang="ts">
  /** Statistiques : progression par niveau européen, réussite par règle, révisions du jour. */
  import type { LevelStats, RuleStats } from '../lib/stats';
  import { MASTERY_THRESHOLD, MASTERY_WINDOW } from '../lib/progress';
  import { BUBBLE_FULL, bubbleColor } from '../lib/stats';
  import RuleBubble from './RuleBubble.svelte';

  let { levels, rules, dueTotal, onBack }: { levels: LevelStats[]; rules: RuleStats[]; dueTotal: number; onBack: () => void } =
    $props();

  const pct = (x: number) => `${Math.round(x * 100)} %`;
</script>

<button type="button" class="discret" onclick={onBack}>← Accueil</button>
<h1>Statistiques</h1>

<section class="carte">
  <h2>À revoir aujourd'hui</h2>
  <p class="grand">{dueTotal}</p>
  <p class="muted">exercice{dueTotal > 1 ? 's' : ''} dont la révision tombe aujourd'hui (ou est en retard).</p>
</section>

<section class="carte">
  <h2>Grammaire couverte par niveau</h2>
  {#each levels as l (l.level)}
    <div class="niveau">
      <span class="badge">{l.level}</span>
      <div class="jauge" aria-hidden="true"><div style:width="{(l.acquired / Math.max(l.total, 1)) * 100}%"></div></div>
      <span>{l.acquired} / {l.total} règle{l.total > 1 ? 's' : ''}</span>
    </div>
  {/each}
  <p class="muted petit">
    C'est la part des règles de grammaire de l'appli que tu as acquises à chaque niveau du cadre européen (A1, A2…). Ce
    n'est pas une certification : un niveau complet demande aussi du vocabulaire, de l'écoute et de la conversation.
  </p>
</section>

<section class="carte">
  <h2>Réussite par règle</h2>
  <p class="muted petit legende">
    Pastille : plus elle est <strong>grosse</strong>, plus tu as fait d'exercices (elle atteint sa taille maximale à
    {BUBBLE_FULL} réponses). Sa <strong>couleur</strong> donne ta réussite sur les {MASTERY_WINDOW} dernières réponses :
    <span class="echantillon" style:background={bubbleColor(0.4)}></span> 40&nbsp;% ou moins,
    <span class="echantillon" style:background={bubbleColor(0.65)}></span> 65&nbsp;%,
    <span class="echantillon" style:background={bubbleColor(0.9)}></span> 90&nbsp;% ou plus.
  </p>
  {#each rules as s (s.rule.id)}
    <div class="regle">
      <div class="titre-regle">
        <p><span class="badge">{s.rule.level}</span> {s.rule.title}</p>
        <RuleBubble total={s.total} rate={s.mastery.rate} />
      </div>
      {#if s.total === 0}
        <p class="muted petit">Pas encore commencée.</p>
      {:else}
        <div class="jauge" aria-hidden="true"><div style:width="{s.mastery.rate * 100}%"></div></div>
        <p class="petit">
          {pct(s.mastery.rate)} sur les {s.mastery.count} dernières réponses
          · {s.totalCorrect} / {s.total} depuis le début
        </p>
        <p class="petit">
          {#if s.mastery.acquired}
            <strong class="ok">Acquise</strong>{#if s.needsRefresh} · <strong class="rafraichir">à rafraîchir</strong>{/if}
          {:else}
            Pas encore acquise (il faut {pct(MASTERY_THRESHOLD)} sur {MASTERY_WINDOW} réponses)
          {/if}
          {#if s.dueToday} · {s.dueToday} à revoir aujourd'hui{/if}
        </p>
      {/if}
    </div>
  {/each}
</section>

<style>
  .grand { font-size: 2.5rem; font-weight: 800; color: var(--bleu); margin: 0; }
  .niveau { display: flex; align-items: center; gap: 10px; margin: 8px 0; }
  .niveau .jauge { flex: 1; margin: 0; }
  .jauge { height: 10px; border-radius: 999px; background: var(--bord); overflow: hidden; margin: 6px 0 4px; }
  .jauge div { height: 100%; background: var(--vert); }
  .regle { border-top: 1px solid var(--bord); padding: 10px 0; }
  .regle:first-of-type { border-top: none; }
  .titre-regle { font-weight: 600; margin: 0 0 4px; display: flex; align-items: center; justify-content: space-between; gap: 10px; }
  .titre-regle p { margin: 0; }
  .echantillon { display: inline-block; width: 12px; height: 12px; border-radius: 50%; vertical-align: middle; }
  .legende { line-height: 1.6; }
  .petit { font-size: 0.9rem; margin: 2px 0; }
  .ok { color: var(--vert); }
  .rafraichir { color: var(--bleu); }
</style>
