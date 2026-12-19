import type { ContentBundle, CoursesIndex } from './types';

/** Version du format de bundle que cette appli sait lire. */
export const SUPPORTED_BUNDLE_VERSION = 2;

export class ContentError extends Error {}

export function checkBundle(data: unknown): ContentBundle {
  const b = data as Partial<ContentBundle>;
  if (!b || b.format !== 'freelingo-content') throw new ContentError('Fichier de contenu non reconnu.');
  if (typeof b.schema_version !== 'number' || b.schema_version > SUPPORTED_BUNDLE_VERSION) {
    throw new ContentError("Ce contenu est plus récent que l'appli : rechargez la page pour la mettre à jour.");
  }
  if (b.schema_version < SUPPORTED_BUNDLE_VERSION || !b.course) {
    throw new ContentError('Contenu dans un ancien format : rechargez la page.');
  }
  if (!Array.isArray(b.rules) || !Array.isArray(b.exercises) || !Array.isArray(b.words)) {
    throw new ContentError('Fichier de contenu incomplet.');
  }
  return { glossary: [], ...b } as ContentBundle;
}

export function checkIndex(data: unknown): CoursesIndex {
  const i = data as Partial<CoursesIndex>;
  if (!i || i.format !== 'freelingo-courses' || !Array.isArray(i.courses)) {
    throw new ContentError('Liste des cours non reconnue.');
  }
  if (!i.courses.length) throw new ContentError('Aucun cours publié pour le moment.');
  return i as CoursesIndex;
}

export async function loadIndex(base: string = import.meta.env.BASE_URL): Promise<CoursesIndex> {
  const res = await fetch(`${base}content/index.json`, { cache: 'no-cache' });
  if (!res.ok) throw new ContentError(`Liste des cours introuvable (${res.status}).`);
  return checkIndex(await res.json());
}

export async function loadContent(file: string, base: string = import.meta.env.BASE_URL): Promise<ContentBundle> {
  const res = await fetch(`${base}content/${file}`, { cache: 'no-cache' });
  if (!res.ok) throw new ContentError(`Contenu introuvable (${res.status}).`);
  return checkBundle(await res.json());
}

/** Cours choisi sur cet appareil (simple préférence d'affichage, pas une donnée de progression). */
export const CURRENT_COURSE_KEY = 'freelingo-cours';

/** Le cours à ouvrir : celui choisi avant s'il existe encore, sinon le premier de la liste. */
export function pickCourse(index: CoursesIndex, preferred: string | null): CoursesIndex['courses'][number] {
  return index.courses.find((c) => c.language === preferred) ?? index.courses[0];
}
