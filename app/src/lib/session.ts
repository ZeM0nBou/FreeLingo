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
