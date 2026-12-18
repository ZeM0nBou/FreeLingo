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
  it('pas acquise avant 3 séances (24 réponses), même sans faute', () => {
    const m = ruleMastery('R02', answers(23, () => true));
    expect(m.acquired).toBe(false);
    expect(m.rate).toBe(1);
    expect(m.total).toBe(23);
  });

  it('acquise à 24 réponses avec 80 % sur les 16 dernières', () => {
    // les 8 premières fausses ne comptent pas ; puis 13 justes sur 16
    const m = ruleMastery('R02', answers(24, (i) => i >= 8 && ![9, 14, 20].includes(i)));
    expect(m.count).toBe(16);
    expect(m.rate).toBe(13 / 16);
    expect(m.acquired).toBe(true);
  });

  it('pas acquise sous 80 % sur les 2 dernières séances', () => {
    const m = ruleMastery('R02', answers(24, (i) => i < 8 || i % 4 !== 0)); // 12/16
    expect(m.rate).toBe(0.75);
    expect(m.acquired).toBe(false);
  });

  it('les réponses aidées ne suffisent pas', () => {
    expect(ruleMastery('R02', answers(24, () => true, true)).acquired).toBe(false);
  });

  it('ignore les autres règles', () => {
    expect(ruleMastery('R03', answers(24, () => true)).total).toBe(0);
  });
});
