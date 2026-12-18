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

/**
 * Pastille d'une règle : la taille dit combien de réponses on a données, la couleur la réussite récente.
 * La surface croît avec le nombre de réponses (racine carrée) et plafonne à BUBBLE_FULL réponses,
 * pour qu'elle grandisse encore longtemps sans dépendre des autres règles.
 */
export const BUBBLE_MIN = 18;
export const BUBBLE_MAX = 56;
export const BUBBLE_FULL = 100;

export function bubbleSize(total: number): number {
  const t = Math.min(Math.max(total, 0), BUBBLE_FULL) / BUBBLE_FULL;
  return Math.round(BUBBLE_MIN + (BUBBLE_MAX - BUBBLE_MIN) * Math.sqrt(t));
}

/** Rouge à 40 % de réussite ou moins, vert à 90 % ou plus, en passant par l'orange et le jaune. */
export const BUBBLE_RED_AT = 0.4;
export const BUBBLE_GREEN_AT = 0.9;

export function bubbleHue(rate: number): number {
  const t = (rate - BUBBLE_RED_AT) / (BUBBLE_GREEN_AT - BUBBLE_RED_AT);
  return Math.round(120 * Math.min(Math.max(t, 0), 1));
}

export function bubbleColor(rate: number): string {
  return `hsl(${bubbleHue(rate)} 70% 42%)`;
}
