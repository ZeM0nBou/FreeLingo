/** Maîtrise d'une règle à partir de l'historique des réponses. */
import type { RuleId } from './content/types';
import type { AnswerRecord } from './storage/types';

export const MASTERY_WINDOW = 20;
export const MASTERY_THRESHOLD = 0.8;
export const MIN_UNAIDED = 10;

export interface RuleMastery {
  ruleId: RuleId;
  /** Réponses prises en compte (au plus MASTERY_WINDOW, les plus récentes). */
  count: number;
  correct: number;
  /** Taux de réussite sur la fenêtre, entre 0 et 1 (0 si aucune réponse). */
  rate: number;
  acquired: boolean;
}

export function ruleMastery(ruleId: RuleId, answers: readonly AnswerRecord[]): RuleMastery {
  const recent = answers
    .filter((a) => a.rule_id === ruleId)
    .sort((a, b) => a.date.localeCompare(b.date))
    .slice(-MASTERY_WINDOW);
  const correct = recent.filter((a) => a.correct).length;
  const unaided = recent.filter((a) => a.correct && !a.hint_used).length;
  const rate = recent.length ? correct / recent.length : 0;
  return {
    ruleId,
    count: recent.length,
    correct,
    rate,
    acquired: recent.length >= MASTERY_WINDOW && rate >= MASTERY_THRESHOLD && unaided >= MIN_UNAIDED,
  };
}
