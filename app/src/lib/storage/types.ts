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
  /** Révision : exercice dû dont la carte avance (on sert un autre exercice de la même règle). */
  review_of?: ExerciseId;
  duration_ms: number;
}

/** État FSRS d'un exercice pour un profil (dates en ISO). Toujours recalculé depuis les réponses. */
export interface StoredCard {
  profile_id: string;
  language: string;
  exercise_id: ExerciseId;
  rule_id: RuleId;
  fsrs: {
    due: string;
    state: number;
    stability?: number;
    difficulty?: number;
    scheduled_days?: number;
    learning_steps?: number;
    reps?: number;
    lapses?: number;
    last_review?: string;
  };
}

/** Fichier de sauvegarde (schemas/progress-export.schema.json). */
export interface ProgressExport {
  format: 'freelingo-progress';
  schema_version: number;
  exported_at: string;
  app_version?: string;
  content_version?: string;
  profiles: Profile[];
  answers: AnswerRecord[];
  cards: StoredCard[];
  flags: FlagRecord[];
}

/** Ce qu'un import a changé. */
export interface ImportSummary {
  profiles: number;
  newProfiles: number;
  answers: number;
  newAnswers: number;
  flags: number;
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
  renameProfile(id: string, name: string): Promise<void>;
  /** Supprime le profil et toute sa progression (réponses, cartes, signalements). */
  deleteProfile(id: string): Promise<void>;

  recordAnswer(answer: AnswerRecord): Promise<void>;
  /** « Ma réponse était correcte » : la réponse compte comme juste, et une contestation est enregistrée. */
  overrideAnswer(answerId: string): Promise<void>;
  listAnswers(profileId: string, language: string): Promise<AnswerRecord[]>;
  /** Cartes FSRS, mises à jour à chaque réponse. */
  listCards(profileId: string, language: string): Promise<StoredCard[]>;

  addFlag(flag: FlagRecord): Promise<void>;
  listFlags(profileId: string, language: string): Promise<FlagRecord[]>;

  /** Toute la progression de l'appareil (tous les profils, toutes les langues). */
  exportAll(meta?: { app_version?: string; content_version?: string }): Promise<ProgressExport>;
  /** Note la date du dernier export sur ces profils. */
  markExported(profileIds: string[], date: string): Promise<void>;
  /**
   * Fusionne une sauvegarde : profils, réponses et signalements sont ajoutés ou remplacés par id,
   * puis les cartes des profils concernés sont recalculées. Rien d'autre n'est effacé.
   */
  importAll(data: ProgressExport): Promise<ImportSummary>;
}
