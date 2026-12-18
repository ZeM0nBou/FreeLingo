import { describe, expect, it } from 'vitest';
import { inline, renderMarkdown } from '../src/lib/markdown';

describe('mini Markdown', () => {
  it('met en gras et en italique', () => {
    expect(inline('**-ul** et *băiat*')).toBe('<strong>-ul</strong> et <em>băiat</em>');
  });

  it('fait des paragraphes et des listes', () => {
    const html = renderMarkdown('Ligne un\nsuite.\n\n- a\n- b');
    expect(html).toBe('<p>Ligne un suite.</p><ul><li>a</li><li>b</li></ul>');
  });

  it('échappe le HTML du contenu', () => {
    expect(renderMarkdown('<script>alert(1)</script>')).toBe('<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>');
  });

  it('garde les flèches et les accents', () => {
    expect(inline('*casă* → *casa*')).toBe('<em>casă</em> → <em>casa</em>');
  });
});
