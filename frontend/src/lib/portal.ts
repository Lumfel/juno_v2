/**
 * Lightweight Svelte portal action that mounts floating popovers/dropdowns
 * directly under `document.body` so ancestor `backdrop-filter`, `transform`,
 * or `overflow: hidden` stacking contexts never clip or cover them.
 */
export function portal(node: HTMLElement) {
  if (typeof document !== 'undefined' && node.parentNode !== document.body) {
    document.body.appendChild(node);
  }
  return {
    destroy() {
      if (node.parentNode) {
        node.parentNode.removeChild(node);
      }
    }
  };
}
