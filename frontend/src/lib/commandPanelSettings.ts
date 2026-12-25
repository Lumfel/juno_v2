/**
 * Persistent settings & offline local data types for the Landing Page Command Panel widget.
 * 100% offline (`localStorage` persistence, zero network calls).
 */

export type CommandPanelStyle = 'liquid_waves' | 'empty_glass';
export type CommandPanelTransition = 'panes' | 'ease';
export type CommandPanelTimeFormat = '12h' | '24h';
export type CommandPanelBatteryWaveMode = 'reactive' | 'static';

export interface CommandPanelSettings {
  enabled: boolean;
  panelStyle: CommandPanelStyle;
  tileGap: number;
  transitionStyle: CommandPanelTransition;
  timeFormat: CommandPanelTimeFormat;
  batteryWaveMode: CommandPanelBatteryWaveMode;
  liveWaves: boolean;
  paneTransitions: boolean;
  tileReactions: boolean;
  liquidThemeFlow: boolean;
}

export const DEFAULT_COMMAND_PANEL_SETTINGS: CommandPanelSettings = {
  enabled: true,
  panelStyle: 'liquid_waves',
  tileGap: 10,
  transitionStyle: 'panes',
  timeFormat: '12h',
  batteryWaveMode: 'reactive',
  liveWaves: true,
  paneTransitions: true,
  tileReactions: true,
  liquidThemeFlow: true
};

export const COMMAND_PANEL_SETTINGS_STORAGE_KEY = 'juno_command_panel_settings_v1';
export const COMMAND_PANEL_SETTINGS_EVENT = 'juno-cmd-settings-changed';
const SETTINGS_STORAGE_KEY = COMMAND_PANEL_SETTINGS_STORAGE_KEY;

export function clampTileGap(val: unknown): number {
  const n = Number(val);
  if (!Number.isFinite(n)) return DEFAULT_COMMAND_PANEL_SETTINGS.tileGap;
  return Math.max(4, Math.min(18, Math.round(n)));
}

export function normalizeCommandPanelSettings(raw: unknown): CommandPanelSettings {
  const obj = (raw && typeof raw === 'object' ? raw : {}) as Record<string, unknown>;
  return {
    enabled: typeof obj.enabled === 'boolean' ? obj.enabled : DEFAULT_COMMAND_PANEL_SETTINGS.enabled,
    panelStyle: obj.panelStyle === 'empty_glass' ? 'empty_glass' : 'liquid_waves',
    tileGap: clampTileGap(obj.tileGap),
    transitionStyle: obj.transitionStyle === 'ease' ? 'ease' : 'panes',
    timeFormat: obj.timeFormat === '24h' ? '24h' : '12h',
    batteryWaveMode: obj.batteryWaveMode === 'static' ? 'static' : 'reactive',
    liveWaves: typeof obj.liveWaves === 'boolean' ? obj.liveWaves : DEFAULT_COMMAND_PANEL_SETTINGS.liveWaves,
    paneTransitions:
      typeof obj.paneTransitions === 'boolean' ? obj.paneTransitions : DEFAULT_COMMAND_PANEL_SETTINGS.paneTransitions,
    tileReactions:
      typeof obj.tileReactions === 'boolean' ? obj.tileReactions : DEFAULT_COMMAND_PANEL_SETTINGS.tileReactions,
    liquidThemeFlow:
      typeof obj.liquidThemeFlow === 'boolean' ? obj.liquidThemeFlow : DEFAULT_COMMAND_PANEL_SETTINGS.liquidThemeFlow
  };
}

export function loadCommandPanelSettings(): CommandPanelSettings {
  if (typeof window === 'undefined') return { ...DEFAULT_COMMAND_PANEL_SETTINGS };
  try {
    const raw = window.localStorage.getItem(SETTINGS_STORAGE_KEY);
    if (!raw) return { ...DEFAULT_COMMAND_PANEL_SETTINGS };
    return normalizeCommandPanelSettings(JSON.parse(raw));
  } catch {
    return { ...DEFAULT_COMMAND_PANEL_SETTINGS };
  }
}

export function saveCommandPanelSettings(settings: CommandPanelSettings): void {
  if (typeof window === 'undefined') return;
  const normalized = normalizeCommandPanelSettings(settings);
  try {
    window.localStorage.setItem(SETTINGS_STORAGE_KEY, JSON.stringify(normalized));
  } catch {
    // Ignore storage quota errors cleanly
  }
  try {
    window.dispatchEvent(new CustomEvent(COMMAND_PANEL_SETTINGS_EVENT, { detail: normalized }));
  } catch {
    // Ignore event dispatch errors in restricted environments
  }
}
