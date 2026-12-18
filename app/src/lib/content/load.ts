import type { ContentBundle } from './types';

/** Version du format de bundle que cette appli sait lire. */
export const SUPPORTED_BUNDLE_VERSION = 1;

export class ContentError extends Error {}

export function checkBundle(data: unknown): ContentBundle {
  const b = data as Partial<ContentBundle>;
  if (!b || b.format !== 'freelingo-content') throw new ContentError('Fichier de contenu non reconnu.');
  if (typeof b.schema_version !== 'number' || b.schema_version > SUPPORTED_BUNDLE_VERSION) {
    throw new ContentError("Ce contenu est plus récent que l'appli : rechargez la page pour la mettre à jour.");
  }
  if (!Array.isArray(b.rules) || !Array.isArray(b.exercises) || !Array.isArray(b.words)) {
    throw new ContentError('Fichier de contenu incomplet.');
  }
  return { glossary: [], ...b } as ContentBundle;
}

export async function loadContent(base: string = import.meta.env.BASE_URL): Promise<ContentBundle> {
  const res = await fetch(`${base}content/content.json`, { cache: 'no-cache' });
  if (!res.ok) throw new ContentError(`Contenu introuvable (${res.status}).`);
  return checkBundle(await res.json());
}
