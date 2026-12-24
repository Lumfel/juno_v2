<script lang="ts">
  import type { PageId } from '../lib/particleEngine';

  interface Props {
    onNavigate: (page: PageId) => void;
    onOpenThemes: () => void;
    onOpen3dSettings?: () => void;
  }

  let { onNavigate, onOpenThemes, onOpen3dSettings }: Props = $props();

  type ChapterKey = 'shell' | 'craft' | 'local';
  let activeChapter = $state<ChapterKey>('shell');

  const CHAPTERS: Record<ChapterKey, { title: string; body: string }> = {
    shell: {
      title: 'A clam holding light in deep space',
      body: "Juno's emblem isn't an abstract ring—it is a protective clam shell wrapped around a luminous pearl. Your thoughts, plans, and ledgers stay sheltered inside your own machine, never drifting into external clouds."
    },
    craft: {
      title: 'Japanese Y2K clarity meets frosted rain',
      body: 'Inspired by turn-of-the-millennium Tokyo editorial design, transparent prism-refracted aerogel glass, and Swiss spatial grids, every surface groups related tools cleanly so your eyes move without friction.'
    },
    local: {
      title: 'Built to live offline alongside you',
      body: 'Powered locally through Ollama with customizable themes, Juno pairs warm conversation with structured tasks, timelines, and accounting—always fast, quiet, and under your control.'
    }
  };
</script>

<!-- Approved Japanese Y2K Editorial + Left-Edge Fade-Blur About Page -->
<section class="about-wrap">
  <div class="about-grid">
    <div class="about-left">
      <div class="archive-row">
        <span class="y2k-chrome-pill archive-pill">ジュノ · ARCHIVE</span>
      </div>
      <div class="jp-note">
        <span class="jp-vertical jp-kanji">殻の中の真珠</span>
        <p class="jp-caption">
          The outer shell shields your privacy; the pearl holds quiet clarity at the center.
        </p>
      </div>
    </div>

    <article class="about-right">
      <div class="editorial-fade-left main-editorial y2k-dot-matrix">
        <div class="ed-head hairline-b">
          <div class="ed-title-wrap">
            <span class="pop-accent-bar"></span>
            <h1 class="ed-title font-juno-serif">About Juno</h1>
          </div>
          <span class="jp-vertical ed-seal font-juno-serif">静謐</span>
        </div>

        <p class="ed-lead">
          Inspired by late-90s Tokyo futuristic minimalism and the quiet shelter of a clam cradling a pearl in deep space, Juno is built to feel weightless, personal, and wholly yours.
        </p>

        <div class="chapter-tabs" role="tablist" aria-label="About Juno chapters">
          <button
            type="button"
            class="nav-pill-btn y2k-chrome-pill chapter-pill"
            class:active={activeChapter === 'shell'}
            onclick={() => (activeChapter = 'shell')}
          >
            The Shell &amp; Pearl
          </button>
          <button
            type="button"
            class="nav-pill-btn y2k-chrome-pill chapter-pill"
            class:active={activeChapter === 'craft'}
            onclick={() => (activeChapter = 'craft')}
          >
            Y2K Aerogel Craft
          </button>
          <button
            type="button"
            class="nav-pill-btn y2k-chrome-pill chapter-pill"
            class:active={activeChapter === 'local'}
            onclick={() => (activeChapter = 'local')}
          >
            Local Intelligence
          </button>
        </div>

        <div class="chapter-box inner-fill">
          <h2 class="chapter-title font-juno-serif">{CHAPTERS[activeChapter].title}</h2>
          <p class="chapter-body">{CHAPTERS[activeChapter].body}</p>
        </div>
      </div>

      <div class="editorial-fade-left dual-editorial">
        <div class="dual-cell">
          <span class="dual-head font-juno-serif">Space &amp; Rain</span>
          <p class="dual-body">
            Deep cosmos behind prism-refracted raindrop glass creates calm contrast—giving the eye a quiet resting plane while keeping actions legible.
          </p>
        </div>
        <div class="dual-cell">
          <span class="dual-head font-juno-serif">Ten Atmospheres</span>
          <p class="dual-body">
            Switch between all ten Juno themes—from midnight blue and Raining Paris to Japanese Lantern and Cherry Water Bough—using the top swatch.
          </p>
        </div>
      </div>

      <div class="about-actions">
        <button
          type="button"
          class="orange-pop-cta action-primary"
          onclick={() => (onOpen3dSettings ? onOpen3dSettings() : onNavigate('landing'))}
        >
          Customize 3D Clam &amp; Pearl →
        </button>
        <button type="button" class="aerogel-rain action-secondary" onclick={onOpenThemes}>
          Browse 10 Themes
        </button>
      </div>
    </article>
  </div>
