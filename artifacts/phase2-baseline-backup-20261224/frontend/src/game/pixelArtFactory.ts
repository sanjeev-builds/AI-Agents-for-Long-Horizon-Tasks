import Phaser from 'phaser';

export interface CharacterPalette {
  id: string;
  suit: string;
  trim: string;
  hair: string;
  skin: string;
  visor: string;
}

export const CHARACTER_PALETTES: Record<string, CharacterPalette> = {
  orchestrator: { id: 'orchestrator', suit: '#0284C7', trim: '#38BDF8', hair: '#1E293B', skin: '#FDBA74', visor: '#7DD3FC' },
  planner: { id: 'planner', suit: '#2563EB', trim: '#93C5FD', hair: '#451A03', skin: '#FED7AA', visor: '#BFDBFE' },
  executor: { id: 'executor', suit: '#D97706', trim: '#FCD34D', hair: '#0F172A', skin: '#FDBA74', visor: '#FEF08A' },
  verifier: { id: 'verifier', suit: '#0D9488', trim: '#5EEAD4', hair: '#134E4A', skin: '#FED7AA', visor: '#99F6E4' },
  state_store: { id: 'state_store', suit: '#059669', trim: '#6EE7B7', hair: '#312E81', skin: '#FDBA74', visor: '#A7F3D0' },
  recovery: { id: 'recovery', suit: '#7C3AED', trim: '#C4B5FD', hair: '#4C1D95', skin: '#FED7AA', visor: '#DDD6FE' },
};

function px(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, color: string, scale = 2) {
  ctx.fillStyle = color;
  ctx.fillRect(x * scale, y * scale, w * scale, h * scale);
}

/**
 * Procedurally paints crisp 16x20 pixel-art scientist/engineer character sprites
 * scaled 2x (32x40) with 3 animation frames (idle, walk-L, walk-R) and drop shadow.
 */
function createCharacterTextures(scene: Phaser.Scene, palette: CharacterPalette): void {
  const frames = [0, 1, 2]; // 0=idle, 1=walkA, 2=walkB
  for (const frame of frames) {
    const key = `char_${palette.id}_${frame}`;
    if (scene.textures.exists(key)) continue;
    const canvasTex = scene.textures.createCanvas(key, 32, 40);
    if (!canvasTex) continue;
    const ctx = canvasTex.getContext();
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, 32, 40);

    const bob = frame === 1 ? -1 : 0;
    const leftLegY = frame === 1 ? 15 : 16;
    const rightLegY = frame === 2 ? 15 : 16;

    // Ground shadow
    px(ctx, 3, 18, 10, 2, 'rgba(0,0,0,0.45)');

    // Boots / Legs
    px(ctx, 5, leftLegY, 2, 3, '#1E293B');
    px(ctx, 9, rightLegY, 2, 3, '#1E293B');
    px(ctx, 5, leftLegY + 2, 2, 1, '#0F172A');
    px(ctx, 9, rightLegY + 2, 2, 1, '#0F172A');

    // Lab coat / torso
    px(ctx, 4, 9 + bob, 8, 7, palette.suit);
    px(ctx, 5, 9 + bob, 6, 6, palette.suit);
    // White lab-coat lapel / center badge trim
    px(ctx, 7, 10 + bob, 2, 5, '#E2E8F0');
    px(ctx, 4, 14 + bob, 8, 1, palette.trim);
    px(ctx, 5, 11 + bob, 1, 1, palette.visor); // chest indicator LED

    // Arms (animated swing)
    const armShift = frame === 1 ? -1 : frame === 2 ? 1 : 0;
    px(ctx, 2, 10 + bob + armShift, 2, 4, palette.suit);
    px(ctx, 2, 14 + bob + armShift, 2, 1, palette.skin);
    px(ctx, 12, 10 + bob - armShift, 2, 4, palette.suit);
    px(ctx, 12, 14 + bob - armShift, 2, 1, palette.skin);

    // Head
    px(ctx, 4, 3 + bob, 8, 6, palette.skin);
    // Hair / helmet
    px(ctx, 4, 2 + bob, 8, 2, palette.hair);
    px(ctx, 3, 3 + bob, 1, 3, palette.hair);
    px(ctx, 12, 3 + bob, 1, 3, palette.hair);
    // Role-colored headset / visor band
    px(ctx, 4, 4 + bob, 8, 1, palette.trim);
    // Crisp eyes
    px(ctx, 5, 6 + bob, 2, 2, '#0F172A');
    px(ctx, 9, 6 + bob, 2, 2, '#0F172A');
    px(ctx, 5, 6 + bob, 1, 1, palette.visor);
    px(ctx, 9, 6 + bob, 1, 1, palette.visor);

    canvasTex.refresh();
  }
}

