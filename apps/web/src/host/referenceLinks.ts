import type { PromptContext } from '@cad/core/prompt';

/** Preserve original references in the prompt; append aliases for just its picks. */
export async function referenceLinks(context: PromptContext): Promise<string[]> {
  const documents = new Map<string, Set<string>>();
  for (const part of context.parts) {
    if (part.kind !== 'reference' || part.reference.resource.kind !== 'cad-model' ||
        part.reference.target.kind !== 'cad-selector') continue;
    const id = part.reference.resource.path;
    const refs = documents.get(id) || new Set<string>();
    for (const ref of part.reference.target.selectors) refs.add(ref);
    documents.set(id, refs);
  }
  const rows: string[] = [];
  for (const [id, refs] of documents) {
    const selected = [...refs];
    for (let start = 0; start < selected.length; start += 128) {
      const answer = await fetch('/api/v1/local/reference-links', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id, refs: selected.slice(start, start + 128) })
      });
      if (!answer.ok) continue;
      const result = await answer.json() as { links: { ref: string; url: string }[] };
      for (const { ref, url } of result.links) rows.push(ref + ' -> ' + url);
    }
  }
  return rows;
}
