/**
 * Lecture à voix haute avec la synthèse vocale de l'appareil (Web Speech API).
 * Aucun service externe : sur Android, c'est le moteur de synthèse du téléphone,
 * qui fonctionne hors ligne une fois la voix roumaine installée.
 */

export type SpeakResult = 'ok' | 'pas_de_voix' | 'non_disponible';

/** Message affiché brièvement par l'appli (voix absente…). */
export const speechNotice = $state({ text: '' });

export const NO_VOICE_HELP =
  "Pas de voix roumaine sur cet appareil. Sur Android : Paramètres › Synthèse vocale › moteur Google › Installer des données vocales › Roumain.";

export function speechSupported(win: { speechSynthesis?: unknown } = globalThis as never): boolean {
  return typeof win.speechSynthesis !== 'undefined' && typeof SpeechSynthesisUtterance !== 'undefined';
}

/** Retire ce qui ne doit pas être lu : mise en forme, traductions entre parenthèses, flèches. */
export function cleanForSpeech(text: string): string {
  return text
    .replace(/\*\*?/g, '')
    .replace(/\([^)]*\)/g, ' ')
    .replace(/[«»“”"]/g, ' ')
    .replace(/\s*[→;:]\s*/g, ', ')
    .replace(/\s*\/\s*/g, ', ')
    .replace(/\s+/g, ' ')
    .replace(/^[\s,]+|[\s,]+$/g, '')
    .trim();
}

export function findRomanianVoice(voices: readonly SpeechSynthesisVoice[]): SpeechSynthesisVoice | null {
  const ro = voices.filter((v) => v.lang.toLowerCase().replace('_', '-').startsWith('ro'));
  return ro.find((v) => v.localService) ?? ro[0] ?? null;
}

let noticeShown = false;

/**
 * Lit `text` en roumain. Avec `auto` (lecture automatique), le message « pas de voix roumaine »
 * ne s'affiche qu'une fois, pour ne pas revenir à chaque exercice.
 */
export function speak(
  text: string,
  synth: SpeechSynthesis | undefined = globalThis.speechSynthesis,
  { auto = false }: { auto?: boolean } = {},
): SpeakResult {
  if (!synth || typeof SpeechSynthesisUtterance === 'undefined') return 'non_disponible';
  const spoken = cleanForSpeech(text);
  if (!spoken) return 'ok';
  const voices = synth.getVoices();
  const voice = findRomanianVoice(voices);
  // Liste de voix connue mais sans roumain : mieux vaut prévenir que lire avec une voix française.
  if (voices.length > 0 && !voice) {
    if (!auto || !noticeShown) speechNotice.text = NO_VOICE_HELP;
    noticeShown = true;
    return 'pas_de_voix';
  }
  const u = new SpeechSynthesisUtterance(spoken);
  u.lang = 'ro-RO';
  if (voice) {
    try {
      u.voice = voice;
    } catch {
      // voix refusée par le navigateur : la langue ro-RO suffit à choisir une voix roumaine
    }
  }
  u.rate = 0.85; // un peu plus lent, pour des apprenants
  synth.cancel();
  synth.speak(u);
  return 'ok';
}

// Certains navigateurs chargent la liste des voix plus tard.
if (typeof globalThis.speechSynthesis !== 'undefined') {
  globalThis.speechSynthesis.getVoices();
}
