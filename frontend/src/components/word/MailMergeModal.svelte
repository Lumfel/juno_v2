<script lang="ts">
  import { portal } from '../../lib/portal';
  import { escapeHtml, sanitizeDocumentHtml } from '../../lib/sanitizeHtml';
  import { runDocumentMailMerge, type DocTrackExportMode } from '../../lib/bridge';

  interface Props {
    open: boolean;
    docId: number | null;
    docTitle: string;
    templateHtml: string;
    trackMode: DocTrackExportMode;
    onInsertPlaceholder: (token: string) => void;
    onNotify: (msg: string) => void;
    onClose: () => void;
  }

  let { open, docId, docTitle, templateHtml, trackMode, onInsertPlaceholder, onNotify, onClose }: Props = $props();

  let csvFileName = $state('');
  let columns = $state<string[]>([]);
  let rows = $state<Array<Record<string, string>>>([]);
  let previewIdx = $state(0);
  let filenameColumn = $state('');
  let busy = $state(false);
  let errorMsg = $state('');

  function parseCsvOffline(text: string): { headers: string[]; data: Array<Record<string, string>> } {
    const clean = text.replace(/^\uFEFF/, '');
    const matrix: string[][] = [];
    let row: string[] = [];
    let field = '';
    let inQuotes = false;

    for (let i = 0; i < clean.length; i += 1) {
      const ch = clean[i];
      if (inQuotes) {
        if (ch === '"') {
          if (clean[i + 1] === '"') {
            field += '"';
            i += 1;
          } else {
            inQuotes = false;
          }
        } else {
          field += ch;
        }
      } else if (ch === '"') {
        inQuotes = true;
      } else if (ch === ',') {
        row.push(field.trim());
        field = '';
      } else if (ch === '\r' || ch === '\n') {
        if (ch === '\r' && clean[i + 1] === '\n') i += 1;
        row.push(field.trim());
        if (row.some((cell) => cell.length > 0)) matrix.push(row);
        row = [];
        field = '';
      } else {
        field += ch;
      }
    }
    if (field.length > 0 || row.length > 0) {
      row.push(field.trim());
      if (row.some((cell) => cell.length > 0)) matrix.push(row);
    }

    if (matrix.length < 2) return { headers: [], data: [] };
    const headers = matrix[0].map((h, idx) => h.replace(/[^A-Za-z0-9 _-]/g, '').trim() || `col_${idx + 1}`);
    const data: Array<Record<string, string>> = [];
    for (const rawRow of matrix.slice(1, 201)) {
      const obj: Record<string, string> = {};
      headers.forEach((h, idx) => {
        obj[h] = (rawRow[idx] ?? '').replace(/\u0000/g, '');
      });
      data.push(obj);
    }
    return { headers, data };
  }

  async function handleCsvUpload(e: Event) {
    const inp = e.currentTarget as HTMLInputElement;
    const file = inp.files?.[0];
    inp.value = '';
    if (!file) return;
    errorMsg = '';
    if (file.size > 5 * 1024 * 1024) {
      errorMsg = 'CSV file exceeds 5 MB limit.';
      return;
    }
    try {
      const txt = await file.text();
      const parsed = parseCsvOffline(txt);
      if (parsed.headers.length === 0 || parsed.data.length === 0) {
        errorMsg = 'CSV must contain a header row and at least 1 data row.';
        return;
      }
      csvFileName = file.name;
      columns = parsed.headers;
      rows = parsed.data;
      previewIdx = 0;
      filenameColumn = parsed.headers[0] || '';
    } catch {
      errorMsg = 'Could not read CSV file.';
    }
  }

  const previewHtml = $derived.by(() => {
    if (rows.length === 0) return sanitizeDocumentHtml(templateHtml);
    const activeRow = rows[Math.min(previewIdx, rows.length - 1)] ?? {};
    const ci = new Map<string, string>();
    for (const [k, v] of Object.entries(activeRow)) {
      ci.set(k.trim().toLowerCase(), v);
    }
    const substituted = templateHtml.replace(/\{\{\s*([^{}]+?)\s*\}\}/g, (full, rawKey: string) => {
      const key = rawKey.trim().toLowerCase();
      return ci.has(key) ? escapeHtml(ci.get(key) ?? '') : full;
    });
    return sanitizeDocumentHtml(substituted);
  });

  async function exportMerged(fmt: 'docx_zip' | 'html_pack') {
    if (docId === null || rows.length === 0 || busy) return;
    busy = true;
    errorMsg = '';
    try {
      const { blob, filename } = await runDocumentMailMerge(docId, {
        rows,
        output_format: fmt,
        filename_column: filenameColumn,
        track_mode: trackMode
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
      onNotify(
        fmt === 'docx_zip'
          ? `Exported ${rows.length} merged .docx files (${filename}).`
          : `Exported printable HTML/PDF merge pack (${rows.length} pages).`
      );
    } catch (err) {
      errorMsg = err instanceof Error ? err.message : 'Mail Merge export failed.';
    } finally {
      busy = false;
    }
  }
</script>

{#if open}
  <div use:portal class="mm-portal no-print">
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="mm-backdrop" onclick={onClose}>
      <div
        class="mm-modal aerogel-rain"
        role="dialog"
        tabindex="-1"
        aria-label="Offline CSV Mail Merge"
        onclick={(e) => e.stopPropagation()}
        onkeydown={(e) => e.key === 'Escape' && onClose()}
      >
        <div class="mm-head hairline-b">
          <div>
            <strong>Offline CSV Mail Merge</strong>
            <small>Substitute <code>{'{{column}}'}</code> placeholders locally from any CSV (sanitized, up to 200 rows)</small>
          </div>
          <button type="button" class="mm-btn inner-fill" onclick={onClose}>×</button>
        </div>

        <div class="mm-body">
          <div class="mm-upload-row">
            <label class="mm-file-lbl orange-pop-cta">
              <span>⬆ Choose Local .csv</span>
              <input type="file" accept=".csv,text/csv" onchange={handleCsvUpload} hidden />
            </label>
            {#if csvFileName}
              <span class="mm-meta"><strong>{csvFileName}</strong> · {rows.length} rows · {columns.length} columns</span>
            {:else}
              <span class="mm-meta">Document: <strong>{docTitle || 'Untitled'}</strong></span>
            {/if}
          </div>

          {#if errorMsg}
            <div class="mm-err">{errorMsg}</div>
          {/if}

          {#if columns.length > 0}
            <div class="mm-fields">
              <span class="mm-lbl">Click to insert placeholder into document:</span>
              <div class="mm-chips">
                {#each columns as col (col)}
                  <button
                    type="button"
                    class="mm-chip inner-fill"
                    onclick={() => {
                      onInsertPlaceholder(`{{${col}}}`);
                      onNotify(`Inserted {{${col}}} into document.`);
                    }}
                  >
                    + {'{{'}{col}{'}}'}
                  </button>
                {/each}
              </div>
            </div>

            <div class="mm-preview-head">
              <div class="mm-nav">
                <button type="button" class="mm-btn inner-fill" disabled={previewIdx <= 0} onclick={() => (previewIdx -= 1)}>‹ Prev</button>
                <span>Row <strong>{previewIdx + 1}</strong> of <strong>{rows.length}</strong></span>
                <button type="button" class="mm-btn inner-fill" disabled={previewIdx >= rows.length - 1} onclick={() => (previewIdx += 1)}>Next ›</button>
              </div>
              <label class="mm-fn-sel">
                <span>Filename field</span>
                <select class="mm-sel inner-fill" bind:value={filenameColumn}>
                  <option value="">Row number only</option>
                  {#each columns as col}
                    <option value={col}>{col}</option>
                  {/each}
                </select>
              </label>
            </div>

            <div class="mm-preview-paper">
              {@html previewHtml}
            </div>
          {:else}
            <div class="mm-empty">
              <p>Upload a <code>.csv</code> spreadsheet (e.g., columns <code>name, email, role</code>) and place <code>{'{{name}}'}</code> inside your document.</p>
            </div>
          {/if}
        </div>

        <div class="mm-foot hairline-t">
          <button type="button" class="mm-btn inner-fill" onclick={onClose}>Close</button>
          <div class="mm-foot-acts">
            <button
              type="button"
              class="mm-btn inner-fill"
              disabled={rows.length === 0 || busy}
              onclick={() => void exportMerged('html_pack')}
            >
              📄 Export Printable HTML/PDF Pack
            </button>
            <button
              type="button"
              class="orange-pop-cta mm-cta"
              disabled={rows.length === 0 || busy}
              onclick={() => void exportMerged('docx_zip')}
            >
              {busy ? 'Merging…' : `📦 Export ${rows.length || ''} Individual .docx (.zip)`}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
{/if}

<style>
  .mm-portal {
    position: fixed;
    inset: 0;
    z-index: 9500;
  }
  .mm-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(5, 8, 18, 0.64);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .mm-modal {
    width: min(760px, 95vw);
    max-height: 86vh;
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    color: var(--ink);
  }
  .mm-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 16px;
  }
  .mm-head strong {
    display: block;
    font-size: 14px;
  }
  .mm-head small {
    font-size: 11px;
    color: var(--muted);
  }
  .mm-body {
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
    overflow-y: auto;
  }
  .mm-upload-row {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
  }
  .mm-file-lbl {
    padding: 6px 14px;
    border-radius: 9px;
    font-size: 12px;
    font-weight: 700;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
  }
  .mm-meta {
    font-size: 12px;
    color: var(--muted);
  }
  .mm-err {
    padding: 8px 10px;
    border-radius: 8px;
    background: rgba(239, 68, 68, 0.16);
    color: var(--danger-soft);
    font-size: 12px;
  }
  .mm-fields {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .mm-lbl {
    font-size: 11px;
    color: var(--muted);
  }
  .mm-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .mm-chip {
    padding: 4px 9px;
    border-radius: 999px;
    font-size: 11px;
    font-family: Consolas, monospace;
    color: var(--accent);
  }
  .mm-preview-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    flex-wrap: wrap;
    font-size: 12px;
  }
  .mm-nav {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .mm-fn-sel {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 11.5px;
    color: var(--muted);
  }
  .mm-sel {
    padding: 4px 8px;
    border-radius: 7px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .mm-preview-paper {
    background: #ffffff;
    color: #111827;
    padding: 20px 24px;
    border-radius: 10px;
    max-height: 290px;
    overflow-y: auto;
    border: 1px solid rgba(100, 116, 139, 0.35);
    font-size: 12.5px;
    line-height: 1.55;
  }
  .mm-empty {
    padding: 28px 16px;
    text-align: center;
    font-size: 12.5px;
    color: var(--muted);
    border: 1px dashed rgba(var(--accent-rgb), 0.28);
    border-radius: 12px;
  }
  .mm-foot {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 10px 16px;
    flex-wrap: wrap;
  }
  .mm-foot-acts {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .mm-btn {
    padding: 5px 11px;
    border-radius: 8px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .mm-cta {
    padding: 6px 14px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 700;
  }
</style>
