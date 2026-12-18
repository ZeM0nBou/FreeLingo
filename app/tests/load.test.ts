import { describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { checkBundle, ContentError } from '../src/lib/content/load';

describe('chargement du contenu', () => {
  it('accepte le bundle produit par le pipeline', () => {
    const data = JSON.parse(readFileSync(new URL('../public/content/content.json', import.meta.url), 'utf-8'));
    const b = checkBundle(data);
    expect(b.language).toBe('ro');
    expect(b.rules.some((r) => r.id === 'R02')).toBe(true);
    expect(b.exercises.every((e) => e.status === 'valide')).toBe(true);
  });

  it('refuse un autre format', () => {
    expect(() => checkBundle({ format: 'autre' })).toThrow(ContentError);
  });

  it('refuse un bundle plus récent que l’appli', () => {
    expect(() => checkBundle({ format: 'freelingo-content', schema_version: 99, rules: [], words: [], exercises: [] })).toThrow(/plus récent/);
  });
});
