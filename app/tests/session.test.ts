import { describe, expect, it } from 'vitest';
import type { Exercise } from '../src/lib/content/types';
import { buildReviewSession, buildRuleSession, chooseSubstitute, pickSession, shuffle } from '../src/lib/session';

function seeded(seed: number) {
  return () => {
    seed = (seed * 16807) % 2147483647;
    return (seed - 1) / 2147483646;
  };
}

const make = (id: string, type: Exercise['type']): Exercise => ({
  id, type, rule_id: 'R02', word_ids: ['W0001'], instruction: '', target: '', translation: '',
  accepted_answers: ['x'], explanation: '', status: 'valide',
});

describe('séance', () => {
  const pool = [
    make('E00001', 'phrase_a_trou'), make('E00002', 'phrase_a_trou'),
    make('E00003', 'choix_multiple'), make('E00004', 'choix_multiple'),
    make('E00005', 'transformation'), make('E00006', 'transformation'),
    make('E00007', 'remise_en_ordre'), make('E00008', 'traduction_cible_source'),
    make('E00009', 'traduction_source_cible'), make('E00010', 'traduction_source_cible'),
  ];

  it('mélange sans perdre ni dupliquer', () => {
    const s = shuffle(pool, seeded(1));
    expect(s).toHaveLength(pool.length);
    expect(new Set(s.map((e) => e.id)).size).toBe(pool.length);
  });

  it('prend 8 exercices distincts', () => {
    const s = pickSession(pool, 8, seeded(2));
    expect(s).toHaveLength(8);
    expect(new Set(s.map((e) => e.id)).size).toBe(8);
  });

  it('couvre tous les types quand c’est possible', () => {
    const s = pickSession(pool, 8, seeded(3));
    expect(new Set(s.map((e) => e.type)).size).toBe(6);
  });

  it('se contente de ce qui existe', () => {
    expect(pickSession(pool.slice(0, 3), 8, seeded(4))).toHaveLength(3);
    expect(pickSession([], 8)).toEqual([]);
  });
});

describe('séances avec révisions', () => {
  const pool = [
    make('E00001', 'phrase_a_trou'), make('E00002', 'phrase_a_trou'),
    make('E00003', 'choix_multiple'), make('E00004', 'transformation'),
    make('E00005', 'traduction_source_cible'), make('E00006', 'remise_en_ordre'),
    make('E00007', 'traduction_cible_source'), make('E00008', 'choix_multiple'),
    make('E00009', 'phrase_a_trou'), make('E00010', 'transformation'),
  ];
  const due = (id: string) => ({ exercise_id: id, rule_id: 'R02' });

  it("une révision sert un autre exercice de la même règle, d'un autre type", () => {
    for (let s = 1; s < 20; s++) {
      const sub = chooseSubstitute(due('E00001'), pool, new Set(), new Map(), seeded(s))!;
      expect(sub.id).not.toBe('E00001');
      expect(sub.type).not.toBe('phrase_a_trou');
    }
  });

  it("préfère l'exercice vu il y a le plus longtemps, et retombe sur l'exercice dû s'il n'y a rien d'autre", () => {
    const two = [make('E00001', 'phrase_a_trou'), make('E00002', 'choix_multiple'), make('E00003', 'choix_multiple')];
    const lastSeen = new Map([['E00002', '2026-12-10'], ['E00003', '2026-12-01']]);
    expect(chooseSubstitute(due('E00001'), two, new Set(), lastSeen)!.id).toBe('E00003');
    expect(chooseSubstitute(due('E00001'), two, new Set(['E00002', 'E00003']), lastSeen)!.id).toBe('E00001');
  });

  it("séance d'une règle : au plus 4 révisions, puis des exercices jamais vus", () => {
    const dues = ['E00001', 'E00002', 'E00003', 'E00004', 'E00005', 'E00006'].map(due);
    const seen = new Set(['E00001', 'E00002', 'E00003', 'E00004', 'E00005', 'E00006']);
    const items = buildRuleSession(pool, dues, seen, new Map(), 8, seeded(3));
    expect(items).toHaveLength(8);
    expect(items.filter((i) => i.reviewOf)).toHaveLength(4);
    // les 4 exercices jamais vus sont tous servis (comme révision ou comme nouveauté)
    expect(items.filter((i) => !seen.has(i.exercise.id))).toHaveLength(4);
    expect(new Set(items.map((i) => i.exercise.id)).size).toBe(8);
  });

  it('révisions du jour : une par carte due, sans servir deux fois le même exercice', () => {
    const items = buildReviewSession(pool, [due('E00001'), due('E00003'), due('E00009')], new Map(), 8, seeded(5));
    expect(items.map((i) => i.reviewOf)).toEqual(['E00001', 'E00003', 'E00009']);
    expect(new Set(items.map((i) => i.exercise.id)).size).toBe(3);
  });

  it("une carte dont l'exercice a été retiré est révisée avec un autre exercice de sa règle", () => {
    const items = buildReviewSession(pool, [due('E00999')], new Map(), 8, seeded(2));
    expect(items).toHaveLength(1);
    expect(items[0].exercise.rule_id).toBe('R02');
  });
});
