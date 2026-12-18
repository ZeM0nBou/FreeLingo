/** Correction d'une réponse à un exercice. */
import type { ErrorType, Exercise } from '../content/types';
import { canonical, onlyMissingDiacritics, stripDiacritics, tokens } from './normalize';
import { wordDiff, type WordDiff } from './diff';

export interface GradeResult {
  correct: boolean;
  /** Réponse acceptée malgré des diacritiques oubliés. */
  diacriticsWarning: boolean;
  errorType: ErrorType;
  /** Réponse de référence la plus proche de ce qui a été tapé. */
  expected: string;
  diff: WordDiff;
}

function sameWords(a: string[], b: string[]): boolean {
  if (a.length !== b.length) return false;
  const x = [...a].sort();
  const y = [...b].sort();
  return x.every((w, i) => w === y[i]);
}

export function grade(exercise: Pick<Exercise, 'accepted_answers' | 'diacritics_strict'>, answer: string): GradeResult {
  const a = canonical(answer);
  const candidates = exercise.accepted_answers;
  const result = (correct: boolean, errorType: ErrorType, expected: string, diacriticsWarning = false): GradeResult => ({
    correct,
    diacriticsWarning,
    errorType,
    expected,
    diff: wordDiff(answer, expected),
  });

  // 1. identique (casse, ponctuation, espaces et cédilles ignorés)
  for (const c of candidates) {
    if (canonical(c) === a) return result(true, 'aucune', c);
  }

  // 2. ne diffère que par les diacritiques
  if (a !== '') {
    for (const c of candidates) {
      const cc = canonical(c);
      if (stripDiacritics(cc) !== stripDiacritics(a)) continue;
      if (!exercise.diacritics_strict && onlyMissingDiacritics(a, cc)) {
        return result(true, 'aucune', c, true);
      }
      return result(false, 'diacritiques', c);
    }
  }

  // 3. bons mots, mauvais ordre
  const t = tokens(answer);
  for (const c of candidates) {
    if (t.length > 1 && sameWords(t, tokens(c))) return result(false, 'ordre_des_mots', c);
  }

  // 4. autre erreur : on compare à la réponse la plus proche
  let best = candidates[0];
  let bestDistance = Infinity;
  for (const c of candidates) {
    const d = wordDiff(answer, c).distance;
    if (d < bestDistance) {
      best = c;
      bestDistance = d;
    }
  }
  return result(false, 'autre', best);
}
