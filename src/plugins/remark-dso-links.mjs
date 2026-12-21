/**
 * Remark plugin: a gyökér-relatív (`/wiki/...`, `/media/...`) Markdown linkeket és
 * képeket ellátja a GitHub Pages `base` előtaggal.
 *
 * Így a tartalomban mindig `base` nélküli útvonalat írunk, és az oldal
 * projekt-oldalként (`/heredur/`) és saját domainen (`/`) is működik.
 */

/** @param {{ base?: string }} [options] */
export default function remarkDsoLinks(options = {}) {
  const base = normalizeBase(options.base);

  const prefix = (url) => {
    if (typeof url !== 'string' || !url.startsWith('/') || url.startsWith('//')) return url;
    if (!base) return url;
    if (url === base || url.startsWith(base + '/')) return url;
    return base + url;
  };

  const visit = (node) => {
    if (!node || typeof node !== 'object') return;
    if ((node.type === 'link' || node.type === 'image') && typeof node.url === 'string') {
      node.url = prefix(node.url);
    }
    // MDX-ben a JSX attribútumok (pl. <LinkCard href="/wiki/...">) sem mennek át a link-
    // feldolgozáson, ezért ezeket is ellátjuk a base előtaggal.
    if (
      (node.type === 'mdxJsxFlowElement' || node.type === 'mdxJsxTextElement') &&
      Array.isArray(node.attributes)
    ) {
      for (const attribute of node.attributes) {
        if (
          attribute.type === 'mdxJsxAttribute' &&
          typeof attribute.value === 'string' &&
          (attribute.name === 'href' || attribute.name === 'link')
        ) {
          attribute.value = prefix(attribute.value);
        }
      }
    }
    for (const child of node.children ?? []) visit(child);
  };

  return (tree) => visit(tree);
}

/** @param {string | undefined} base */
export function normalizeBase(base) {
  if (!base || base === '/') return '';
  return ('/' + base).replace(/\/+/g, '/').replace(/\/+$/, '');
}
