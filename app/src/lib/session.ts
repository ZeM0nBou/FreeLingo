/** Composition d'une séance courte (environ 5 minutes). */
import type { Exercise } from './content/types';

export const SESSION_SIZE = 8;

export type Rng = () => number;

export function shuffle<T>(items: readonly T[], rng: Rng = Math.random): T[] {
  const a = [...items];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

/**
 * Choisit jusqu'à `size` exercices d'une règle, en variant les types :
 * on pioche tour à tour dans chaque type, dans un ordre aléatoire.
 */
export function pickSession(exercises: readonly Exercise[], size = SESSION_SIZE, rng: Rng = Math.random): Exercise[] {
  const byType = new Map<string, Exercise[]>();
  for (const ex of shuffle(exercises, rng)) {
    const list = byType.get(ex.type) ?? [];
    list.push(ex);
    byType.set(ex.type, list);
  }
  const queues = shuffle([...byType.values()], rng);
  const picked: Exercise[] = [];
  while (picked.length < size && queues.some((q) => q.length > 0)) {
    for (const q of queues) {
      const ex = q.shift();
      if (ex && picked.length < size) picked.push(ex);
    }
  }
  return picked;
}

// --------------------------------------------------------------------------- séances avec révisions

/** Un exercice de la séance ; `reviewOf` : c'est une révision, la carte de cet exercice avancera. */
export interface SessionItem {
  exercise: Exercise;
  reviewOf?: string;
}

/** Au plus autant de révisions dans une séance consacrée à une règle (le reste : de la nouveauté). */
export const MAX_REVIEWS_IN_RULE_SESSION = 4;

interface DueCard {
  exercise_id: string;
  rule_id: string;
}

/**
 * Exercice servi pour réviser `due` : un autre exercice de la même règle, d'un autre type si possible,
 * pas déjà dans la séance, et de préférence pas vu récemment. À défaut, l'exercice dû lui-même.
 */
export function chooseSubstitute(
  due: DueCard,
  ruleExercises: readonly Exercise[],
  used: ReadonlySet<string>,
  lastSeen: ReadonlyMap<string, string>,
  rng: Rng = Math.random,
): Exercise | undefined {
  const own = ruleExercises.find((e) => e.id === due.exercise_id);
  const others = shuffle(
    ruleExercises.filter((e) => e.id !== due.exercise_id && !used.has(e.id)),
    rng,
  );
  const score = (e: Exercise) => [own && e.type === own.type ? 1 : 0, lastSeen.get(e.id) ?? ''] as const;
  others.sort((a, b) => {
    const [ta, sa] = score(a);
    const [tb, sb] = score(b);
    return ta - tb || sa.localeCompare(sb);
  });
  return others[0] ?? (own && !used.has(own.id) ? own : undefined);
}

function reviewItems(
  due: readonly DueCard[],
  exercises: readonly Exercise[],
  max: number,
  used: Set<string>,
  lastSeen: ReadonlyMap<string, string>,
  rng: Rng,
): SessionItem[] {
  const items: SessionItem[] = [];
  for (const card of due) {
    if (items.length >= max) break;
    const pool = exercises.filter((e) => e.rule_id === card.rule_id);
    const ex = chooseSubstitute(card, pool, used, lastSeen, rng);
    if (!ex) continue;
    used.add(ex.id);
    items.push({ exercise: ex, reviewOf: card.exercise_id });
  }
  return items;
}

/**
 * Séance d'une règle : d'abord ses révisions dues (au plus 4), puis des exercices jamais vus,
 * en variant les types ; s'il n'y en a plus, les moins récemment vus.
 */
export function buildRuleSession(
  ruleExercises: readonly Exercise[],
  due: readonly DueCard[],
  seen: ReadonlySet<string>,
  lastSeen: ReadonlyMap<string, string>,
  size = SESSION_SIZE,
  rng: Rng = Math.random,
): SessionItem[] {
  const used = new Set<string>();
  const items = reviewItems(due, ruleExercises, Math.min(MAX_REVIEWS_IN_RULE_SESSION, size), used, lastSeen, rng);
  const fresh = ruleExercises.filter((e) => !used.has(e.id) && !seen.has(e.id));
  for (const ex of pickSession(fresh, size - items.length, rng)) {
    used.add(ex.id);
    items.push({ exercise: ex });
  }
  if (items.length < size) {
    const old = ruleExercises
      .filter((e) => !used.has(e.id))
      .sort((a, b) => (lastSeen.get(a.id) ?? '').localeCompare(lastSeen.get(b.id) ?? ''));
    for (const ex of old.slice(0, size - items.length)) items.push({ exercise: ex });
  }
  return shuffle(items, rng);
}

/** Séance « Révisions du jour » : les cartes dues de toutes les règles, les plus en retard d'abord. */
export function buildReviewSession(
  exercises: readonly Exercise[],
  due: readonly DueCard[],
  lastSeen: ReadonlyMap<string, string>,
  size = SESSION_SIZE,
  rng: Rng = Math.random,
): SessionItem[] {
  return reviewItems(due, exercises, size, new Set(), lastSeen, rng);
}
