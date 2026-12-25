import type { WorkstationId } from '../types';
import { H, STATIONS, W, hub, roles, type Point } from './stations';
export function surface(w: number, h: number, scale = 2) {
  const el = document.createElement('canvas');
  el.width = w * scale;
  el.height = h * scale;
  const ctx = el.getContext('2d')!;
  ctx.scale(scale, scale);
  return ctx;
}
const ink = '#101727';
function kit(c: CanvasRenderingContext2D) {
  const box = (x: number, y: number, w: number, h: number, fill: string, r = 0) => {
    c.fillStyle = fill;
    c.beginPath();
    c.roundRect(x, y, w, h, r);
    c.fill();
  };
  function poly(points: Point[], fill: string, stroke = '', width = 1) {
    c.beginPath();
    for (const [x, y] of points) c.lineTo(x, y);
    if (fill) {
      c.closePath();
      c.fillStyle = fill;
      c.fill();
    }
    if (stroke) {
      c.lineWidth = width;
      c.strokeStyle = stroke;
      c.stroke();
    }
  }
  function oval(x: number, y: number, w: number, h: number, color: string) {
    c.fillStyle = color;
    c.beginPath();
    c.ellipse(x, y, w, h, 0, 0, Math.PI * 2);
    c.fill();
  }
  function glow(x: number, y: number, w: number, h: number, color: string) {
    c.save();
    c.translate(x, y);
    c.scale(w, h);
    const g = c.createRadialGradient(0, 0, 0, 0, 0, 1);
    g.addColorStop(0, color);
    g.addColorStop(1, 'transparent');
    c.fillStyle = g;
    c.fillRect(-1, -1, 2, 2);
    c.restore();
  }
  function diamond(x: number, y: number, w: number): Point[] {
    return [
      [x - w, y],
      [x, y - w / 2],
      [x + w, y],
      [x, y + w / 2],
    ];
  }
  function block(
    x: number,
    y: number,
    w: number,
    h: number,
    color = '#697c94',
    left = '#3a495e',
    right = '#243047',
  ) {
    poly(
      [
        [x - w, y - h],
        [x + w, y - h],
        [x + w, y],
        [x, y + w / 2],
        [x - w, y],
      ],
      right,
      ink,
      2,
    );
    poly(
      [
        [x - w, y - h],
        [x, y + w / 2 - h],
        [x, y + w / 2],
        [x - w, y],
      ],
      left,
    );
    poly(diamond(x, y - h, w), color, '#aabed455');
  }
  return { box, poly, oval, glow, diamond, block };
}
export function laboratory() {
  const c = surface(W, H, 1.5),
    { poly, box, oval, glow, block, diamond } = kit(c);
  const floor: Point[] = [
    [42, 339],
    [518, 101],
    [682, 101],
    [1158, 339],
    [1158, 469],
    [676, 710],
    [524, 710],
    [42, 469],
  ];
  glow(600, 425, 650, 380, '#36557699');
  for (const z of [44, 34, 29, 19, 0]) {
    poly(
      floor.map(([x, y]) => [x, y + z]),
      z === 0 ? '#354256' : z === 29 ? '#6f8598' : z === 34 ? '#0f1728' : '#202e43',
      '#506179',
      2,
    );
  }
  for (let side of [-1, 1]) {
    c.save();
    c.translate(600, 0);
    c.scale(side, 1);
    for (let i = 0; i < 24; i++) {
      let x = 78 + i * 20,
        y = 750 - i * 10;
      poly(
        [
          [x, y],
          [x + 15, y - 7.5],
          [x + 15, y - 20],
          [x, y - 12],
        ],
        i % 5 === 0 ? '#ff995a' : '#101826',
      );
    }
    c.restore();
  }
  c.save();
  poly(floor, '#38455a');
  c.clip();
  for (let i = 0; i < 21; i++)
    for (let j = 0; j < 21; j++) {
      let x = 600 + (i - j) * 40,
        y = (i + j) * 20 + 5;
      poly(
        diamond(x, y, 40),
        ['#425167', '#46556b', '#48576b', '#405065'][(i * 17 + j * 7 + i * j) % 4],
        '#2b394d',
        1.5,
      );
      poly(
        [
          [x - 36, y],
          [x, y - 18],
          [x + 36, y],
        ],
        '',
        '#8594ab55',
      );
      if ((i + j) % 3 === 0) box(x - 3, y - 1, 6, 2, '#27394d');
    }
  for (const st of Object.values(STATIONS)) {
    const path: Point[] = [[st.x, st.y], st.gate, hub];
    for (const [size, col] of [
      [23, '#60738b'],
      [20, '#192639'],
      [13, '#29374c'],
      [3, st.color],
    ] as const)
      poly(path, '', col, size);
    glow(st.x, st.y, 180, 105, st.color + '52');
  }
  c.restore();
  function rack(x: number, y: number, col: string, h = 90) {
    oval(x, y + 6, 46, 20, '#111a2aa0');
    block(x, y, 34, h);
    c.save();
    c.translate(x - 31, y - h + 5);
    c.transform(1, 0.5, 0, 1, 0, 0);
    box(0, 0, 28, h - 11, '#101a2a');
    for (let j = 4; j < h - 17; j += 10) {
      box(2, j, 24, 7, '#364860');
      box(4, j + 2, 12, 2, '#111c2a');
      box(19, j + 2, 4, 2, col);
    }
    c.restore();
    poly(
      [
        [x + 6, y - h + 20],
        [x + 27, y - h + 10],
      ],
      '',
      col,
      3,
    );
  }
  for (const side of [-1, 1]) {
    c.save();
    c.translate(600, 0);
    c.scale(side, 1);
    for (let i = 0; i < 10; i++) {
      const x = 78 + i * 48,
        y = 101 + i * 24;
      c.save();
      c.translate(x, y);
      c.transform(1, 0.5, 0, 1, 0, 0);
      box(0, -89, 49, 96, '#243146');
      box(1, -85, 46, 73, '#516179');
      box(5, -76, 38, 53, ink);
      box(7, -74, 34, 44, i % 3 ? '#22334b' : '#364960');
      for (let j = 0; j < 5; j++) box(10, -69 + j * 7, 28, 3, i % 3 ? '#344861' : '#182436');
      box(5, -15, 38, 4, '#98bfd7');
      box(0, -91, 49, 6, '#97a9bb');
      if (i % 3 === 0) {
        box(-4, -95, 10, 102, '#1e283c');
        box(-1, -81, 4, 62, '#caebff');
      }
      c.restore();
    }
    for (let i = 0; i < 3; i++) rack(150 + i * 45, 166 + i * 22, '#76baff', 98);
    rack(484, 338, '#8cbaff');
    rack(484, 456, '#83e9e4', 62);
    for (let j = 0; j < 3; j++) {
      const x = 392 + j * 45,
        y = 537 - j * 22;
      block(x, y, 31, 28);
      block(x, y - 26, 28, 4, '#61758c');
      poly(
        [
          [x - 20, y - 22],
          [x - 4, y - 14],
        ],
        '',
        '#ffae60',
        4,
      );
    }
    c.restore();
  }
  for (const key of roles) {
    const { x, y, color } = STATIONS[key];
    c.save();
    c.translate(x, y);
    if (x > 600) c.scale(-1, 1);
    oval(0, 1, 132, 46, '#10172588');
    const base: Point[] = [
      [-143, -26],
      [-35, -80],
      [45, -80],
      [136, -34],
      [136, 5],
      [32, 57],
      [-45, 57],
      [-143, 8],
    ];
    for (let z of [13, 8, 4, 0])
      poly(
        base.map(([xx, yy]) => [xx, yy + z]),
        z === 13 ? ink : z === 8 ? color : z === 4 ? '#2b364e' : '#5c6e85',
        '#253749',
      );
    poly(
      base.map(([xx, yy]) => [xx * 0.93, yy * 0.92]),
      '#37465c',
      '#95a4b4',
    );
    glow(0, -20, 164, 89, color + '50');
    for (let side of [-1, 1]) {
      c.save();
      c.scale(side, 1);
      if (key === 'state_store' || (side === -1 && key === 'executor')) {
        rack(85, -10, color, 75);
        rack(49, -30, color, 75);
      } else {
        c.save();
        c.translate(6, -55);
        c.transform(1, 0.5, 0, 1, 0, 0);
        box(0, -33, 103, 42, ink, 3);
        box(4, -30, 96, 38, '#43556b');
        box(-3, -39, 109, 10, '#b1bfce', 3);
        box(8, -25, 87, 3, color);
        for (let j = 0; j < 8; j++) box(11 + j * 10, -15, 6, 6, ink);
        box(42, -65, 12, 28, '#718398');
        box(1, -102, 96, 58, ink, 5);
        box(4, -99, 90, 51, '#172639', 3);
        box(7, -96, 84, 5, color);
        for (let j = 0; j < 6; j++) box(11, -86 + j * 6, 12 + ((j * 13) % 27), 2, j % 2 ? '#8d9fb5' : color);
        if (key === 'planner') {
          poly(
            [
              [50, -80],
              [66, -70],
              [80, -83],
              [80, -59],
              [66, -70],
              [50, -60],
            ],
            '',
            color,
            2,
          );
          for (let i = 0; i < 4; i++) box(48 + 28 * (i % 2), -84 + 20 * Math.floor(i / 2), 8, 8, color);
        } else if (key === 'verifier') {
          oval(67, -70, 16, 16, '#234e4a');
          poly(
            [
              [56, -70],
              [64, -62],
              [78, -79],
            ],
            '',
            color,
            4,
          );
        } else for (let j = 0; j < 7; j++) box(48 + j * 6, -54, 4, -(8 + ((j * 13) % 25)), color);
        glow(44, -68, 65, 45, color + '35');
        c.restore();
      }
      c.restore();
    }
    if (key === 'orchestrator') {
      box(-82, -178, 164, 80, ink, 6);
      box(-78, -174, 156, 72, '#263347', 4);
      for (let j = 0; j < 3; j++) poly(diamond(0, -146 + j * 8, 36), j === 0 ? '#ffb17e' : '', color, 2);
      for (let j = 0; j < 5; j++) {
        box(-66, -160 + 9 * j, 20, 3, color);
        box(46, -160 + 9 * j, 20, 3, '#9fb3cd');
      }
    }
    if (key === 'recovery') {
      block(-109, 5, 28, 40, '#ffe2a0', '#cc7a3a', '#955331');
      box(-124, -31, 5, 18, ink);
      box(-130, -25, 17, 5, ink);
    }
    if (key === 'state_store') {
      for (let i = 0; i < 3; i++) {
        let y = -60 - i * 17;
        box(-33, y, 66, 15, ink);
        oval(0, y + 12, 33, 12, color);
        oval(0, y, 33, 12, '#223b50');
        oval(0, y, 24, 8, color);
      }
    }
    c.restore();
  }
  block(600, 409, 71, 8);
  block(600, 400, 65, 5, '#1d2c40');
  for (let j = 0; j < 3; j++) poly(diamond(600, 396 - j * 5, 26), '', '#c7d3dc', 2);
  for (const id of ['budget', 'audit_log'] as const) {
    let st = STATIONS[id];
    block(st.x, st.y, 39, 36);
    block(st.x, st.y - 36, 32, 6, st.color);
  }
  return c.canvas;
}

