/**
 * Révisions espacées (FSRS, bibliothèque ts-fsrs).
 *
 * Une carte par exercice vu, par profil et par langue. Les cartes se recalculent toujours à partir
 * de l'historique des réponses (« rejouer »), règle par règle : elles restent cohérentes après une
 * contestation, un import ou une migration, et le calcul est déterministe.
 *
 * Une révision sert un autre exercice de la même règle que celui qui est dû : la réponse porte alors
 * `review_of`, et c'est la carte de l'exercice dû qui avance.
 */
import { createEmptyCard, fsrs, generatorParameters, Rating, State, type Card, type Grade } from 'ts-fsrs';
import type { ExerciseId, RuleId } from '../content/types';
import type { AnswerRecord, StoredCard } from '../storage/types';

/** Rythme quotidien : pas d'étapes de quelques minutes, pas de hasard (calcul reproductible). */
export const scheduler = fsrs(generatorParameters({ enable_fuzz: false, enable_short_term: false }));

/** Fenêtre (en réponses) pour le taux d'erreur d'une règle. */
export const ERROR_WINDOW = 20;
/** Au-delà de ce taux d'erreur, les intervalles de la règle sont raccourcis. */
export const ERROR_RATE_THRESHOLD = 0.2;
/** Les intervalles ne sont jamais réduits à moins de cette fraction. */
export const MIN_INTERVAL_FACTOR = 0.4;
/** Sous cette probabilité moyenne de rappel, une règle acquise est « à rafraîchir ». */
export const FRESHNESS_THRESHOLD = 0.85;

const DAY = 24 * 60 * 60 * 1000;

/** Note FSRS d'une réponse : fausse → « à revoir », juste avec aide ou accent oublié → « difficile ». */
export function ratingFor(a: Pick<AnswerRecord, 'correct' | 'hint_used' | 'diacritics_warning'>): Grade {
  if (!a.correct) return Rating.Again;
  if (a.hint_used || a.diacritics_warning) return Rating.Hard;
  return Rating.Good;
}

/** Exercice dont la carte avance avec cette réponse. */
export function cardTarget(a: Pick<AnswerRecord, 'exercise_id' | 'review_of'>): ExerciseId {
  return a.review_of ?? a.exercise_id;
}

/**
 * Raccourcit l'intervalle quand la règle a un taux d'erreur élevé :
 * à 50 % d'erreurs, l'intervalle est divisé par deux (jamais moins de MIN_INTERVAL_FACTOR).
 */
export function adjustForErrors(card: Card, errorRate: number): Card {
  if (card.state !== State.Review || errorRate <= ERROR_RATE_THRESHOLD || !card.last_review) return card;
  const factor = Math.max(MIN_INTERVAL_FACTOR, 1 - errorRate);
  const start = card.last_review.getTime();
  const interval = card.due.getTime() - start;
  const days = Math.max(1, Math.round((interval * factor) / DAY));
  return { ...card, due: new Date(start + days * DAY), scheduled_days: days };
}

/** Rejoue les réponses d'une règle (dans l'ordre) et rend la carte de chaque exercice vu. */
export function replayRule(answers: readonly AnswerRecord[]): Map<ExerciseId, Card> {
  const sorted = [...answers].sort((a, b) => a.date.localeCompare(b.date));
  const cards = new Map<ExerciseId, Card>();
  const results: boolean[] = [];
  for (const a of sorted) {
    const now = new Date(a.date);
    const target = cardTarget(a);
    results.push(a.correct);
    const recent = results.slice(-ERROR_WINDOW);
    const errorRate = recent.filter((ok) => !ok).length / recent.length;
    const previous = cards.get(target) ?? createEmptyCard(now);
    const next = scheduler.next(previous, now, ratingFor(a)).card;
    cards.set(target, adjustForErrors(next, errorRate));
  }
  return cards;
}

export function serializeCard(card: Card): StoredCard['fsrs'] {
  return {
    due: card.due.toISOString(),
    state: card.state,
    stability: card.stability,
    difficulty: card.difficulty,
    scheduled_days: card.scheduled_days,
    learning_steps: card.learning_steps,
    reps: card.reps,
    lapses: card.lapses,
    ...(card.last_review ? { last_review: card.last_review.toISOString() } : {}),
  };
}

export function deserializeCard(s: StoredCard['fsrs']): Card {
  return {
    due: new Date(s.due),
    state: s.state as State,
    stability: s.stability ?? 0,
    difficulty: s.difficulty ?? 0,
    scheduled_days: s.scheduled_days ?? 0,
    learning_steps: s.learning_steps ?? 0,
    reps: s.reps ?? 0,
    lapses: s.lapses ?? 0,
    ...(s.last_review ? { last_review: new Date(s.last_review) } : {}),
  } as Card;
}

/** Toutes les cartes d'un profil et d'une langue, recalculées depuis ses réponses. */
export function buildCards(profileId: string, language: string, answers: readonly AnswerRecord[]): StoredCard[] {
  const byRule = new Map<RuleId, AnswerRecord[]>();
  for (const a of answers) {
    if (a.profile_id !== profileId || a.language !== language) continue;
    const list = byRule.get(a.rule_id) ?? [];
    list.push(a);
    byRule.set(a.rule_id, list);
  }
  const out: StoredCard[] = [];
  for (const [ruleId, list] of byRule) {
    for (const [exerciseId, card] of replayRule(list)) {
      out.push({ profile_id: profileId, language, exercise_id: exerciseId, rule_id: ruleId, fsrs: serializeCard(card) });
    }
  }
  return out.sort((a, b) => a.exercise_id.localeCompare(b.exercise_id));
}

/** Fin de la journée locale : « à revoir aujourd'hui » = dû avant ce moment. */
export function endOfDay(now: Date): Date {
  const d = new Date(now);
  d.setHours(23, 59, 59, 999);
  return d;
}

/** Cartes dues à `limit` (par défaut : aujourd'hui), les plus en retard d'abord. */
export function dueCards(cards: readonly StoredCard[], now: Date, limit: Date = endOfDay(now)): StoredCard[] {
  return cards
    .filter((c) => new Date(c.fsrs.due).getTime() <= limit.getTime())
    .sort((a, b) => a.fsrs.due.localeCompare(b.fsrs.due));
}

/** Probabilité moyenne de se souvenir des exercices d'une règle (null si aucune carte). */
export function ruleRetrievability(cards: readonly StoredCard[], ruleId: RuleId, now: Date): number | null {
  const own = cards.filter((c) => c.rule_id === ruleId);
  if (!own.length) return null;
  const sum = own.reduce((s, c) => s + scheduler.retrievability(deserializeCard(c.fsrs), now), 0);
  return sum / own.length;
}
