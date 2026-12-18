/** Données de progression (miroir de schemas/answer.schema.json et progress-export.schema.json). */
import type { ErrorType, ExerciseId, RuleId } from '../content/types';

export interface Profile {
  id: string;
  name: string;
  created_at: string;
  last_export_at?: string;
}

export interface AnswerRecord {
  id: string;
  profile_id: string;
  language: string;
  date: string;
  exercise_id: ExerciseId;
  rule_id: RuleId;
  answer: string;
  correct: boolean;
  error_type: ErrorType;
  diacritics_warning?: boolean;
  overridden?: boolean;
  hint_used?: boolean;
  duration_ms: number;
}

export interface FlagRecord {
  id: string;
  profile_id: string;
  language: string;
  date: string;
  exercise_id: ExerciseId;
  kind: 'contestation' | 'signalement';
  answer?: string;
  comment?: string;
}

/**
 * Accès à la progression. Tout le reste de l'appli passe par cette interface
 * (jamais directement par Dexie), pour pouvoir ajouter une synchronisation plus tard.
 */
export interface ProgressStore {
  listProfiles(): Promise<Profile[]>;
  createProfile(name: string): Promise<Profile>;
  /** Premier profil existant, ou un profil créé s'il n'y en a aucun. */
  ensureProfile(defaultName: string): Promise<Profile>;

  recordAnswer(answer: AnswerRecord): Promise<void>;
  /** « Ma réponse était correcte » : la réponse compte comme juste, et une contestation est enregistrée. */
  overrideAnswer(answerId: string): Promise<void>;
  listAnswers(profileId: string, language: string): Promise<AnswerRecord[]>;

  addFlag(flag: FlagRecord): Promise<void>;
  listFlags(profileId: string, language: string): Promise<FlagRecord[]>;
}
