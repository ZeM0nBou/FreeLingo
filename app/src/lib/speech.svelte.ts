/**
 * Lecture à voix haute avec la synthèse vocale de l'appareil (Web Speech API).
 * Aucun service externe : sur Android, c'est le moteur de synthèse du téléphone,
 * qui fonctionne hors ligne une fois la voix de la langue installée.
 * La langue lue est celle du cours ouvert (course.speech_lang, ex. ro-RO).
 */
import { course } from './course.svelte';

export type SpeakResult = 'ok' | 'pas_de_voix' | 'non_disponible';

/** Message affiché brièvement par l'appli (voix absente…). */
export const speechNotice = $state({ text: '' });

export function noVoiceHelp(name: string = course.name): string {
  return `Pas de voix pour le ${name.toLowerCase()} sur cet appareil. Sur Android : Paramètres › Synthèse vocale › moteur Google › Installer des données vocales › ${name}.`;
}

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

/** Une voix pour la langue `lang` (ex. ro-RO ou ro) : de préférence locale, qui marche hors ligne. */
export function findVoice(voices: readonly SpeechSynthesisVoice[], lang: string = course.speech_lang): SpeechSynthesisVoice | null {
  const base = lang.toLowerCase().split('-')[0];
  const matching = voices.filter((v) => v.lang.toLowerCase().replace('_', '-').split('-')[0] === base);
  const exact = matching.filter((v) => v.lang.toLowerCase().replace('_', '-') === lang.toLowerCase());
  return exact.find((v) => v.localService) ?? exact[0] ?? matching.find((v) => v.localService) ?? matching[0] ?? null;
}

let noticeShown = false;

/**
 * Lit `text` dans la langue du cours. Avec `auto` (lecture automatique), le message « pas de voix »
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
  const voice = findVoice(voices);
  // Liste de voix connue mais sans la langue du cours : mieux vaut prévenir que lire avec une voix française.
  if (voices.length > 0 && !voice) {
    if (!auto || !noticeShown) speechNotice.text = noVoiceHelp();
    noticeShown = true;
    return 'pas_de_voix';
  }
  const u = new SpeechSynthesisUtterance(spoken);
  u.lang = course.speech_lang;
  if (voice) {
    try {
      u.voice = voice;
    } catch {
      // voix refusée par le navigateur : la langue (ex. ro-RO) suffit à choisir une voix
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