/**
 * Generates crisp 14x14 (scaled 2x -> 28x28) pixel-art data & artifact packages.
 */
function createPackageTextures(scene: Phaser.Scene): void {
  const specs: Array<{ key: string; fill: string; border: string; accent: string; glyph: 'doc' | 'crate' | 'check' | 'x' | 'lock' | 'bp' }> = [
    { key: 'pkg_plan_doc', fill: '#1D4ED8', border: '#93C5FD', accent: '#EFF6FF', glyph: 'doc' },
    { key: 'pkg_dataset_crate', fill: '#B45309', border: '#FCD34D', accent: '#FEF3C7', glyph: 'crate' },
    { key: 'pkg_untrusted_folder', fill: '#D97706', border: '#FDE68A', accent: '#FFFBEB', glyph: 'doc' },
    { key: 'pkg_verified_seal', fill: '#059669', border: '#6EE7B7', accent: '#ECFDF5', glyph: 'check' },
    { key: 'pkg_rejected_folder', fill: '#DC2626', border: '#FCA5A5', accent: '#FEF2F2', glyph: 'x' },
    { key: 'pkg_revised_blueprint', fill: '#7C3AED', border: '#DDD6FE', accent: '#F5F3FF', glyph: 'bp' },
    { key: 'pkg_evidence_file', fill: '#334155', border: '#CBD5E1', accent: '#F8FAFC', glyph: 'doc' },
    { key: 'pkg_preserved_archive', fill: '#047857', border: '#34D399', accent: '#D1FAE5', glyph: 'lock' },
  ];

  for (const s of specs) {
    if (scene.textures.exists(s.key)) continue;
    const tex = scene.textures.createCanvas(s.key, 28, 28);
    if (!tex) continue;
    const ctx = tex.getContext();
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, 28, 28);

    // Outer pixel box
    px(ctx, 1, 2, 12, 11, '#090D16');
    px(ctx, 2, 3, 10, 9, s.border);
    px(ctx, 3, 4, 8, 7, s.fill);

    if (s.glyph === 'doc' || s.glyph === 'bp') {
      px(ctx, 4, 5, 6, 1, s.accent);
      px(ctx, 4, 7, 5, 1, s.accent);
      px(ctx, 4, 9, 4, 1, s.accent);
    } else if (s.glyph === 'crate') {
      px(ctx, 3, 7, 8, 1, s.border);
      px(ctx, 6, 4, 2, 7, s.border);
      px(ctx, 5, 6, 4, 3, s.accent);
    } else if (s.glyph === 'check') {
      px(ctx, 4, 8, 1, 1, s.accent);
      px(ctx, 5, 9, 1, 1, s.accent);
      px(ctx, 6, 8, 1, 1, s.accent);
      px(ctx, 7, 7, 1, 1, s.accent);
      px(ctx, 8, 6, 1, 1, s.accent);
      px(ctx, 9, 5, 1, 1, s.accent);
    } else if (s.glyph === 'x') {
      px(ctx, 4, 5, 1, 1, s.accent);
      px(ctx, 5, 6, 1, 1, s.accent);
      px(ctx, 6, 7, 2, 1, s.accent);
      px(ctx, 8, 8, 1, 1, s.accent);
      px(ctx, 9, 9, 1, 1, s.accent);
      px(ctx, 9, 5, 1, 1, s.accent);
      px(ctx, 8, 6, 1, 1, s.accent);
      px(ctx, 5, 8, 1, 1, s.accent);
      px(ctx, 4, 9, 1, 1, s.accent);
    } else if (s.glyph === 'lock') {
      px(ctx, 5, 5, 4, 2, s.border);
      px(ctx, 6, 6, 2, 1, s.fill);
      px(ctx, 4, 7, 6, 3, s.accent);
      px(ctx, 6, 8, 2, 1, s.fill);
    }
    tex.refresh();
  }
}

export function registerPixelArtTextures(scene: Phaser.Scene): void {
  for (const pal of Object.values(CHARACTER_PALETTES)) {
    createCharacterTextures(scene, pal);
  }
  createPackageTextures(scene);
}
