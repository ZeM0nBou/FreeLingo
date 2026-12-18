import { describe, expect, it } from 'vitest';
import { ruleMastery } from '../src/lib/progress';
import type { AnswerRecord } from '../src/lib/storage/types';

function answers(n: number, correctEvery: (i: number) => boolean, hint = false): AnswerRecord[] {
  return Array.from({ length: n }, (_, i) => ({
    id: `a${i}`, profile_id: 'p', language: 'ro',
    date: new Date(Date.UTC(2026, 0, 1, 0, i)).toISOString(),
    exercise_id: 'E00001', rule_id: 'R02', answer: '', correct: correctEvery(i),
    error_type: correctEvery(i) ? 'aucune' : 'autre', duration_ms: 1000, hint_used: hint,
  }));
}

describe('maîtrise d’une règle', () => {
  it('pas acquise sans assez de réponses', () => {
    const m = ruleMastery('R02', answers(10, () => true));
    expect(m.acquired).toBe(false);
    expect(m.rate).toBe(1);
  });

  it('acquise à 80 % sur les 20 dernières', () => {
    const m = ruleMastery('R02', answers(20, (i) => i % 5 !== 0)); // 16/20
    expect(m.rate).toBe(0.8);
    expect(m.acquired).toBe(true);
  });

  it('ne regarde que les 20 dernières réponses', () => {
    const old = answers(20, () => false);
    const recent = answers(40, () => true).slice(20);
    expect(ruleMastery('R02', [...old, ...recent]).acquired).toBe(true);
  });

  it('les réponses aidées ne suffisent pas', () => {
    expect(ruleMastery('R02', answers(20, () => true, true)).acquired).toBe(false);
  });

  it('ignore les autres règles', () => {
    expect(ruleMastery('R03', answers(20, () => true)).count).toBe(0);
  });
});
