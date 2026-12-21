<script module lang="ts">
  import type {
    DeckThemePreset,
    DocLineSpacing,
    DocMargins,
    DocOrientation,
    DocPageSize,
    DocPaperStyle,
    SlideData,
    SlideElement
  } from '../../lib/bridge';

  export interface WordGalleryTemplate {
    id: string;
    name: string;
    title: string;
    page_size: DocPageSize;
    margins: DocMargins;
    orientation: DocOrientation;
    paper_style: DocPaperStyle;
    line_spacing: DocLineSpacing;
    columns: 1 | 2 | 3;
    header_text: string;
    footer_text: string;
    accent: string;
    previewKind: 'blank' | 'resume_adj' | 'letter' | 'newsletter' | 'resume_block' | 'brief';
    content_html: string;
  }

  export interface SlidesGalleryTemplate {
    id: string;
    name: string;
    title: string;
    theme_preset: DeckThemePreset;
    previewBg: string;
    previewSurface: string;
    previewInk: string;
    previewAccent: string;
    previewKind: 'blank' | 'pitch' | 'defense' | 'data' | 'lookbook' | 'keynote';
    buildSlides: () => SlideData[];
  }

  export const WORD_GALLERY_TEMPLATES: WordGalleryTemplate[] = [
    {
      id: 'blank',
      name: 'Blank document',
      title: 'Untitled Document',
      page_size: 'letter',
      margins: 'normal',
      orientation: 'portrait',
      paper_style: 'print_white',
      line_spacing: '1.15',
      columns: 1,
      header_text: '',
      footer_text: '',
      accent: '#2E75B6',
      previewKind: 'blank',
      content_html: '<p></p>'
    },
    {
      id: 'resume_adjacency',
      name: 'Resume (Adjacency)',
      title: 'Resume — Adjacency',
      page_size: 'letter',
      margins: 'narrow',
      orientation: 'portrait',
      paper_style: 'print_white',
      line_spacing: '1.15',
      columns: 1,
      header_text: '',
      footer_text: '',
      accent: '#1F4E79',
      previewKind: 'resume_adj',
      content_html:
        '<h1 style="color:#1F4E79; margin-bottom:2px;">ALEXANDRA REYES</h1>' +
        '<p style="color:#475569; margin-top:0;">Product Designer · Manila, PH · alexandra@example.com · portfolio.local</p>' +
        '<hr>' +
        '<h2 style="color:#1F4E79;">EXPERIENCE</h2>' +
        '<p><strong>Senior Product Designer — Northstar Studio</strong> <em>(2023 – Present)</em></p>' +
        '<ul><li>Led end-to-end redesign of desktop productivity suite, cutting task latency by 38%.</li>' +
        '<li>Established accessible design tokens across 10 light and dark themes.</li></ul>' +
        '<p><strong>UX Designer — Harbor Systems</strong> <em>(2020 – 2023)</em></p>' +
        '<ul><li>Built interactive prototypes and ran bi-weekly usability studies with 40+ customers.</li></ul>' +
        '<h2 style="color:#1F4E79;">EDUCATION</h2>' +
        '<p><strong>B.S. in Information Design</strong> — University of the Philippines <em>(2016 – 2020)</em></p>' +
        '<h2 style="color:#1F4E79;">SKILLS</h2>' +
        '<p>Design Systems · Typography · Prototyping · Accessibility (WCAG AA) · HTML/CSS · Research</p>'
    },
    {
      id: 'formal_letter',
      name: 'Formal letter',
      title: 'Formal Letter',
      page_size: 'letter',
      margins: 'normal',
      orientation: 'portrait',
      paper_style: 'print_white',
      line_spacing: '1.15',
      columns: 1,
      header_text: '',
      footer_text: '',
      accent: '#334155',
      previewKind: 'letter',
      content_html:
        '<p><strong>Jordan Santos</strong><br>412 Harbor Avenue, Suite 300<br>Iloilo City, 5000<br>jordan@example.com</p>' +
        '<p>December 21, 2026</p>' +
        '<p><strong>Elena Cruz</strong><br>Director of Operations<br>Meridian Publishing Group</p>' +
        '<p>Dear Ms. Cruz,</p>' +
        '<p>I am writing to formally confirm our partnership schedule for the upcoming Q1 editorial release. Our team has finalized the manuscript guidelines, production milestones, and offline review workflow.</p>' +
        '<p>Enclosed with this correspondence is the finalized project brief detailing deliverables, proofing standards, and target publication dates. Please let us know if any adjustments are required prior to kickoff.</p>' +
        '<p>Thank you for your continued collaboration and thoughtful leadership.</p>' +
        '<p>Sincerely,</p>' +
        '<p><strong>Jordan Santos</strong><br>Managing Editor</p>'
    },
    {
      id: 'newsletter_2col',
      name: 'Newsletter (2-column)',
      title: 'Studio Dispatch — Issue 04',
      page_size: 'letter',
      margins: 'narrow',
      orientation: 'portrait',
      paper_style: 'print_white',
      line_spacing: '1.15',
      columns: 2,
      header_text: 'STUDIO DISPATCH · QUARTERLY EDITION',
      footer_text: 'Issue 04 · Offline Archive',
      accent: '#C2410C',
      previewKind: 'newsletter',
      content_html:
        '<h1 style="color:#C2410C;">THE STUDIO DISPATCH</h1>' +
        '<p><em>Issue 04 · Winter Edition · Craft, Typography &amp; Local-First Tools</em></p>' +
        '<h2>Designing Calm Offline Workspaces</h2>' +
        '<p>Thoughtful software respects attention. By keeping documents, dictionaries, and media stored locally, writers gain instantaneous feedback without network latency or distracting popups.</p>' +
        '<blockquote>"Clarity comes from removing everything that competes with the page."</blockquote>' +
        '<h2>Notes From the Workshop</h2>' +
        '<ul><li><strong>New Multi-Page Engine:</strong> Crisp Letter, A4, and Legal sheets with live margins.</li>' +
        '<li><strong>System Typography:</strong> Full native font support directly from your operating system.</li>' +
        '<li><strong>Curated Palettes:</strong> Six balanced color stories built for legible print and slides.</li></ul>' +
        '<h2>Upcoming Calendar</h2>' +
        '<p>Join our next studio showcase on the first Friday of next month for live typography critiques and layout reviews.</p>'
    },
    {
      id: 'resume_color_block',
      name: 'Color block resume',
      title: 'Resume — Color Block',
      page_size: 'a4',
      margins: 'narrow',
      orientation: 'portrait',
      paper_style: 'print_white',
      line_spacing: '1.15',
      columns: 1,
      header_text: '',
      footer_text: '',
      accent: '#14532D',
      previewKind: 'resume_block',
      content_html:
        '<div class="callout-box" style="background:#14532D; color:#F0FDF4; border-left:6px solid #65A30D; padding:14px 16px; border-radius:6px;">' +
        '<h1 style="margin:0; color:#F0FDF4;">MARCO VILLANUEVA</h1>' +
        '<p style="margin:4px 0 0; color:#D9F99D;">Software Engineer · Local-First Systems &amp; Full-Stack Architecture</p>' +
        '</div>' +
        '<h2 style="color:#14532D;">PROFILE</h2>' +
        '<p>Pragmatic engineer focused on fast offline desktop applications, deterministic NLP tooling, and resilient SQLite data models.</p>' +
        '<h2 style="color:#14532D;">EXPERIENCE &amp; IMPACT</h2>' +
        '<table><thead><tr><th>Role &amp; Organization</th><th>Period</th><th>Key Outcomes</th></tr></thead>' +
        '<tbody><tr><td><strong>Lead Engineer</strong> · Pacific Labs</td><td>2023–2026</td><td>Architected Python + Svelte offline desktop suite serving 12k users.</td></tr>' +
        '<tr><td><strong>Systems Developer</strong> · Kestrel Co.</td><td>2020–2023</td><td>Cut build and query latency by 64% using SQLite WAL + FTS5.</td></tr></tbody></table>' +
        '<h2 style="color:#14532D;">CORE STACK</h2>' +
        '<ul><li>Python · FastAPI · SQLite FTS5 · TypeScript · Svelte 5 · WebGL / Three.js</li></ul>'
    },
    {
      id: 'project_brief',
      name: 'Project brief',
      title: 'Project Brief — Q1 Initiative',
      page_size: 'a4',
      margins: 'normal',
      orientation: 'portrait',
      paper_style: 'print_white',
      line_spacing: '1.5',
      columns: 1,
      header_text: 'PROJECT BRIEF · INTERNAL',
      footer_text: 'Confidential Draft',
      accent: '#4F46E5',
      previewKind: 'brief',
      content_html:
        '<h1 style="color:#4F46E5;">Project Brief: Studio Redesign</h1>' +
        '<p><strong>Owner:</strong> Product Team · <strong>Target Launch:</strong> March 2026 · <strong>Status:</strong> Active</p>' +
        '<h2>1. Objective</h2>' +
        '<p>Deliver a unified offline document and presentation experience with instant system typography, curated color palettes, and zero-friction templates.</p>' +
        '<h2>2. Scope &amp; Milestones</h2>' +
        '<table><thead><tr><th>Milestone</th><th>Deliverable</th><th>Target Date</th><th>Owner</th></tr></thead>' +
        '<tbody><tr><td>M1 · Foundations</td><td>OS Font API &amp; Palette System</td><td>Week 1</td><td>Core</td></tr>' +
        '<tr><td>M2 · Authoring</td><td>Template Gallery &amp; Ribbon Polish</td><td>Week 2</td><td>Design</td></tr>' +
        '<tr><td>M3 · QA</td><td>Cross-Theme Contrast &amp; Export Tests</td><td>Week 3</td><td>QA</td></tr></tbody></table>' +
        '<h2>3. Success Criteria</h2>' +
        '<ul><li>Zero layout clipping from 30% to 200% zoom.</li><li>100% offline compatibility across Windows, Linux, and macOS.</li></ul>'
    }
  ];

  function uid(prefix: string): string {
    return `${prefix}_${Math.random().toString(36).slice(2, 8)}`;
  }

  function mkEl(
    spec: Omit<SlideElement, 'id' | 'rotation' | 'opacity' | 'locked'> &
      Partial<Pick<SlideElement, 'rotation' | 'opacity' | 'locked'>>
  ): SlideElement {
    return {
      id: uid('el'),
      rotation: 0,
      opacity: 1,
      locked: false,
      ...spec
    };
  }

  export const SLIDES_GALLERY_TEMPLATES: SlidesGalleryTemplate[] = [
    {
      id: 'blank_deck',
      name: 'Blank deck',
      title: 'Untitled Deck',
      theme_preset: 'match_juno',
      previewBg: '#0A1329',
      previewSurface: '#112242',
      previewInk: '#E8F0FB',
      previewAccent: '#B9D3EE',
      previewKind: 'blank',
      buildSlides: () => [
        {
          id: uid('sl'),
          layout: 'blank',
          heading: 'Slide 1',
          subheading: '',
          body: '',
          body_right: '',
          notes: '',
          image_filename: '',
          transition: 'fade',
          transition_ms: 350,
          background: { color: '', gradient: '', image_filename: '' },
          footer_text: '',
          show_slide_number: false,
          hidden: false,
          elements: [
            mkEl({
              kind: 'text',
              x: 10,
              y: 36,
              w: 80,
              h: 18,
              z: 1,
              text: 'Click to add title',
              font_size: 42,
              bold: true,
              align: 'center'
            })
          ]
        }
      ]
    },
    {
      id: 'minimal_pitch',
      name: 'Minimal pitch',
      title: 'Minimal Pitch Deck',
      theme_preset: 'swiss_white',
      previewBg: '#F8FAFC',
      previewSurface: '#FFFFFF',
      previewInk: '#111827',
      previewAccent: '#E11D48',
      previewKind: 'pitch',
      buildSlides: () => [
        {
          id: uid('sl'),
          layout: 'title',
          heading: 'Calm Software, Zero Latency',
          subheading: 'Seed Pitch · 2026',
          body: '',
          body_right: '',
          notes: 'Open with the core user problem in one crisp sentence.',
          image_filename: '',
          transition: 'fade',
          transition_ms: 400,
          background: { color: '', gradient: '', image_filename: '' },
          footer_text: 'Minimal Pitch',
          show_slide_number: true,
          hidden: false,
          elements: [
            mkEl({ kind: 'shape', x: 8, y: 20, w: 12, h: 1.5, z: 1, shape_kind: 'rect', fill: '#E11D48', stroke: '#E11D48' }),
            mkEl({ kind: 'text', x: 8, y: 26, w: 84, h: 24, z: 2, text: 'Calm Software,\nZero Latency.', font_size: 46, bold: true, color: '#111827' }),
            mkEl({ kind: 'text', x: 8, y: 58, w: 72, h: 12, z: 3, text: 'Offline-first productivity built for focused teams.', font_size: 20, color: '#475569' })
          ]
        },
        {
          id: uid('sl'),
          layout: 'two_column',
          heading: 'Problem & Solution',
          subheading: '',
          body: '',
          body_right: '',
          notes: 'Contrast cloud bloat against local-first speed.',
          image_filename: '',
          transition: 'slide',
          transition_ms: 380,
          background: { color: '', gradient: '', image_filename: '' },
          footer_text: 'Minimal Pitch',
          show_slide_number: true,
          hidden: false,
          elements: [
            mkEl({ kind: 'text', x: 7, y: 8, w: 86, h: 12, z: 1, text: 'Problem & Solution', font_size: 32, bold: true, color: '#111827' }),
            mkEl({ kind: 'shape', x: 7, y: 25, w: 41, h: 58, z: 1, shape_kind: 'rounded', fill: '#FFFFFF', stroke: '#E2E8F0' }),
            mkEl({ kind: 'text', x: 10, y: 30, w: 35, h: 48, z: 2, text: 'The Problem\nCloud suites lag, lock files behind subscriptions, and interrupt deep work.', font_size: 18, color: '#334155' }),
            mkEl({ kind: 'shape', x: 52, y: 25, w: 41, h: 58, z: 1, shape_kind: 'rounded', fill: '#FFF1F2', stroke: '#FECDD3' }),
            mkEl({ kind: 'text', x: 55, y: 30, w: 35, h: 48, z: 2, text: 'Our Solution\n100% local SQLite storage with native typography and sub-millisecond tools.', font_size: 18, color: '#111827' })
          ]
        },
        {
          id: uid('sl'),
          layout: 'kpi_metrics',
          heading: 'Traction & Momentum',
          subheading: '',
          body: '',
          body_right: '',
          notes: 'Walk through the three headline metrics.',
          image_filename: '',
          transition: 'fade',
          transition_ms: 380,
          background: { color: '', gradient: '', image_filename: '' },
          footer_text: 'Minimal Pitch',
          show_slide_number: true,
          hidden: false,
          elements: [
            mkEl({ kind: 'text', x: 7, y: 8, w: 86, h: 12, z: 1, text: 'Traction & Momentum', font_size: 32, bold: true, color: '#111827' }),
            mkEl({ kind: 'shape', x: 7, y: 28, w: 26, h: 46, z: 1, shape_kind: 'rounded', fill: '#FFFFFF', stroke: '#CBD5E1' }),
            mkEl({ kind: 'text', x: 9, y: 38, w: 22, h: 28, z: 2, text: '42k\nActive Workspaces', font_size: 24, bold: true, align: 'center', color: '#E11D48' }),
            mkEl({ kind: 'shape', x: 37, y: 28, w: 26, h: 46, z: 1, shape_kind: 'rounded', fill: '#FFFFFF', stroke: '#CBD5E1' }),
            mkEl({ kind: 'text', x: 39, y: 38, w: 22, h: 28, z: 2, text: '0 ms\nCloud Lock-In', font_size: 24, bold: true, align: 'center', color: '#111827' }),
            mkEl({ kind: 'shape', x: 67, y: 28, w: 26, h: 46, z: 1, shape_kind: 'rounded', fill: '#FFFFFF', stroke: '#CBD5E1' }),
            mkEl({ kind: 'text', x: 69, y: 38, w: 22, h: 28, z: 2, text: '94%\nWeekly Retention', font_size: 24, bold: true, align: 'center', color: '#111827' })
          ]
        }
      ]
    },
    {
      id: 'academic_defense',
      name: 'Academic defense',
      title: 'Thesis Defense Presentation',
      theme_preset: 'juno_night',
      previewBg: '#0A1329',
      previewSurface: '#112242',
      previewInk: '#F1F5F9',
      previewAccent: '#FF7A3D',
      previewKind: 'defense',
      buildSlides: () => [
        {
          id: uid('sl'),
          layout: 'title',
          heading: 'Empirical Evaluation of Local-First NLP Systems',
          subheading: 'Thesis Defense · Candidate Name · Department of Computer Science',
          body: '',
          body_right: '',
          notes: 'Greet the committee and introduce the thesis title.',
          image_filename: '',
          transition: 'fade',
          transition_ms: 420,
          background: { color: '', gradient: '', image_filename: '' },
          footer_text: 'Thesis Defense · 2026',
          show_slide_number: true,
          hidden: false,
          elements: [
            mkEl({ kind: 'text', x: 8, y: 22, w: 84, h: 26, z: 1, text: 'Empirical Evaluation of\nLocal-First NLP Systems', font_size: 38, bold: true, color: '#F1F5F9' }),
            mkEl({ kind: 'text', x: 8, y: 54, w: 84, h: 14, z: 2, text: 'Candidate Name · Department of Computer Science · 2026', font_size: 18, color: '#B9D3EE' }),
            mkEl({ kind: 'shape', x: 8, y: 74, w: 20, h: 1.5, z: 3, shape_kind: 'rect', fill: '#FF7A3D', stroke: '#FF7A3D' })
          ]
        },
        {
          id: uid('sl'),
          layout: 'title_body',
          heading: 'Methodology & Corpus',
          subheading: '',
          body: '',
          body_right: '',
          notes: 'Explain the evaluation datasets and deterministic benchmarks.',
          image_filename: '',
          transition: 'slide',
          transition_ms: 380,
          background: { color: '', gradient: '', image_filename: '' },
          footer_text: 'Thesis Defense · 2026',
          show_slide_number: true,
          hidden: false,
          elements: [
            mkEl({ kind: 'text', x: 7, y: 8, w: 86, h: 12, z: 1, text: 'Methodology & Evaluation Protocol', font_size: 30, bold: true, color: '#F1F5F9' }),
            mkEl({
              kind: 'table',
              x: 7,
              y: 25,
              w: 86,
              h: 54,
              z: 2,
              accent_color: '#FF7A3D',
              rows: [
                ['Stage', 'Method', 'Dataset Size', 'Latency'],
                ['Lexicon', 'SQLite WAL + FTS5', '1,570 roots', '< 1 ms'],
                ['Grammar', 'SymSpell + Viterbi HMM', '38,400 forms', '2.4 ms'],
                ['Translator', 'PPMI + Permutation Matrix', 'Multi-clause', '3.1 ms']
              ]
            })
          ]
        },
        {
          id: uid('sl'),
          layout: 'title_body',
          heading: 'Key Findings',
          subheading: '',
          body: '',
          body_right: '',
          notes: 'Highlight accuracy vs latency across models.',
          image_filename: '',
          transition: 'fade',
          transition_ms: 380,
          background: { color: '', gradient: '', image_filename: '' },
          footer_text: 'Thesis Defense · 2026',
          show_slide_number: true,
          hidden: false,
          elements: [
            mkEl({ kind: 'text', x: 7, y: 8, w: 86, h: 12, z: 1, text: 'Benchmark Accuracy by Module (%)', font_size: 30, bold: true, color: '#F1F5F9' }),
            mkEl({
              kind: 'chart',
              x: 10,
              y: 23,
              w: 80,
              h: 62,
              z: 2,
              chart_type: 'bar',
              title: 'Offline Precision (%)',
              labels: ['Lemmatization', 'SymSpell', 'POS Rules', 'Matrix MT'],
              values: [96, 94, 91, 89],
              accent_color: '#FF7A3D'
            })
          ]
        }
      ]
    },
    {
      id: 'data_executive',
      name: 'Data executive',
      title: 'Executive Quarterly Review',
      theme_preset: 'emerald_exec',
      previewBg: '#06281E',
      previewSurface: '#0B3B2D',
      previewInk: '#ECFDF5',
      previewAccent: '#F59E0B',
      previewKind: 'data',
      buildSlides: () => [
        {
          id: uid('sl'),
          layout: 'title',
          heading: 'Q4 Executive Performance Brief',
          subheading: 'Financial Overview · Operating Margin · 2027 Outlook',
          body: '',
          body_right: '',
          notes: 'Set the agenda for the executive board review.',
          image_filename: '',
          transition: 'fade',
          transition_ms: 400,
          background: { color: '', gradient: '', image_filename: '' },
          footer_text: 'Executive Brief',
          show_slide_number: true,
          hidden: false,
          elements: [
            mkEl({ kind: 'text', x: 8, y: 24, w: 84, h: 24, z: 1, text: 'Q4 Executive\nPerformance Brief', font_size: 44, bold: true, color: '#ECFDF5' }),
            mkEl({ kind: 'text', x: 8, y: 56, w: 80, h: 12, z: 2, text: 'Revenue Growth · Margin Discipline · Capital Plan', font_size: 19, color: '#A7F3D0' }),
            mkEl({ kind: 'shape', x: 8, y: 72, w: 18, h: 1.5, z: 3, shape_kind: 'rect', fill: '#F59E0B', stroke: '#F59E0B' })
          ]
        },
        {
          id: uid('sl'),
          layout: 'title_body',
          heading: 'Quarterly Revenue Trend',
          subheading: '',
          body: '',
          body_right: '',
          notes: 'Emphasize Q4 expansion and recurring revenue stability.',
          image_filename: '',
          transition: 'slide',
          transition_ms: 380,
          background: { color: '', gradient: '', image_filename: '' },
          footer_text: 'Executive Brief',
          show_slide_number: true,
          hidden: false,
          elements: [
            mkEl({ kind: 'text', x: 7, y: 8, w: 86, h: 12, z: 1, text: 'Quarterly Revenue Trend ($M)', font_size: 30, bold: true, color: '#ECFDF5' }),
            mkEl({
              kind: 'chart',
              x: 8,
              y: 24,
              w: 84,
              h: 62,
              z: 2,
              chart_type: 'line',
              title: 'Net Revenue ($M)',
              labels: ['Q1', 'Q2', 'Q3', 'Q4'],
              values: [4.2, 5.1, 6.4, 7.9],
              accent_color: '#F59E0B'
            })
          ]
        }
      ]
    },
    {
      id: 'editorial_lookbook',
      name: 'Editorial lookbook',
      title: 'Seasonal Editorial Lookbook',
      theme_preset: 'editorial_warm',
      previewBg: '#FAF6EE',
      previewSurface: '#F3EBDC',
      previewInk: '#292524',
      previewAccent: '#C2410C',
      previewKind: 'lookbook',
      buildSlides: () => [
        {
          id: uid('sl'),
          layout: 'title',
          heading: 'AUTUMN / WINTER COLLECTION',
          subheading: 'Editorial Lookbook · Curated Materials & Form',
          body: '',
          body_right: '',
          notes: 'Introduce the aesthetic direction and tactile palette.',
          image_filename: '',
          transition: 'fade',
          transition_ms: 480,
          background: { color: '', gradient: '', image_filename: '' },
          footer_text: 'Lookbook · Vol. IV',
          show_slide_number: true,
          hidden: false,
          elements: [
            mkEl({ kind: 'text', x: 10, y: 28, w: 80, h: 22, z: 1, text: 'AUTUMN / WINTER\nLOOKBOOK', font_size: 44, bold: true, align: 'center', font_family: 'Georgia', color: '#292524' }),
            mkEl({ kind: 'text', x: 15, y: 58, w: 70, h: 10, z: 2, text: 'Tactile fabrics, quiet proportions, natural light.', font_size: 18, italic: true, align: 'center', font_family: 'Georgia', color: '#78716C' })
          ]
        },
        {
          id: uid('sl'),
          layout: 'quote',
          heading: 'Design Ethos',
          subheading: '',
          body: '',
          body_right: '',
          notes: 'Pause briefly on the editorial statement.',
          image_filename: '',
          transition: 'fade',
          transition_ms: 480,
          background: { color: '', gradient: '', image_filename: '' },
          footer_text: 'Lookbook · Vol. IV',
          show_slide_number: true,
          hidden: false,
          elements: [
            mkEl({ kind: 'text', x: 12, y: 26, w: 76, h: 32, z: 1, text: '“Good design is as little design as possible — quiet, durable, and unmistakably human.”', font_size: 30, italic: true, align: 'center', font_family: 'Georgia', color: '#292524' }),
            mkEl({ kind: 'text', x: 20, y: 64, w: 60, h: 10, z: 2, text: '— STUDIO ARCHIVE NOTES', font_size: 14, bold: true, align: 'center', color: '#C2410C' })
          ]
        }
      ]
    },
    {
      id: 'dark_keynote',
      name: 'Dark keynote',
      title: 'Keynote Showcase',
      theme_preset: 'monochrome_noir',
      previewBg: '#09090B',
      previewSurface: '#18181B',
      previewInk: '#FAFAFA',
      previewAccent: '#38BDF8',
      previewKind: 'keynote',
      buildSlides: () => [
        {
          id: uid('sl'),
          layout: 'title',
          heading: 'Built for What Comes Next.',
          subheading: 'Annual Keynote · Live Demo',
          body: '',
          body_right: '',
          notes: 'Hold 3 seconds on the dark stage title before speaking.',
          image_filename: '',
          transition: 'zoom',
          transition_ms: 480,
          background: { color: '', gradient: '', image_filename: '' },
          footer_text: '',
          show_slide_number: false,
          hidden: false,
          elements: [
            mkEl({ kind: 'text', x: 8, y: 30, w: 84, h: 24, z: 1, text: 'Built for What\nComes Next.', font_size: 52, bold: true, align: 'center', color: '#FAFAFA' }),
            mkEl({ kind: 'text', x: 16, y: 62, w: 68, h: 10, z: 2, text: 'KEYNOTE SHOWCASE · 2026', font_size: 16, align: 'center', color: '#A1A1AA' })
          ]
        },
        {
          id: uid('sl'),
          layout: 'title_body',
          heading: 'One Engine. Zero Friction.',
          subheading: '',
          body: '',
          body_right: '',
          notes: 'Walk through the three core pillars.',
          image_filename: '',
          transition: 'fade',
          transition_ms: 420,
          background: { color: '', gradient: '', image_filename: '' },
          footer_text: '',
          show_slide_number: true,
          hidden: false,
          elements: [
            mkEl({ kind: 'text', x: 8, y: 12, w: 84, h: 14, z: 1, text: 'One Engine. Zero Friction.', font_size: 36, bold: true, align: 'center', color: '#FAFAFA' }),
            mkEl({ kind: 'shape', x: 8, y: 36, w: 26, h: 42, z: 1, shape_kind: 'rounded', fill: '#18181B', stroke: '#3F3F46' }),
            mkEl({ kind: 'text', x: 10, y: 44, w: 22, h: 26, z: 2, text: 'Private\n100% local files & SQLite.', font_size: 18, align: 'center', color: '#FAFAFA' }),
            mkEl({ kind: 'shape', x: 37, y: 36, w: 26, h: 42, z: 1, shape_kind: 'rounded', fill: '#18181B', stroke: '#3F3F46' }),
            mkEl({ kind: 'text', x: 39, y: 44, w: 22, h: 26, z: 2, text: 'Instant\nSub-millisecond editing.', font_size: 18, align: 'center', color: '#FAFAFA' }),
            mkEl({ kind: 'shape', x: 66, y: 36, w: 26, h: 42, z: 1, shape_kind: 'rounded', fill: '#18181B', stroke: '#3F3F46' }),
            mkEl({ kind: 'text', x: 68, y: 44, w: 22, h: 26, z: 2, text: 'Portable\nNative .docx & .pptx export.', font_size: 18, align: 'center', color: '#FAFAFA' })
          ]
        }
      ]
    }
  ];
