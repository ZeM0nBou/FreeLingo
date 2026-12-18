import { describe, expect, it } from 'vitest';
import { Rating, State } from 'ts-fsrs';
import {
  adjustForErrors,
  buildCards,
  dueCards,
  ratingFor,
  replayRule,
  ruleRetrievability,
  serializeCard,
  deserializeCard,
} from '../src/lib/srs/srs';
import type { AnswerRecord } from '../src/lib/storage/types';

const DAY = 86_400_000;
let k = 0;
const ans = (exercise_id: string, date: string, correct = true, extra: Partial<AnswerRecord> = {}): AnswerRecord => ({
  id: `a${++k}`, profile_id: 'p1', language: 'ro', date, exercise_id, rule_id: 'R02',
  answer: 'x', correct, error_type: correct ? 'aucune' : 'autre', duration_ms: 1000, ...extra,
});
const days = (card: { due: Date; last_review?: Date }) => Math.round((card.due.getTime() - card.last_review!.getTime()) / DAY);

describe('révisions FSRS', () => {
  it('note une réponse : fausse, aidée ou juste', () => {
    expect(ratingFor({ correct: false })).toBe(Rating.Again);
    expect(ratingFor({ correct: true, hint_used: true })).toBe(Rating.Hard);
    expect(ratingFor({ correct: true, diacritics_warning: true })).toBe(Rating.Hard);
    expect(ratingFor({ correct: true })).toBe(Rating.Good);
  });

  it('une bonne réponse espace la révision de plusieurs jours, une erreur la ramène dès le lendemain', () => {
    const ok = replayRule([ans('E00001', '2026-12-01T10:00:00Z')]).get('E00001')!;
    const ko = replayRule([ans('E00002', '2026-12-01T10:00:00Z', false)]).get('E00002')!;
    expect(days(ok)).toBeGreaterThanOrEqual(2);
    expect(days(ko)).toBe(1);
    expect(ko.due.getTime()).toBeLessThan(ok.due.getTime());
  });

  it('les intervalles grandissent quand on répond juste à chaque révision', () => {
    const a1 = ans('E00001', '2026-12-01T10:00:00Z');
    const c1 = replayRule([a1]).get('E00001')!;
    const a2 = ans('E00001', c1.due.toISOString());
    const c2 = replayRule([a1, a2]).get('E00001')!;
    expect(days(c2)).toBeGreaterThan(days(c1));
  });

  it("une révision fait avancer la carte de l'exercice dû, pas celle de l'exercice servi", () => {
    const cards = replayRule([
      ans('E00001', '2026-12-01T10:00:00Z'),
      ans('E00005', '2026-12-04T10:00:00Z', true, { review_of: 'E00001' }),
    ]);
    expect(cards.has('E00005')).toBe(false);
    expect(cards.get('E00001')!.reps).toBe(2);
  });

  it('raccourcit les intervalles des règles souvent ratées', () => {
    const base = replayRule([ans('E00001', '2026-12-01T10:00:00Z')]).get('E00001')!;
    const long = { ...base, state: State.Review, due: new Date(base.last_review!.getTime() + 10 * DAY) };
    expect(days(adjustForErrors(long, 0.1))).toBe(10);
    expect(days(adjustForErrors(long, 0.5))).toBe(5);
    expect(days(adjustForErrors(long, 0.9))).toBe(4); // jamais moins de 40 %
  });

  it('le calcul est reproductible et ne dépend pas de l’ordre d’arrivée', () => {
    const list = [ans('E00001', '2026-12-01T10:00:00Z'), ans('E00001', '2026-12-05T10:00:00Z', false)];
    const a = buildCards('p1', 'ro', list);
    const b = buildCards('p1', 'ro', [...list].reverse());
    expect(a).toEqual(b);
    expect(a[0].rule_id).toBe('R02');
  });

  it('sérialise et relit une carte sans perte', () => {
    const card = replayRule([ans('E00001', '2026-12-01T10:00:00Z')]).get('E00001')!;
    expect(deserializeCard(serializeCard(card))).toEqual(card);
  });

  it("liste les cartes dues aujourd'hui, les plus en retard d'abord, et estime le souvenir", () => {
    const cards = buildCards('p1', 'ro', [
      ans('E00001', '2026-12-01T10:00:00Z', false),
      ans('E00002', '2026-12-02T10:00:00Z', false),
      ans('E00003', '2026-12-10T10:00:00Z'),
    ]);
    // à 9 h, E00003 (dû à 10 h, intervalle raccourci par les erreurs de la règle) ne l'est pas encore
    const due = dueCards(cards, new Date('2026-12-11T09:00:00Z'), new Date('2026-12-11T09:00:00Z'));
    expect(due.map((c) => c.exercise_id)).toEqual(['E00001', 'E00002']);
    const r = ruleRetrievability(cards, 'R02', new Date('2026-12-11T09:00:00Z'))!;
    expect(r).toBeGreaterThan(0);
    expect(r).toBeLessThan(1);
    expect(ruleRetrievability(cards, 'R05', new Date())).toBeNull();
  });
});
