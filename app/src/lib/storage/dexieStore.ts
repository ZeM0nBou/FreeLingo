/** Implémentation IndexedDB (Dexie) de ProgressStore. Seul fichier de l'appli qui importe Dexie. */
import Dexie, { type Table } from 'dexie';
import type { AnswerRecord, FlagRecord, Profile, ProgressStore } from './types';

export const PROGRESS_DB_NAME = 'freelingo-progress';

class ProgressDb extends Dexie {
  profiles!: Table<Profile, string>;
  answers!: Table<AnswerRecord, string>;
  flags!: Table<FlagRecord, string>;

  constructor(name: string) {
    super(name);
    // Version 1. Toute évolution : nouvelle version + fonction upgrade + test de migration.
    this.version(1).stores({
      profiles: 'id, created_at',
      answers: 'id, [profile_id+language], exercise_id, rule_id, date',
      flags: 'id, [profile_id+language], exercise_id, date',
    });
  }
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

  async recordAnswer(answer: AnswerRecord) {
    await this.db.answers.put(answer);
  }

  async overrideAnswer(answerId: string) {
    await this.db.transaction('rw', this.db.answers, this.db.flags, async () => {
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
