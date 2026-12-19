/** Types du bundle de contenu (miroir de schemas/*.schema.json). */

export type RuleId = string; // R01
export type WordId = string; // W0001
export type ExerciseId = string; // E00001

export interface Table {
  caption?: string;
  headers: string[];
  rows: string[][];
  /** Colonnes écrites dans la langue apprise (lues à voix haute). */
  target_columns?: number[];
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
  examples: { target: string; translation: string; note?: string }[];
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
  /** Traduire une phrase de la langue apprise vers la langue de l'apprenant (roumain → français). */
  | 'traduction_cible_source'
  /** Traduire vers la langue apprise (français → roumain). */
  | 'traduction_source_cible';

export interface Exercise {
  id: ExerciseId;
  rule_id: RuleId;
  word_ids: WordId[];
  type: ExerciseType;
  instruction: string;
  /** Phrase dans la langue apprise. */
  target: string;
  /** Sa traduction dans la langue de l'apprenant. */
  translation: string;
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

/** Un cours : une langue apprise, enseignée depuis une langue source (schemas/course.schema.json). */
export interface Course {
  language: string;
  source_language: string;
  /** Nom affiché, ex. « Roumain ». */
  name: string;
  /** Langue de la synthèse vocale, ex. ro-RO. */
  speech_lang: string;
  /** Lettres proposées au-dessus du champ de saisie. */
  keyboard?: string[];
  /** Caractères remplacés avant de comparer une réponse (roumain : ş → ș). */
  forbidden_characters?: Record<string, string>;
}

/** Liste des cours publiés (app/public/content/index.json, schemas/courses-index.schema.json). */
export interface CoursesIndex {
  format: 'freelingo-courses';
  schema_version: number;
  courses: { language: string; source_language: string; name: string; content_version: string; file: string }[];
}

export interface ContentBundle {
  format: 'freelingo-content';
  schema_version: number;
  language: string;
  course: Course;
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