</section>

<style>
  .about-wrap {
    max-width: 1152px;
    margin: 0 auto;
    padding: 40px 32px 64px;
  }
  .about-grid {
    display: grid;
    grid-template-columns: 5fr 7fr;
    gap: 32px;
    align-items: start;
  }
  .about-left {
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-height: 490px;
    pointer-events: none;
  }
  .archive-pill {
    display: inline-block;
    padding: 5px 12px;
    border-radius: 999px;
    font-size: 11px;
    letter-spacing: 0.24em;
    text-transform: uppercase;
    color: var(--accent);
  }
  .jp-note {
    display: flex;
    align-items: flex-end;
    gap: 16px;
    padding-bottom: 16px;
  }
  .jp-kanji {
    font-size: 12px;
    opacity: 0.72;
    color: var(--accent);
  }
  .jp-caption {
    margin: 0;
    font-size: 12px;
    max-width: 185px;
    line-height: 1.6;
    font-weight: 300;
    color: var(--muted);
  }
  .about-right {
    display: flex;
    flex-direction: column;
    gap: 20px;
  }
  .main-editorial {
    border-radius: 12px 24px 24px 12px;
    padding: 28px 32px;
  }
  .ed-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    padding-bottom: 20px;
  }
  .ed-title-wrap {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .ed-title {
    margin: 0;
    font-size: clamp(1.9rem, 3vw, 2.35rem);
    letter-spacing: 0.07em;
    line-height: 1.15;
    font-weight: 400;
  }
  .ed-seal {
    font-size: 12px;
    opacity: 0.8;
    color: var(--accent);
  }
  .ed-lead {
    margin: 20px 0 0;
    font-size: 15.5px;
    line-height: 1.65;
    font-weight: 300;
    color: var(--ink);
    opacity: 0.92;
  }
  .chapter-tabs {
    margin-top: 22px;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .chapter-pill {
    padding: 6px 14px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 500;
  }
  .chapter-box {
    margin-top: 18px;
    padding: 20px;
    border-radius: 16px;
  }
  .chapter-title {
    margin: 0 0 8px;
    font-size: 19px;
    letter-spacing: 0.02em;
    font-weight: 400;
  }
  .chapter-body {
    margin: 0;
    font-size: 14px;
    line-height: 1.65;
    font-weight: 300;
    color: var(--ink);
    opacity: 0.86;
  }
  .dual-editorial {
    border-radius: 12px 24px 24px 12px;
    display: grid;
    grid-template-columns: repeat(2, 1fr);
  }
  .dual-cell {
    padding: 22px 24px;
    border-right: 1px solid rgba(var(--accent-rgb), 0.14);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .dual-cell:last-child {
    border-right: none;
  }
  .dual-head {
    font-size: 12px;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--accent);
  }
  .dual-body {
    margin: 0;
    font-size: 13.5px;
    font-weight: 300;
    line-height: 1.6;
    color: var(--ink);
    opacity: 0.84;
  }
  .about-actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    padding-top: 4px;
  }
  .action-primary {
    padding: 10px 22px;
    font-size: 12px;
    letter-spacing: 0.03em;
  }
  .action-secondary {
    padding: 10px 16px;
    border-radius: 999px;
    font-size: 12px;
    color: var(--accent);
  }
  @media (max-width: 960px) {
    .about-grid {
      grid-template-columns: 1fr;
    }
    .about-left {
      min-height: auto;
    }
    .jp-note {
      display: none;
    }
    .dual-editorial {
      grid-template-columns: 1fr;
    }
    .dual-cell {
      border-right: none;
      border-bottom: 1px solid rgba(var(--accent-rgb), 0.14);
    }
    .dual-cell:last-child {
      border-bottom: none;
    }
  }
</style>
