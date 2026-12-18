/** Types du bundle de contenu (miroir de schemas/*.schema.json). */

export type RuleId = string; // R01
export type WordId = string; // W0001
export type ExerciseId = string; // E00001

export interface Table {
  caption?: string;
  headers: string[];
  rows: string[][];
  /** Colonnes écrites en roumain (lues à voix haute). */
  ro_columns?: number[];
}

export interface Rule {
  id: RuleId;
  title: string;
  level: 'A1' | 'A2' | 'B1';
  order: number;
  prerequisites: RuleId[];
  explanation: string;
  forms_table: Table;
  more_tables?: Table[];
  exceptions: string[];
  typical_errors: { wrong: string; right: string; why: string }[];
  examples: { ro: string; fr: string; note?: string }[];
  review_status: 'brouillon' | 'a_relire' | 'valide';
  pronunciation?: { grapheme: string; simple: string; ipa: string; example: string }[];
  glossary_terms?: string[];
}

export interface Word {
  id: WordId;
  lemma: string;
  translations: string[];
  category: string;
  gender?: 'm' | 'f' | 'n';
  forms: Record<string, string>;
  available_from_rule: RuleId;
}

export type ExerciseType =
  | 'choix_multiple'
  | 'phrase_a_trou'
  | 'remise_en_ordre'
  | 'transformation'
  | 'traduction_ro_fr'
  | 'traduction_fr_ro';

export interface Exercise {
  id: ExerciseId;
  rule_id: RuleId;
  word_ids: WordId[];
  type: ExerciseType;
  instruction: string;
  ro: string;
  fr: string;
  prompt?: string;
  choices?: string[];
  tokens?: string[];
  accepted_answers: string[];
  diacritics_strict?: boolean;
  register?: 'courant' | 'familier' | 'soutenu';
  explanation: string;
  status: 'valide';
}

export interface GlossaryEntry {
  id: string;
  term: string;
  simple: string;
  example?: string;
}

export interface ContentBundle {
  format: 'freelingo-content';
  schema_version: number;
  language: string;
  content_version: string;
  generated_at: string;
  rules: Rule[];
  words: Word[];
  exercises: Exercise[];
  glossary: GlossaryEntry[];
  retired_exercise_ids?: ExerciseId[];
}

export type ErrorType =
  | 'aucune'
  | 'diacritiques'
  | 'article'
  | 'genre_accord'
  | 'conjugaison'
  | 'pluriel'
  | 'ordre_des_mots'
  | 'vocabulaire'
  | 'orthographe'
  | 'autre';
