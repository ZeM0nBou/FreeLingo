import { describe, expect, it } from 'vitest';
import { canonical, fixLetters, onlyMissingDiacritics, stripDiacritics, tokens } from '../src/lib/grading/normalize';

describe('normalisation', () => {
  it('traite œ et oe comme identiques', () => {
    expect(canonical('Une sœur.')).toBe(canonical('une soeur'));
  });

  it('remplace les cédilles par des virgules', () => {
    expect(fixLetters('Ştiu, ţară, ş, ţ')).toBe('Știu, țară, ș, ț');
    // un autre cours (turc…) garde ses ş : seuls les caractères interdits du cours sont remplacés
    expect(fixLetters('aşa', {})).toBe('aşa');
  });

  it('ignore casse, ponctuation finale et espaces en trop', () => {
    expect(canonical('  Casa   este MARE. ')).toBe('casa este mare');
    expect(canonical('Casa este mare !!!')).toBe('casa este mare');
    expect(canonical('casa este mare')).toBe(canonical('Casa este mare.'));
  });

  it('garde le trait d’union et l’apostrophe', () => {
    expect(canonical('Într-o casă.')).toBe('într-o casă');
    expect(canonical('L’enfant')).toBe("l'enfant");
  });

  it('retire les diacritiques roumains et français', () => {
    expect(stripDiacritics('ă â î ș ț')).toBe('a a i s t');
    expect(stripDiacritics('à é è ç')).toBe('a e e c');
  });

  it('distingue un oubli de diacritique d’un diacritique faux', () => {
    expect(onlyMissingDiacritics('lucreaza', 'lucrează')).toBe(true);
    expect(onlyMissingDiacritics('tată', 'tata')).toBe(false); // ă en trop
    expect(onlyMissingDiacritics('casă', 'casa')).toBe(false);
    expect(onlyMissingDiacritics('casa', 'casa')).toBe(false); // aucune différence
    expect(onlyMissingDiacritics('câine', 'cîine')).toBe(false);
  });

  it('découpe en mots canoniques', () => {
    expect(tokens('Băiatul are un câine.')).toEqual(['băiatul', 'are', 'un', 'câine']);
    expect(tokens('   ')).toEqual([]);
  });
});
