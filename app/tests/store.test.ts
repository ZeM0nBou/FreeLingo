import 'fake-indexeddb/auto';
import { afterEach, describe, expect, it } from 'vitest';
import { DexieProgressStore } from '../src/lib/storage/dexieStore';
import type { AnswerRecord } from '../src/lib/storage/types';

let store: DexieProgressStore;
let n = 0;

afterEach(async () => {
  await store?.destroy();
});

function fresh() {
  store = new DexieProgressStore(`test-${++n}`);
  return store;
}

const answer = (id: string, profile_id: string, language = 'ro', date = '2026-12-18T10:00:00Z'): AnswerRecord => ({
  id, profile_id, language, date, exercise_id: 'E00001', rule_id: 'R02',
  answer: 'casa', correct: false, error_type: 'autre', duration_ms: 1200,
});

describe('stockage de la progression', () => {
  it('crée un profil par défaut une seule fois', async () => {
    const s = fresh();
    const a = await s.ensureProfile('Moi');
    const b = await s.ensureProfile('Autre');
    expect(b.id).toBe(a.id);
    expect(await s.listProfiles()).toHaveLength(1);
  });

  it('enregistre et relit les réponses, par profil et par langue, dans l’ordre', async () => {
    const s = fresh();
    await s.recordAnswer(answer('2', 'p1', 'ro', '2026-12-18T11:00:00Z'));
    await s.recordAnswer(answer('1', 'p1', 'ro', '2026-12-18T10:00:00Z'));
    await s.recordAnswer(answer('3', 'p2', 'ro'));
    await s.recordAnswer(answer('4', 'p1', 'it'));
    const list = await s.listAnswers('p1', 'ro');
    expect(list.map((a) => a.id)).toEqual(['1', '2']);
  });

  it('« Ma réponse était correcte » corrige la réponse et crée une contestation', async () => {
    const s = fresh();
    await s.recordAnswer(answer('1', 'p1'));
    await s.overrideAnswer('1');
    const [a] = await s.listAnswers('p1', 'ro');
    expect(a.correct).toBe(true);
    expect(a.overridden).toBe(true);
    const flags = await s.listFlags('p1', 'ro');
    expect(flags).toHaveLength(1);
    expect(flags[0].kind).toBe('contestation');
    expect(flags[0].answer).toBe('casa');
  });

  it('enregistre un signalement', async () => {
    const s = fresh();
    await s.addFlag({ id: 'f1', profile_id: 'p1', language: 'ro', date: '2026-12-18T10:00:00Z', exercise_id: 'E00002', kind: 'signalement', comment: 'phrase bizarre' });
    expect((await s.listFlags('p1', 'ro'))[0].comment).toBe('phrase bizarre');
  });

  it('la progression survit à la réouverture de la base', async () => {
    const s = fresh();
    await s.recordAnswer(answer('1', 'p1'));
    const reopened = new DexieProgressStore(`test-${n}`);
    expect(await reopened.listAnswers('p1', 'ro')).toHaveLength(1);
  });
});
