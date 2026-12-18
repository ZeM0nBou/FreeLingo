import 'fake-indexeddb/auto';
import Dexie from 'dexie';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import Ajv2020 from 'ajv/dist/2020';
import { afterEach, describe, expect, it } from 'vitest';
import { needsExportReminder, parseExport, BackupError } from '../src/lib/backup';
import { DexieProgressStore, EXPORT_SCHEMA_VERSION } from '../src/lib/storage/dexieStore';
import type { AnswerRecord, ProgressExport } from '../src/lib/storage/types';

const stores: DexieProgressStore[] = [];
let n = 0;
afterEach(async () => {
  for (const s of stores.splice(0)) await s.destroy();
});
function fresh(name = `v2-${++n}`) {
  const s = new DexieProgressStore(name);
  stores.push(s);
  return s;
}

let k = 0;
const ans = (profile_id: string, exercise_id: string, date: string, correct = true, extra: Partial<AnswerRecord> = {}): AnswerRecord => ({
  id: `r${++k}`, profile_id, language: 'ro', date, exercise_id, rule_id: 'R02',
  answer: 'x', correct, error_type: correct ? 'aucune' : 'autre', duration_ms: 900, ...extra,
});

function schemaValidator() {
  const ajv = new Ajv2020({ allErrors: true, strict: false });
  for (const f of ['common', 'answer', 'progress-export']) {
    ajv.addSchema(JSON.parse(readFileSync(resolve(__dirname, `../../schemas/${f}.schema.json`), 'utf-8')));
  }
  return ajv.getSchema('https://freelingo.local/schemas/progress-export.schema.json')!;
}

describe('progression, version 2 (cartes FSRS)', () => {
  it('migre une base version 1 : les réponses restent, les cartes sont calculées', async () => {
    const name = `migration-${++n}`;
    const v1 = new Dexie(name);
    v1.version(1).stores({
      profiles: 'id, created_at',
      answers: 'id, [profile_id+language], exercise_id, rule_id, date',
      flags: 'id, [profile_id+language], exercise_id, date',
    });
    await v1.table('profiles').add({ id: 'p1', name: 'Moi', created_at: '2026-12-01T10:00:00Z' });
    await v1.table('answers').bulkAdd([
      ans('p1', 'E00001', '2026-12-01T10:00:00Z'),
      ans('p1', 'E00002', '2026-12-01T10:05:00Z', false),
    ]);
    v1.close();

    const s = fresh(name);
    expect(await s.listAnswers('p1', 'ro')).toHaveLength(2);
    const cards = await s.listCards('p1', 'ro');
    expect(cards.map((c) => c.exercise_id).sort()).toEqual(['E00001', 'E00002']);
    expect(cards.every((c) => c.rule_id === 'R02' && c.fsrs.reps === 1)).toBe(true);
  });

  it('met la carte à jour à chaque réponse, et après « Ma réponse était correcte »', async () => {
    const s = fresh();
    const a = ans('p1', 'E00001', '2026-12-01T10:00:00Z', false);
    await s.recordAnswer(a);
    const before = (await s.listCards('p1', 'ro'))[0];
    expect(before.fsrs.lapses).toBe(0);
    await s.overrideAnswer(a.id);
    const after = (await s.listCards('p1', 'ro'))[0];
    expect(new Date(after.fsrs.due).getTime()).toBeGreaterThan(new Date(before.fsrs.due).getTime());
  });

  it('une révision fait avancer la carte due', async () => {
    const s = fresh();
    await s.recordAnswer(ans('p1', 'E00001', '2026-12-01T10:00:00Z'));
    await s.recordAnswer(ans('p1', 'E00007', '2026-12-04T10:00:00Z', true, { review_of: 'E00001' }));
    const cards = await s.listCards('p1', 'ro');
    expect(cards.map((c) => c.exercise_id)).toEqual(['E00001']);
    expect(cards[0].fsrs.reps).toBe(2);
  });

  it('renomme et supprime un profil avec toute sa progression, sans toucher aux autres', async () => {
    const s = fresh();
    const p1 = await s.createProfile('Moi');
    const p2 = await s.createProfile('Ana');
    await s.recordAnswer(ans(p1.id, 'E00001', '2026-12-01T10:00:00Z'));
    await s.recordAnswer(ans(p2.id, 'E00001', '2026-12-01T10:00:00Z'));
    await s.addFlag({ id: 'f1', profile_id: p2.id, language: 'ro', date: '2026-12-01T10:00:00Z', exercise_id: 'E00001', kind: 'signalement' });
    await s.renameProfile(p1.id, 'Alex');
    await s.deleteProfile(p2.id);
    expect((await s.listProfiles()).map((p) => p.name)).toEqual(['Alex']);
    expect(await s.listAnswers(p2.id, 'ro')).toEqual([]);
    expect(await s.listCards(p2.id, 'ro')).toEqual([]);
    expect(await s.listFlags(p2.id, 'ro')).toEqual([]);
    expect(await s.listAnswers(p1.id, 'ro')).toHaveLength(1);
  });

  it('exporte un fichier conforme au schéma, et le réimporte à l’identique sur un autre appareil', async () => {
    const s = fresh();
    const p = await s.createProfile('Moi');
    await s.recordAnswer(ans(p.id, 'E00001', '2026-12-01T10:00:00Z'));
    await s.recordAnswer(ans(p.id, 'E00002', '2026-12-02T10:00:00Z', false));
    await s.recordAnswer(ans(p.id, 'E00009', '2026-12-04T10:00:00Z', true, { review_of: 'E00001', hint_used: true }));
    await s.addFlag({ id: 'f1', profile_id: p.id, language: 'ro', date: '2026-12-02T10:01:00Z', exercise_id: 'E00002', kind: 'contestation', answer: 'x' });
    await s.markExported([p.id], '2026-12-05T10:00:00Z');
    const data = await s.exportAll({ content_version: 'abc' });

    const validate = schemaValidator();
    expect(validate(data), JSON.stringify(validate.errors)).toBe(true);
    expect(data.schema_version).toBe(EXPORT_SCHEMA_VERSION);

    const other = fresh();
    const summary = await other.importAll(parseExport(JSON.stringify(data)));
    expect(summary).toMatchObject({ newProfiles: 1, newAnswers: 3, flags: 1 });
    const again = await other.exportAll({ content_version: 'abc' });
    expect({ ...again, exported_at: '' }).toEqual({ ...data, exported_at: '' });

    // réimporter le même fichier ne duplique rien
    const twice = await other.importAll(parseExport(JSON.stringify(data)));
    expect(twice.newAnswers).toBe(0);
    expect(await other.listAnswers(p.id, 'ro')).toHaveLength(3);
  });

  it('fusionne une sauvegarde avec la progression déjà présente', async () => {
    const a = fresh();
    const pa = await a.createProfile('Moi');
    await a.recordAnswer(ans(pa.id, 'E00001', '2026-12-01T10:00:00Z'));
    const b = fresh();
    const pb = await b.createProfile('Ana');
    await b.recordAnswer(ans(pb.id, 'E00003', '2026-12-01T10:00:00Z'));
    await b.importAll(await a.exportAll());
    expect((await b.listProfiles()).map((p) => p.name).sort()).toEqual(['Ana', 'Moi']);
    expect(await b.listAnswers(pb.id, 'ro')).toHaveLength(1);
    expect(await b.listCards(pa.id, 'ro')).toHaveLength(1);
  });
});

