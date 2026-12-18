/** Sauvegarde de la progression : lecture d'un fichier, migration des anciennes versions, rappel. */
import { EXPORT_SCHEMA_VERSION } from './storage/dexieStore';
import type { AnswerRecord, Profile, ProgressExport } from './storage/types';

export const EXPORT_REMINDER_DAYS = 30;
const DAY = 24 * 60 * 60 * 1000;

export class BackupError extends Error {}

function isObject(x: unknown): x is Record<string, unknown> {
  return typeof x === 'object' && x !== null && !Array.isArray(x);
}

function requireArray(data: Record<string, unknown>, key: string): unknown[] {
  const v = data[key];
  if (!Array.isArray(v)) throw new BackupError(`Le fichier est incomplet (« ${key} » manque).`);
  return v;
}

function requireFields(items: unknown[], kind: string, fields: string[]) {
  items.forEach((item, i) => {
    if (!isObject(item) || fields.some((f) => !(f in item))) {
      throw new BackupError(`Le fichier est abîmé : ${kind} n° ${i + 1} incomplet.`);
    }
  });
}

/**
 * Migrations successives. Version 1 → 2 : les réponses peuvent porter `review_of` et les cartes
 * `rule_id` ; une sauvegarde v1 n'en a pas, et les cartes sont de toute façon recalculées à l'import.
 */
const MIGRATIONS: Record<number, (d: Record<string, unknown>) => Record<string, unknown>> = {
  1: (d) => ({ ...d, schema_version: 2 }),
};

/** Lit et vérifie un fichier de sauvegarde ; lève une BackupError au message lisible. */
export function parseExport(text: string): ProgressExport {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    throw new BackupError("Ce fichier n'est pas une sauvegarde FreeLingo (format illisible).");
  }
  if (!isObject(data) || data.format !== 'freelingo-progress') {
    throw new BackupError("Ce fichier n'est pas une sauvegarde FreeLingo.");
  }
  const raw = data.schema_version;
  if (typeof raw !== 'number' || !Number.isInteger(raw) || raw < 1) {
    throw new BackupError('La version de la sauvegarde est illisible.');
  }
  let version: number = raw;
  if (version > EXPORT_SCHEMA_VERSION) {
    throw new BackupError("Cette sauvegarde vient d'une version plus récente de l'appli. Recharge l'appli puis réessaie.");
  }
  while (version < EXPORT_SCHEMA_VERSION) {
    data = MIGRATIONS[version](data as Record<string, unknown>);
    version = (data as Record<string, unknown>).schema_version as number;
  }
  const d = data as Record<string, unknown>;
  requireFields(requireArray(d, 'profiles'), 'profil', ['id', 'name', 'created_at']);
  requireFields(requireArray(d, 'answers'), 'réponse', ['id', 'profile_id', 'language', 'date', 'exercise_id', 'rule_id', 'correct']);
  requireFields(requireArray(d, 'flags'), 'signalement', ['id', 'profile_id', 'language', 'date', 'exercise_id', 'kind']);
  requireArray(d, 'cards');
  return d as unknown as ProgressExport;
}

export function exportFileName(date: Date): string {
  const p = (n: number) => String(n).padStart(2, '0');
  return `freelingo-sauvegarde-${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())}.json`;
}

/** Fait télécharger le fichier par le navigateur. */
export function downloadExport(data: ProgressExport) {
  const blob = new Blob([JSON.stringify(data, null, 1)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = exportFileName(new Date(data.exported_at));
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

/**
 * Rappel discret : la dernière sauvegarde date de plus de 30 jours,
 * ou il n'y en a jamais eu et la première réponse a plus de 30 jours.
 */
export function needsExportReminder(profile: Profile, answers: readonly AnswerRecord[], now: Date): boolean {
  if (!answers.length) return false;
  const since = profile.last_export_at ?? answers.reduce((m, a) => (a.date < m ? a.date : m), answers[0].date);
  return now.getTime() - new Date(since).getTime() > EXPORT_REMINDER_DAYS * DAY;
}
