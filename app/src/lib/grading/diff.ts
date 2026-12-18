/** Comparaison mot à mot, pour montrer précisément la partie fausse d'une réponse. */
import { canonical } from './normalize';

export interface DiffToken {
  text: string; // texte affiché, tel que tapé (ou tel qu'attendu)
  ok: boolean; // false : mot faux (réponse) ou manquant (attendu)
}

export interface WordDiff {
  answer: DiffToken[];
  expected: DiffToken[];
  /** Nombre de mots à changer (distance d'édition approximative). */
  distance: number;
}

function displayTokens(s: string): { text: string; key: string }[] {
  return s
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map((text) => ({ text, key: canonical(text) }))
    .filter((t) => t.key !== '');
}

/** Plus longue sous-séquence commune sur les mots canoniques. */
export function wordDiff(answer: string, expected: string): WordDiff {
  const a = displayTokens(answer);
  const e = displayTokens(expected);
  const n = a.length;
  const m = e.length;
  const lcs: number[][] = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      lcs[i][j] = a[i].key === e[j].key ? lcs[i + 1][j + 1] + 1 : Math.max(lcs[i + 1][j], lcs[i][j + 1]);
    }
  }
  const aOk = new Array(n).fill(false);
  const eOk = new Array(m).fill(false);
  let i = 0;
  let j = 0;
  while (i < n && j < m) {
    if (a[i].key === e[j].key) {
      aOk[i] = eOk[j] = true;
      i++;
      j++;
    } else if (lcs[i + 1][j] >= lcs[i][j + 1]) {
      i++;
    } else {
      j++;
    }
  }
  const common = lcs[0][0];
  return {
    answer: a.map((t, k) => ({ text: t.text, ok: aOk[k] })),
    expected: e.map((t, k) => ({ text: t.text, ok: eOk[k] })),
    distance: Math.max(n, m) - common,
  };
}
