<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { isSafeLocalAssetUrl } from '../lib/sanitizeHtml';
  import {
    createStudyCard,
    createStudyDeck,
    deleteStudyCard,
    deleteStudyDeck,
    getGallery,
    listStudyCards,
    listStudyDecks,
    submitStudyReview,
    type GalleryItem,
    type StudyCard,
    type StudyDeck,
    type StudyRating,
    type StudyStats
  } from '../lib/bridge';

  interface Props {
    onAskAi: (promptText: string) => void;
    onNotify: (msg: string) => void;
  }

  let { onAskAi, onNotify }: Props = $props();

  let decks = $state<StudyDeck[]>([]);
  let activeDeckId = $state<number | null>(null);
  let stats = $state<StudyStats | null>(null);
  let allCards = $state<StudyCard[]>([]);
  let studyMode = $state<'review' | 'quiz' | 'manage'>('review');

  // Deck composer
  let showNewDeck = $state(false);
  let newDeckName = $state('');
  let newDeckDesc = $state('');

  // Spaced Review state (including intra-session re-queue for cards rated "Again")
  let revealed = $state(false);
  let sessionReviewed = $state(0);
  let sessionLapsedIds = $state<number[]>([]);

  // Quiz / Cram state
  let quizQueue = $state<StudyCard[]>([]);
  let quizIdx = $state(0);
  let quizInput = $state('');
  let quizChecked = $state(false);
  let quizCorrect = $state(0);
  let quizTotal = $state(0);

  // Card Manager state
  let cardSearch = $state('');
  let cardMode = $state<'standard' | 'cloze'>('standard');
  let newFront = $state('');
  let newBack = $state('');
  let newCloze = $state('');
  let newTags = $state('');
  let newImgFilename = $state('');
  let showGalleryPicker = $state(false);
  let galleryItems = $state<GalleryItem[]>([]);

  // Theme-Adaptive Pomodoro Timer
  const POMO_PRESETS = {
    focus: { label: 'Focus', seconds: 25 * 60 },
    short: { label: 'Short Break', seconds: 5 * 60 },
    long: { label: 'Long Break', seconds: 15 * 60 }
  } as const;
  type PomoMode = keyof typeof POMO_PRESETS;
  let pomoMode = $state<PomoMode>('focus');
  let pomoLeft = $state<number>(POMO_PRESETS.focus.seconds);
  let pomoRunning = $state(false);
  let pomoCompleted = $state(0);
  let pomoTimer: ReturnType<typeof setInterval> | null = null;

  const activeDeck = $derived(decks.find((d) => d.id === activeDeckId) ?? null);
  const dueCards = $derived.by(() => {
    const lapsedSet = new Set(sessionLapsedIds);
    const primary = allCards.filter((c) => (c.is_due || c.is_learning_due) && !lapsedSet.has(c.id));
    const byId = new Map(allCards.map((c) => [c.id, c]));
    const lapsedTail = sessionLapsedIds
      .map((id) => byId.get(id))
      .filter((c): c is StudyCard => Boolean(c));
    return [...primary, ...lapsedTail];
  });
  const currentReviewCard = $derived(dueCards[0] ?? null);
  const currentQuizCard = $derived(quizQueue[quizIdx] ?? null);

  const filteredManageCards = $derived.by(() => {
    const q = cardSearch.trim().toLowerCase();
    if (!q) return allCards;
    return allCards.filter(
      (c) =>
        c.front.toLowerCase().includes(q) ||
        c.back.toLowerCase().includes(q) ||
        c.cloze_text.toLowerCase().includes(q) ||
        c.tags.toLowerCase().includes(q)
    );
  });

  const pomoTotal = $derived(POMO_PRESETS[pomoMode].seconds);
  const pomoProgress = $derived(Math.max(0, Math.min(1, (pomoTotal - pomoLeft) / pomoTotal)));
  const pomoDashOffset = $derived(276.46 * (1 - pomoProgress));

  const maxHistCount = $derived.by(() => {
    const arr = stats?.history_7d ?? [];
    return Math.max(1, ...arr.map((d) => d.count));
  });

  function formatMMSS(sec: number): string {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  }

  function formatIntervalLabel(days: number, rating: StudyRating): string {
    if (rating === 'again' || days <= 0) return '10 min';
    return days === 1 ? '1 day' : `${days} days`;
  }

  function playGentleChime() {
    try {
      const AC = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      if (!AC) return;
      const ctx = new AC();
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(523.25, ctx.currentTime);
      osc.frequency.exponentialRampToValueAtTime(659.25, ctx.currentTime + 0.18);
      gain.gain.setValueAtTime(0.08, ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.55);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start();
      osc.stop(ctx.currentTime + 0.58);
      setTimeout(() => void ctx.close().catch(() => {}), 700);
    } catch {
      // Ignore audio errors if autoplay policy blocks
    }
  }

  function setPomoPreset(mode: PomoMode) {
    stopPomo();
    pomoMode = mode;
    pomoLeft = POMO_PRESETS[mode].seconds;
  }

  function stopPomo() {
    pomoRunning = false;
    if (pomoTimer) {
      clearInterval(pomoTimer);
      pomoTimer = null;
    }
  }

  function togglePomo() {
    if (pomoRunning) {
      stopPomo();
      return;
    }
    pomoRunning = true;
    pomoTimer = setInterval(() => {
      if (pomoLeft <= 1) {
        stopPomo();
        pomoLeft = 0;
        playGentleChime();
        if (pomoMode === 'focus') {
          pomoCompleted += 1;
          onNotify('Pomodoro Focus complete! Time for a short break.');
        } else {
          onNotify('Break finished! Ready for your next review block.');
        }
      } else {
        pomoLeft -= 1;
      }
    }, 1000);
  }

  async function refreshDecksAndCards(keepDeckId = activeDeckId) {
    try {
      const res = await listStudyDecks(true);
      decks = res.decks;
      stats = res.stats;
      const targetId =
        keepDeckId !== null && decks.some((d) => d.id === keepDeckId)
          ? keepDeckId
          : (decks[0]?.id ?? null);
      activeDeckId = targetId;
      if (targetId !== null) {
        const cRes = await listStudyCards({ deck_id: targetId });
        allCards = cRes.cards;
      } else {
        allCards = [];
      }
      revealed = false;
    } catch {
      onNotify('Could not load Study decks from SQLite.');
    }
  }

  async function selectDeck(id: number) {
    activeDeckId = id;
    revealed = false;
    sessionLapsedIds = [];
    try {
      const cRes = await listStudyCards({ deck_id: id });
      allCards = cRes.cards;
      if (studyMode === 'quiz') startQuizSession();
    } catch {
      onNotify('Could not load cards for this deck.');
    }
  }

  async function handleCreateDeck() {
    if (!newDeckName.trim()) return;
    try {
      const res = await createStudyDeck(newDeckName.trim(), newDeckDesc.trim());
      newDeckName = '';
      newDeckDesc = '';
      showNewDeck = false;
      await refreshDecksAndCards(res.deck.id);
      onNotify(`Created deck "${res.deck.name}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create deck.');
    }
  }

  async function handleDeleteDeck(deck: StudyDeck) {
    try {
      await deleteStudyDeck(deck.id);
      await refreshDecksAndCards(null);
      onNotify(`Deleted deck "${deck.name}".`);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not delete deck.');
    }
  }

  async function handleRateCard(rating: StudyRating) {
    if (!currentReviewCard) return;
    const ratedId = currentReviewCard.id;
    try {
      const res = await submitStudyReview(ratedId, rating);
      stats = res.stats;
      sessionReviewed += 1;
      revealed = false;
      if (rating === 'again') {
        // Re-queue lapsed card at the back of the active session so it never vanishes with "All caught up!"
        sessionLapsedIds = [...sessionLapsedIds.filter((id) => id !== ratedId), ratedId];
      } else {
        sessionLapsedIds = sessionLapsedIds.filter((id) => id !== ratedId);
      }
      await refreshDecksAndCards(activeDeckId);
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not submit SM-2 review.');
    }
  }

  function startQuizSession(shuffle = true) {
    const pool = [...allCards];
    if (shuffle) {
      for (let i = pool.length - 1; i > 0; i -= 1) {
        const j = Math.floor(Math.random() * (i + 1));
        [pool[i], pool[j]] = [pool[j], pool[i]];
      }
    }
    quizQueue = pool;
    quizIdx = 0;
    quizInput = '';
    quizChecked = false;
    quizCorrect = 0;
    quizTotal = 0;
  }

  function checkQuizSelf(passed: boolean) {
    quizTotal += 1;
    if (passed) quizCorrect += 1;
    if (quizIdx + 1 < quizQueue.length) {
      quizIdx += 1;
      quizInput = '';
      quizChecked = false;
    } else {
      onNotify(`Cram session done: ${quizCorrect}/${quizTotal} recalled!`);
      startQuizSession(true);
    }
  }

  async function handleCreateCard() {
    if (activeDeckId === null) return;
    try {
      const payload =
        cardMode === 'cloze'
          ? {
              deck_id: activeDeckId,
              cloze_text: newCloze.trim(),
              tags: newTags.trim(),
              image_filename: newImgFilename
            }
          : {
              deck_id: activeDeckId,
              front: newFront.trim(),
              back: newBack.trim(),
              tags: newTags.trim(),
              image_filename: newImgFilename
            };
      await createStudyCard(payload);
      newFront = '';
      newBack = '';
      newCloze = '';
      newTags = '';
      newImgFilename = '';
      await refreshDecksAndCards(activeDeckId);
      onNotify('Added flashcard to SQLite.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not create flashcard.');
    }
  }

  async function handleDeleteCard(card: StudyCard) {
    try {
      await deleteStudyCard(card.id);
      await refreshDecksAndCards(activeDeckId);
      onNotify('Deleted flashcard.');
    } catch (err) {
      onNotify(err instanceof Error ? err.message : 'Could not delete flashcard.');
    }
  }

  async function openGalleryModal() {
    showGalleryPicker = true;
    try {
      const res = await getGallery();
      galleryItems = res.items;
    } catch {
      galleryItems = [];
    }
  }

  function handleOptInAiExplain() {
    const card = studyMode === 'quiz' ? currentQuizCard : currentReviewCard || allCards[0];
    if (!card) {
      onNotify('Create or select a flashcard first before asking Juno AI.');
      return;
    }
    const promptText = card.cloze_parsed.has_cloze
      ? card.cloze_parsed.answer
      : `Front: ${card.front}\nBack: ${card.back}`;
    onAskAi(`Help me deeply understand and remember this flashcard with a concise mnemonic or analogy:\n\n${promptText}`);
  }

  function handleKeydown(e: KeyboardEvent) {
    const tag = (e.target as HTMLElement | null)?.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
    if (studyMode !== 'review' || !currentReviewCard) return;

    if (e.code === 'Space') {
      e.preventDefault();
      revealed = !revealed;
    } else if (revealed) {
      if (e.key === '1') void handleRateCard('again');
      else if (e.key === '2') void handleRateCard('hard');
      else if (e.key === '3') void handleRateCard('good');
      else if (e.key === '4') void handleRateCard('easy');
    }
  }

  onMount(() => {
    void refreshDecksAndCards(null);
  });

  onDestroy(() => {
    stopPomo();
  });
</script>

<svelte:window onkeydown={handleKeydown} />

<section class="study-studio">
  <!-- 1. Left Rail: Decks + Streak & Retention Dashboard -->
  <aside class="aerogel-rain deck-rail">
    <div class="rail-head hairline-b">
      <div>
        <h2 class="rail-title font-juno-serif">Juno Study</h2>
        <span class="rail-sub">Offline SM-2</span>
      </div>
      <button type="button" class="orange-pop-cta rail-cta" onclick={() => (showNewDeck = !showNewDeck)}>
        {showNewDeck ? 'Cancel' : '+ Deck'}
      </button>
    </div>

    {#if showNewDeck}
      <form
        class="new-deck-form hairline-b"
        onsubmit={(e) => {
          e.preventDefault();
          void handleCreateDeck();
        }}
      >
        <input type="text" bind:value={newDeckName} placeholder="Deck name*" class="st-in inner-fill" required />
        <input type="text" bind:value={newDeckDesc} placeholder="Short description..." class="st-in inner-fill" />
        <button type="submit" class="orange-pop-cta st-save">Create Deck</button>
      </form>
    {/if}

    <div class="deck-list">
      {#each decks as d (d.id)}
        <div class="deck-item inner-fill" class:active={d.id === activeDeckId}>
          <button type="button" class="deck-pick" onclick={() => void selectDeck(d.id)}>
            <span class="deck-name">{d.name}</span>
            <span class="deck-counts">
              <strong class:due-hot={d.due_count > 0}>{d.due_count} due</strong> · {d.card_count} cards
            </span>
          </button>
          {#if decks.length > 1}
            <button type="button" class="deck-del" title="Delete deck" onclick={() => void handleDeleteDeck(d)}>×</button>
          {/if}
        </div>
      {/each}
    </div>

    <!-- Streak & Retention Stats -->
    {#if stats}
      <div class="stats-box hairline-t">
        <div class="stat-grid">
          <div class="stat-tile inner-fill">
            <span class="stat-val">{stats.streak_days}d</span>
            <span class="stat-lbl">Streak</span>
          </div>
          <div class="stat-tile inner-fill">
            <span class="stat-val">{stats.retention_pct}%</span>
            <span class="stat-lbl">Retention</span>
          </div>
          <div class="stat-tile inner-fill">
            <span class="stat-val">{stats.reviewed_today}</span>
            <span class="stat-lbl">Today</span>
          </div>
          <div class="stat-tile inner-fill">
            <span class="stat-val">{stats.mastered_cards}</span>
            <span class="stat-lbl">Mastered</span>
          </div>
        </div>
        <div class="hist-box" title="7-day review activity">
          {#each stats.history_7d as day}
            <div class="hist-col">
              <div
                class="hist-bar"
                style="height: {Math.max(4, Math.round((day.count / maxHistCount) * 34))}px;"
                class:active={day.count > 0}
              ></div>
              <span class="hist-day">{day.date.slice(8)}</span>
            </div>
          {/each}
        </div>
      </div>
    {/if}
  </aside>

  <!-- 2. Center Study Stage: Spaced Review | Quiz / Cram | Manage Cards -->
  <div class="aerogel-rain stage-shell">
    <div class="stage-head hairline-b">
      <div>
        <h3 class="deck-heading font-juno-serif">{activeDeck?.name || 'Select a Deck'}</h3>
        <p class="deck-desc">
          {activeDeck?.description || 'Pure-algorithm SM-2 spaced repetition & Cloze flashcards'}
        </p>
      </div>
      <div class="mode-pills">
        <button
          type="button"
          class="mode-pill inner-fill"
          class:active={studyMode === 'review'}
          onclick={() => {
            studyMode = 'review';
            revealed = false;
          }}
        >
          Spaced Review ({dueCards.length})
        </button>
        <button
          type="button"
          class="mode-pill inner-fill"
          class:active={studyMode === 'quiz'}
          onclick={() => {
            studyMode = 'quiz';
            startQuizSession(true);
          }}
        >
          Quiz / Cram ({allCards.length})
        </button>
        <button
          type="button"
          class="mode-pill inner-fill"
          class:active={studyMode === 'manage'}
          onclick={() => (studyMode = 'manage')}
        >
          Cards ({allCards.length})
        </button>
        <button
          type="button"
          class="mode-pill ai-btn inner-fill"
          onclick={handleOptInAiExplain}
          title="Optional: ask Juno AI to explain this card (zero automatic AI calls)"
        >
          Ask Juno AI →
        </button>
      </div>
    </div>

    <div class="stage-body">
      {#if studyMode === 'review'}
        {#if currentReviewCard}
          <div class="review-wrap">
            <div class="review-progress">
              <span>{dueCards.length} due remaining · {sessionReviewed} reviewed this session</span>
              <span>Ease {currentReviewCard.ease_factor.toFixed(2)} · Rep #{currentReviewCard.repetitions}</span>
            </div>

            <div class="flashcard inner-fill">
              {#if currentReviewCard.tags}
                <div class="card-tags">
                  {#each currentReviewCard.tags.split(',').filter((t) => t.trim()) as tag}
                    <span class="tag-pill">{tag.trim()}</span>
                  {/each}
                </div>
              {/if}

              {#if currentReviewCard.image_url && isSafeLocalAssetUrl(currentReviewCard.image_url)}
                <img src={currentReviewCard.image_url} alt="Card artwork" class="card-img" />
              {/if}

              <div class="card-face front-face">
                {currentReviewCard.cloze_parsed.has_cloze
                  ? currentReviewCard.cloze_parsed.prompt
                  : currentReviewCard.front}
              </div>

              {#if revealed}
                <div class="card-divider hairline-t"></div>
                <div class="card-face back-face">
                  {currentReviewCard.cloze_parsed.has_cloze
                    ? currentReviewCard.cloze_parsed.answer
                    : currentReviewCard.back}
                </div>
              {/if}
            </div>

            {#if !revealed}
              <button type="button" class="orange-pop-cta reveal-btn" onclick={() => (revealed = true)}>
                Show Answer (Space)
              </button>
            {:else}
              <div class="rating-row">
                <button type="button" class="rate-btn again" onclick={() => void handleRateCard('again')}>
                  <strong>1 · Again</strong>
                  <span>{formatIntervalLabel(currentReviewCard.interval_previews.again, 'again')}</span>
                </button>
                <button type="button" class="rate-btn hard" onclick={() => void handleRateCard('hard')}>
                  <strong>2 · Hard</strong>
                  <span>{formatIntervalLabel(currentReviewCard.interval_previews.hard, 'hard')}</span>
                </button>
                <button type="button" class="rate-btn good" onclick={() => void handleRateCard('good')}>
                  <strong>3 · Good</strong>
                  <span>{formatIntervalLabel(currentReviewCard.interval_previews.good, 'good')}</span>
                </button>
                <button type="button" class="rate-btn easy" onclick={() => void handleRateCard('easy')}>
                  <strong>4 · Easy</strong>
                  <span>{formatIntervalLabel(currentReviewCard.interval_previews.easy, 'easy')}</span>
                </button>
              </div>
            {/if}
          </div>
        {:else}
          <div class="done-state inner-fill">
            <h4 class="font-juno-serif">All caught up!</h4>
            <p>Zero cards are due right now in "{activeDeck?.name}".</p>
            <div class="done-actions">
              <button
                type="button"
                class="orange-pop-cta reveal-btn"
                onclick={() => {
                  studyMode = 'quiz';
                  startQuizSession(true);
                }}
              >
                Practice in Quiz / Cram Mode
              </button>
              <button type="button" class="mode-pill inner-fill" onclick={() => (studyMode = 'manage')}>
                + Add New Cards
              </button>
            </div>
          </div>
        {/if}
      {:else if studyMode === 'quiz'}
        {#if currentQuizCard}
          <div class="review-wrap">
            <div class="review-progress">
              <span>Cram Card {quizIdx + 1} / {quizQueue.length} · Score {quizCorrect}/{quizTotal}</span>
              <button type="button" class="mini-link" onclick={() => startQuizSession(true)}>Shuffle Deck</button>
            </div>

            <div class="flashcard inner-fill">
              {#if currentQuizCard.image_url && isSafeLocalAssetUrl(currentQuizCard.image_url)}
                <img src={currentQuizCard.image_url} alt="Card artwork" class="card-img" />
              {/if}
              <div class="card-face front-face">
                {currentQuizCard.cloze_parsed.has_cloze
                  ? currentQuizCard.cloze_parsed.prompt
                  : currentQuizCard.front}
              </div>

              <input
                type="text"
                bind:value={quizInput}
                placeholder="Type your recall answer (optional) then click Check..."
                class="st-in inner-fill quiz-inp"
                onkeydown={(e) => e.key === 'Enter' && (quizChecked = true)}
              />

              {#if quizChecked}
                <div class="card-divider hairline-t"></div>
                <div class="card-face back-face">
                  {currentQuizCard.cloze_parsed.has_cloze
                    ? currentQuizCard.cloze_parsed.answer
                    : currentQuizCard.back}
                </div>
              {/if}
            </div>

            {#if !quizChecked}
              <button type="button" class="orange-pop-cta reveal-btn" onclick={() => (quizChecked = true)}>
                Check Answer
              </button>
            {:else}
              <div class="quiz-grade-row">
                <button type="button" class="rate-btn again" onclick={() => checkQuizSelf(false)}>Needs Review</button>
                <button type="button" class="rate-btn good" onclick={() => checkQuizSelf(true)}>Got It ✓</button>
              </div>
            {/if}
          </div>
        {:else}
          <div class="done-state inner-fill">
            <p>Add cards in the <strong>Cards</strong> tab to start a Quiz / Cram session.</p>
          </div>
        {/if}
      {:else}
        <!-- Manage & Compose Cards (Front/Back + Cloze + Gallery Image) -->
        <div class="manage-wrap">
          <form
            class="card-composer inner-fill"
            onsubmit={(e) => {
              e.preventDefault();
              void handleCreateCard();
            }}
          >
            <div class="comp-top">
              <strong>+ New Flashcard</strong>
              <div class="comp-switch">
                <button
                  type="button"
                  class="mode-pill inner-fill"
                  class:active={cardMode === 'standard'}
                  onclick={() => (cardMode = 'standard')}
                >
                  Front / Back
                </button>
                <button
                  type="button"
                  class="mode-pill inner-fill"
                  class:active={cardMode === 'cloze'}
                  onclick={() => (cardMode = 'cloze')}
                >
                  Cloze {`{{c1::...}}`}
                </button>
              </div>
            </div>

            {#if cardMode === 'standard'}
              <input type="text" bind:value={newFront} placeholder="Front (question, term, or prompt)*" class="st-in inner-fill" required />
              <textarea bind:value={newBack} rows="2" placeholder="Back (definition, answer, or explanation)*" class="st-in inner-fill" required></textarea>
            {:else}
              <textarea
                bind:value={newCloze}
                rows="2"
                placeholder={`Cloze text, e.g.: The capital of Japan is {{c1::Tokyo::city}}.`}
                class="st-in inner-fill"
                required
              ></textarea>
            {/if}

            <div class="comp-foot">
              <input type="text" bind:value={newTags} placeholder="Tags (comma-separated)" class="st-in inner-fill" style="flex:1;" />
              <button type="button" class="mode-pill inner-fill" onclick={openGalleryModal}>
                🎨 {newImgFilename ? `Art: ${newImgFilename}` : 'Attach Gallery Art'}
              </button>
              {#if newImgFilename}
                <button type="button" class="mini-link" onclick={() => (newImgFilename = '')}>Clear Art</button>
              {/if}
              <button type="submit" class="orange-pop-cta st-save">Add Card</button>
            </div>
          </form>

          <input
            type="text"
            bind:value={cardSearch}
            placeholder="Filter cards by front, back, cloze, or tag..."
            class="st-in inner-fill"
          />

          <div class="cards-list">
            {#each filteredManageCards as c (c.id)}
              <div class="manage-card inner-fill">
                <div class="mc-main">
                  <div class="mc-front">{c.cloze_parsed.has_cloze ? c.cloze_text : c.front}</div>
                  <div class="mc-back">{c.back}</div>
                  <div class="mc-meta">
                    <span>{c.is_due ? 'Due now' : `Next: ${c.interval_days}d`}</span>
                    <span>· Ease {c.ease_factor.toFixed(2)}</span>
                    {#if c.tags}<span>· {c.tags}</span>{/if}
                    {#if c.image_filename}<span>· 🖼 {c.image_filename}</span>{/if}
                  </div>
                </div>
                <button type="button" class="deck-del" title="Delete card" onclick={() => void handleDeleteCard(c)}>×</button>
              </div>
            {/each}
          </div>
        </div>
      {/if}
    </div>
  </div>

  <!-- 3. Right Rail: Theme-Adaptive Pomodoro Timer -->
  <aside class="aerogel-rain pomo-rail">
    <div class="rail-head hairline-b">
      <div>
        <h3 class="pomo-title font-juno-serif">Pomodoro</h3>
        <span class="rail-sub">Completed: {pomoCompleted}</span>
      </div>
    </div>

    <div class="pomo-body">
      <div class="pomo-presets">
        {#each (['focus', 'short', 'long'] as PomoMode[]) as pm}
          <button
            type="button"
            class="mode-pill inner-fill"
            class:active={pomoMode === pm}
            onclick={() => setPomoPreset(pm)}
          >
            {POMO_PRESETS[pm].label}
          </button>
        {/each}
      </div>

      <div class="pomo-ring-wrap">
        <svg class="pomo-svg" viewBox="0 0 110 110" aria-hidden="true">
          <circle cx="55" cy="55" r="44" fill="none" stroke="rgba(var(--accent-rgb), 0.18)" stroke-width="7" />
          <circle
            cx="55"
            cy="55"
            r="44"
            fill="none"
            stroke="var(--brand)"
            stroke-width="7"
            stroke-linecap="round"
            stroke-dasharray="276.46"
            stroke-dashoffset={pomoDashOffset}
            transform="rotate(-90 55 55)"
          />
        </svg>
        <div class="pomo-readout">
          <span class="pomo-time">{formatMMSS(pomoLeft)}</span>
          <span class="pomo-mode">{POMO_PRESETS[pomoMode].label}</span>
        </div>
      </div>

      <div class="pomo-btns">
        <button type="button" class="orange-pop-cta st-save" onclick={togglePomo}>
          {pomoRunning ? 'Pause' : 'Start'}
        </button>
        <button type="button" class="mode-pill inner-fill" onclick={() => setPomoPreset(pomoMode)}>
          Reset
        </button>
      </div>

      <div class="pomo-tip inner-fill">
        <strong>Keyboard Shortcuts</strong>
        <span><code>Space</code> Flip card</span>
        <span><code>1–4</code> Again / Hard / Good / Easy</span>
      </div>
    </div>
  </aside>
</section>

<!-- Local 3D Gallery Artwork Picker Modal -->
{#if showGalleryPicker}
  <div class="modal-backdrop" role="presentation" onclick={() => (showGalleryPicker = false)}>
    <div
      class="modal-card aerogel-rain"
      role="dialog"
      tabindex="-1"
      aria-label="Attach artwork from Juno Gallery"
      onclick={(e) => e.stopPropagation()}
      onkeydown={(e) => e.key === 'Escape' && (showGalleryPicker = false)}
    >
      <div class="rail-head hairline-b">
        <strong>Attach Juno Gallery Artwork</strong>
        <button type="button" class="mode-pill inner-fill" onclick={() => (showGalleryPicker = false)}>Close</button>
      </div>
      {#if galleryItems.length === 0}
        <p class="deck-desc" style="padding:18px;">No artworks in gallery/ yet.</p>
      {:else}
        <div class="gal-grid">
          {#each galleryItems as item (item.id)}
            <button
              type="button"
              class="gal-item inner-fill"
              onclick={() => {
                newImgFilename = item.filename;
                showGalleryPicker = false;
              }}
            >
              {#if isSafeLocalAssetUrl(item.url)}
                <img src={item.url} alt={item.title} class="gal-thumb" />
              {/if}
              <span>{item.title || item.filename}</span>
            </button>
          {/each}
        </div>
      {/if}
    </div>
  </div>
{/if}

<style>
  .study-studio {
    max-width: 1380px;
    margin: 0 auto;
    padding: 16px 20px 44px;
    display: grid;
    grid-template-columns: 265px 1fr 245px;
    gap: 14px;
    min-height: calc(100vh - 96px);
  }
  .deck-rail,
  .stage-shell,
  .pomo-rail {
    border-radius: 22px;
    display: flex;
    flex-direction: column;
    min-height: 0;
  }
  .rail-head {
    padding: 14px 16px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .rail-title,
  .pomo-title {
    margin: 0;
    font-size: 16px;
    font-weight: 400;
    color: var(--ink);
  }
  .rail-sub {
    font-size: 11px;
    color: var(--muted);
  }
  .rail-cta {
    padding: 5px 12px;
    font-size: 11.5px;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .new-deck-form {
    padding: 10px 14px;
    display: flex;
    flex-direction: column;
    gap: 7px;
  }
  .st-in {
    width: 100%;
    padding: 7px 11px;
    border-radius: 12px;
    font-size: 12.5px;
    color: var(--ink);
    outline: none;
  }
  .st-in:focus {
    border-color: var(--accent);
  }
  .st-save {
    padding: 6px 14px;
    font-size: 12px;
  }
  .deck-list {
    flex: 1;
    padding: 10px;
    display: flex;
    flex-direction: column;
    gap: 7px;
    overflow-y: auto;
  }
  .deck-item {
    border-radius: 14px;
    padding: 8px 10px;
    display: flex;
    align-items: center;
    gap: 6px;
    border: 1px solid rgba(var(--accent-rgb), 0.16);
  }
  .deck-item.active {
    border-color: var(--accent);
    background: rgba(var(--brand-rgb), 0.26);
  }
  .deck-pick {
    flex: 1;
    text-align: left;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .deck-name {
    font-size: 13px;
    font-weight: 600;
    color: var(--ink);
  }
  .deck-counts {
    font-size: 11px;
    color: var(--muted);
  }
  .due-hot {
    color: var(--accent);
  }
  .deck-del {
    color: var(--muted);
    font-size: 15px;
    padding: 2px 6px;
  }
  .deck-del:hover {
    color: #ef4444;
  }
  .stats-box {
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }
  .stat-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 6px;
  }
  .stat-tile {
    padding: 8px;
    border-radius: 12px;
    display: flex;
    flex-direction: column;
    align-items: center;
  }
  .stat-val {
    font-size: 15px;
    font-weight: 700;
    color: var(--ink);
  }
  .stat-lbl {
    font-size: 10px;
    color: var(--muted);
  }
  .hist-box {
    display: grid;
    grid-template-columns: repeat(7, 1fr);
    gap: 4px;
    align-items: end;
    height: 50px;
    padding: 4px 6px 0;
  }
  .hist-col {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
  }
  .hist-bar {
    width: 100%;
    border-radius: 4px;
    background: rgba(var(--accent-rgb), 0.22);
  }
  .hist-bar.active {
    background: var(--brand);
  }
  .hist-day {
    font-size: 9px;
    color: var(--muted);
  }
  .stage-head {
    padding: 14px 18px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
  }
  .deck-heading {
    margin: 0;
    font-size: 18px;
    font-weight: 400;
    color: var(--ink);
  }
  .deck-desc {
    margin: 2px 0 0;
    font-size: 11.5px;
    color: var(--muted);
  }
  .mode-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .mode-pill {
    padding: 5px 11px;
    border-radius: 999px;
    font-size: 11.5px;
    color: var(--ink);
    border: 1px solid rgba(var(--accent-rgb), 0.2);
  }
  .mode-pill.active {
    background: var(--brand);
    color: var(--brand-ink);
    border-color: var(--accent);
    font-weight: 600;
  }
  .ai-btn {
    color: var(--accent);
  }
  .stage-body {
    flex: 1;
    padding: 20px;
    display: flex;
    flex-direction: column;
    overflow-y: auto;
  }
  .review-wrap {
    max-width: 660px;
    width: 100%;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 16px;
  }
  .review-progress {
    width: 100%;
    display: flex;
    justify-content: space-between;
    font-size: 11.5px;
    color: var(--muted);
  }
  .flashcard {
    width: 100%;
    min-height: 250px;
    padding: 28px 26px;
    border-radius: 22px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 14px;
    text-align: center;
    border: 1px solid rgba(var(--accent-rgb), 0.26);
  }
  .card-tags {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
  }
  .tag-pill {
    font-size: 10px;
    padding: 2px 8px;
    border-radius: 999px;
    background: rgba(var(--brand-rgb), 0.24);
    color: var(--accent);
  }
  .card-img {
    max-height: 150px;
    max-width: 100%;
    border-radius: 12px;
    object-fit: contain;
  }
  .card-face {
    font-size: 19px;
    line-height: 1.55;
    color: var(--ink);
    white-space: pre-wrap;
  }
  .back-face {
    font-size: 16px;
    color: var(--accent);
  }
  .card-divider {
    width: 72%;
  }
  .reveal-btn {
    padding: 10px 26px;
    font-size: 13px;
  }
  .rating-row {
    width: 100%;
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
  }
  .quiz-grade-row {
    display: flex;
    gap: 12px;
  }
  .rate-btn {
    padding: 10px 12px;
    border-radius: 14px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
    font-size: 12px;
    color: var(--ink);
    background: rgba(var(--panel-rgb), 0.6);
    border: 1px solid rgba(var(--accent-rgb), 0.25);
    transition: transform 0.14s ease, border-color 0.14s ease;
  }
  .rate-btn:hover {
    transform: translateY(-2px);
    border-color: var(--accent);
  }
  .rate-btn span {
    font-size: 10.5px;
    color: var(--muted);
  }
  .rate-btn.again {
    border-color: rgba(239, 68, 68, 0.55);
  }
  .rate-btn.good {
    background: var(--brand);
    color: var(--brand-ink);
  }
  .rate-btn.good span {
    color: var(--brand-ink);
    opacity: 0.85;
  }
  .done-state {
    max-width: 520px;
    margin: 36px auto;
    padding: 32px 24px;
    border-radius: 22px;
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 12px;
  }
  .done-state h4 {
    margin: 0;
    font-size: 22px;
    color: var(--ink);
  }
  .done-state p {
    margin: 0;
    font-size: 13px;
    color: var(--muted);
  }
  .done-actions {
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
    justify-content: center;
  }
  .quiz-inp {
    max-width: 460px;
    text-align: center;
  }
  .mini-link {
    font-size: 11px;
    color: var(--accent);
  }
  .manage-wrap {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .card-composer {
    padding: 14px;
    border-radius: 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .comp-top,
  .comp-foot {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .comp-switch {
    display: flex;
    gap: 6px;
  }
  .cards-list {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .manage-card {
    padding: 11px 14px;
    border-radius: 14px;
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 10px;
  }
  .mc-main {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .mc-front {
    font-size: 13px;
    font-weight: 600;
    color: var(--ink);
  }
  .mc-back {
    font-size: 12px;
    color: var(--muted);
    white-space: pre-wrap;
  }
  .mc-meta {
    font-size: 10.5px;
    color: var(--accent);
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }
  .pomo-body {
    padding: 14px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 14px;
  }
  .pomo-presets {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    gap: 5px;
  }
  .pomo-ring-wrap {
    position: relative;
    width: 142px;
    height: 142px;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .pomo-svg {
    width: 100%;
    height: 100%;
  }
  .pomo-readout {
    position: absolute;
    display: flex;
    flex-direction: column;
    align-items: center;
  }
  .pomo-time {
    font-size: 24px;
    font-weight: 700;
    color: var(--ink);
    font-variant-numeric: tabular-nums;
  }
  .pomo-mode {
    font-size: 10.5px;
    color: var(--muted);
  }
  .pomo-btns {
    display: flex;
    gap: 8px;
  }
  .pomo-tip {
    width: 100%;
    padding: 10px 12px;
    border-radius: 14px;
    font-size: 11px;
    color: var(--muted);
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .pomo-tip strong {
    color: var(--ink);
  }
  .modal-backdrop {
    position: fixed;
    inset: 0;
    background: var(--modal-backdrop, rgba(0, 0, 0, 0.52));
    z-index: 160;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .modal-card {
    width: min(640px, 100%);
    max-height: 80vh;
    border-radius: 22px;
    background: var(--modal-surface, rgba(var(--panel-rgb), 0.94));
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .gal-grid {
    padding: 14px;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(125px, 1fr));
    gap: 10px;
    overflow-y: auto;
  }
  .gal-item {
    padding: 8px;
    border-radius: 12px;
    display: flex;
    flex-direction: column;
    gap: 5px;
    font-size: 11px;
    color: var(--ink);
  }
  .gal-thumb {
    width: 100%;
    height: 92px;
    object-fit: cover;
    border-radius: 8px;
  }
  @media (max-width: 1080px) {
    .study-studio {
      grid-template-columns: 1fr;
    }
  }
</style>
