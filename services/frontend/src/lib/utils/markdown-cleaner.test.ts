
import { cleanMarkdownResponse } from './markdown-cleaner';

describe('cleanMarkdownResponse', () => {
  it('removes empty bullet points on their own lines', () => {
    const input = `
* Item 1
*
* Item 2
-
- Item 3
`;
    const expected = `
* Item 1
* Item 2
- Item 3
`.trim();

    expect(cleanMarkdownResponse(input)).toBe(expected);
  });

  it('compacts lists with excessive newlines between items', () => {
    const input = `
* Item 1

* Item 2

* Item 3
`;
    const expected = `
* Item 1
* Item 2
* Item 3
`.trim();

    expect(cleanMarkdownResponse(input)).toBe(expected);
  });

  it('handles mixed content (paragraphs and lists)', () => {
    const input = `
Here is a list:

* Item A

* Item B

End of list.
`;
    const expected = `
Here is a list:

* Item A
* Item B

End of list.
`.trim();

    expect(cleanMarkdownResponse(input)).toBe(expected);
  });

  it('preserves correct lists', () => {
    const input = `
* Item 1
* Item 2
* Item 3
`.trim();

    expect(cleanMarkdownResponse(input)).toBe(input);
  });

  it('removes empty numbered list items', () => {
    const input = `
1. First
2.
3. Third
`;
    const expected = `
1. First
3. Third
`.trim();

    expect(cleanMarkdownResponse(input)).toBe(expected);
  });

  it('normalizes excessive newlines (3+ becomes 2)', () => {
    const input = 'Paragraph 1\n\n\n\nParagraph 2';
    const expected = 'Paragraph 1\n\nParagraph 2';
    expect(cleanMarkdownResponse(input)).toBe(expected);
  });
});