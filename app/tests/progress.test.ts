import { describe, expect, it } from 'vitest';
import { recentSessions, ruleMastery, sessionHue } from '../src/lib/progress';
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

describe('3 dernières séances', () => {
  it('remplit les blocs dans l’ordre tant qu’il y a moins de 24 réponses', () => {
    expect(recentSessions('R02', answers(10, (i) => i % 2 === 0))).toEqual([
      { count: 8, correct: 4 },
      { count: 2, correct: 1 },
      { count: 0, correct: 0 },
    ]);
  });
  it('découpe en séances fixes de 8 et montre les 3 dernières, la dernière pouvant être en cours', () => {
    const full = recentSessions('R02', answers(32, (i) => i >= 20));
    expect(full.map((b) => b.count)).toEqual([8, 8, 8]);
    expect(full.map((b) => b.correct)).toEqual([0, 4, 8]);
    const started = recentSessions('R02', answers(26, (i) => i >= 20));
    expect(started.map((b) => b.count)).toEqual([8, 8, 2]);
    expect(started.map((b) => b.correct)).toEqual([0, 4, 2]);
  });
  it('couleur : rouge à 40 % ou moins, jaune juste sous 80 %, vert à 80 % ou plus', () => {
    expect(sessionHue(0.2)).toBe(0);
    expect(sessionHue(0.6)).toBe(25);
    expect(sessionHue(0.79)).toBeLessThanOrEqual(50);
    expect(sessionHue(0.8)).toBe(120);
    expect(sessionHue(1)).toBe(120);
  });
});
