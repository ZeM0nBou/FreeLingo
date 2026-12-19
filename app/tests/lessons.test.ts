import { describe, expect, it } from 'vitest';
import type { Rule } from '../src/lib/content/types';
import { filterLessons, lessonLevels, sortLessons } from '../src/lib/lessons';

const r = (id: string, level: string, order: number) => ({ id, level, order }) as unknown as Rule;
const rules = [r('R05', 'A2', 5), r('R01', 'A1', 1), r('R06', 'A1', 6), r('R07', 'A2', 7), r('R02', 'A1', 2)];

describe('leçons', () => {
  it('sont toujours triées par niveau, puis dans l’ordre du programme', () => {
    expect(sortLessons(rules).map((x) => x.id)).toEqual(['R01', 'R02', 'R06', 'R05', 'R07']);
  });
  it('filtrent par niveau, et restent triées par niveau quand plusieurs sont choisis', () => {
    expect(filterLessons(rules, new Set(['A2'])).map((x) => x.id)).toEqual(['R05', 'R07']);
    expect(filterLessons(rules, new Set(['A2', 'A1'])).map((x) => x.id)).toEqual(['R01', 'R02', 'R06', 'R05', 'R07']);
  });
  it('sans niveau choisi, montrent tout', () => {
    expect(filterLessons(rules, new Set()).length).toBe(5);
  });
  it('listent les niveaux présents', () => {
    expect(lessonLevels(rules)).toEqual(['A1', 'A2']);
  });
});
