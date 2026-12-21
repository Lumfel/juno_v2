<script lang="ts">
  import { onMount } from 'svelte';
  import {
    lookupDictionaryWord,
    searchDictionary,
    sendToFlashcards,
    type DictionaryEntry,
    type DictionaryLang
  } from '../lib/bridge';

  interface Props {
    externalWord?: string;
    sourceLabel?: string;
    onNotify: (msg: string) => void;
  }

  let { externalWord = '', sourceLabel = 'Juno Word', onNotify }: Props = $props();

  let query = $state('');
  let lang = $state<'all' | DictionaryLang>('all');
  let era = $state<string>('all');
  let entries = $state<DictionaryEntry[]>([]);
  let crossMatches = $state<DictionaryEntry[]>([]);
  let elapsedMs = $state('0.0');
  let lastExternal = '';

  async function runSearch(qText = query) {
    const t0 = performance.now();
    const cleaned = qText.trim();
    try {
      if (cleaned && era === 'all') {
        const lk = await lookupDictionaryWord(cleaned, lang);
        const combined = [...lk.exact, ...lk.related];
        entries = combined;
        crossMatches = lk.cross_matches;
      } else {
        const res = await searchDictionary({
          q: cleaned,
          lang,
          era,
          slang_only: era === 'slang',
          limit: 28
        });
        entries = res.entries;
        crossMatches = [];
      }
      elapsedMs = Math.max(0.1, performance.now() - t0).toFixed(1);
    } catch {
      entries = [];
      crossMatches = [];
    }
  }

  async function handleSendFlashcard(entry: DictionaryEntry) {
    const front = `${entry.word} (${entry.lang.toUpperCase()}${entry.era ? ` · ${entry.era}` : ''})`;
    const parts = [entry.definition];
    if (entry.plain_meaning) parts.unshift(`Plain meaning: ${entry.plain_meaning}`);
    if (entry.examples[0]) parts.push(`Example: "${entry.examples[0]}"`);
    const tags = [entry.lang, entry.pos, entry.era, sourceLabel].filter(Boolean).join(', ');
    try {
      const res = await sendToFlashcards({
        front,
        back: parts.join('\n'),
        tags,
        deck_name: 'Word & Dictionary'
      });
      onNotify(`Sent "${entry.word}" to Flashcards (${res.deck_name}).`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not send to Flashcards.');
    }
  }

  $effect(() => {
    const incoming = (externalWord || '').trim();
    if (incoming && incoming !== lastExternal) {
      lastExternal = incoming;
      query = incoming;
      era = 'all';
      void runSearch(incoming);
    }
  });

  onMount(() => {
    void runSearch(externalWord || '');
  });
</script>

<div class="wdict-root">
  <input
    type="text"
    bind:value={query}
    oninput={() => void runSearch()}
    placeholder="Define EN, HIL, TL, ES, or slang..."
    class="wdict-in inner-fill"
    aria-label="Dictionary search"
  />

  <div class="wdict-pills">
    {#each (['all', 'en', 'hil', 'tl', 'es'] as const) as lc}
      <button
        type="button"
        class="wpill"
        class:active={lang === lc}
        onclick={() => {
          lang = lc;
          void runSearch();
        }}
      >
        {lc === 'all' ? 'All' : lc.toUpperCase()}
      </button>
    {/each}
  </div>

  <div class="wdict-pills">
    {#each ['all', 'Boomer', 'Gen X', 'Millennial', 'Gen Z'] as e}
      <button
        type="button"
        class="wpill"
        class:active={era === e}
        onclick={() => {
          era = e;
          void runSearch();
        }}
      >
        {e === 'all' ? 'All Eras' : e}
      </button>
    {/each}
  </div>

  <div class="wdict-meta">
    <span>{entries.length} entries · {elapsedMs} ms · 0 AI</span>
    <span>Double-click any word in doc</span>
  </div>

  {#if crossMatches.length > 0}
    <div class="cross-box inner-fill">
      <span class="cross-lbl">Cross-language matches:</span>
      <div class="chip-wrap">
        {#each crossMatches as cm (cm.id)}
          <button
            type="button"
            class="wchip"
            onclick={() => {
              query = cm.word;
              void runSearch(cm.word);
            }}
          >
            {cm.lang.toUpperCase()}: {cm.word}
          </button>
        {/each}
      </div>
    </div>
  {/if}

  <div class="wdict-list">
    {#if entries.length === 0}
      <div class="wdict-empty">No offline match for "{query}". Try a root word or switch language/era.</div>
    {:else}
      {#each entries as entry (entry.id)}
        <article class="wdict-card inner-fill">
          <div class="wc-head">
            <div>
              <strong class="wc-word">{entry.word}</strong>
              <span class="wc-pos">{entry.pos}</span>
            </div>
            <div class="wc-tags">
              <span class="wc-tag">{entry.lang.toUpperCase()}</span>
              {#if entry.era}
                <span class="wc-tag era">{entry.era}</span>
              {/if}
            </div>
          </div>

          {#if entry.plain_meaning}
            <div class="wc-plain">Means: <strong>{entry.plain_meaning}</strong></div>
          {/if}

          <p class="wc-def">{entry.definition}</p>

          {#if entry.examples[0]}
            <p class="wc-ex">“{entry.examples[0]}”</p>
          {/if}

          {#if entry.synonyms.length > 0}
            <div class="chip-wrap">
              {#each entry.synonyms.slice(0, 4) as syn}
                <button
                  type="button"
                  class="wchip"
                  onclick={() => {
                    query = syn;
                    void runSearch(syn);
                  }}
                >
                  ≈ {syn}
                </button>
              {/each}
            </div>
          {/if}

          <div class="wc-foot">
            <button type="button" class="fc-btn" onclick={() => void handleSendFlashcard(entry)}>
              + Send to Flashcards
            </button>
          </div>
        </article>
      {/each}
    {/if}
  </div>
</div>

<style>
  .wdict-root {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .wdict-in {
    width: 100%;
    padding: 7px 11px;
    border-radius: 999px;
    font-size: 12px;
    color: var(--ink);
    outline: none;
  }
  .wdict-in:focus {
    border-color: var(--accent);
  }
  .wdict-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .wpill {
    padding: 3px 8px;
    border-radius: 999px;
    font-size: 10.5px;
    color: var(--muted);
    background: rgba(var(--bg-rgb), 0.3);
    border: 1px solid rgba(var(--accent-rgb), 0.18);
  }
  .wpill.active {
    background: var(--brand);
    color: var(--brand-ink);
    border-color: var(--accent);
    font-weight: 600;
  }
  .wdict-meta {
    display: flex;
    justify-content: space-between;
    font-size: 10.5px;
    color: var(--muted);
  }
  .cross-box {
    padding: 7px 9px;
    border-radius: 10px;
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .cross-lbl {
    font-size: 10.5px;
    color: var(--muted);
  }
  .wdict-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .wdict-empty {
    padding: 16px 10px;
    font-size: 12px;
    color: var(--muted);
    text-align: center;
  }
  .wdict-card {
    padding: 10px 11px;
    border-radius: 12px;
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .wc-head {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 6px;
  }
  .wc-word {
    font-size: 14px;
    color: var(--ink);
  }
  .wc-pos {
    font-size: 10.5px;
    color: var(--muted);
    margin-left: 5px;
    font-style: italic;
  }
  .wc-tags {
    display: flex;
    gap: 4px;
  }
  .wc-tag {
    font-size: 9.5px;
    padding: 2px 6px;
    border-radius: 999px;
    background: rgba(var(--brand-rgb), 0.24);
    color: var(--ink);
  }
  .wc-tag.era {
    background: rgba(var(--accent-rgb), 0.22);
    color: var(--accent);
    font-weight: 600;
  }
  .wc-plain {
    font-size: 11px;
    color: var(--accent);
  }
  .wc-def {
    margin: 0;
    font-size: 11.5px;
    line-height: 1.45;
    color: var(--ink);
  }
  .wc-ex {
    margin: 0;
    font-size: 11px;
    color: var(--muted);
    font-style: italic;
  }
  .chip-wrap {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .wchip {
    font-size: 10px;
    padding: 2px 7px;
    border-radius: 999px;
    border: 1px solid rgba(var(--accent-rgb), 0.2);
    background: rgba(var(--bg-rgb), 0.3);
    color: var(--ink);
  }
  .wc-foot {
    margin-top: 2px;
    display: flex;
    justify-content: flex-end;
  }
  .fc-btn {
    font-size: 10.5px;
    padding: 3px 9px;
    border-radius: 999px;
    background: rgba(var(--brand-rgb), 0.28);
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.28);
  }
  .fc-btn:hover {
    background: var(--brand);
    color: var(--brand-ink);
  }
</style>
