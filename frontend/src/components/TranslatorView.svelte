<script lang="ts">
  import { onDestroy, onMount, tick } from 'svelte';
  import HoverDiffCard from './HoverDiffCard.svelte';
  import ProofreadSidebar from './ProofreadSidebar.svelte';
  import {
    clearGrammarHighlights,
    computeCardAnchor,
    extractEditorSegments,
    findHoveredFindingAtPoint,
    makeRangeForOffsets,
    paintGrammarHighlights
  } from '../lib/grammarHighlight';
  import {
    addLexiconWord,
    addOfflineDictionaryEntry,
    addPersonalDictionaryWord,
    checkGrammar,
    convertDialect,
    deletePersonalDictionaryWord,
    getDictionaryStats,
    importDictionaryPack,
    listPersonalDictionary,
    quickAddStudyCard,
    searchDictionary,
    translateOffline,
    type DialectCode,
    type DictionaryEntry,
    type DictionaryLang,
    type DictionaryStats,
    type GrammarCheckResult,
    type GrammarFinding,
    type GrammarRegister,
    type LangCode,
    type PersonalDictionaryEntry,
    type TranslationResult
  } from '../lib/bridge';

  interface Props {
    onPolishInChat: (promptText: string) => void;
    onNotify: (msg: string) => void;
  }

  let { onPolishInChat, onNotify }: Props = $props();

  // Top-level tab: Translator | Proofread | Dictionary
  let activeTab = $state<'translate' | 'grammar' | 'dictionary'>('translate');

  // 6-Language Translator state
  type TranslateEngineMode = 'matrix' | 'deep';
  interface DeepOfflineStatus {
    available: boolean;
    runtime_installed: boolean;
    model_dir: string;
    resolved_model_path: string | null;
    device: string;
    compute_type: string;
    vram_gb: number;
    setup_hint: string;
  }

  let sourceLang = $state<LangCode>('hil');
  let targetLang = $state<LangCode>('en');
  let translateMode = $state<TranslateEngineMode>('matrix');
  let deepStatus = $state<DeepOfflineStatus | null>(null);
  let deepFallbackHint = $state('');
  let inputText = $state('Nagakaon ako sang kan-on');
  let result = $state<TranslationResult | null>(null);
  let elapsedMs = $state('0.0');
  let deepDebounceTimer: ReturnType<typeof setTimeout> | null = null;

  // Inline `+ Add word` 6-language lexicon editor state
  let addingWord = $state<string | null>(null);
  let lexEn = $state('');
  let lexTl = $state('');
  let lexHil = $state('');
  let lexFr = $state('');
  let lexEs = $state('');
  let lexJa = $state('');
  let lexJaRomaji = $state('');
  let lexPos = $state('noun');

  // US/UK Grammar & Hover Proofread Lab state
  let grammarDialect = $state<DialectCode>('en-US');
  let grammarRegister = $state<GrammarRegister>('formal');
  let grammarInitial =
    'IT has changed the way how information, communication and services are managed in the community. In the context of residential subdivisions, it is important to note that we must organise our favourite colour notes.';
  let grammarEditorEl = $state<HTMLDivElement | null>(null);
  let grammarResult = $state<GrammarCheckResult | null>(null);
  let grammarMs = $state('0.0');
  let personalDict = $state<PersonalDictionaryEntry[]>([]);
  let dismissedKeys = $state<string[]>([]);
  let hoverCard = $state<{ finding: GrammarFinding; x: number; y: number } | null>(null);
  let hoveredSidebarId = $state<string | null>(null);
  let pointerInCard = false;
  let hoverOpenTimer: ReturnType<typeof setTimeout> | null = null;
  let hoverCloseTimer: ReturnType<typeof setTimeout> | null = null;
  let lastHoverCandidateId: string | null = null;

  // Phase 3 Authoritative Offline Dictionary (`data/dictionary.db`, FTS5)
  interface PackImportSummary {
    filename: string;
    added: number;
    updated: number;
    skipped: number;
    total_entries: number;
    elapsed_ms?: number;
  }

  let dictQuery = $state('');
  let dictLang = $state<'all' | DictionaryLang>('all');
  let dictEntries = $state<DictionaryEntry[]>([]);
  let dictStats = $state<DictionaryStats | null>(null);
  let dictElapsedMs = $state('0.0');
  let dictPackInputEl = $state<HTMLInputElement | null>(null);
  let dictImporting = $state(false);
  let dictImportingName = $state('');
  let dictDragActive = $state(false);
  let dictLastImport = $state<PackImportSummary | null>(null);
  let showAddDictForm = $state(false);
  let newDictWord = $state('');
  let newDictLang = $state<DictionaryLang>('en');
  let newDictPhonetic = $state('');
  let newDictPos = $state('noun');
  let newDictDef = $state('');
  let newDictExample = $state('');

  const LANG_NAMES: Record<LangCode, string> = {
    en: 'English',
    hil: 'Hiligaynon',
    tl: 'Tagalog',
    fr: 'French',
    es: 'Spanish',
    ja: 'Japanese'
  };

  const LANG_ORDER: LangCode[] = ['en', 'hil', 'tl', 'fr', 'es', 'ja'];

  const SAMPLES: Array<{ src: LangCode; dst: LangCode; text: string }> = [
    { src: 'hil', dst: 'en', text: 'Nagakaon ako sang kan-on' },
    { src: 'en', dst: 'hil', text: 'Good morning! I eat rice' },
    { src: 'fr', dst: 'es', text: 'La belle maison' },
    { src: 'en', dst: 'ja', text: 'I eat rice' },
    { src: 'ja', dst: 'en', text: '私はご飯を食べています' },
    { src: 'hil', dst: 'ja', text: 'Maayong aga!' }
  ];

  const visibleGrammarFindings = $derived.by(() => {
    if (!grammarResult) return [];
    const set = new Set(dismissedKeys);
    return grammarResult.findings.filter((f) => !set.has(`${f.rule_id}::${f.original.toLowerCase()}`));
  });

  async function fetchDeepStatus() {
    try {
      const res = await fetch('/api/translate/deep-status');
      if (res.ok) {
        deepStatus = (await res.json()) as DeepOfflineStatus;
      }
    } catch {
      // ignore transient status errors
    }
  }

  async function runTranslate() {
    const text = inputText.trim();
    if (!text) {
      result = null;
      deepFallbackHint = '';
      return;
    }
    const t0 = performance.now();
    try {
      if (translateMode === 'matrix') {
        deepFallbackHint = '';
        result = await translateOffline(text, sourceLang, targetLang);
      } else {
        const res = await fetch('/api/translate', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            text,
            source_lang: sourceLang,
            target_lang: targetLang,
            mode: 'deep'
          })
        });
        if (!res.ok) {
          throw new Error((await res.text().catch(() => res.statusText)) || `HTTP ${res.status}`);
        }
        const data = (await res.json()) as TranslationResult;
        result = data;
        deepFallbackHint =
          typeof data.stages?.['deep_fallback_hint'] === 'string'
            ? String(data.stages['deep_fallback_hint'])
            : '';
      }
      elapsedMs = Math.max(0.1, performance.now() - t0).toFixed(1);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Translator request failed.');
    }
  }

  function handleTranslateInput() {
    if (deepDebounceTimer) {
      clearTimeout(deepDebounceTimer);
      deepDebounceTimer = null;
    }
    if (translateMode === 'deep') {
      deepDebounceTimer = setTimeout(() => {
        void runTranslate();
      }, 220);
    } else {
      void runTranslate();
    }
  }

  function setTranslateMode(next: TranslateEngineMode) {
    if (translateMode === next) return;
    translateMode = next;
    if (next === 'deep' && !deepStatus) {
      void fetchDeepStatus();
    }
    void runTranslate();
  }

  function swapLangs() {
    const tmp = sourceLang;
    sourceLang = targetLang;
    targetLang = tmp;
    void runTranslate();
  }

  function startAddWord(word: string) {
    addingWord = word;
    lexEn = sourceLang === 'en' ? word : '';
    lexTl = sourceLang === 'tl' ? word : '';
    lexHil = sourceLang === 'hil' ? word : '';
    lexFr = sourceLang === 'fr' ? word : '';
    lexEs = sourceLang === 'es' ? word : '';
    lexJa = sourceLang === 'ja' ? word : '';
    lexJaRomaji = '';
    lexPos = 'noun';
  }

  async function saveLexiconWord() {
    const en = lexEn.trim() || addingWord || '';
    const tl = lexTl.trim() || en;
    const hil = lexHil.trim() || tl;
    if (!en) return;
    try {
      await addLexiconWord({
        en,
        tl,
        hil,
        fr: lexFr.trim(),
        es: lexEs.trim(),
        ja: lexJa.trim(),
        ja_romaji: lexJaRomaji.trim(),
        pos: lexPos
      });
      const saved = addingWord;
      addingWord = null;
      await runTranslate();
      onNotify(`Saved "${saved}" to local 6-language SQLite FTS5 lexicon.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not save lexicon entry.');
    }
  }

  function handoffPolish() {
    const src = inputText.trim();
    if (!src) return;
    const draft = result?.translated_text || '';
    onPolishInChat(
      `Polish this ${LANG_NAMES[sourceLang]} → ${LANG_NAMES[targetLang]} translation naturally:\nSource: "${src}"\nDraft: "${draft}"`
    );
  }

  async function sendTranslationToFlashcards() {
    const src = inputText.trim();
    const dst = result?.translated_text?.trim() || '';
    if (!src || !dst) return;
    try {
      const back = result?.romaji ? `${dst}\nRomaji: ${result.romaji}` : dst;
      const res = await quickAddStudyCard({
        front: `${src} (${sourceLang.toUpperCase()} → ${targetLang.toUpperCase()})`,
        back,
        tags: `${sourceLang}, ${targetLang}, translator`,
        deck_name: 'Translator Vocabulary'
      });
      onNotify(`Sent translation to Flashcards (${res.deck_name}).`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not send to Flashcards.');
    }
  }

  async function sendDictEntryToFlashcards(entry: DictionaryEntry) {
    const parts = entry.definitions.map((d, idx) => `${idx + 1}. ${d}`);
    if (entry.examples[0]) parts.push(`Example: "${entry.examples[0]}"`);
    try {
      const res = await quickAddStudyCard({
        front: entry.phonetic ? `${entry.word} ${entry.phonetic}` : entry.word,
        back: parts.join('\n'),
        tags: [entry.lang, entry.part_of_speech, 'dictionary'].filter(Boolean).join(', '),
        deck_name: 'Word & Dictionary'
      });
      onNotify(`Sent "${entry.word}" to Flashcards (${res.deck_name}).`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not send to Flashcards.');
    }
  }

  // ------------------------------------------------------------------
  // US/UK Pure-Algorithm Hover Grammar & Proofread Lab Actions
  // ------------------------------------------------------------------
  function paintLabHighlights() {
    paintGrammarHighlights(
      grammarEditorEl,
      visibleGrammarFindings,
      hoveredSidebarId || hoverCard?.finding.id || null
    );
  }

  async function runGrammarCheck() {
    const text = grammarEditorEl ? extractEditorSegments(grammarEditorEl).text : grammarInitial;
    const t0 = performance.now();
    try {
      grammarResult = await checkGrammar(text, grammarDialect, grammarRegister);
      grammarMs = Math.max(0.1, performance.now() - t0).toFixed(1);
      await tick();
      paintLabHighlights();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Grammar check failed.');
    }
  }

  async function runOfflineDictSearch() {
    const t0 = performance.now();
    try {
      const res = await searchDictionary({
        q: dictQuery.trim(),
        lang: dictLang,
        limit: 48
      });
      dictEntries = res.entries;
      dictElapsedMs = Math.max(0.1, performance.now() - t0).toFixed(1);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Offline dictionary search failed.');
    }
  }

  async function openDictionaryTab() {
    activeTab = 'dictionary';
    hoverCard = null;
    clearGrammarHighlights();
    try {
      const [st] = await Promise.all([getDictionaryStats(), runOfflineDictSearch()]);
      dictStats = st;
    } catch {
      await runOfflineDictSearch();
    }
  }

  async function handleAddDictEntry() {
    if (!newDictWord.trim() || !newDictDef.trim()) return;
    try {
      const res = await addOfflineDictionaryEntry({
        word: newDictWord.trim(),
        definitions: [newDictDef.trim()],
        lang: newDictLang,
        phonetic: newDictPhonetic.trim(),
        part_of_speech: newDictPos,
        examples: newDictExample.trim() ? [newDictExample.trim()] : []
      });
      dictStats = res.stats;
      const added = res.entry.word;
      newDictWord = '';
      newDictPhonetic = '';
      newDictDef = '';
      newDictExample = '';
      showAddDictForm = false;
      dictQuery = added;
      await runOfflineDictSearch();
      onNotify(`Saved "${added}" to offline dictionary (data/dictionary.db).`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not save dictionary entry.');
    }
  }

  async function processDictPackFile(file: File) {
    if (dictImporting) return;
    dictImporting = true;
    dictImportingName = file.name;
    try {
      const res = (await importDictionaryPack(file)) as {
        imported: number;
        added?: number;
        updated?: number;
        skipped: number;
        total_entries: number;
        by_lang?: Record<DictionaryLang, number>;
        elapsed_ms?: number;
        filename: string;
      };
      const added = typeof res.added === 'number' ? res.added : res.imported;
      const updated = typeof res.updated === 'number' ? res.updated : 0;
      dictLastImport = {
        filename: res.filename || file.name,
        added,
        updated,
        skipped: res.skipped,
        total_entries: res.total_entries,
        elapsed_ms: res.elapsed_ms
      };
      dictStats = await getDictionaryStats();
      await runOfflineDictSearch();
      onNotify(
        `Imported ${res.filename}: +${added.toLocaleString()} added, ${updated.toLocaleString()} updated, ${res.skipped.toLocaleString()} skipped (${res.total_entries.toLocaleString()} total).`
      );
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Dictionary pack import failed.');
    } finally {
      dictImporting = false;
      dictImportingName = '';
    }
  }

  async function handleImportDictPack(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    await processDictPackFile(file);
  }

  function handleDictPackDrop(e: DragEvent) {
    e.preventDefault();
    dictDragActive = false;
    const file = e.dataTransfer?.files?.[0];
    if (file) {
      void processDictPackFile(file);
    }
  }

  async function openGrammarTab() {
    activeTab = 'grammar';
    await tick();
    if (grammarEditorEl && !grammarEditorEl.textContent?.trim()) {
      grammarEditorEl.textContent = grammarInitial;
    }
    await runGrammarCheck();
  }

  async function loadDictionary() {
    try {
      const res = await listPersonalDictionary();
      personalDict = res.words;
    } catch {
      // ignore transient errors
    }
  }

  function applyGrammarFix(finding: GrammarFinding, replacement: string) {
    if (!grammarEditorEl) return;
    const { segments } = extractEditorSegments(grammarEditorEl);
    const range = makeRangeForOffsets(segments, finding.start, finding.end);
    if (!range) return;
    range.deleteContents();
    range.insertNode(document.createTextNode(replacement));
    grammarEditorEl.normalize();
    hoverCard = null;
    void runGrammarCheck();
  }

  function dismissGrammarFinding(finding: GrammarFinding) {
    const k = `${finding.rule_id}::${finding.original.toLowerCase()}`;
    if (!dismissedKeys.includes(k)) dismissedKeys = [...dismissedKeys, k];
    hoverCard = null;
    paintLabHighlights();
  }

  async function addWordToPersonalDict(word: string) {
    try {
      const res = await addPersonalDictionaryWord(word);
      personalDict = res.words;
      hoverCard = null;
      await runGrammarCheck();
      onNotify(`Added "${word}" to personal dictionary.`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to save dictionary word.');
    }
  }

  async function removeWordFromPersonalDict(word: string) {
    try {
      const res = await deletePersonalDictionaryWord(word);
      personalDict = res.words;
      await runGrammarCheck();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Failed to remove word.');
    }
  }

  async function runDialectConvert(target: DialectCode) {
    if (!grammarEditorEl) return;
    const { text, segments } = extractEditorSegments(grammarEditorEl);
    try {
      const res = await convertDialect(text, target);
      grammarDialect = target;
      if (res.changes.length > 0) {
        const sorted = [...res.changes].sort((a, b) => b.start - a.start);
        for (const ch of sorted) {
          const r = makeRangeForOffsets(segments, ch.start, ch.end);
          if (r) {
            r.deleteContents();
            r.insertNode(document.createTextNode(ch.converted));
          }
        }
        grammarEditorEl.normalize();
      }
      hoverCard = null;
      await runGrammarCheck();
      onNotify(
        res.change_count > 0
          ? `Converted ${res.change_count} ${res.change_count === 1 ? 'word' : 'words'} to ${target}.`
          : `Text already matches ${target}.`
      );
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Dialect conversion failed.');
    }
  }

  function handleLabMouseMove(e: MouseEvent) {
    if (!grammarEditorEl || visibleGrammarFindings.length === 0) return;
    const hit = findHoveredFindingAtPoint(grammarEditorEl, visibleGrammarFindings, e.clientX, e.clientY);
    if (hit) {
      if (hoverCloseTimer) {
        clearTimeout(hoverCloseTimer);
        hoverCloseTimer = null;
      }
      if (hoverCard?.finding.id === hit.finding.id) return;
      if (lastHoverCandidateId === hit.finding.id && hoverOpenTimer) return;
      lastHoverCandidateId = hit.finding.id;
      if (hoverOpenTimer) clearTimeout(hoverOpenTimer);
      const pos = computeCardAnchor(hit.rect);
      hoverOpenTimer = setTimeout(() => {
        hoverCard = { finding: hit.finding, x: pos.x, y: pos.y };
        paintLabHighlights();
      }, 110);
    } else {
      lastHoverCandidateId = null;
      if (hoverOpenTimer) {
        clearTimeout(hoverOpenTimer);
        hoverOpenTimer = null;
      }
      if (hoverCard && !pointerInCard && !hoverCloseTimer) {
        hoverCloseTimer = setTimeout(() => {
          if (!pointerInCard) {
            hoverCard = null;
            paintLabHighlights();
          }
          hoverCloseTimer = null;
        }, 260);
      }
    }
  }

  function handleLabMouseLeave() {
    lastHoverCandidateId = null;
    if (hoverOpenTimer) {
      clearTimeout(hoverOpenTimer);
      hoverOpenTimer = null;
    }
    if (hoverCard && !pointerInCard && !hoverCloseTimer) {
      hoverCloseTimer = setTimeout(() => {
        if (!pointerInCard) {
          hoverCard = null;
          paintLabHighlights();
        }
        hoverCloseTimer = null;
      }, 280);
    }
  }

  onMount(() => {
    void runTranslate();
    void loadDictionary();
    void fetchDeepStatus();
  });

  onDestroy(() => {
    clearGrammarHighlights();
    if (hoverOpenTimer) clearTimeout(hoverOpenTimer);
    if (hoverCloseTimer) clearTimeout(hoverCloseTimer);
    if (deepDebounceTimer) clearTimeout(deepDebounceTimer);
  });
</script>

<!-- Offline Language Studio (Translator, Proofread, Dictionary) -->
<section class="tr-page">
  <div class="aerogel-rain tr-card">
    <div class="tr-head hairline-b">
      <div>
        <div class="tab-pills">
          <button
            type="button"
            class="tab-pill inner-fill"
            class:active={activeTab === 'translate'}
            onclick={() => {
              activeTab = 'translate';
              hoverCard = null;
              clearGrammarHighlights();
            }}
          >
            6-Language Translator
          </button>
          <button
            type="button"
            class="tab-pill inner-fill"
            class:active={activeTab === 'grammar'}
            onclick={() => void openGrammarTab()}
          >
            US / UK Proofread Lab
          </button>
          <button
            type="button"
            class="tab-pill inner-fill"
            class:active={activeTab === 'dictionary'}
            onclick={() => void openDictionaryTab()}
          >
            Dictionary
          </button>
        </div>
        {#if activeTab === 'translate'}
          <h2 class="tr-title font-juno-serif">Offline Translator</h2>
          <p class="tr-sub">
            {#if translateMode === 'deep'}
              Deep Offline (CTranslate2 int8 CPU · 0 GB VRAM · MADLAD-400) · EN · HIL · TL · FR · ES · JA
            {:else}
              100% algorithmic · EN · HIL · TL · FR · ES · JA
            {/if}
          </p>
        {:else if activeTab === 'grammar'}
          <h2 class="tr-title font-juno-serif">US / UK Proofread Lab</h2>
          <p class="tr-sub">
            Hover over colored underlines for instant diff suggestions · HMM + SymSpell
          </p>
        {:else}
          <h2 class="tr-title font-juno-serif">Offline Dictionary</h2>
          <p class="tr-sub">
            EN · HIL · TL · ES{dictStats ? ` · ${dictStats.total_entries.toLocaleString()} entries` : ''}
          </p>
        {/if}
      </div>

      {#if activeTab === 'translate'}
        <div class="lang-bar">
          <div class="mode-toggle inner-fill" role="group" aria-label="Translator engine mode">
            <button
              type="button"
              class="mode-btn"
              class:active={translateMode === 'matrix'}
              title="Instant 0-AI Matrix & RBMT engine (default)"
              onclick={() => setTranslateMode('matrix')}
            >
              Matrix
            </button>
            <button
              type="button"
              class="mode-btn"
              class:active={translateMode === 'deep'}
              title={deepStatus?.available
                ? 'Deep Offline MADLAD-400 (CTranslate2 int8 CPU · 0 GB VRAM)'
                : 'Deep Offline (opt-in local MADLAD-400 in models/translator/ · falls back to Matrix)'}
              onclick={() => setTranslateMode('deep')}
            >
              Deep
            </button>
          </div>
          <select bind:value={sourceLang} onchange={runTranslate} class="lang-sel inner-fill" aria-label="Source language">
            {#each LANG_ORDER as code}
              <option value={code}>{LANG_NAMES[code]}</option>
            {/each}
          </select>
          <button type="button" class="swap-btn inner-fill" onclick={swapLangs} title="Swap languages">⇄</button>
          <select bind:value={targetLang} onchange={runTranslate} class="lang-sel inner-fill" aria-label="Target language">
            {#each LANG_ORDER as code}
              <option value={code}>{LANG_NAMES[code]}</option>
            {/each}
          </select>
        </div>
      {:else if activeTab === 'grammar'}
        <div class="lang-bar">
          <select
            bind:value={grammarDialect}
            onchange={runGrammarCheck}
            class="lang-sel inner-fill"
            aria-label="English dialect"
          >
            <option value="en-US">American English (en-US)</option>
            <option value="en-GB">British English (en-GB)</option>
          </select>
          <select
            bind:value={grammarRegister}
            onchange={runGrammarCheck}
            class="lang-sel inner-fill"
            aria-label="Writing register"
          >
            <option value="formal">Formal Register</option>
            <option value="casual">Casual / Creative</option>
          </select>
          <button
            type="button"
            class="swap-btn inner-fill"
            onclick={() => runDialectConvert(grammarDialect === 'en-US' ? 'en-GB' : 'en-US')}
            title="Convert all US/UK spellings in 1 click"
          >
            Convert to {grammarDialect === 'en-US' ? 'en-GB' : 'en-US'}
          </button>
        </div>
      {:else}
        <div class="lang-bar">
          <button
            type="button"
            class="swap-btn inner-fill"
            onclick={() => (showAddDictForm = !showAddDictForm)}
          >
            {showAddDictForm ? 'Close Form' : '+ Add Word'}
          </button>
          <button
            type="button"
            class="swap-btn inner-fill"
            disabled={dictImporting}
            onclick={() => dictPackInputEl?.click()}
            title="Import offline .jsonl, .jsonl.gz (Wiktionary Kaikki), WordNet, .csv, or .tsv pack"
          >
            {dictImporting ? 'Importing…' : 'Import Pack'}
          </button>
          <input
            bind:this={dictPackInputEl}
            type="file"
            accept=".jsonl,.jsonl.gz,.ndjson,.ndjson.gz,.csv,.csv.gz,.tsv,.tsv.gz,.gz,.noun,.verb,.adj,.adv"
            style="display:none;"
            onchange={handleImportDictPack}
          />
        </div>
      {/if}
    </div>

    {#if activeTab === 'translate'}
      <div class="samples">
        <span class="sample-label">Try:</span>
        {#each SAMPLES as s}
          <button
            type="button"
            class="sample-chip inner-fill"
            onclick={() => {
              sourceLang = s.src;
              targetLang = s.dst;
              inputText = s.text;
              void runTranslate();
            }}
          >
            {s.src.toUpperCase()}→{s.dst.toUpperCase()}: {s.text}
          </button>
        {/each}
      </div>

      {#if translateMode === 'deep' && deepFallbackHint}
        <div class="deep-hint-bar inner-fill" role="status">
          <span class="deep-hint-text">{deepFallbackHint}</span>
        </div>
      {/if}

      <div class="tr-grid">
        <textarea
          bind:value={inputText}
          oninput={handleTranslateInput}
          rows="4"
          placeholder="Type in English, Hiligaynon, Tagalog, French, Spanish, or Japanese..."
          class="tr-input inner-fill"
        ></textarea>

        <div class="tr-output-box inner-fill">
          <div>
            <div class="tr-output">{result?.translated_text || 'Translation appears instantly…'}</div>
            {#if result?.romaji}
              <div class="tr-romaji">Romaji: {result.romaji}</div>
            {/if}
          </div>
          <div class="tr-foot hairline-t">
            <span class="tr-meta" title={result?.stages?.['5_transfer_rule'] ? String(result.stages['5_transfer_rule']) : ''}>
              {elapsedMs} ms{result?.stages?.['5_transfer_rule'] ? ` · ${result.stages['5_transfer_rule']}` : ''}
            </span>
            <div style="display:flex; gap:6px; align-items:center;">
              <button
                type="button"
                class="polish-btn inner-fill"
                disabled={!result?.translated_text}
                title="Read translation aloud offline (Juno Orb TTS)"
                onclick={() => {
                  const txt = result?.translated_text?.trim();
                  if (!txt) return;
                  window.dispatchEvent(
                    new CustomEvent('juno:open-voice-orb', {
                      detail: { mode: 'tts', text: txt, autoStartTts: true }
                    })
                  );
                }}
              >
                🔊 Read
              </button>
              <button
                type="button"
                class="polish-btn inner-fill"
                disabled={!result?.translated_text}
                onclick={() => void sendTranslationToFlashcards()}
              >
                + Flashcard
              </button>
              <button type="button" class="polish-btn inner-fill" onclick={handoffPolish}>
                Ask Juno AI to polish →
              </button>
            </div>
          </div>
        </div>
      </div>

      {#if result && result.unknown_words.length > 0}
        <div class="unknown-bar inner-fill">
          {#if addingWord}
            <form
              class="lex-form"
              onsubmit={(e) => {
                e.preventDefault();
                void saveLexiconWord();
              }}
            >
              <span class="unk-label">Add "{addingWord}" to 6-language SQLite lexicon:</span>
              <input type="text" bind:value={lexEn} placeholder="English" class="lex-in inner-fill" />
              <input type="text" bind:value={lexTl} placeholder="Tagalog" class="lex-in inner-fill" />
              <input type="text" bind:value={lexHil} placeholder="Hiligaynon" class="lex-in inner-fill" />
              <input type="text" bind:value={lexFr} placeholder="French" class="lex-in inner-fill" />
              <input type="text" bind:value={lexEs} placeholder="Spanish" class="lex-in inner-fill" />
              <input type="text" bind:value={lexJa} placeholder="Japanese" class="lex-in inner-fill" />
              <input type="text" bind:value={lexJaRomaji} placeholder="Romaji" class="lex-in inner-fill" />
              <select bind:value={lexPos} class="lex-in inner-fill">
                <option value="noun">noun</option>
                <option value="verb">verb</option>
                <option value="adjective">adjective</option>
                <option value="adverb">adverb</option>
                <option value="phrase">phrase</option>
              </select>
              <button type="submit" class="orange-pop-cta lex-save">Save</button>
              <button type="button" class="lex-cancel" onclick={() => (addingWord = null)}>Cancel</button>
            </form>
          {:else}
            <span class="unk-label">Unknown words ([?]):</span>
            {#each [...new Set(result.unknown_words)] as unk}
              <button type="button" class="unk-btn inner-fill" onclick={() => startAddWord(unk)}>
                + Add "{unk}" to local lexicon
              </button>
            {/each}
          {/if}
        </div>
      {/if}

      {#if result && result.morphemes.length > 0}
        <div class="morph-section">
          <span class="morph-label">Morpheme &amp; Transfer Breakdown</span>
          <div class="morph-chips">
            {#each result.morphemes as m, idx (idx)}
              <div class="morph-chip inner-fill" class:phrase-chip={m.is_phrase}>
                <strong>{m.surface}</strong>
                <span class="m-meta">
                  ({m.affixes.length ? `${m.affixes.join(' + ')} + ${m.root} [${m.aspect}]` : m.pos})
                </span>
                <span>→</span>
                <span class:m-accent={!m.unknown} class:m-warn={m.unknown}>{m.target_lemma || '∅'}</span>
              </div>
            {/each}
          </div>
        </div>
      {/if}
    {:else if activeTab === 'grammar'}
      <!-- Hover-to-Improve US/UK Proofread Lab -->
      <div class="gram-grid">
        <div class="gram-editor-col">
          <div
            bind:this={grammarEditorEl}
            class="gram-editable inner-fill"
            contenteditable="true"
            role="textbox"
            tabindex="0"
            aria-multiline="true"
            aria-label="Proofread editor"
            spellcheck="false"
            oninput={() => {
              hoverCard = null;
              void runGrammarCheck();
            }}
            onpaste={(e) => {
              e.preventDefault();
              const plain = e.clipboardData?.getData('text/plain') || '';
              if (plain && grammarEditorEl) {
                const sel = window.getSelection();
                if (sel && sel.rangeCount > 0 && grammarEditorEl.contains(sel.anchorNode)) {
                  const range = sel.getRangeAt(0);
                  range.deleteContents();
                  const tn = document.createTextNode(plain);
                  range.insertNode(tn);
                  range.setStartAfter(tn);
                  range.collapse(true);
                  sel.removeAllRanges();
                  sel.addRange(range);
                } else {
                  grammarEditorEl.textContent = (grammarEditorEl.textContent || '') + plain;
                }
              }
              hoverCard = null;
              void runGrammarCheck();
            }}
            onmousemove={handleLabMouseMove}
            onmouseleave={handleLabMouseLeave}
          ></div>
          <span class="hover-tip">Hover over any colored wavy underline to preview and Accept fixes in 1 click.</span>
        </div>

        <div class="gram-panel inner-fill">
          <ProofreadSidebar
            findings={visibleGrammarFindings}
            dialect={grammarDialect}
            register={grammarRegister}
            readability={grammarResult?.readability ?? null}
            elapsedMs={grammarMs}
            ignoredCount={dismissedKeys.length}
            activeFindingId={hoverCard?.finding.id ?? hoveredSidebarId}
            onAccept={applyGrammarFix}
            onDismiss={dismissGrammarFinding}
            onAddDictionary={(f) => addWordToPersonalDict(f.original)}
            onRestoreIgnored={() => {
              dismissedKeys = [];
              paintLabHighlights();
            }}
            onConvertDialect={runDialectConvert}
            onChangeRegister={(reg) => {
              grammarRegister = reg;
              void runGrammarCheck();
            }}
            onHoverFinding={(f) => {
              hoveredSidebarId = f?.id ?? null;
              paintLabHighlights();
            }}
            onAskAiStrengthen={() => {
              const txt = grammarEditorEl ? extractEditorSegments(grammarEditorEl).text.trim() : '';
              if (txt) onPolishInChat(`Strengthen and polish this ${grammarDialect} text:\n\n${txt}`);
            }}
          />
        </div>
      </div>

      {#if personalDict.length > 0}
        <div class="dict-strip inner-fill">
          <span class="unk-label">Personal Dictionary ({personalDict.length}):</span>
          {#each personalDict as d (d.id)}
            <button
              type="button"
              class="sample-chip inner-fill"
              title="Click to remove from personal dictionary"
              onclick={() => removeWordFromPersonalDict(d.word)}
            >
              {d.word} ×
            </button>
          {/each}
        </div>
      {/if}
    {:else}
      <!-- Authoritative Offline Dictionary (`data/dictionary.db`, FTS5) -->
      <div class="dict-controls">
        <input
          type="text"
          bind:value={dictQuery}
          oninput={runOfflineDictSearch}
          placeholder="Search EN, Hiligaynon, Tagalog, or Spanish (inflected words resolve automatically)…"
          class="dict-search inner-fill"
          aria-label="Search offline dictionary"
        />
        <span class="tr-meta">{dictEntries.length} shown · {dictElapsedMs} ms</span>
      </div>

      <div class="dict-filters">
        <div class="filter-group" aria-label="Filter by language with live counts">
          {#each (['all', 'en', 'tl', 'hil', 'es'] as const) as lc}
            {@const countVal =
              lc === 'all'
                ? dictStats?.total_entries ?? null
                : dictStats?.by_lang?.[lc] ?? null}
            <button
              type="button"
              class="sample-chip inner-fill"
              class:chip-active={dictLang === lc}
              onclick={() => {
                dictLang = lc;
                void runOfflineDictSearch();
              }}
            >
              <span>{lc === 'all' ? 'All' : lc.toUpperCase()}</span>
              {#if countVal !== null}
                <span class="lang-count">{countVal.toLocaleString()}</span>
              {/if}
            </button>
          {/each}
        </div>
      </div>

      <!-- Offline Pack Import Drag-and-Drop Zone (100k+ scalable streaming SQLite FTS5) -->
      <div
        class="dict-dropzone inner-fill"
        class:drop-active={dictDragActive}
        class:drop-busy={dictImporting}
        role="region"
        aria-label="Import offline dictionary pack"
        ondragover={(e) => {
          e.preventDefault();
          dictDragActive = true;
        }}
        ondragleave={() => (dictDragActive = false)}
        ondrop={handleDictPackDrop}
      >
        <div class="drop-main">
          {#if dictImporting}
            <span class="drop-title">Streaming <strong>{dictImportingName}</strong> into data/dictionary.db…</span>
            <span class="drop-sub">Batched SQLite transactions · automatic deduplication &amp; FTS5 index rebuild</span>
          {:else}
            <span class="drop-title">
              Drop an offline dictionary pack here (<code>.jsonl</code>, <code>.jsonl.gz</code> Kaikki, WordNet, <code>.csv</code>, <code>.tsv</code>)
            </span>
            <span class="drop-sub">
              Scales to 100,000+ words · deduplicates by (word, lang, POS) · or run <code>scripts/import_dictionary_pack.py</code> for massive dumps
            </span>
          {/if}
        </div>
        <button
          type="button"
          class="orange-pop-cta drop-btn"
          disabled={dictImporting}
          onclick={() => dictPackInputEl?.click()}
        >
          {dictImporting ? 'Importing…' : 'Choose Pack'}
        </button>
      </div>

      {#if dictLastImport}
        <div class="dict-import-banner inner-fill" role="status">
          <div class="dib-stats">
            <strong>{dictLastImport.filename}</strong>
            <span class="dib-added">+{dictLastImport.added.toLocaleString()} added</span>
            <span class="dib-updated">{dictLastImport.updated.toLocaleString()} updated</span>
            <span class="dib-skipped">{dictLastImport.skipped.toLocaleString()} skipped</span>
            {#if dictLastImport.elapsed_ms !== undefined}
              <span class="dib-time">{dictLastImport.elapsed_ms.toFixed(0)} ms</span>
            {/if}
            <span class="dib-total">DB total: {dictLastImport.total_entries.toLocaleString()}</span>
          </div>
          <button
            type="button"
            class="dib-close"
            title="Dismiss import summary"
            aria-label="Dismiss import summary"
            onclick={() => (dictLastImport = null)}
          >×</button>
        </div>
      {/if}

      {#if showAddDictForm}
        <form
          class="dict-add-form inner-fill"
          onsubmit={(e) => {
            e.preventDefault();
            void handleAddDictEntry();
          }}
        >
          <input type="text" bind:value={newDictWord} placeholder="Word*" class="lex-in inner-fill" required />
          <select bind:value={newDictLang} class="lex-in inner-fill">
            <option value="en">EN</option>
            <option value="hil">HIL</option>
            <option value="tl">TL</option>
            <option value="es">ES</option>
          </select>
          <input type="text" bind:value={newDictPhonetic} placeholder="Phonetic (e.g. /wɜːrd/)" class="lex-in inner-fill" style="width:150px;" />
          <select bind:value={newDictPos} class="lex-in inner-fill">
            <option value="noun">noun</option>
            <option value="verb">verb</option>
            <option value="adjective">adjective</option>
            <option value="adverb">adverb</option>
            <option value="preposition">preposition</option>
            <option value="conjunction">conjunction</option>
            <option value="phrase">phrase</option>
          </select>
          <input type="text" bind:value={newDictDef} placeholder="Definition*" class="lex-in inner-fill" style="flex:1; min-width:220px;" required />
          <input type="text" bind:value={newDictExample} placeholder="Example sentence (optional)" class="lex-in inner-fill" style="flex:1; min-width:200px;" />
          <button type="submit" class="orange-pop-cta lex-save">Save</button>
        </form>
      {/if}

      <div class="dict-grid">
        {#if dictEntries.length === 0}
          <div class="dict-empty inner-fill">
            No offline entries matched "{dictQuery}". Click <strong>+ Add Word</strong> or import a CSV/TSV/JSONL dictionary pack.
          </div>
        {:else}
          {#each dictEntries as entry (entry.id)}
            <article class="dict-card inner-fill">
              <div class="dict-card-head">
                <div class="dict-word-wrap">
                  <strong class="dict-word">{entry.word}</strong>
                  {#if entry.phonetic}
                    <span class="dict-phonetic">{entry.phonetic}</span>
                  {/if}
                  <span class="dict-pos">{entry.part_of_speech}</span>
                </div>
                <span class="dict-lang-code">{entry.lang.toUpperCase()}</span>
              </div>

              <ol class="dict-def-list">
                {#each entry.definitions as defn}
                  <li>{defn}</li>
                {/each}
              </ol>

              {#if entry.examples.length > 0}
                <p class="dict-ex">“{entry.examples[0]}”</p>
              {/if}

              {#if Object.keys(entry.cross_links).length > 0}
                <div class="dict-meta-row">
                  {#each Object.entries(entry.cross_links) as [k, v]}
                    <button
                      type="button"
                      class="dict-link-chip"
                      onclick={() => {
                        dictQuery = v;
                        dictLang = 'all';
                        void runOfflineDictSearch();
                      }}
                    >
                      {k.toUpperCase()}: {v}
                    </button>
                  {/each}
                </div>
              {/if}

              {#if entry.synonyms.length > 0 || entry.antonyms.length > 0}
                <div class="dict-meta-row">
                  {#each entry.synonyms.slice(0, 4) as syn}
                    <button
                      type="button"
                      class="dict-syn-chip"
                      onclick={() => {
                        dictQuery = syn;
                        void runOfflineDictSearch();
                      }}
                    >
                      ≈ {syn}
                    </button>
                  {/each}
                  {#each entry.antonyms.slice(0, 2) as ant}
                    <button
                      type="button"
                      class="dict-ant-chip"
                      onclick={() => {
                        dictQuery = ant;
                        void runOfflineDictSearch();
                      }}
                    >
                      ≠ {ant}
                    </button>
                  {/each}
                </div>
              {/if}

              <div class="dict-meta-row" style="justify-content:flex-end;">
                <button
                  type="button"
                  class="dict-link-chip"
                  onclick={() => void sendDictEntryToFlashcards(entry)}
                >
                  + Send to Flashcards
                </button>
              </div>
            </article>
          {/each}
        {/if}
      </div>
    {/if}
  </div>
</section>

{#if hoverCard}
  <HoverDiffCard
    finding={hoverCard.finding}
    x={hoverCard.x}
    y={hoverCard.y}
    onAccept={applyGrammarFix}
    onDismiss={dismissGrammarFinding}
    onAddDictionary={(f) => addWordToPersonalDict(f.original)}
    onAskAiRewrite={(f) => {
      hoverCard = null;
      onPolishInChat(`Rewrite this ${grammarDialect} sentence cleanly:\n\n"${f.sentence_text || f.original}"`);
    }}
    onCardEnter={() => {
      pointerInCard = true;
      if (hoverCloseTimer) {
        clearTimeout(hoverCloseTimer);
        hoverCloseTimer = null;
      }
    }}
    onCardLeave={() => {
      pointerInCard = false;
      hoverCloseTimer = setTimeout(() => {
        if (!pointerInCard) {
          hoverCard = null;
          paintLabHighlights();
        }
        hoverCloseTimer = null;
      }, 220);
    }}
  />
{/if}

<style>
  .tr-page {
    max-width: 1060px;
    margin: 0 auto;
    padding: 24px 24px 54px;
  }
  .tr-card {
    border-radius: 24px;
    padding: 24px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .tr-head {
    padding-bottom: 14px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }
  .tab-pills {
    display: flex;
    gap: 8px;
    margin-bottom: 8px;
  }
  .tab-pill {
    padding: 5px 12px;
    border-radius: 999px;
    font-size: 11.5px;
    color: var(--muted);
  }
  .tab-pill.active {
    color: var(--ink);
    border-color: var(--accent);
    background: rgba(var(--brand-rgb), 0.28);
  }
  .tr-title {
    margin: 0;
    font-size: 19px;
    font-weight: 400;
    letter-spacing: 0.04em;
  }
  .tr-sub {
    margin: 3px 0 0;
    font-size: 12px;
    color: var(--muted);
  }
  .lang-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
  }
  .mode-toggle {
    display: inline-flex;
    align-items: center;
    padding: 2px;
    border-radius: 999px;
    gap: 2px;
  }
  .mode-btn {
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 11px;
    font-weight: 500;
    color: var(--muted);
    transition: background 0.14s ease, color 0.14s ease;
  }
  .mode-btn.active {
    background: var(--brand);
    color: var(--brand-ink);
    font-weight: 600;
  }
  .deep-hint-bar {
    padding: 8px 13px;
    border-radius: 12px;
    border: 1px dashed rgba(var(--accent-rgb), 0.34);
    font-size: 11.5px;
    color: var(--muted);
  }
  .deep-hint-text {
    color: var(--ink);
  }
  .lang-sel {
    padding: 6px 12px;
    border-radius: 999px;
    font-size: 12px;
    outline: none;
  }
  .swap-btn {
    padding: 6px 11px;
    border-radius: 999px;
    font-size: 12px;
    color: var(--accent);
  }
  .samples {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
    font-size: 11px;
  }
  .sample-label {
    color: var(--muted);
  }
  .sample-chip {
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 11.5px;
    color: var(--ink);
  }
  .tr-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 14px;
  }
  .tr-input {
    width: 100%;
    padding: 16px;
    border-radius: 16px;
    font-size: 14px;
    line-height: 1.55;
    resize: none;
    outline: none;
  }
  .tr-input:focus {
    border-color: var(--accent);
  }
  .tr-output-box {
    padding: 16px;
    border-radius: 16px;
    min-height: 126px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 12px;
  }
  .tr-output {
    font-size: 15px;
    line-height: 1.55;
    color: var(--ink);
  }
  .tr-romaji {
    margin-top: 6px;
    font-size: 12px;
    color: var(--accent);
    letter-spacing: 0.02em;
  }
  .tr-foot {
    padding-top: 10px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .tr-meta {
    font-size: 11px;
    color: var(--muted);
  }
  .polish-btn {
    padding: 5px 12px;
    border-radius: 999px;
    font-size: 11.5px;
    color: var(--accent);
  }
  .unknown-bar,
  .dict-strip {
    padding: 12px 14px;
    border-radius: 16px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    font-size: 12px;
  }
  .unk-label {
    color: var(--muted);
  }
  .unk-btn {
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 11.5px;
    color: var(--pop-orange);
  }
  .lex-form {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    width: 100%;
  }
  .lex-in {
    padding: 5px 10px;
    border-radius: 999px;
    font-size: 12px;
    width: 114px;
    outline: none;
  }
  .lex-save {
    padding: 5px 14px;
    font-size: 12px;
  }
  .lex-cancel {
    font-size: 12px;
    color: var(--muted);
  }
  .morph-section {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .morph-label {
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.14em;
    color: var(--muted);
  }
  .morph-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .morph-chip {
    padding: 6px 10px;
    border-radius: 12px;
    font-size: 11.5px;
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }
  .phrase-chip {
    background: rgba(var(--brand-rgb), 0.2);
  }
  .m-meta {
    color: var(--muted);
  }
  .m-accent {
    color: var(--accent);
  }
  .m-warn {
    color: var(--pop-orange);
  }
  .gram-grid {
    display: grid;
    grid-template-columns: 1.15fr 1fr;
    gap: 14px;
  }
  .gram-editor-col {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .gram-editable {
    min-height: 280px;
    padding: 18px 20px;
    border-radius: 16px;
    font-size: 15px;
    line-height: 1.7;
    outline: none;
    white-space: pre-wrap;
    color: var(--ink);
  }
  .gram-editable:focus {
    border-color: var(--accent);
  }
  .hover-tip {
    font-size: 11.5px;
    color: var(--muted);
  }
  .gram-panel {
    padding: 14px;
    border-radius: 16px;
    max-height: 410px;
    overflow-y: auto;
  }
  .dict-controls {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
  }
  .dict-search {
    flex: 1;
    min-width: 240px;
    padding: 10px 16px;
    border-radius: 999px;
    font-size: 13.5px;
    color: var(--ink);
    outline: none;
  }
  .dict-search:focus {
    border-color: var(--accent);
  }
  .dict-filters {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px;
  }
  .filter-group {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .chip-active {
    background: var(--brand);
    color: var(--brand-ink);
    border-color: var(--accent);
    font-weight: 600;
  }
  .lang-count {
    margin-left: 5px;
    font-size: 10.5px;
    opacity: 0.78;
    font-variant-numeric: tabular-nums;
  }
  .dict-dropzone {
    padding: 11px 14px;
    border-radius: 14px;
    border: 1px dashed rgba(var(--accent-rgb), 0.34);
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    transition: border-color 0.14s ease, background 0.14s ease;
  }
  .dict-dropzone.drop-active {
    border-style: solid;
    border-color: var(--brand);
    background: rgba(var(--brand-rgb), 0.16);
  }
  .dict-dropzone.drop-busy {
    opacity: 0.82;
  }
  .drop-main {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
  }
  .drop-title {
    font-size: 12px;
    color: var(--ink);
  }
  .drop-sub {
    font-size: 11px;
    color: var(--muted);
  }
  .drop-title code,
  .drop-sub code {
    font-size: 10.5px;
    padding: 1px 4px;
    border-radius: 5px;
    background: rgba(var(--bg-rgb), 0.42);
    color: var(--accent);
  }
  .drop-btn {
    padding: 6px 13px;
    font-size: 11.5px;
    flex-shrink: 0;
  }
  .dict-import-banner {
    padding: 9px 13px;
    border-radius: 12px;
    border: 1px solid rgba(var(--accent-rgb), 0.28);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    font-size: 11.5px;
  }
  .dib-stats {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    color: var(--ink);
    font-variant-numeric: tabular-nums;
  }
  .dib-added {
    color: #10b981;
    font-weight: 600;
  }
  .dib-updated {
    color: var(--accent);
    font-weight: 600;
  }
  .dib-skipped,
  .dib-time {
    color: var(--muted);
  }
  .dib-total {
    font-weight: 600;
  }
  .dib-close {
    width: 22px;
    height: 22px;
    border-radius: 6px;
    color: var(--muted);
    font-size: 15px;
  }
  .dict-add-form {
    padding: 12px 14px;
    border-radius: 16px;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }
  .dict-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
    gap: 12px;
    max-height: 480px;
    overflow-y: auto;
    padding-right: 4px;
  }
  .dict-empty {
    grid-column: 1 / -1;
    padding: 24px;
    border-radius: 16px;
    text-align: center;
    font-size: 13px;
    color: var(--muted);
  }
  .dict-card {
    padding: 14px 16px;
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    gap: 7px;
  }
  .dict-card-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 8px;
  }
  .dict-word-wrap {
    display: flex;
    align-items: baseline;
    gap: 7px;
    flex-wrap: wrap;
  }
  .dict-word {
    font-size: 16px;
    color: var(--ink);
    letter-spacing: 0.01em;
  }
  .dict-phonetic {
    font-size: 11.5px;
    color: var(--muted);
    font-family: ui-monospace, 'Cascadia Mono', monospace;
  }
  .dict-pos {
    font-size: 11px;
    color: var(--accent);
    font-style: italic;
  }
  .dict-lang-code {
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.06em;
    color: var(--muted);
  }
  .dict-def-list {
    margin: 0;
    padding-left: 17px;
    display: flex;
    flex-direction: column;
    gap: 3px;
    font-size: 12.5px;
    line-height: 1.5;
    color: var(--ink);
  }
  .dict-ex {
    margin: 0;
    font-size: 11.5px;
    color: var(--muted);
    font-style: italic;
  }
  .dict-meta-row {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
    margin-top: 2px;
  }
  .dict-link-chip,
  .dict-syn-chip,
  .dict-ant-chip {
    font-size: 10.5px;
    padding: 2px 8px;
    border-radius: 999px;
    border: 1px solid rgba(var(--accent-rgb), 0.22);
    background: rgba(var(--bg-rgb), 0.32);
    color: var(--ink);
  }
  .dict-link-chip {
    color: var(--accent);
  }
  .dict-ant-chip {
    color: var(--muted);
  }
  @media (max-width: 767px) {
    .tr-grid,
    .gram-grid {
      grid-template-columns: 1fr;
    }
  }
</style>
