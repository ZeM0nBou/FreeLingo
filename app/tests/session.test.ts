import { describe, expect, it } from 'vitest';
import type { Exercise } from '../src/lib/content/types';
import { pickSession, shuffle } from '../src/lib/session';

function seeded(seed: number) {
  return () => {
    seed = (seed * 16807) % 2147483647;
    return (seed - 1) / 2147483646;
  };
}

const make = (id: string, type: Exercise['type']): Exercise => ({
  id, type, rule_id: 'R02', word_ids: ['W0001'], instruction: '', ro: '', fr: '',
  accepted_answers: ['x'], explanation: '', status: 'valide',
});

describe('séance', () => {
  const pool = [
    make('E00001', 'phrase_a_trou'), make('E00002', 'phrase_a_trou'),
    make('E00003', 'choix_multiple'), make('E00004', 'choix_multiple'),
    make('E00005', 'transformation'), make('E00006', 'transformation'),
    make('E00007', 'remise_en_ordre'), make('E00008', 'traduction_ro_fr'),
    make('E00009', 'traduction_fr_ro'), make('E00010', 'traduction_fr_ro'),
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
