/**
 * Maîtrise d'une règle à partir de l'historique des réponses.
 * Une règle est acquise quand on a fait au moins 3 séances d'exercices dessus (24 réponses)
 * et qu'on a au moins 80 % de réussite sur les 2 dernières séances (16 dernières réponses),
 * dont au moins la moitié sans l'aide.
 */
import type { RuleId } from './content/types';
import type { AnswerRecord } from './storage/types';

/** Taille d'une séance (reprise de session.ts, sans import pour éviter un cycle). */
const SESSION = 8;
export const MASTERY_SESSIONS = 3;
export const MASTERY_MIN_ANSWERS = MASTERY_SESSIONS * SESSION;
export const MASTERY_WINDOW = 2 * SESSION;
export const MASTERY_THRESHOLD = 0.8;
export const MIN_UNAIDED = MASTERY_WINDOW / 2;

export interface RuleMastery {
  ruleId: RuleId;
  /** Toutes les réponses données sur la règle. */
  total: number;
  /** Réponses prises en compte pour la réussite (au plus MASTERY_WINDOW, les plus récentes). */
  count: number;
  correct: number;
  /** Taux de réussite sur la fenêtre, entre 0 et 1 (0 si aucune réponse). */
  rate: number;
  acquired: boolean;
}

export function ruleMastery(ruleId: RuleId, answers: readonly AnswerRecord[]): RuleMastery {
  const own = answers.filter((a) => a.rule_id === ruleId).sort((a, b) => a.date.localeCompare(b.date));
  const recent = own.slice(-MASTERY_WINDOW);
  const correct = recent.filter((a) => a.correct).length;
  const unaided = recent.filter((a) => a.correct && !a.hint_used).length;
  const rate = recent.length ? correct / recent.length : 0;
  return {
    ruleId,
    total: own.length,
    count: recent.length,
    correct,
    rate,
    acquired: own.length >= MASTERY_MIN_ANSWERS && rate >= MASTERY_THRESHOLD && unaided >= MIN_UNAIDED,
  };
}