export function bot(id: WorkstationId, pose = 'idle', stride = 0) {
  const c = surface(114, 120),
    { box, oval, poly, glow } = kit(c);
  const col = pose === 'error' ? '#ff676f' : STATIONS[id].color;
  c.translate(57, 106);
  oval(0, -2, 38, 10, '#091322aa');
  glow(0, -5, 50, 12, col + '55');
  for (const s of [-1, 1]) {
    box(13 * s - 10, -22, 20, 21 - stride * s, ink, 6);
    box(13 * s - 7, -13 - stride * s, 14, 9, '#9aacc3', 3);
    const lift = pose === 'success' || (pose === 'work' && s === 1) || (pose === 'verify' && s === -1);
    const y = lift ? -57 + stride : -40 + stride * s;
    box(s * 27 - 10, y, 20, 29, ink, 8);
    box(s * 27 - 8, y + 2, 16, 17, col, 5);
    box(s * 27 - 6, y + 19, 12, 7, '#ccd9e6', 3);
  }
  box(-21, -49, 42, 35, ink, 9);
  box(-17, -46, 34, 28, '#cfdeec', 6);
  box(-15, -38, 30, 16, col, 5);
  box(-7, -35, 14, 8, ink, 2);
  box(-4, -33, 8, 4, col);
  c.translate(0, -Math.abs(stride) * 0.7);
  if (pose === 'error') c.rotate(-0.17);
  box(-35, -83, 70, 47, ink, 17);
  box(-32, -81, 64, 42, '#99aec4', 14);
  box(-31, -81, 62, 35, id === 'executor' ? col : '#f2f7ff', 13);
  box(-28, -73, 56, 31, ink, 12);
  box(-23, -70, 46, 22, '#172942', 9);
  for (const s of [-1, 1]) {
    box(33 * s - 6, -69, 12, 23, ink, 5);
    box(s * 33 - 4, -67, 8, 18, col, 4);
    glow(11 * s, -58, 14, 15, col + '70');
    box(11 * s - 3, -64, 6, 13, col, 3);
    if (pose === 'error')
      poly(
        [
          [11 * s - 6, -64],
          [11 * s + 6, -53],
        ],
        '',
        col,
        3,
      );
    if (id === 'verifier') {
      c.beginPath();
      c.arc(13 * s, -58, 12, 0, Math.PI * 2);
      c.strokeStyle = col;
      c.lineWidth = 2;
      c.stroke();
    }
  }
  if (id === 'orchestrator') {
    box(-5, -94, 10, 18, ink);
    oval(0, -96, 7, 7, col);
    box(-17, -81, 34, 6, col, 3);
  }
  if (id === 'planner') {
    box(-29, -91, 56, 15, col, 6);
    box(-32, -83, 71, 7, '#337acc', 3);
    box(22, -70, 5, 23, col);
  }
  if (id === 'recovery') {
    box(-32, -92, 64, 17, col, 8);
    box(-39, -81, 78, 7, col, 3);
    box(-2, -90, 5, 14, ink);
    box(-7, -86, 15, 5, ink);
  }
  if (id === 'state_store') {
    box(-42, -73, 13, 33, ink, 5);
    box(29, -73, 13, 33, ink, 5);
    box(-24, -88, 48, 11, col, 4);
    box(-23, -58, 46, 4, col);
  }
  if (id === 'executor')
    for (const s of [-1, 1])
      poly(
        [
          [s * 30, -72],
          [s * 38, -101],
          [s * 12, -80],
        ],
        col,
        ink,
        3,
      );
  return c.canvas;
}
export function preview() {
  const c = surface(W, H, 1);
  c.drawImage(laboratory(), 0, 0, W, H);
  for (const id of roles) {
    const a = STATIONS[id];
    c.drawImage(bot(id), a.x - 57, a.y - 106, 114, 120);
  }
  return c.canvas;
}