describe('date de dernière sauvegarde', () => {
  it("un vieux fichier importé ne fait pas reculer la date de dernière sauvegarde", async () => {
    const s = fresh();
    const p = await s.createProfile('Moi');
    const old = await s.exportAll();
    await s.markExported([p.id], '2026-12-10T10:00:00Z');
    await s.importAll(old);
    expect((await s.listProfiles())[0].last_export_at).toBe('2026-12-10T10:00:00Z');
  });
});

describe('fichier de sauvegarde', () => {
  const v1: Omit<ProgressExport, 'schema_version'> & { schema_version: number } = {
    format: 'freelingo-progress', schema_version: 1, exported_at: '2026-12-01T10:00:00Z',
    profiles: [{ id: 'p1', name: 'Moi', created_at: '2026-11-01T10:00:00Z' }],
    answers: [ans('p1', 'E00001', '2026-11-02T10:00:00Z')],
    cards: [{ profile_id: 'p1', language: 'ro', exercise_id: 'E00001', rule_id: 'R02', fsrs: { due: '2026-11-05T10:00:00Z', state: 2 } }],
    flags: [],
  };

  it('migre une sauvegarde version 1', () => {
    const d = parseExport(JSON.stringify(v1));
    expect(d.schema_version).toBe(2);
    expect(d.answers).toHaveLength(1);
  });

  it('refuse un fichier qui n’est pas une sauvegarde, abîmé ou trop récent', () => {
    expect(() => parseExport('pas du json')).toThrow(BackupError);
    expect(() => parseExport('{"format":"autre"}')).toThrow(/pas une sauvegarde/);
    expect(() => parseExport(JSON.stringify({ ...v1, schema_version: 99 }))).toThrow(/plus récente/);
    expect(() => parseExport(JSON.stringify({ ...v1, answers: [{ id: 'x' }] }))).toThrow(/réponse n° 1/);
    expect(() => parseExport(JSON.stringify({ ...v1, flags: undefined }))).toThrow(/flags/);
  });

  it('rappelle de sauvegarder au-delà de 30 jours', () => {
    const p = { id: 'p1', name: 'Moi', created_at: '2026-10-01T10:00:00Z' };
    const old = [ans('p1', 'E00001', '2026-10-02T10:00:00Z')];
    const now = new Date('2026-11-15T10:00:00Z');
    expect(needsExportReminder(p, [], now)).toBe(false);
    expect(needsExportReminder(p, old, now)).toBe(true);
    expect(needsExportReminder({ ...p, last_export_at: '2026-11-01T10:00:00Z' }, old, now)).toBe(false);
    expect(needsExportReminder({ ...p, last_export_at: '2026-10-10T10:00:00Z' }, old, now)).toBe(true);
    expect(needsExportReminder(p, [ans('p1', 'E00001', '2026-11-10T10:00:00Z')], now)).toBe(false);
  });
});
