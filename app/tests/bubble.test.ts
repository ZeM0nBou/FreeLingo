import { describe, expect, it } from 'vitest';
import { BUBBLE_FULL, BUBBLE_MAX, BUBBLE_MIN, bubbleHue, bubbleSize } from '../src/lib/stats';

describe('pastille des règles', () => {
  it('grandit avec le nombre de réponses, puis plafonne', () => {
    expect(bubbleSize(0)).toBe(BUBBLE_MIN);
    expect(bubbleSize(10)).toBeGreaterThan(bubbleSize(5));
    expect(bubbleSize(50)).toBeGreaterThan(bubbleSize(10));
    expect(bubbleSize(BUBBLE_FULL)).toBe(BUBBLE_MAX);
    expect(bubbleSize(BUBBLE_FULL * 3)).toBe(BUBBLE_MAX);
  });
  it('passe du rouge au vert selon la réussite', () => {
    expect(bubbleHue(0)).toBe(0);
    expect(bubbleHue(0.4)).toBe(0);
    expect(bubbleHue(0.65)).toBe(60);
    expect(bubbleHue(0.9)).toBe(120);
    expect(bubbleHue(1)).toBe(120);
  });
});
