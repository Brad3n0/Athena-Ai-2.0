// Accent colours. Everything gold (buttons, logo, orb, stars) follows the chosen accent.

export const ACCENTS = {
  gold: {
    name: 'Gold', accent: '#f5c542', accent2: '#ffd970', deep: '#805900', rgb: [245, 197, 66], light: [255, 217, 112],
    logo: ['#ffd970', '#d49b17'], orb: [[255, 205, 90], [240, 140, 20], [255, 236, 170]], base: '#6b4210', star: [255, 222, 150],
  },
  rose: {
    name: 'Rose gold', accent: '#eaa597', accent2: '#f7c9bf', deep: '#944c40', rgb: [234, 165, 151], light: [247, 201, 191],
    logo: ['#f9d3ca', '#c9786a'], orb: [[247, 190, 175], [214, 120, 105], [255, 228, 220]], base: '#5a2a24', star: [255, 212, 202],
  },
  silver: {
    name: 'Silver', accent: '#d6dbe4', accent2: '#f1f4f9', deep: '#535c6d', rgb: [214, 219, 228], light: [236, 240, 246],
    logo: ['#ffffff', '#9aa3b2'], orb: [[225, 230, 240], [150, 160, 180], [255, 255, 255]], base: '#2e3440', star: [222, 230, 246],
  },
  cyan: {
    name: 'Cyan', accent: '#22d3ee', accent2: '#67e8f9', deep: '#09667e', rgb: [34, 211, 238], light: [103, 232, 249],
    logo: ['#a5f3fc', '#0891b2'], orb: [[103, 232, 249], [14, 165, 233], [207, 250, 254]], base: '#0e3a50', star: [170, 235, 250],
  },
  emerald: {
    name: 'Emerald', accent: '#34d399', accent2: '#6ee7b7', deep: '#076449', rgb: [52, 211, 153], light: [110, 231, 183],
    logo: ['#a7f3d0', '#059669'], orb: [[110, 231, 183], [16, 185, 129], [209, 250, 229]], base: '#0b3b2c', star: [170, 240, 210],
  },
  aurora: {
    name: 'Aurora', accent: '#2dd4bf', accent2: '#a78bfa', deep: '#0b625b', rgb: [45, 212, 191], light: [167, 139, 250],
    logo: ['#5eead4', '#8b5cf6'], orb: [[94, 234, 212], [139, 92, 246], [236, 254, 255]], base: '#1e1b4b', star: [180, 170, 255],
  },
  sunset: {
    name: 'Sunset', accent: '#fb923c', accent2: '#f472b6', deep: '#a53a0b', rgb: [251, 146, 60], light: [249, 168, 212],
    logo: ['#fdba74', '#ec4899'], orb: [[253, 186, 116], [236, 72, 153], [255, 237, 213]], base: '#4a1530', star: [255, 196, 170],
  },
  violet: {
    name: 'Violet', accent: '#b69afa', accent2: '#c4b5fd', deep: '#6331b7', rgb: [182, 154, 250], light: [196, 181, 253],
    logo: ['#ddd6fe', '#7c3aed'], orb: [[196, 181, 253], [124, 58, 237], [245, 243, 255]], base: '#2e1065', star: [205, 195, 255],
  },
  sakura: {
    name: 'Sakura', accent: '#f9a8d4', accent2: '#fbcfe8', deep: '#a21b55', rgb: [249, 168, 212], light: [251, 207, 232],
    logo: ['#fce7f3', '#ec4899'], orb: [[251, 207, 232], [236, 72, 153], [255, 241, 248]], base: '#4a1034', star: [255, 205, 230],
  },
  ice: {
    name: 'Ice', accent: '#93c5fd', accent2: '#dbeafe', deep: '#214dc4', rgb: [147, 197, 253], light: [219, 234, 254],
    logo: ['#eff6ff', '#60a5fa'], orb: [[191, 219, 254], [59, 130, 246], [255, 255, 255]], base: '#0c1e45', star: [205, 225, 255],
  },
  lime: {
    name: 'Neon lime', accent: '#a3e635', accent2: '#d9f99d', deep: '#41630f', rgb: [163, 230, 53], light: [217, 249, 157],
    logo: ['#d9f99d', '#65a30d'], orb: [[217, 249, 157], [101, 163, 13], [247, 254, 231]], base: '#1a2e05', star: [215, 245, 170],
  },
};

let current = ACCENTS.gold;
export const palette = () => current;

export function applyAccent(name) {
  current = Object.hasOwn(ACCENTS, name) ? ACCENTS[name] : ACCENTS.gold;
  const root = document.documentElement;
  const light = root.dataset.theme === 'light';
  const set = (k, v) => root.style.setProperty(k, v);
  set('--accent', light ? current.deep : current.accent);
  set('--accent-2', light ? current.deep : current.accent2);
  // In light mode, use the stronger ink color for UI tints as well as
  // labels, while keeping the original orb and star palette intact.
  const lightRgb = current.deep.slice(1).match(/../g).map(x => parseInt(x, 16));
  set('--accent-rgb', (light ? lightRgb : current.rgb).join(', '));
  // A metallic gradient remains visible on white, even with Silver/Ice.
  const logoHighlight = lightRgb.map(x => Math.round(x * .78 + 255 * .22));
  const lightLogo = '#' + logoHighlight.map(x => x.toString(16).padStart(2, '0')).join('');
  set('--logo-1', light ? lightLogo : current.logo[0]);
  set('--logo-2', light ? current.deep : current.logo[1]);
  root.dataset.accent = Object.hasOwn(ACCENTS, name) ? name : 'gold';
}

let uid = 0;
/** The spearhead A + spark logo as inline SVG, so it can follow the accent colour. */
export function logoSvg(cls = '') {
  const id = `lg${++uid}`;
  return `<svg class="logo-mark ${cls}" viewBox="10 9 44 44" aria-hidden="true"><defs><linearGradient id="${id}" x1="0" y1="0" x2="1" y2="1">` +
    `<stop offset="0" style="stop-color:var(--logo-1)"/><stop offset="1" style="stop-color:var(--logo-2)"/></linearGradient></defs>` +
    `<path d="M17 49 L32 13 L47 49" fill="none" stroke="url(#${id})" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>` +
    `<path d="M32 31 Q33 37 38 38 Q33 39 32 45 Q31 39 26 38 Q31 37 32 31 Z" style="fill:var(--logo-1)"/></svg>`;
}
