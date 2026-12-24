/**
 * 100% Offline Stroke-Based SVG Icon Library (~44 icons) for Juno Word & Juno Slides.
 * Zero external icon CDNs, zero raw user SVG injection (hardcoded safe primitives only).
 */

export type OfflineIconCategory = 'essentials' | 'business' | 'tech' | 'media';

export interface OfflineIconDef {
  id: string;
  label: string;
  category: OfflineIconCategory;
  tags: string[];
  body: string;
}

export const OFFLINE_ICON_CATEGORIES: Array<{ id: 'all' | OfflineIconCategory; label: string }> = [
  { id: 'all', label: 'All' },
  { id: 'essentials', label: 'Essentials' },
  { id: 'business', label: 'Business' },
  { id: 'tech', label: 'Tech' },
  { id: 'media', label: 'Media & Nav' }
];

export const OFFLINE_ICONS: OfflineIconDef[] = [
  // Essentials (12)
  {
    id: 'star',
    label: 'Star',
    category: 'essentials',
    tags: ['favorite', 'rating', 'highlight'],
    body: '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2" />'
  },
  {
    id: 'heart',
    label: 'Heart',
    category: 'essentials',
    tags: ['like', 'love', 'health'],
    body: '<path d="M19.5 12.57 12 20l-7.5-7.43A5 5 0 0 1 12 6.01a5 5 0 0 1 7.5 6.56Z" />'
  },
  {
    id: 'check-circle',
    label: 'Check Circle',
    category: 'essentials',
    tags: ['done', 'ok', 'verified', 'success'],
    body: '<circle cx="12" cy="12" r="9.5" /><polyline points="8.5 12.2 11 14.7 16 9.5" />'
  },
  {
    id: 'alert-triangle',
    label: 'Warning',
    category: 'essentials',
    tags: ['caution', 'alert', 'risk'],
    body: '<path d="M10.3 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" /><line x1="12" y1="9" x2="12" y2="13.5" /><line x1="12" y1="17" x2="12.01" y2="17" />'
  },
  {
    id: 'info',
    label: 'Info',
    category: 'essentials',
    tags: ['help', 'note', 'about'],
    body: '<circle cx="12" cy="12" r="9.5" /><line x1="12" y1="16" x2="12" y2="12" /><line x1="12" y1="8.2" x2="12.01" y2="8.2" />'
  },
  {
    id: 'sparkles',
    label: 'Sparkles',
    category: 'essentials',
    tags: ['magic', 'idea', 'new', 'featured'],
    body: '<path d="m12 3 1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3Z" /><path d="M19 3v3M20.5 4.5h-3M5 17v3M6.5 18.5h-3" />'
  },
  {
    id: 'bolt',
    label: 'Lightning',
    category: 'essentials',
    tags: ['fast', 'power', 'energy', 'zap'],
    body: '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />'
  },
  {
    id: 'flame',
    label: 'Flame',
    category: 'essentials',
    tags: ['hot', 'trend', 'fire'],
    body: '<path d="M12 2.5c2.2 3 5.5 5.4 5.5 10a5.5 5.5 0 1 1-11 0c0-2.4 1.2-4.6 2.5-6.2.3 1.8 1.5 2.7 1.5 2.7.2-2.6 1.5-4.7 1.5-6.5Z" />'
  },
  {
    id: 'flag',
    label: 'Flag',
    category: 'essentials',
    tags: ['milestone', 'goal', 'report'],
    body: '<path d="M5 21V4h13l-2.5 5L18 14H5" />'
  },
  {
    id: 'bookmark',
    label: 'Bookmark',
    category: 'essentials',
    tags: ['save', 'tag', 'read'],
    body: '<path d="M6 3h12a1 1 0 0 1 1 1v17l-7-4-7 4V4a1 1 0 0 1 1-1Z" />'
  },
  {
    id: 'bell',
    label: 'Bell',
    category: 'essentials',
    tags: ['notify', 'reminder', 'alert'],
    body: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" /><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />'
  },
  {
    id: 'lock',
    label: 'Lock',
    category: 'essentials',
    tags: ['security', 'private', 'safe'],
    body: '<rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" />'
  },

  // Business & Data (12)
  {
    id: 'trending-up',
    label: 'Growth',
    category: 'business',
    tags: ['chart', 'up', 'revenue', 'kpi'],
    body: '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17" /><polyline points="16 7 22 7 22 13" />'
  },
  {
    id: 'bar-chart',
    label: 'Bar Chart',
    category: 'business',
    tags: ['analytics', 'metrics', 'data'],
    body: '<line x1="18" y1="20" x2="18" y2="10" /><line x1="12" y1="20" x2="12" y2="4" /><line x1="6" y1="20" x2="6" y2="14" /><line x1="3" y1="20" x2="21" y2="20" />'
  },
  {
    id: 'pie-chart',
    label: 'Pie Chart',
    category: 'business',
    tags: ['share', 'budget', 'breakdown'],
    body: '<path d="M21.2 15.9A10 10 0 1 1 8.1 2.8" /><path d="M22 12A10 10 0 0 0 12 2v10Z" />'
  },
  {
    id: 'target',
    label: 'Target',
    category: 'business',
    tags: ['goal', 'objective', 'okr', 'focus'],
    body: '<circle cx="12" cy="12" r="9.5" /><circle cx="12" cy="12" r="5.5" /><circle cx="12" cy="12" r="1.8" />'
  },
  {
    id: 'briefcase',
    label: 'Briefcase',
    category: 'business',
    tags: ['work', 'job', 'company', 'enterprise'],
    body: '<rect x="3" y="7" width="18" height="13" rx="2" /><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" /><line x1="3" y1="13" x2="21" y2="13" />'
  },
  {
    id: 'calendar',
    label: 'Calendar',
    category: 'business',
    tags: ['date', 'schedule', 'timeline'],
    body: '<rect x="3" y="4" width="18" height="17" rx="2" /><line x1="16" y1="2" x2="16" y2="6" /><line x1="8" y1="2" x2="8" y2="6" /><line x1="3" y1="10" x2="21" y2="10" />'
  },
  {
    id: 'clock',
    label: 'Clock',
    category: 'business',
    tags: ['time', 'deadline', 'duration'],
    body: '<circle cx="12" cy="12" r="9.5" /><polyline points="12 6.5 12 12 16 14" />'
  },
  {
    id: 'award',
    label: 'Award',
    category: 'business',
    tags: ['medal', 'prize', 'quality'],
    body: '<circle cx="12" cy="8.5" r="5.5" /><path d="M8.5 13.5 7 22l5-2.5L17 22l-1.5-8.5" />'
  },
  {
    id: 'shield-check',
    label: 'Shield Check',
    category: 'business',
    tags: ['trust', 'compliance', 'security'],
    body: '<path d="M12 2.5 4.5 5.5v6c0 5 3.3 8.8 7.5 10 4.2-1.2 7.5-5 7.5-10v-6L12 2.5Z" /><polyline points="9 12 11.2 14.2 15.5 9.8" />'
  },
  {
    id: 'users',
    label: 'Team',
    category: 'business',
    tags: ['people', 'group', 'customers'],
    body: '<circle cx="9" cy="8" r="3.5" /><path d="M2.5 20a6.5 6.5 0 0 1 13 0" /><circle cx="17" cy="9" r="2.8" /><path d="M16.5 14.5a5 5 0 0 1 5 5.5" />'
  },
  {
    id: 'dollar',
    label: 'Finance',
    category: 'business',
    tags: ['money', 'price', 'cost', 'revenue'],
    body: '<line x1="12" y1="2.5" x2="12" y2="21.5" /><path d="M16.5 6.5c0-1.8-2-3-4.5-3s-4.5 1.2-4.5 3 1.5 2.7 4.5 3.4 4.5 1.6 4.5 3.6-2 3.5-4.5 3.5-4.5-1.4-4.5-3.3" />'
  },
  {
    id: 'layers',
    label: 'Layers',
    category: 'business',
    tags: ['stack', 'architecture', 'tiers'],
    body: '<polygon points="12 2.5 2.5 7.5 12 12.5 21.5 7.5 12 2.5" /><polyline points="2.5 12.5 12 17.5 21.5 12.5" /><polyline points="2.5 17 12 22 21.5 17" />'
  },

  // Tech & Dev (10)
  {
    id: 'code',
    label: 'Code',
    category: 'tech',
    tags: ['dev', 'programming', 'html', 'syntax'],
    body: '<polyline points="16 18 22 12 16 6" /><polyline points="8 6 2 12 8 18" />'
  },
  {
    id: 'terminal',
    label: 'Terminal',
    category: 'tech',
    tags: ['cli', 'shell', 'console'],
    body: '<rect x="3" y="4" width="18" height="16" rx="2" /><polyline points="7 10 10.5 13 7 16" /><line x1="12.5" y1="16" x2="17" y2="16" />'
  },
  {
    id: 'cpu',
    label: 'CPU Chip',
    category: 'tech',
    tags: ['hardware', 'ai', 'compute', 'processor'],
    body: '<rect x="6" y="6" width="12" height="12" rx="2" /><rect x="9.5" y="9.5" width="5" height="5" /><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4" />'
  },
  {
    id: 'database',
    label: 'Database',
    category: 'tech',
    tags: ['storage', 'sqlite', 'sql', 'server'],
    body: '<ellipse cx="12" cy="5.5" rx="8" ry="3" /><path d="M4 5.5v13c0 1.7 3.6 3 8 3s8-1.3 8-3v-13" /><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3" />'
  },
  {
    id: 'globe',
    label: 'Globe',
    category: 'tech',
    tags: ['web', 'world', 'network', 'global'],
    body: '<circle cx="12" cy="12" r="9.5" /><line x1="2.5" y1="12" x2="21.5" y2="12" /><path d="M12 2.5a14 14 0 0 1 0 19 14 14 0 0 1 0-19Z" />'
  },
  {
    id: 'cloud',
    label: 'Cloud',
    category: 'tech',
    tags: ['sync', 'weather', 'hosting'],
    body: '<path d="M17.5 19H7a4.5 4.5 0 0 1-.8-8.9A6 6 0 0 1 17.8 8.5 4.5 4.5 0 0 1 17.5 19Z" />'
  },
  {
    id: 'git-branch',
    label: 'Git Branch',
    category: 'tech',
    tags: ['version', 'workflow', 'fork'],
    body: '<circle cx="6" cy="6" r="2.5" /><circle cx="18" cy="6" r="2.5" /><circle cx="6" cy="18" r="2.5" /><line x1="6" y1="8.5" x2="6" y2="15.5" /><path d="M18 8.5a7 7 0 0 1-7 7H8.5" />'
  },
  {
    id: 'rocket',
    label: 'Rocket',
    category: 'tech',
    tags: ['launch', 'startup', 'ship', 'speed'],
    body: '<path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09Z" /><path d="m12 15-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2Z" /><path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0" /><path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5" />'
  },
  {
    id: 'search',
    label: 'Search',
    category: 'tech',
    tags: ['find', 'magnify', 'inspect'],
    body: '<circle cx="10.5" cy="10.5" r="7" /><line x1="21" y1="21" x2="15.6" y2="15.6" />'
  },
  {
    id: 'settings',
    label: 'Gear',
    category: 'tech',
    tags: ['config', 'system', 'options'],
    body: '<circle cx="12" cy="12" r="3.2" /><path d="M12 2.5v2.2M12 19.3v2.2M4.9 4.9l1.6 1.6M17.5 17.5l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.9 19.1l1.6-1.6M17.5 6.5l1.6-1.6" />'
  },

  // Media & Navigation (10)
  {
    id: 'lightbulb',
    label: 'Idea',
    category: 'media',
    tags: ['tip', 'insight', 'creative', 'bulb'],
    body: '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.7.6 1 1.3 1 2.1h5c0-.8.3-1.5 1-2.1A6 6 0 0 0 12 3Z" />'
  },
  {
    id: 'compass',
    label: 'Compass',
    category: 'media',
    tags: ['direction', 'strategy', 'explore'],
    body: '<circle cx="12" cy="12" r="9.5" /><polygon points="16.2 7.8 14.1 14.1 7.8 16.2 9.9 9.9 16.2 7.8" />'
  },
  {
    id: 'map-pin',
    label: 'Location',
    category: 'media',
    tags: ['place', 'pin', 'map', 'address'],
    body: '<path d="M12 21.5s-7-6.2-7-11.5a7 7 0 1 1 14 0c0 5.3-7 11.5-7 11.5Z" /><circle cx="12" cy="10" r="2.5" />'
  },
  {
    id: 'mail',
    label: 'Mail',
    category: 'media',
    tags: ['email', 'contact', 'inbox'],
    body: '<rect x="3" y="5" width="18" height="14" rx="2" /><polyline points="3 7 12 13 21 7" />'
  },
  {
    id: 'message',
    label: 'Chat',
    category: 'media',
    tags: ['comment', 'quote', 'feedback'],
    body: '<path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 8.5 8.5 0 0 1-3.8-.9L3 20.5l1.5-4.8A8.3 8.3 0 0 1 3.6 11.5a8.5 8.5 0 0 1 8.4-8.5 8.5 8.5 0 0 1 9 8.5Z" />'
  },
  {
    id: 'music',
    label: 'Music Note',
    category: 'media',
    tags: ['audio', 'song', 'sound'],
    body: '<path d="M9 18V5l12-2v13" /><circle cx="6" cy="18" r="3" /><circle cx="18" cy="16" r="3" />'
  },
  {
    id: 'camera',
    label: 'Camera',
    category: 'media',
    tags: ['photo', 'image', 'visual'],
    body: '<path d="M21 18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2h3l2-3h4l2 3h3a2 2 0 0 1 2 2Z" /><circle cx="12" cy="13" r="3.5" />'
  },
  {
    id: 'play-circle',
    label: 'Play',
    category: 'media',
    tags: ['video', 'demo', 'start'],
    body: '<circle cx="12" cy="12" r="9.5" /><polygon points="10 8.5 16 12 10 15.5 10 8.5" />'
  },
  {
    id: 'arrow-right',
    label: 'Arrow Right',
    category: 'media',
    tags: ['next', 'flow', 'step', 'direction'],
    body: '<line x1="4" y1="12" x2="20" y2="12" /><polyline points="14 6 20 12 14 18" />'
  },
  {
    id: 'refresh',
    label: 'Cycle',
    category: 'media',
    tags: ['loop', 'iterate', 'sync', 'repeat'],
    body: '<polyline points="21 4 21 10 15 10" /><polyline points="3 20 3 14 9 14" /><path d="M3.5 9a9 9 0 0 1 14.9-3.4L21 10M3 14l2.6 4.4A9 9 0 0 0 20.5 15" />'
  }
];

const ICON_MAP = new Map<string, OfflineIconDef>(OFFLINE_ICONS.map((ic) => [ic.id, ic]));

export function getOfflineIcon(iconId: string | undefined | null): OfflineIconDef | null {
  if (!iconId) return null;
  return ICON_MAP.get(iconId) ?? null;
}

export function sanitizeHexColor(hex: string | undefined, fallback = '#2E75B6'): string {
  const cleaned = String(hex ?? '').trim();
  return /^#[0-9a-fA-F]{6}$/.test(cleaned) ? cleaned : fallback;
}

export function buildOfflineIconSvg(iconId: string, color = '#2E75B6', sizePx = 96): string | null {
  const icon = getOfflineIcon(iconId);
  if (!icon) return null;
  const col = sanitizeHexColor(color, '#2E75B6');
  const sz = Math.max(24, Math.min(512, Math.round(sizePx)));
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${sz}" height="${sz}" viewBox="0 0 24 24" fill="none" stroke="${col}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${icon.body}</svg>`;
}
