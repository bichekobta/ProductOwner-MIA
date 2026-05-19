/**
 * Addresses issues like:
 * - Empty list items (bullets with no content)
 * - Excessive newlines between list items causing "double spacing"
 * - Trailing/leading whitespace issues
 */
export function cleanMarkdownResponse(markdown: string): string {
  if (!markdown) return '';

  // 1. Remove empty list items (e.g., "* ", "- ", "1. ") on their own lines
  // Regex looks for: Start of line, optional whitespace, bullet (*, -, +) or number (1.), optional whitespace, end of line
  let cleaned = markdown.replace(/^[\t ]*[\*\-\+](\s*)$/gm, ''); // Bullets
  cleaned = cleaned.replace(/^[\t ]*\d+\.(\s*)$/gm, ''); // Numbered lists

  // 2. Fix "spaced out" lists (double newlines between items)
  // This collapses 2+ newlines into 1 if they are between list items
  // A safer approach for list compaction:
  // Split by lines, process, join back.
  const lines = cleaned.split('\n');
  const resultLines: string[] = [];

  let inList = false;

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const trimLine = line.trim();

    // Check if line is a list item
    const isListItem = /^[\*\-\+] /.test(trimLine) || /^\d+\. /.test(trimLine);
    const isEmpty = trimLine === '';

    if (isListItem) {
      inList = true;
      resultLines.push(line);
    } else if (isEmpty) {
      // If we are in a list, and the NEXT line is also a list item, skip this empty line
      // This compacts the list.
      const nextLine = lines[i + 1];
      const nextIsListItem = nextLine && (/^[\t ]*[\*\-\+] /.test(nextLine.trim()) || /^[\t ]*\d+\. /.test(nextLine.trim()));

      if (inList && nextIsListItem) {
        // Skip this empty line to compact the list
        continue;
      } else {
        // Otherwise keep it (paragraph break or end of list)
        if (!nextIsListItem) inList = false;
        resultLines.push(line);
      }
    } else {
      // Normal text
      inList = false;
      resultLines.push(line);
    }
  }

  cleaned = resultLines.join('\n');

  // 3. Remove 3+ consecutive newlines (normalization)
  cleaned = cleaned.replace(/\n{3,}/g, '\n\n');

  return cleaned.trim();
}