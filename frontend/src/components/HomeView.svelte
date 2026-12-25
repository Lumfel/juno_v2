<script lang="ts">
  import type { Snippet } from 'svelte';
  import CommandPanel from './CommandPanel.svelte';
  import PoemBox from './PoemBox.svelte';
  import type { CommandPanelSettings } from '../lib/commandPanelSettings';
  import type { JunoMusicPlayer, MusicSnapshot } from '../lib/musicPlayer';
  import type { PageId } from '../lib/particleEngine';
  import type { ThemeKey } from '../lib/themes';

  interface Props {
    assistantName: string;
    themeKey: ThemeKey;
    commandPanelSettings: CommandPanelSettings;
    desktopMode?: boolean;
    poemLoop?: boolean;
    musicSnap?: MusicSnapshot;
    musicPlayer?: JunoMusicPlayer | null;
    voiceOrbOpen?: boolean;
    onToggleMusic?: () => void;
    onSetMusicShuffle?: (on: boolean) => void;
    onSetMusicVolume?: (vol: number) => void;
    onRescanMusic?: () => void;
    onOpenVoiceOrb?: () => void;
    onCycleTheme?: () => void;
    onNotify?: (msg: string) => void;
    settingsContent?: Snippet;
    onOpenSettings?: () => void;
    onNavigate: (page: PageId) => void;
  }

  let {
    assistantName,
    themeKey,
    commandPanelSettings,
    desktopMode = false,
    poemLoop = true,
    musicSnap,
    musicPlayer = null,
    voiceOrbOpen = false,
    onToggleMusic,
    onSetMusicShuffle,
    onSetMusicVolume,
    onRescanMusic,
    onOpenVoiceOrb,
    onCycleTheme,
    onNotify,
    settingsContent,
    onOpenSettings,
    onNavigate
  }: Props = $props();

  type SpecimenKey = 'chat' | 'workspace' | 'accounting';
  let activeSpecimen = $state<SpecimenKey>('chat');

  const SPECIMENS: Record<SpecimenKey, { prompt: string; reply: string }> = {
    chat: {
      prompt: '"My head feels scattered tonight—help me pick just the two things that actually matter."',
      reply: 'Take a breath first. Leave the rest for tomorrow and name what makes tonight lighter.'
    },
    workspace: {
      prompt: '"Add a milestone for the UI review on Dec 19 and link it after the particle prototype."',
      reply: 'Added "UI Review" for Dec 19 on your Gantt timeline and connected it in Workflow.'
    },
    accounting: {
      prompt: '"Record an expense of ₱1,250 for domain renewal today under Operations."',
      reply: 'Logged Expense #104 — ₱1,250.00 under Operations. Cash balance updated and reversible anytime.'
    }
  };
</script>

