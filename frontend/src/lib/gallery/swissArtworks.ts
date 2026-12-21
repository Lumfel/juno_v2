/**
 * 20 procedural Swiss Modernist starter artworks preserved verbatim from
 * `kunsthalle_3d_fabric_swiss_art_gallery.html` (100% offline, local system fonts).
 */

import type { GalleryRoom } from '../bridge';

export interface ProceduralArtwork {
  code: string;
  room: GalleryRoom;
  title: string;
  year: string;
  draw: (g: CanvasRenderingContext2D, w: number, h: number) => void;
}

const SWISS_FONT = 'system-ui, "Segoe UI", "Helvetica Neue", Helvetica, Arial, sans-serif';

export const SWISS_STARTER_ARTWORKS: ProceduralArtwork[] = [
  // ROOM 01 — KONSTRUKTIVE KUNST
  {
    code: '01',
    room: '01',
    title: 'VIERFACHE PROGRESSION',
    year: '1962',
    draw(g, w, h) {
      g.fillStyle = '#F4F3EE'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#141414'; g.fillRect(w * 0.1, h * 0.1, w * 0.38, h * 0.38);
      g.fillStyle = '#E30613'; g.fillRect(w * 0.52, h * 0.1, w * 0.38, h * 0.38);
      g.fillStyle = '#C99B3B'; g.fillRect(w * 0.1, h * 0.52, w * 0.38, h * 0.38);
      g.fillStyle = '#1E4680'; g.fillRect(w * 0.52, h * 0.52, w * 0.18, h * 0.38);
      g.fillStyle = '#141414'; g.fillRect(w * 0.72, h * 0.52, w * 0.18, h * 0.18);
    }
  },
  {
    code: '02',
    room: '01',
    title: 'MODULARE ORDNUNG IV',
    year: '1966',
    draw(g, w, h) {
      g.fillStyle = '#F7F6F2'; g.fillRect(0, 0, w, h);
      const cols = ['#141414', '#E30613', '#1E4680', '#C99B3B'];
      const pad = w * 0.1;
      const cw = (w - pad * 2) / 4;
      const ch = (h - pad * 2) / 5;
      for (let r = 0; r < 5; r++) {
        for (let c = 0; c < 4; c++) {
          g.fillStyle = cols[(r + c) % 4];
          g.fillRect(pad + c * cw, pad + r * ch, cw * 0.9, ch * 0.9);
        }
      }
    }
  },
  {
    code: '03',
    room: '01',
    title: 'DIAGONALE ACHSE 02',
    year: '1971',
    draw(g, w, h) {
      g.fillStyle = '#F4F3EE'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#141414';
      g.beginPath(); g.moveTo(w * 0.5, h * 0.1); g.lineTo(w * 0.9, h * 0.5); g.lineTo(w * 0.5, h * 0.9); g.lineTo(w * 0.1, h * 0.5); g.closePath(); g.fill();
      g.fillStyle = '#F4F3EE';
      g.beginPath(); g.moveTo(w * 0.5, h * 0.26); g.lineTo(w * 0.74, h * 0.5); g.lineTo(w * 0.5, h * 0.74); g.lineTo(w * 0.26, h * 0.5); g.closePath(); g.fill();
      g.fillStyle = '#E30613';
      g.beginPath(); g.moveTo(w * 0.5, h * 0.26); g.lineTo(w * 0.74, h * 0.5); g.lineTo(w * 0.5, h * 0.5); g.closePath(); g.fill();
    }
  },
  {
    code: '04',
    room: '01',
    title: 'PRIMÄR-KONSTELLATION',
    year: '1965',
    draw(g, w, h) {
      g.fillStyle = '#F5F4F0'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#1E4680'; g.fillRect(w * 0.1, h * 0.08, w * 0.3, h * 0.84);
      g.fillStyle = '#E30613'; g.fillRect(w * 0.44, h * 0.08, w * 0.46, h * 0.34);
      g.fillStyle = '#D9A726'; g.fillRect(w * 0.44, h * 0.46, w * 0.26, h * 0.46);
      g.fillStyle = '#141414'; g.fillRect(w * 0.74, h * 0.46, w * 0.16, h * 0.46);
    }
  },
  {
    code: '05',
    room: '01',
    title: 'KONZENTRISCHE STUDIE',
    year: '1968',
    draw(g, w, h) {
      g.fillStyle = '#FFFFFF'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#E4E2DA'; g.fillRect(w * 0.08, h * 0.12, w * 0.84, h * 0.76);
      g.fillStyle = '#C49A6C'; g.fillRect(w * 0.2, h * 0.26, w * 0.6, h * 0.56);
      g.fillStyle = '#141414'; g.fillRect(w * 0.32, h * 0.4, w * 0.36, h * 0.34);
      g.fillStyle = '#E30613'; g.fillRect(w * 0.44, h * 0.52, w * 0.12, h * 0.12);
    }
  },

  // ROOM 02 — SKULPTUREN
  {
    code: '06',
    room: '02',
    title: 'MONOLITH III',
    year: '1978',
    draw(g, w, h) {
      g.fillStyle = '#EAE8E1'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#D6D4CC';
      g.beginPath(); g.moveTo(w * 0.5, h * 0.16); g.lineTo(w * 0.76, h * 0.28); g.lineTo(w * 0.5, h * 0.4); g.lineTo(w * 0.24, h * 0.28); g.closePath(); g.fill();
      g.fillStyle = '#7E7C74';
      g.beginPath(); g.moveTo(w * 0.24, h * 0.28); g.lineTo(w * 0.5, h * 0.4); g.lineTo(w * 0.5, h * 0.86); g.lineTo(w * 0.24, h * 0.74); g.closePath(); g.fill();
      g.fillStyle = '#242422';
      g.beginPath(); g.moveTo(w * 0.76, h * 0.28); g.lineTo(w * 0.5, h * 0.4); g.lineTo(w * 0.5, h * 0.86); g.lineTo(w * 0.76, h * 0.74); g.closePath(); g.fill();
    }
  },
  {
    code: '07',
    room: '02',
    title: 'KRAGARM-EBENEN',
    year: '1984',
    draw(g, w, h) {
      g.fillStyle = '#F2F0EA'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#181818'; g.fillRect(w * 0.24, h * 0.14, w * 0.1, h * 0.72);
      g.fillStyle = '#C49A6C'; g.fillRect(w * 0.34, h * 0.22, w * 0.46, h * 0.1);
      g.fillStyle = '#9E7B54'; g.fillRect(w * 0.34, h * 0.44, w * 0.46, h * 0.1);
      g.fillStyle = '#705438'; g.fillRect(w * 0.34, h * 0.66, w * 0.46, h * 0.1);
    }
  },
  {
    code: '08',
    room: '02',
    title: 'BOGEN & ACHSE',
    year: '1991',
    draw(g, w, h) {
      g.fillStyle = '#ECEAE3'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#1A1A1A'; g.fillRect(w * 0.47, h * 0.14, w * 0.06, h * 0.72);
      g.fillStyle = '#C49A6C';
      g.beginPath();
      g.arc(w * 0.5, h * 0.52, w * 0.32, -Math.PI * 0.5, Math.PI * 0.7);
      g.arc(w * 0.5, h * 0.52, w * 0.2, Math.PI * 0.7, -Math.PI * 0.5, true);
      g.closePath(); g.fill();
    }
  },
  {
    code: '09',
    room: '02',
    title: 'LEERRAUM-KUBUS',
    year: '1992',
    draw(g, w, h) {
      g.fillStyle = '#EFECE6'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#161616'; g.fillRect(w * 0.26, h * 0.14, w * 0.48, h * 0.72);
      g.fillStyle = '#EFECE6'; g.fillRect(w * 0.38, h * 0.3, w * 0.24, h * 0.38);
      g.fillStyle = '#E30613'; g.fillRect(w * 0.38, h * 0.3, w * 0.05, h * 0.38);
    }
  },
  {
    code: '10',
    room: '02',
    title: 'KUBUS-VERSCHIEBUNG',
    year: '2004',
    draw(g, w, h) {
      g.fillStyle = '#F3F2EC'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#B4B2AA'; g.fillRect(w * 0.22, h * 0.52, w * 0.42, h * 0.34);
      g.fillStyle = '#84827A'; g.fillRect(w * 0.64, h * 0.52, w * 0.12, h * 0.34);
      g.fillStyle = '#141414'; g.fillRect(w * 0.34, h * 0.18, w * 0.42, h * 0.34);
      g.fillStyle = '#E30613'; g.fillRect(w * 0.34, h * 0.18, w * 0.08, h * 0.34);
    }
  },

  // ROOM 03 — MINIMALISMUS
  {
    code: '11',
    room: '03',
    title: 'HOMMAGE AN DAS LICHT',
    year: '1964',
    draw(g, w, h) {
      g.fillStyle = '#E2E0D8'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#C9A27B'; g.fillRect(w * 0.1, h * 0.14, w * 0.8, h * 0.78);
      g.fillStyle = '#A6825E'; g.fillRect(w * 0.2, h * 0.28, w * 0.6, h * 0.58);
      g.fillStyle = '#F4F3EE'; g.fillRect(w * 0.32, h * 0.44, w * 0.36, h * 0.34);
    }
  },
  {
    code: '12',
    room: '03',
    title: 'APERTUR VII',
    year: '1981',
    draw(g, w, h) {
      const bg = g.createLinearGradient(0, 0, 0, h);
      bg.addColorStop(0, '#E2E0D8'); bg.addColorStop(1, '#CECCC3');
      g.fillStyle = bg; g.fillRect(0, 0, w, h);
      const glow = g.createRadialGradient(w * 0.5, h * 0.5, w * 0.05, w * 0.5, h * 0.5, w * 0.48);
      glow.addColorStop(0, '#FFFFFF');
      glow.addColorStop(0.6, 'rgba(244,243,238,0.85)');
      glow.addColorStop(1, 'rgba(226,224,216,0)');
      g.fillStyle = glow; g.fillRect(w * 0.12, h * 0.16, w * 0.76, h * 0.68);
    }
  },
  {
    code: '13',
    room: '03',
    title: 'STILLER HORIZONT',
    year: '1975',
    draw(g, w, h) {
      g.fillStyle = '#E8E6DF'; g.fillRect(0, 0, w, h * 0.58);
      g.fillStyle = '#181818'; g.fillRect(0, h * 0.58, w, h * 0.42);
      g.fillStyle = '#E30613'; g.fillRect(0, h * 0.575, w, h * 0.01);
    }
  },
  {
    code: '14',
    room: '03',
    title: 'RHYTHMUS DER STILLE',
    year: '2011',
    draw(g, w, h) {
      g.fillStyle = '#F5F4F0'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#141414';
      const ws = [0.014, 0.024, 0.038, 0.056, 0.08, 0.11];
      const xs = [0.12, 0.21, 0.32, 0.45, 0.6, 0.77];
      for (let i = 0; i < ws.length; i++) {
        g.fillRect(w * xs[i], h * 0.14, w * ws[i], h * 0.72);
      }
    }
  },
  {
    code: '15',
    room: '03',
    title: 'ALABASTERFELD',
    year: '1998',
    draw(g, w, h) {
      const gr = g.createRadialGradient(w * 0.35, h * 0.3, w * 0.04, w * 0.5, h * 0.5, h * 0.65);
      gr.addColorStop(0, '#FFFFFF'); gr.addColorStop(0.55, '#EFECE5'); gr.addColorStop(1, '#D4D2C9');
      g.fillStyle = gr; g.fillRect(0, 0, w, h);
      g.fillStyle = 'rgba(255,255,255,0.45)'; g.fillRect(w * 0.16, h * 0.18, w * 0.68, h * 0.64);
    }
  },

  // ROOM 04 — GRAFIK & TYPOGRAFIE
  {
    code: '16',
    room: '04',
    title: 'MUSICA VIVA ZÜRICH',
    year: '1958',
    draw(g, w, h) {
      g.fillStyle = '#F4F3EE'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#141414';
      g.beginPath();
      g.arc(w * 0.88, h * 0.88, w * 0.72, Math.PI, Math.PI * 1.5);
      g.arc(w * 0.88, h * 0.88, w * 0.6, Math.PI * 1.5, Math.PI, true);
      g.closePath(); g.fill();
      g.fillStyle = '#E30613';
      g.beginPath();
      g.arc(w * 0.88, h * 0.88, w * 0.5, Math.PI, Math.PI * 1.5);
      g.arc(w * 0.88, h * 0.88, w * 0.42, Math.PI * 1.5, Math.PI, true);
      g.closePath(); g.fill();
      g.fillStyle = '#141414';
      g.font = `700 ${Math.round(w * 0.08)}px ${SWISS_FONT}`;
      g.fillText('MUSICA VIVA', w * 0.1, h * 0.14);
    }
  },
  {
    code: '17',
    room: '04',
    title: 'AKZIDENZ 04',
    year: '1961',
    draw(g, w, h) {
      g.fillStyle = '#141414'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#F4F3EE';
      g.font = `700 ${Math.round(w * 0.92)}px ${SWISS_FONT}`;
      g.fillText('A', -w * 0.06, h * 0.78);
      g.fillStyle = '#E30613';
      g.beginPath(); g.arc(w * 0.78, h * 0.22, w * 0.09, 0, Math.PI * 2); g.fill();
    }
  },
  {
    code: '18',
    room: '04',
    title: 'NEUE GRAFIK 04',
    year: '1966',
    draw(g, w, h) {
      g.fillStyle = '#FFFFFF'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#141414';
      g.font = `700 ${Math.round(w * 0.5)}px ${SWISS_FONT}`;
      g.fillText('0', w * 0.08, h * 0.44);
      g.fillStyle = '#E30613';
      g.fillText('4', w * 0.52, h * 0.44);
      g.fillStyle = '#141414';
      g.font = `600 ${Math.round(w * 0.06)}px ${SWISS_FONT}`;
      g.fillText('NEUE GRAFIK', w * 0.12, h * 0.72);
      g.fillStyle = '#888888';
      g.fillText('ZÜRICH 1966', w * 0.12, h * 0.8);
    }
  },
  {
    code: '19',
    room: '04',
    title: 'BASEL FORM',
    year: '1963',
    draw(g, w, h) {
      g.fillStyle = '#F4F3EE'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#141414';
      g.font = `700 ${Math.round(w * 0.82)}px ${SWISS_FONT}`;
      g.fillText('g', w * 0.04, h * 0.62);
      g.fillStyle = '#E30613';
      g.fillRect(w * 0.56, h * 0.74, w * 0.3, h * 0.025);
      g.fillStyle = '#141414';
      g.font = `600 ${Math.round(w * 0.06)}px ${SWISS_FONT}`;
      g.fillText('BASEL', w * 0.56, h * 0.84);
    }
  },
  {
    code: '20',
    room: '04',
    title: 'KUNSTHALLE FORM',
    year: '2026',
    draw(g, w, h) {
      g.fillStyle = '#E6E5DF'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#F6F5F0'; g.fillRect(w * 0.1, h * 0.1, w * 0.8, h * 0.8);
      g.fillStyle = '#C49A6C';
      g.beginPath();
      g.arc(w * 0.5, h * 0.68, w * 0.3, Math.PI, 0);
      g.arc(w * 0.5, h * 0.68, w * 0.22, 0, Math.PI, true);
      g.closePath(); g.fill();
      g.fillStyle = '#E30613';
      g.beginPath(); g.arc(w * 0.5, h * 0.6, w * 0.05, 0, Math.PI * 2); g.fill();
      g.fillStyle = '#141414';
      g.font = `600 ${Math.round(w * 0.055)}px ${SWISS_FONT}`;
      g.fillText('KUNSTHALLE', w * 0.18, h * 0.22);
    }
  }
];
