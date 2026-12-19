import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { ROMANIAN, setCourse } from '../src/lib/course.svelte';
import { cleanForSpeech, findVoice, speak, speechNotice } from '../src/lib/speech.svelte';

class FakeUtterance {
  lang = '';
  voice: unknown = null;
  rate = 1;
  constructor(public text: string) {}
}

function voice(lang: string, localService = true) {
  return { lang, localService, name: lang } as SpeechSynthesisVoice;
}

function synth(voices: SpeechSynthesisVoice[]) {
  return { getVoices: () => voices, cancel: vi.fn(), speak: vi.fn() } as unknown as SpeechSynthesis & {
    speak: ReturnType<typeof vi.fn>;
  };
}

beforeEach(() => {
  vi.stubGlobal('SpeechSynthesisUtterance', FakeUtterance);
  speechNotice.text = '';
});
afterEach(() => {
  vi.unstubAllGlobals();
  setCourse(ROMANIAN);
});

describe('cleanForSpeech', () => {
  it('retire mise en forme, parenthèses et flèches', () => {
    expect(cleanForSpeech('scaun**ele**')).toBe('scaunele');
    expect(cleanForSpeech('Vreau să dorm. (Je veux dormir.)')).toBe('Vreau să dorm.');
    expect(cleanForSpeech('student → studenți ; carte → cărți')).toBe('student, studenți, carte, cărți');
    expect(cleanForSpeech('eu (je)')).toBe('eu');
    expect(cleanForSpeech('a vrea : vreau, vrei')).toBe('a vrea, vreau, vrei');
  });
});

describe('findVoice', () => {
  it('préfère une voix roumaine locale', () => {
    const v = findVoice([voice('fr-FR'), voice('ro-RO', false), voice('ro_RO')]);
    expect(v?.lang).toBe('ro_RO');
  });
  it('rien si aucune voix roumaine', () => {
    expect(findVoice([voice('fr-FR')])).toBeNull();
  });
});

describe('speak', () => {
  it('lit en roumain avec la voix roumaine', () => {
    const s = synth([voice('fr-FR'), voice('ro-RO')]);
    expect(speak('Casa este mare.', s)).toBe('ok');
    const u = s.speak.mock.calls[0][0] as FakeUtterance;
    expect(u.lang).toBe('ro-RO');
    expect((u.voice as SpeechSynthesisVoice).lang).toBe('ro-RO');
    expect(u.text).toBe('Casa este mare.');
  });

  it('prévient au lieu de lire avec une voix française', () => {
    const s = synth([voice('fr-FR')]);
    expect(speak('Casa', s)).toBe('pas_de_voix');
    expect(s.speak).not.toHaveBeenCalled();
    expect(speechNotice.text).toContain('Roumain');
  });

  it('essaie quand même si la liste des voix est vide (certains Android)', () => {
    const s = synth([]);
    expect(speak('Casa', s)).toBe('ok');
    expect((s.speak.mock.calls[0][0] as FakeUtterance).lang).toBe('ro-RO');
  });

  it('lit dans la langue du cours ouvert', () => {
    setCourse({ language: 'es', source_language: 'fr', name: 'Espagnol', speech_lang: 'es-ES' });
    const s = synth([voice('ro-RO'), voice('es-MX'), voice('es-ES')]);
    expect(speak('Hola', s)).toBe('ok');
    const u = s.speak.mock.calls[0][0] as FakeUtterance;
    expect(u.lang).toBe('es-ES');
    expect((u.voice as SpeechSynthesisVoice).lang).toBe('es-ES');
  });

  it('non disponible sans synthèse vocale', () => {
    expect(speak('Casa', undefined)).toBe('non_disponible');
  });
});

describe('lecture automatique', () => {
  it("ne répète pas l'avis de voix absente à chaque exercice", async () => {
    vi.resetModules(); // module neuf : l'avis n'a encore jamais été montré
    const { speak, speechNotice } = await import('../src/lib/speech.svelte');
    const s = synth([voice('fr-FR')]);
    speak('Casa', s, { auto: true });
    expect(speechNotice.text).toContain('Roumain');
    speechNotice.text = '';
    speak('Casa', s, { auto: true });
    expect(speechNotice.text).toBe('');
  });
});
