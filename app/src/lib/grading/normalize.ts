/** Normalisation des réponses avant comparaison. */
import { course } from '../course.svelte';

/** Ponctuation ignorée dans la comparaison (on garde l'apostrophe et le trait d'union : « într-o »). */
const PUNCTUATION = /[.,!?;:…"«»“”„()\[\]]/g;

/**
 * Remplace les caractères interdits du cours par leur forme correcte (roumain : ş/ţ à cédille → ș/ț à virgule),
 * et unifie les apostrophes.
 */
export function fixLetters(s: string, replacements: Record<string, string> = course.forbidden_characters ?? {}): string {
  let out = s.normalize('NFC');
  for (const [bad, good] of Object.entries(replacements)) out = out.split(bad).join(good);
  return out.replace(/[’‘`´]/g, "'");
}

/**
 * Forme canonique d'une réponse : lettres corrigées, minuscules, sans ponctuation,
 * espaces réduits. Deux réponses de même forme canonique sont considérées identiques.
 */
export function canonical(s: string): string {
  return fixLetters(s)
    .toLowerCase()
    .replace(/œ/g, 'oe') // « soeur » tapé sans ligature = « sœur »
    .replace(/æ/g, 'ae')
    .replace(PUNCTUATION, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

/** Retire les diacritiques (ă â î ș ț, mais aussi é è à ç…). */
export function stripDiacritics(s: string): string {
  return s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').normalize('NFC');
}

export function hasDiacritics(s: string): boolean {
  return stripDiacritics(s) !== s;
}

/**
 * Vrai si `answer` ne diffère de `expected` que par des diacritiques OUBLIÉS
 * (et non par des diacritiques en trop ou différents : « tată » pour « tata » n'est pas un oubli).
 * Les deux chaînes doivent déjà être canoniques.
 */
export function onlyMissingDiacritics(answer: string, expected: string): boolean {
  const a = [...answer];
  const e = [...expected];
  if (a.length !== e.length) return false;
  let differs = false;
  for (let i = 0; i < a.length; i++) {
    if (a[i] === e[i]) continue;
    // la lettre tapée doit être la lettre de base, sans accent, de la lettre attendue
    if (hasDiacritics(a[i]) || stripDiacritics(e[i]) !== a[i]) return false;
    differs = true;
  }
  return differs;
}

/** Mots d'une réponse canonique. */
export function tokens(s: string): string[] {
  const c = canonical(s);
  return c === '' ? [] : c.split(' ');
}