</script>

<script lang="ts">
  interface Props {
    mode: 'word' | 'slides';
    expanded?: boolean;
    onToggle?: (next: boolean) => void;
    onSelectWord?: (tpl: WordGalleryTemplate) => void;
    onSelectSlides?: (tpl: SlidesGalleryTemplate) => void;
  }

  let {
    mode,
    expanded = $bindable(true),
    onToggle,
    onSelectWord,
    onSelectSlides
  }: Props = $props();

  function handleToggle() {
    expanded = !expanded;
    onToggle?.(expanded);
  }
</script>

<div class="tpl-shelf hairline-b no-print" role="region" aria-label="New template gallery">
  <button
    type="button"
    class="tpl-toggle"
    aria-expanded={expanded}
    onclick={handleToggle}
    title={expanded ? 'Collapse New template gallery' : 'Expand New template gallery'}
  >
    <span class="chev">{expanded ? '▾' : '▸'}</span>
    <span class="tpl-heading">New</span>
    <span class="tpl-count">{mode === 'word' ? WORD_GALLERY_TEMPLATES.length : SLIDES_GALLERY_TEMPLATES.length} templates</span>
  </button>

  {#if expanded}
    <div class="tpl-strip">
      {#if mode === 'word'}
        {#each WORD_GALLERY_TEMPLATES as tpl (tpl.id)}
          <button
            type="button"
            class="tpl-card"
            onclick={() => onSelectWord?.(tpl)}
            title="Create new {tpl.name}"
          >
            <div class="mini-paper" style="--tpl-acc:{tpl.accent};">
              {#if tpl.previewKind === 'blank'}
                <div class="mp-blank"></div>
              {:else if tpl.previewKind === 'resume_adj'}
                <div class="mp-hdr-line" style="background:{tpl.accent}; width:62%;"></div>
                <div class="mp-sub-line" style="width:78%;"></div>
                <div class="mp-rule" style="background:{tpl.accent};"></div>
                <div class="mp-sec" style="background:{tpl.accent};"></div>
                <div class="mp-line w90"></div>
                <div class="mp-line w75"></div>
                <div class="mp-sec" style="background:{tpl.accent}; margin-top:4px;"></div>
                <div class="mp-line w85"></div>
                <div class="mp-line w60"></div>
              {:else if tpl.previewKind === 'letter'}
                <div class="mp-line w40"></div>
                <div class="mp-line w32"></div>
                <div class="mp-gap"></div>
                <div class="mp-line w35"></div>
                <div class="mp-gap"></div>
                <div class="mp-line w92"></div>
                <div class="mp-line w88"></div>
                <div class="mp-line w78"></div>
                <div class="mp-gap"></div>
                <div class="mp-line w90"></div>
                <div class="mp-line w64"></div>
              {:else if tpl.previewKind === 'newsletter'}
                <div class="mp-banner" style="background:{tpl.accent};"></div>
                <div class="mp-2col">
                  <div class="mp-col">
                    <div class="mp-line w90"></div>
                    <div class="mp-line w82"></div>
                    <div class="mp-box" style="border-color:{tpl.accent};"></div>
                    <div class="mp-line w85"></div>
                  </div>
                  <div class="mp-col">
                    <div class="mp-line w86"></div>
                    <div class="mp-line w74"></div>
                    <div class="mp-line w92"></div>
                    <div class="mp-line w68"></div>
                  </div>
                </div>
              {:else if tpl.previewKind === 'resume_block'}
                <div class="mp-color-block" style="background:{tpl.accent};">
                  <span class="mp-cb-bar"></span>
                  <span class="mp-cb-sub"></span>
                </div>
                <div class="mp-sec" style="background:{tpl.accent}; margin-top:4px;"></div>
                <div class="mp-line w88"></div>
                <div class="mp-tbl">
                  <span></span><span></span><span></span><span></span>
                </div>
              {:else}
                <div class="mp-hdr-line" style="background:{tpl.accent}; width:72%;"></div>
                <div class="mp-line w84"></div>
                <div class="mp-tbl">
                  <span></span><span></span><span></span><span></span>
                </div>
                <div class="mp-sec" style="background:{tpl.accent}; margin-top:4px;"></div>
                <div class="mp-line w78"></div>
              {/if}
            </div>
            <span class="tpl-name">{tpl.name}</span>
          </button>
        {/each}
      {:else}
        {#each SLIDES_GALLERY_TEMPLATES as tpl (tpl.id)}
          <button
            type="button"
            class="tpl-card slide-card"
            onclick={() => onSelectSlides?.(tpl)}
            title="Create new {tpl.name}"
          >
            <div
              class="mini-slide"
              style="background:{tpl.previewBg}; color:{tpl.previewInk}; --sl-acc:{tpl.previewAccent}; --sl-surf:{tpl.previewSurface};"
            >
              {#if tpl.previewKind === 'blank'}
                <div class="ms-center-bar"></div>
              {:else if tpl.previewKind === 'pitch'}
                <div class="ms-acc-bar"></div>
                <div class="ms-title-l"></div>
                <div class="ms-cols">
                  <span class="ms-card"></span>
                  <span class="ms-card acc"></span>
                </div>
              {:else if tpl.previewKind === 'defense'}
                <div class="ms-title-l"></div>
                <div class="ms-sub-l"></div>
                <div class="ms-bars">
                  <span style="height:48%;"></span>
                  <span style="height:76%;"></span>
                  <span style="height:62%;"></span>
                  <span style="height:90%;"></span>
                </div>
              {:else if tpl.previewKind === 'data'}
                <div class="ms-title-l"></div>
                <div class="ms-kpis">
                  <span></span><span></span><span></span>
                </div>
                <div class="ms-line-graph"></div>
              {:else if tpl.previewKind === 'lookbook'}
                <div class="ms-serif-frame">
                  <span class="ms-center-bar"></span>
                  <span class="ms-center-sub"></span>
                </div>
              {:else}
                <div class="ms-center-bar big"></div>
                <div class="ms-center-sub"></div>
              {/if}
            </div>
            <span class="tpl-name">{tpl.name}</span>
          </button>
        {/each}
      {/if}
    </div>
  {/if}
</div>

<style>
  .tpl-shelf {
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 6px 10px 10px;
    background: rgba(var(--bg-rgb), 0.16);
  }
  .tpl-toggle {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    align-self: flex-start;
    padding: 2px 6px;
    border-radius: 6px;
    color: var(--ink);
    font-size: 12px;
    font-weight: 600;
  }
  .tpl-toggle:hover {
    background: rgba(var(--accent-rgb), 0.14);
  }
  .chev {
    font-size: 11px;
    color: var(--muted);
  }
  .tpl-count {
    font-size: 10.5px;
    font-weight: 400;
    color: var(--muted);
  }
  .tpl-strip {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    overflow-x: auto;
    padding: 2px 2px 4px;
  }
  .tpl-card {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 5px;
    flex-shrink: 0;
    width: 96px;
    padding: 4px;
    border-radius: 9px;
    border: 1px solid transparent;
    color: var(--ink);
    transition: transform 0.12s ease, border-color 0.12s ease, background 0.12s ease;
  }
  .tpl-card.slide-card {
    width: 126px;
  }
  .tpl-card:hover {
    transform: translateY(-1px);
    background: rgba(var(--accent-rgb), 0.12);
    border-color: rgba(var(--accent-rgb), 0.32);
  }
  .tpl-name {
    font-size: 10.5px;
    line-height: 1.25;
    text-align: center;
    color: var(--ink);
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  /* Word portrait miniature */
  .mini-paper {
    width: 74px;
    height: 94px;
    border-radius: 4px;
    background: #ffffff;
    border: 1px solid rgba(15, 23, 42, 0.22);
    box-shadow: 0 3px 10px rgba(0, 0, 0, 0.18);
    padding: 8px 7px;
    display: flex;
    flex-direction: column;
    gap: 3px;
    overflow: hidden;
  }
  .mp-blank {
    flex: 1;
  }
  .mp-hdr-line {
    height: 5px;
    border-radius: 2px;
  }
  .mp-sub-line {
    height: 2.5px;
    border-radius: 2px;
    background: #94a3b8;
  }
  .mp-rule {
    height: 1.5px;
    width: 100%;
    opacity: 0.7;
    margin: 1px 0;
  }
  .mp-sec {
    height: 3px;
    width: 42%;
    border-radius: 2px;
    opacity: 0.85;
  }
  .mp-line {
    height: 2.5px;
    border-radius: 2px;
    background: #cbd5e1;
  }
  .w92 { width: 92%; }
  .w90 { width: 90%; }
  .w88 { width: 88%; }
  .w86 { width: 86%; }
  .w85 { width: 85%; }
  .w84 { width: 84%; }
  .w82 { width: 82%; }
  .w78 { width: 78%; }
  .w75 { width: 75%; }
  .w74 { width: 74%; }
  .w68 { width: 68%; }
  .w64 { width: 64%; }
  .w60 { width: 60%; }
  .w40 { width: 40%; }
  .w35 { width: 35%; }
  .w32 { width: 32%; }
  .mp-gap {
    height: 4px;
  }
  .mp-banner {
    height: 12px;
    border-radius: 2px;
    margin-bottom: 2px;
  }
  .mp-2col {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 4px;
    flex: 1;
  }
  .mp-col {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .mp-box {
    height: 16px;
    border-left: 2px solid;
    background: #f1f5f9;
    border-radius: 1px;
  }
  .mp-color-block {
    padding: 5px 5px;
    border-radius: 3px;
    display: flex;
    flex-direction: column;
    gap: 2.5px;
  }
  .mp-cb-bar {
    height: 4px;
    width: 72%;
    border-radius: 2px;
    background: rgba(255, 255, 255, 0.92);
  }
  .mp-cb-sub {
    height: 2px;
    width: 52%;
    border-radius: 2px;
    background: rgba(255, 255, 255, 0.6);
  }
  .mp-tbl {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 2px;
    margin-top: 2px;
  }
  .mp-tbl span {
    height: 8px;
    background: #e2e8f0;
    border-radius: 1px;
  }

  /* Slides 16:9 miniature */
  .mini-slide {
    width: 112px;
    height: 64px;
    border-radius: 5px;
    border: 1px solid rgba(var(--accent-rgb), 0.3);
    box-shadow: 0 3px 10px rgba(0, 0, 0, 0.22);
    padding: 7px 8px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    gap: 4px;
    overflow: hidden;
  }
  .ms-acc-bar {
    width: 20px;
    height: 2.5px;
    border-radius: 2px;
    background: var(--sl-acc);
  }
  .ms-title-l {
    width: 68%;
    height: 5px;
    border-radius: 2px;
    background: currentColor;
    opacity: 0.9;
  }
  .ms-sub-l {
    width: 48%;
    height: 2.5px;
    border-radius: 2px;
    background: currentColor;
    opacity: 0.45;
  }
  .ms-cols {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 4px;
    margin-top: 2px;
  }
  .ms-card {
    height: 22px;
    border-radius: 3px;
    background: var(--sl-surf);
    border: 1px solid rgba(128, 128, 128, 0.25);
  }
  .ms-card.acc {
    border-color: var(--sl-acc);
  }
  .ms-bars {
    display: flex;
    align-items: flex-end;
    gap: 4px;
    height: 24px;
    margin-top: 2px;
  }
  .ms-bars span {
    flex: 1;
    border-radius: 2px 2px 0 0;
    background: var(--sl-acc);
  }
  .ms-kpis {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 3px;
  }
  .ms-kpis span {
    height: 14px;
    border-radius: 2px;
    background: var(--sl-surf);
    border-top: 2px solid var(--sl-acc);
  }
  .ms-line-graph {
    height: 12px;
    border-bottom: 2px solid var(--sl-acc);
    background: linear-gradient(165deg, transparent 45%, rgba(245, 158, 11, 0.24) 100%);
  }
  .ms-serif-frame {
    border: 1px solid var(--sl-acc);
    padding: 8px 6px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
  }
  .ms-center-bar {
    width: 64%;
    height: 5px;
    margin: 0 auto;
    border-radius: 2px;
    background: currentColor;
    opacity: 0.85;
  }
  .ms-center-bar.big {
    height: 7px;
    width: 72%;
  }
  .ms-center-sub {
    width: 44%;
    height: 2.5px;
    margin: 0 auto;
    border-radius: 2px;
    background: var(--sl-acc);
  }
</style>
