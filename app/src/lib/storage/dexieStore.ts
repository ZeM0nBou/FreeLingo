/** Implémentation IndexedDB (Dexie) de ProgressStore. Seul fichier de l'appli qui importe Dexie. */
import Dexie, { type Table } from 'dexie';
import { buildCards } from '../srs/srs';
import type { AnswerRecord, FlagRecord, ImportSummary, Profile, ProgressExport, ProgressStore, StoredCard } from './types';

/** Version du fichier de sauvegarde produit par cette appli. */
export const EXPORT_SCHEMA_VERSION = 2;

export const PROGRESS_DB_NAME = 'freelingo-progress';

class ProgressDb extends Dexie {
  profiles!: Table<Profile, string>;
  answers!: Table<AnswerRecord, string>;
  flags!: Table<FlagRecord, string>;
  cards!: Table<StoredCard, [string, string, string]>;

  constructor(name: string) {
    super(name);
    // Version 1. Toute évolution : nouvelle version + fonction upgrade + test de migration.
    this.version(1).stores({
      profiles: 'id, created_at',
      answers: 'id, [profile_id+language], exercise_id, rule_id, date',
      flags: 'id, [profile_id+language], exercise_id, date',
    });
    // Version 2 (étape 6) : cartes FSRS, calculées à partir des réponses déjà enregistrées.
    this.version(2)
      .stores({ cards: '[profile_id+language+exercise_id], [profile_id+language], rule_id' })
      .upgrade(async (tx) => {
        const answers = (await tx.table('answers').toArray()) as AnswerRecord[];
        await tx.table('cards').bulkPut(cardsFor(answers));
      });
  }
}

/** Cartes de tous les couples (profil, langue) présents dans ces réponses. */
function cardsFor(answers: readonly AnswerRecord[]): StoredCard[] {
  const pairs = new Map<string, [string, string]>();
  for (const a of answers) pairs.set(`${a.profile_id}\u0000${a.language}`, [a.profile_id, a.language]);
  return [...pairs.values()].flatMap(([p, l]) => buildCards(p, l, answers));
}

function newId(): string {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
}

export class DexieProgressStore implements ProgressStore {
  private db: ProgressDb;

  constructor(name: string = PROGRESS_DB_NAME) {
    this.db = new ProgressDb(name);
  }

  async listProfiles() {
    return this.db.profiles.orderBy('created_at').toArray();
  }

  async createProfile(name: string) {
    const profile: Profile = { id: newId(), name, created_at: new Date().toISOString() };
    await this.db.profiles.add(profile);
    return profile;
  }

  async ensureProfile(defaultName: string) {
    return this.db.transaction('rw', this.db.profiles, async () => {
      const first = await this.db.profiles.orderBy('created_at').first();
      return first ?? this.createProfile(defaultName);
    });
  }

  async renameProfile(id: string, name: string) {
    await this.db.profiles.update(id, { name });
  }

  async deleteProfile(id: string) {
    const db = this.db;
    await db.transaction('rw', db.profiles, db.answers, db.flags, db.cards, async () => {
      await db.answers.filter((a) => a.profile_id === id).delete();
      await db.flags.filter((f) => f.profile_id === id).delete();
      await db.cards.filter((c) => c.profile_id === id).delete();
      await db.profiles.delete(id);
    });
  }

  /** Recalcule les cartes d'une règle depuis ses réponses (à appeler dans une transaction). */
  private async refreshRuleCards(profileId: string, language: string, ruleId: string) {
    const db = this.db;
    const answers = await db.answers
      .where('[profile_id+language]')
      .equals([profileId, language])
      .filter((a) => a.rule_id === ruleId)
      .toArray();
    await db.cards
      .where('[profile_id+language]')
      .equals([profileId, language])
      .filter((c) => c.rule_id === ruleId)
      .delete();
    await db.cards.bulkPut(buildCards(profileId, language, answers));
  }

  async recordAnswer(answer: AnswerRecord) {
    const db = this.db;
    await db.transaction('rw', db.answers, db.cards, async () => {
      await db.answers.put(answer);
      await this.refreshRuleCards(answer.profile_id, answer.language, answer.rule_id);
    });
  }

