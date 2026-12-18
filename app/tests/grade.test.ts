import { describe, expect, it } from 'vitest';
import { grade } from '../src/lib/grading/grade';

const ex = (accepted_answers: string[], diacritics_strict = false) => ({ accepted_answers, diacritics_strict });

describe('correction', () => {
  it('accepte la réponse exacte, quelle que soit la casse ou la ponctuation', () => {
    const r = grade(ex(['Băiatul citește o carte.']), 'băiatul citește o carte');
    expect(r.correct).toBe(true);
    expect(r.diacriticsWarning).toBe(false);
  });

  it('accepte une cédille à la place de la virgule, sans avertissement', () => {
    const r = grade(ex(['Băiatul citește.']), 'Băiatul citeşte.');
    expect(r.correct).toBe(true);
    expect(r.diacriticsWarning).toBe(false);
  });

  it('accepte des diacritiques oubliés, avec un avertissement', () => {
    const r = grade(ex(['Tata lucrează.', 'Tatăl lucrează.']), 'Tata lucreaza');
    expect(r.correct).toBe(true);
    expect(r.diacriticsWarning).toBe(true);
  });

  it('refuse « Tată » (sans article) même si les lettres de base sont celles de « Tata »', () => {
    const r = grade(ex(['Tata lucrează.', 'Tatăl lucrează.']), 'Tată lucrează.');
    expect(r.correct).toBe(false);
    expect(r.errorType).toBe('diacritiques');
  });

  it('refuse un oubli de diacritique quand il distingue deux formes (casă / casa)', () => {
    const strict = ex(['casă'], true);
    const r = grade(strict, 'casa');
    expect(r.correct).toBe(false);
    expect(r.errorType).toBe('diacritiques');
  });

  it('refuse « Casă » quand « Casa » est attendu', () => {
    const r = grade(ex(['Casa'], true), 'Casă');
    expect(r.correct).toBe(false);
  });

  it('accepte une variante listée', () => {
    expect(grade(ex(['Familia este mare.', 'Familia e mare.']), 'Familia e mare').correct).toBe(true);
  });

  it('reconnaît une erreur d’ordre des mots', () => {
    const r = grade(ex(['Băiatul are un câine.']), 'Un câine are băiatul');
    expect(r.correct).toBe(false);
    expect(r.errorType).toBe('ordre_des_mots');
  });

  it('montre précisément le mot faux', () => {
    const r = grade(ex(['Câinele doarme.']), 'Câinul doarme.');
    expect(r.correct).toBe(false);
    expect(r.diff.answer).toEqual([
      { text: 'Câinul', ok: false },
      { text: 'doarme.', ok: true },
    ]);
    expect(r.diff.expected).toEqual([
      { text: 'Câinele', ok: false },
      { text: 'doarme.', ok: true },
    ]);
  });

  it('compare à la réponse acceptée la plus proche', () => {
    const r = grade(ex(['La fille est à la maison.', 'La fille est chez elle.']), 'La fille est chez lui');
    expect(r.expected).toBe('La fille est chez elle.');
  });

  it('refuse une réponse vide', () => {
    const r = grade(ex(['Casa']), '   ');
    expect(r.correct).toBe(false);
    expect(r.diff.expected.every((t) => !t.ok)).toBe(true);
  });

  it('accepte une réponse française sans accents, avec un avertissement', () => {
    const r = grade(ex(['La fille est à la maison.']), 'la fille est a la maison');
    expect(r.correct).toBe(true);
    expect(r.diacriticsWarning).toBe(true);
  });
});
