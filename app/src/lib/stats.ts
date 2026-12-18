/** Statistiques : réussite par règle, révisions du jour, grammaire couverte par niveau européen. */
import type { Rule, RuleId } from './content/types';
import { ruleMastery, type RuleMastery } from './progress';
import { dueCards, FRESHNESS_THRESHOLD, ruleRetrievability } from './srs/srs';
import type { AnswerRecord, StoredCard } from './storage/types';

export interface RuleStats {
  rule: Rule;
  mastery: RuleMastery;
  /** Toutes les réponses de la règle, depuis le début. */
  total: number;
  totalCorrect: number;
  /** Exercices de la règle à revoir aujourd'hui. */
  dueToday: number;
  /** Probabilité moyenne de se souvenir (null si rien n'a encore été vu). */
  retrievability: number | null;
  /** Règle acquise dont le souvenir s'estompe. */
  needsRefresh: boolean;
}

export interface LevelStats {
  level: string;
  acquired: number;
  total: number;
}

export function ruleStats(rule: Rule, answers: readonly AnswerRecord[], cards: readonly StoredCard[], now: Date): RuleStats {
  const own = answers.filter((a) => a.rule_id === rule.id);
  const mastery = ruleMastery(rule.id, answers);
  const retrievability = ruleRetrievability(cards, rule.id, now);
  return {
    rule,
    mastery,
    total: own.length,
    totalCorrect: own.filter((a) => a.correct).length,
    dueToday: dueCards(cards.filter((c) => c.rule_id === rule.id), now).length,
    retrievability,
    needsRefresh: mastery.acquired && retrievability !== null && retrievability < FRESHNESS_THRESHOLD,
  };
}

/** Pour chaque niveau présent dans le programme : règles acquises sur règles du niveau. */
export function levelStats(rules: readonly Rule[], mastery: ReadonlyMap<RuleId, RuleMastery>): LevelStats[] {
  const levels = [...new Set(rules.map((r) => r.level))].sort();
  return levels.map((level) => {
    const own = rules.filter((r) => r.level === level);
    return { level, total: own.length, acquired: own.filter((r) => mastery.get(r.id)?.acquired).length };
  });
}

/** Date de la dernière réponse à chaque exercice (pour servir d'abord ce qu'on a vu il y a longtemps). */
export function lastSeenMap(answers: readonly AnswerRecord[]): Map<string, string> {
  const m = new Map<string, string>();
  for (const a of answers) if ((m.get(a.exercise_id) ?? '') < a.date) m.set(a.exercise_id, a.date);
  return m;
}