<!-- Approved Symmetrical Diagonal Landing Page: Top-Left JUNO ↔ Bottom-Right Stack -->
<section class="home-wrap">
  <div class="home-inner">
    <!-- Top-Left: JUNO Title with Shapeless Canvas Gaussian Bokeh Blur + Preserved 8-line Poem -->
    <div class="hero-left">
      <div id="junoTitleAnchor" class="juno-borderless-blur">
        <div class="juno-blur-content">
          <div class="eyebrow-row">
            <span class="pop-accent-bar"></span>
            <span class="eyebrow">Local · Quiet · Yours</span>
          </div>
          <h1 class="hero-title font-juno-serif">{assistantName}</h1>
        </div>
      </div>

      <div class="poem-anchor">
        <PoemBox loop={poemLoop} />
      </div>
    </div>

    <!-- Bottom-Right: Tagline + CTAs (Web only) directly ABOVE Command Panel (or classic Preview Card fallback) -->
    <div class="hero-right" class:has-cmd={commandPanelSettings.enabled}>
      {#if !desktopMode}
        <div class="hero-copy">
          <p class="tagline">
            A calm shell around a quiet pearl—your private companion, workspace, and ledger suspended in local space.
          </p>

          <div class="cta-row">
            <button type="button" class="orange-pop-cta cta-primary" onclick={() => onNavigate('chat')}>
              Start chatting
            </button>
            <button type="button" class="aerogel-rain cta-secondary" onclick={() => onNavigate('workspace')}>
              Open Workspace →
            </button>
          </div>

          <div class="meta-row">
            <span>Runs locally through Ollama.</span>
            <button type="button" class="about-link" onclick={() => onNavigate('about')}>About Juno →</button>
          </div>
        </div>
      {/if}

      {#if commandPanelSettings.enabled}
        <div class="cmd-panel-anchor">
          <CommandPanel
            {themeKey}
            {assistantName}
            settings={commandPanelSettings}
            {musicSnap}
            {musicPlayer}
            {voiceOrbOpen}
            {onToggleMusic}
            {onSetMusicShuffle}
            {onSetMusicVolume}
            {onRescanMusic}
            {onOpenVoiceOrb}
            {onCycleTheme}
            {onNotify}
            {onNavigate}
            {settingsContent}
            {onOpenSettings}
          />
        </div>
      {:else}
        <aside class="specimen-wrap">
          <div class="aerogel-rain specimen-card">
            <div class="specimen-tabs">
              <button
                type="button"
                class="specimen-tab font-juno-serif"
                class:is-active={activeSpecimen === 'chat'}
                onclick={() => (activeSpecimen = 'chat')}
              >
                Chat
              </button>
              <button
                type="button"
                class="specimen-tab font-juno-serif"
                class:is-active={activeSpecimen === 'workspace'}
                onclick={() => (activeSpecimen = 'workspace')}
              >
                Workspace
              </button>
              <button
                type="button"
                class="specimen-tab font-juno-serif"
                class:is-active={activeSpecimen === 'accounting'}
                onclick={() => (activeSpecimen = 'accounting')}
              >
                Ledger
              </button>
            </div>
            <div class="specimen-body hairline-t">
              <p class="spec-prompt">{SPECIMENS[activeSpecimen].prompt}</p>
              <p class="spec-reply hairline-t">
                <span class="spec-name font-juno-serif">{assistantName}</span>
                <span>{SPECIMENS[activeSpecimen].reply}</span>
              </p>
            </div>
          </div>
        </aside>
      {/if}
    </div>
  </div>
</section>

<style>
  .home-wrap {
    width: 100%;
    min-height: calc(100vh - 72px);
    display: flex;
  }
  .home-inner {
    width: 100%;
    max-width: 1260px;
    margin: 0 auto;
    padding: 48px 24px 40px 36px;
    display: flex;
    flex-direction: row;
    justify-content: space-between;
    gap: 56px;
  }
  .hero-left {
    align-self: stretch;
    text-align: left;
    flex-shrink: 0;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 24px;
  }
  .poem-anchor {
    margin-top: auto;
  }
  .juno-borderless-blur {
    position: relative;
    display: inline-block;
  }
  .juno-blur-content {
    position: relative;
    z-index: 2;
    display: flex;
    flex-direction: column;
    gap: 10px;
    text-shadow: 0 0 22px rgba(var(--bg-rgb), 0.48), 0 0 10px rgba(var(--accent-rgb), 0.22);
  }
  .eyebrow-row {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .eyebrow {
    font-size: 11px;
    letter-spacing: 0.26em;
    text-transform: uppercase;
    color: var(--accent);
  }
  .hero-title {
    margin: 0;
    font-size: clamp(3rem, 5.2vw, 3.85rem);
    letter-spacing: 0.18em;
    text-transform: uppercase;
    line-height: 1;
    font-weight: 400;
  }
  .hero-right {
    width: 100%;
    max-width: 368px;
    margin-left: auto;
    align-self: flex-end;
    display: flex;
    flex-direction: column;
    gap: 20px;
  }
  .hero-right.has-cmd {
    max-width: 500px;
    padding-left: 16px;
  }
  .cmd-panel-anchor {
    width: 100%;
    max-width: 472px;
    margin-left: auto;
  }
  .hero-copy {
    display: flex;
    flex-direction: column;
    gap: 14px;
    text-align: left;
  }
  .tagline {
    margin: 0;
    font-size: 15px;
    line-height: 1.65;
    font-weight: 300;
    color: var(--ink);
  }
  .cta-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
  }
  .cta-primary {
    padding: 10px 20px;
    font-size: 13px;
    letter-spacing: 0.02em;
  }
  .cta-secondary {
    padding: 10px 16px;
    border-radius: 999px;
    font-size: 13px;
    font-weight: 500;
    color: var(--ink);
  }
  .cta-secondary:hover {
    opacity: 0.94;
  }
  .meta-row {
    display: flex;
    align-items: center;
    gap: 16px;
    font-size: 12px;
    color: var(--muted);
  }
  .about-link {
    color: var(--accent);
    padding: 0;
    font-size: 12px;
  }
  .about-link:hover {
    text-decoration: underline;
  }
  .specimen-card {
    border-radius: 16px;
  }
  .specimen-tabs {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
  }
  .specimen-tab {
    padding: 10px 8px;
    font-size: 12px;
    letter-spacing: 0.04em;
    color: var(--ink);
    border-right: 1px solid rgba(var(--accent-rgb), 0.16);
    transition: background 0.22s ease;
  }
  .specimen-tab:last-child {
    border-right: none;
  }
  .specimen-tab:hover {
    background: rgba(var(--accent-rgb), 0.08);
  }
  .specimen-tab.is-active {
    background: rgba(var(--brand-rgb), 0.24);
  }
  .specimen-body {
    padding: 14px;
    background: rgba(var(--bg-rgb), 0.14);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .spec-prompt {
    margin: 0;
    font-size: 12px;
    line-height: 1.55;
    color: var(--ink);
  }
  .spec-reply {
    margin: 0;
    padding-top: 8px;
    font-size: 11px;
    font-weight: 300;
    line-height: 1.55;
    color: var(--muted);
  }
  .spec-name {
    text-transform: uppercase;
    letter-spacing: 0.16em;
    font-size: 10px;
    color: var(--accent);
    margin-right: 6px;
  }
  @media (max-width: 1024px) {
    .home-inner {
      flex-direction: column;
      padding: 28px 18px 36px;
      gap: 28px;
    }
    .hero-right,
    .hero-right.has-cmd {
      max-width: 100%;
      padding-left: 0;
      margin-left: 0;
      align-self: stretch;
    }
    .cmd-panel-anchor {
      margin-left: auto;
      margin-right: auto;
    }
  }
</style>