  async overrideAnswer(answerId: string) {
    await this.db.transaction('rw', this.db.answers, this.db.flags, this.db.cards, async () => {
      const a = await this.db.answers.get(answerId);
      if (!a) return;
      await this.db.answers.update(answerId, { correct: true, overridden: true, error_type: 'aucune' });
      await this.db.flags.add({
        id: newId(),
        profile_id: a.profile_id,
        language: a.language,
        date: new Date().toISOString(),
        exercise_id: a.exercise_id,
        kind: 'contestation',
        answer: a.answer,
      });
      await this.refreshRuleCards(a.profile_id, a.language, a.rule_id);
    });
  }

  async listAnswers(profileId: string, language: string) {
    const rows = await this.db.answers.where('[profile_id+language]').equals([profileId, language]).toArray();
    return rows.sort((a, b) => a.date.localeCompare(b.date));
  }

  async addFlag(flag: FlagRecord) {
    await this.db.flags.add(flag);
  }

  async listFlags(profileId: string, language: string) {
    return this.db.flags.where('[profile_id+language]').equals([profileId, language]).toArray();
  }

  async listCards(profileId: string, language: string) {
    return this.db.cards.where('[profile_id+language]').equals([profileId, language]).toArray();
  }

  async exportAll(meta: { app_version?: string; content_version?: string } = {}): Promise<ProgressExport> {
    const db = this.db;
    return db.transaction('r', db.profiles, db.answers, db.cards, db.flags, async () => ({
      format: 'freelingo-progress' as const,
      schema_version: EXPORT_SCHEMA_VERSION,
      exported_at: new Date().toISOString(),
      ...meta,
      profiles: await db.profiles.orderBy('created_at').toArray(),
      answers: (await db.answers.toArray()).sort((a, b) => a.date.localeCompare(b.date)),
      cards: await db.cards.toArray(),
      flags: (await db.flags.toArray()).sort((a, b) => a.date.localeCompare(b.date)),
    }));
  }

  async markExported(profileIds: string[], date: string) {
    await this.db.profiles.where('id').anyOf(profileIds).modify({ last_export_at: date });
  }

  async importAll(data: ProgressExport): Promise<ImportSummary> {
    const db = this.db;
    return db.transaction('rw', db.profiles, db.answers, db.flags, db.cards, async () => {
      const knownProfiles = new Set(await db.profiles.toCollection().primaryKeys());
      const knownAnswers = new Set(await db.answers.where('id').anyOf(data.answers.map((a) => a.id)).primaryKeys());
      // la date de dernière sauvegarde la plus récente l'emporte (un vieux fichier ne la fait pas reculer)
      const existing = new Map((await db.profiles.bulkGet(data.profiles.map((p) => p.id))).filter((p) => p).map((p) => [p!.id, p!]));
      await db.profiles.bulkPut(
        data.profiles.map((p) => {
          const dates = [p.last_export_at, existing.get(p.id)?.last_export_at].filter((d): d is string => !!d).sort();
          return dates.length ? { ...p, last_export_at: dates.at(-1) } : p;
        }),
      );
      await db.answers.bulkPut(data.answers);
      await db.flags.bulkPut(data.flags);
      // Cartes : recalculées depuis toutes les réponses des profils touchés (jamais copiées telles quelles).
      const touched = new Set([...data.profiles.map((p) => p.id), ...data.answers.map((a) => a.profile_id)]);
      const answers = await db.answers.filter((a) => touched.has(a.profile_id)).toArray();
      await db.cards.filter((c) => touched.has(c.profile_id)).delete();
      await db.cards.bulkPut(cardsFor(answers));
      return {
        profiles: data.profiles.length,
        newProfiles: data.profiles.filter((p) => !knownProfiles.has(p.id)).length,
        answers: data.answers.length,
        newAnswers: data.answers.filter((a) => !knownAnswers.has(a.id)).length,
        flags: data.flags.length,
      };
    });
  }

  /** Pour les tests. */
  async destroy() {
    await this.db.delete();
  }
}

export { newId };

/** Demande au navigateur de ne pas effacer les données (une seule fois). */
export async function requestPersistentStorage(): Promise<boolean | undefined> {
  if (!navigator.storage?.persist) return undefined;
  if (await navigator.storage.persisted()) return true;
  return navigator.storage.persist();
}
