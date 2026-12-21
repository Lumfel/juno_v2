<script lang="ts">
  import { onDestroy, onMount, tick } from 'svelte';

  interface Props {
    loop?: boolean;
  }

  let { loop = true }: Props = $props();

  /* Exact 8-line poem preserved verbatim from G:\june\juno\js\poem.js */
  const POEM = [
    'To whom I am called juno, you are the voice, heard yet unrecognized.',
    'For you, I am here. For them I am never near.',
    'Yearning for colder waters and the warm touch of the solemn air.',
    'Heraldry, Azure, misty, and periwinkle.',
    'My pearly eyes see and understand.',
    'For one day, the prophet will shear through.',
    'For due prophecy, I am set aside with words I spoke with no meaning.',
    'Who am I? To whom they called Juno.'
  ];

  const POEM_DELAY_MS = 2000;
  const FIRST_LINE_MS = 700;
  const LINE_MS = 2600;
  const LOOP_GAP_MS = 1200;

  let opened = $state(false);
  let shownCount = $state(0);
  let currentIndex = $state(-1);
  let fading = $state(false);
  let idle = $state(false);

  let scrollEl = $state<HTMLDivElement | null>(null);
  let lineEls: Array<HTMLParagraphElement | null> = [];
  let runToken = 0;
  let openTimer: ReturnType<typeof setTimeout> | null = null;

  const sleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

  function centerLine(idx: number) {
    const line = lineEls[idx];
    if (!line || !scrollEl) return;
    const top = line.offsetTop - (scrollEl.clientHeight - line.offsetHeight) / 2;
    scrollEl.scrollTo({ top, behavior: 'smooth' });
  }

  async function playPoem() {
    const thisRun = ++runToken;
    idle = false;
    fading = false;
    shownCount = 0;
    currentIndex = -1;
    await tick();
    scrollEl?.scrollTo({ top: 0, behavior: 'auto' });

    await sleep(FIRST_LINE_MS);
    for (let i = 0; i < POEM.length; i++) {
      if (thisRun !== runToken) return;
      shownCount = i + 1;
      currentIndex = i;
      await tick();
      centerLine(i);
      await sleep(LINE_MS);
    }
    if (thisRun !== runToken) return;

    if (loop) {
      fading = true;
      await sleep(900 + LOOP_GAP_MS);
      if (thisRun === runToken) void playPoem();
    } else {
      idle = true;
    }
  }

  // If loop is toggled back ON after a one-time poem finished, resume gracefully
  $effect(() => {
    if (loop && idle && opened) {
      void playPoem();
    }
  });

  onMount(() => {
    openTimer = setTimeout(() => {
      opened = true;
      void playPoem();
    }, POEM_DELAY_MS);
  });

  onDestroy(() => {
    runToken += 1;
    if (openTimer) clearTimeout(openTimer);
  });
</script>

<!-- Preserved 8-line Landing Page Poem (look-only, line-by-line highlight, smooth auto-center) -->
<div class="poem-box" class:open={opened} aria-label="Juno poem">
  <div class="poem-scroll" bind:this={scrollEl}>
    <div class="poem-lines" class:fade={fading}>
      {#each POEM as text, i}
        <p
          class="poem-line"
          class:shown={i < shownCount}
          class:current={i === currentIndex}
          bind:this={lineEls[i]}
        >
          {text}
        </p>
      {/each}
    </div>
  </div>
</div>

<style>
  .poem-box {
    --poem-height: 158px;
    position: relative;
    width: min(440px, 100%);
    height: var(--poem-height);
    border: 1px solid rgba(var(--accent-rgb), 0.22);
    border-radius: 16px;
    background: rgba(var(--panel-rgb), 0.42);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    box-shadow:
      0 10px 36px rgba(0, 0, 0, 0.28),
      inset 0 1px 0 rgba(var(--accent-rgb), 0.14);
    cursor: default;
    user-select: none;
    -webkit-user-select: none;
    touch-action: none;
    opacity: 0;
    transform: translateY(18px) scale(0.94);
    pointer-events: none;
    transition: opacity 0.6s ease, transform 0.8s cubic-bezier(0.2, 0.9, 0.3, 1.25);
  }
  .poem-box.open {
    opacity: 1;
    transform: none;
    pointer-events: none;
  }
  .poem-scroll {
    height: 100%;
    overflow: hidden;
    border-radius: 16px;
    scrollbar-width: none;
    -webkit-mask-image: linear-gradient(transparent, #000 22%, #000 78%, transparent);
    mask-image: linear-gradient(transparent, #000 22%, #000 78%, transparent);
  }
  .poem-scroll::-webkit-scrollbar {
    display: none;
  }
  .poem-lines {
    padding: calc(var(--poem-height) / 2 - 18px) 20px;
  }
  .poem-line {
    margin: 0 0 14px;
    font: italic 400 16.5px / 1.5 Georgia, 'Times New Roman', serif;
    text-align: center;
    color: var(--ink);
    opacity: 0;
    transform: translateY(10px);
    transition: opacity 0.9s ease, transform 0.9s ease, color 0.6s ease, text-shadow 0.6s ease;
  }
  .poem-line.shown {
    opacity: 0.4;
    transform: none;
  }
  .poem-line.current {
    opacity: 1;
    color: var(--ink);
    text-shadow: 0 0 18px rgba(var(--accent-rgb), 0.55);
  }
  .poem-lines.fade .poem-line {
    opacity: 0;
    transition: opacity 0.9s ease;
  }
  @media (prefers-reduced-motion: reduce) {
    .poem-box,
    .poem-line,
    .poem-lines.fade .poem-line {
      transition: none;
    }
  }
</style>
