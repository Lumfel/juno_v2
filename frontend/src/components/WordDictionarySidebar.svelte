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
  let entries = $state<DictionaryEntry[]>([]);
  let crossMatches = $state<DictionaryEntry[]>([]);
  let resolvedLemma = $state('');
  let elapsedMs = $state('0.0');
  let lastExternal = '';

  async function runSearch(qText = query) {
    const t0 = performance.now();
    const cleaned = qText.trim();
    try {
      if (cleaned) {
        const lk = await lookupDictionaryWord(cleaned, lang);
        resolvedLemma = lk.resolved_lemma && lk.resolved_lemma !== cleaned.toLowerCase() ? lk.resolved_lemma : '';
        entries = [...lk.exact, ...lk.related];
        crossMatches = lk.cross_matches;
      } else {
        resolvedLemma = '';
        const res = await searchDictionary({
          q: '',
          lang,
          limit: 28
        });
        entries = res.entries;
        crossMatches = [];
      }
      elapsedMs = Math.max(0.1, performance.now() - t0).toFixed(1);
    } catch {
      entries = [];
      crossMatches = [];
      resolvedLemma = '';
    }
  }

  async function handleSendFlashcard(entry: DictionaryEntry) {
    const front = entry.phonetic ? `${entry.word} ${entry.phonetic}` : entry.word;
    const parts = entry.definitions.map((d, idx) => `${idx + 1}. ${d}`);
    if (entry.examples[0]) parts.push(`Example: "${entry.examples[0]}"`);
    const tags = [entry.lang, entry.part_of_speech, sourceLabel].filter(Boolean).join(', ');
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
    placeholder="Define EN, HIL, TL, or ES word…"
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

  <div class="wdict-meta">
    <span>{entries.length} entries · {elapsedMs} ms</span>
    {#if resolvedLemma}
      <span>→ {resolvedLemma}</span>
    {:else}
      <span>Double-click word</span>
    {/if}
  </div>

  {#if crossMatches.length > 0}
    <div class="cross-box inner-fill">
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
      <div class="wdict-empty">No match for "{query}".</div>
    {:else}
      {#each entries as entry (entry.id)}
        <article class="wdict-card inner-fill">
          <div class="wc-head">
            <div class="wc-title">
              <strong class="wc-word">{entry.word}</strong>
              {#if entry.phonetic}
                <span class="wc-phon">{entry.phonetic}</span>
              {/if}
            </div>
            <span class="wc-pos">{entry.part_of_speech}</span>
          </div>

          <ol class="wc-defs">
            {#each entry.definitions as defn}
              <li>{defn}</li>
            {/each}
          </ol>

          {#if entry.examples[0]}
            <p class="wc-ex">“{entry.examples[0]}”</p>
          {/if}

          {#if entry.synonyms.length > 0 || entry.antonyms.length > 0}
            <div class="chip-wrap">
              {#each entry.synonyms.slice(0, 4) as syn}
                <button
                  type="button"
                  class="wchip"
                  title="Synonym"
                  onclick={() => {
                    query = syn;
                    void runSearch(syn);
                  }}
                >
                  ≈ {syn}
                </button>
              {/each}
              {#each entry.antonyms.slice(0, 2) as ant}
                <button
                  type="button"
                  class="wchip ant"
                  title="Antonym"
                  onclick={() => {
                    query = ant;
                    void runSearch(ant);
                  }}
                >
                  ≠ {ant}
                </button>
              {/each}
            </div>
          {/if}

          <div class="wc-foot">
            <button
              type="button"
              class="fc-btn"
              title="Send to Flashcards"
              aria-label="Send to Flashcards"
              onclick={() => void handleSendFlashcard(entry)}
            >
              + Flashcard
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
    border-radius: 10px;
    padding: 7px 8px;
  }
  .wdict-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .wdict-empty {
    font-size: 11.5px;
    color: var(--muted);
    text-align: center;
    padding: 18px 8px;
  }
  .wdict-card {
    border-radius: 12px;
    padding: 10px 11px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .wc-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 6px;
  }
  .wc-title {
    display: flex;
    align-items: baseline;
    gap: 6px;
    flex-wrap: wrap;
  }
  .wc-word {
    font-size: 13.5px;
    color: var(--ink);
  }
  .wc-phon {
    font-size: 11px;
    color: var(--muted);
    font-family: ui-monospace, 'Cascadia Mono', monospace;
  }
  .wc-pos {
    font-size: 10.5px;
    font-style: italic;
    color: var(--accent);
  }
  .wc-defs {
    margin: 0;
    padding-left: 16px;
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-size: 12px;
    line-height: 1.45;
    color: var(--ink);
  }
  .wc-ex {
    margin: 0;
    font-size: 11px;
    font-style: italic;
    color: var(--muted);
  }
  .chip-wrap {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .wchip {
    padding: 2px 7px;
    border-radius: 999px;
    font-size: 10.5px;
    color: var(--ink);
    background: rgba(var(--accent-rgb), 0.14);
    border: 1px solid rgba(var(--accent-rgb), 0.22);
  }
  .wchip.ant {
    background: rgba(239, 68, 68, 0.12);
    border-color: rgba(239, 68, 68, 0.25);
  }
  .wc-foot {
    display: flex;
    justify-content: flex-end;
  }
  .fc-btn {
    padding: 3px 8px;
    border-radius: 999px;
    font-size: 10.5px;
    color: var(--ink);
    background: rgba(var(--bg-rgb), 0.35);
    border: 1px solid rgba(var(--accent-rgb), 0.2);
  }
</style>
