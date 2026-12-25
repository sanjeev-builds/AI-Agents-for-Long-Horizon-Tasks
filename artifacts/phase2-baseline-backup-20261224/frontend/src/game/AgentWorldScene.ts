import Phaser from 'phaser';
import type { AnimationStep } from '../state/eventReducer';
import type { WorkstationId } from '../types';
import { registerPixelArtTextures } from './pixelArtFactory';

export interface StationMeta {
  id: WorkstationId;
  label: string;
  roleTag: string;
  x: number;
  y: number;
  w: number;
  h: number;
  accent: number;
  accentHex: string;
  door: { x: number; y: number };
  deskPos: { x: number; y: number };
  charId?: string;
}

const LAB_WIDTH = 960;
const LAB_HEIGHT = 560;

// 8 interconnected rooms arranged around a central glowing cyan corridor loop
export const STATIONS: Record<WorkstationId, StationMeta> = {
  planner: {
    id: 'planner',
    label: 'PLANNER ROOM',
    roleTag: 'LLM (qwen2.5:7b)',
    x: 28,
    y: 26,
    w: 248,
    h: 174,
    accent: 0x60a5fa,
    accentHex: '#60A5FA',
    door: { x: 152, y: 204 },
    deskPos: { x: 152, y: 120 },
    charId: 'planner',
  },
  orchestrator: {
    id: 'orchestrator',
    label: 'ORCHESTRATOR HUB',
    roleTag: 'Deterministic Ctrl',
    x: 356,
    y: 26,
    w: 248,
    h: 174,
    accent: 0x38bdf8,
    accentHex: '#38BDF8',
    door: { x: 480, y: 204 },
    deskPos: { x: 480, y: 120 },
    charId: 'orchestrator',
  },
  executor: {
    id: 'executor',
    label: 'EXECUTOR LAB',
    roleTag: 'LLM + 8 Tools',
    x: 684,
    y: 26,
    w: 248,
    h: 174,
    accent: 0xf59e0b,
    accentHex: '#F59E0B',
    door: { x: 808, y: 204 },
    deskPos: { x: 808, y: 120 },
    charId: 'executor',
  },
  budget: {
    id: 'budget',
    label: 'BUDGET',
    roleTag: 'Limits',
    x: 28,
    y: 234,
    w: 112,
    h: 92,
    accent: 0xf59e0b,
    accentHex: '#F59E0B',
    door: { x: 146, y: 280 },
    deskPos: { x: 84, y: 282 },
  },
  audit_log: {
    id: 'audit_log',
    label: 'AUDIT LOG',
    roleTag: 'JSONL',
    x: 820,
    y: 234,
    w: 112,
    h: 92,
    accent: 0x94a3b8,
    accentHex: '#94A3B8',
    door: { x: 814, y: 280 },
    deskPos: { x: 876, y: 282 },
  },
  recovery: {
    id: 'recovery',
    label: 'RECOVERY & REPLAN',
    roleTag: 'Policy + Selective',
    x: 28,
    y: 360,
    w: 248,
    h: 174,
    accent: 0xa78bfa,
    accentHex: '#A78BFA',
    door: { x: 152, y: 356 },
    deskPos: { x: 152, y: 446 },
    charId: 'recovery',
  },
  state_store: {
    id: 'state_store',
    label: 'STATE & EVIDENCE VAULT',
    roleTag: 'Single Writer + SHA',
    x: 356,
    y: 360,
    w: 248,
    h: 174,
    accent: 0x34d399,
    accentHex: '#34D399',
    door: { x: 480, y: 356 },
    deskPos: { x: 480, y: 446 },
    charId: 'state_store',
  },
  verifier: {
    id: 'verifier',
    label: 'INDEPENDENT VERIFIER',
    roleTag: 'Read-Only Decimal',
    x: 684,
    y: 360,
    w: 248,
    h: 174,
    accent: 0x2dd4bf,
    accentHex: '#2DD4BF',
    door: { x: 808, y: 356 },
    deskPos: { x: 808, y: 446 },
    charId: 'verifier',
  },
};

// Corridor highway spine at y = 280; every station enters/exits cleanly through its doorway!
const CORRIDOR_Y = 280;

function computeCorridorPath(fromId: WorkstationId, toId: WorkstationId): Array<{ x: number; y: number }> {
  const from = STATIONS[fromId];
  const to = STATIONS[toId];
  if (fromId === toId) {
    return [{ x: from.deskPos.x, y: from.deskPos.y }];
  }
  const pts: Array<{ x: number; y: number }> = [
    { x: from.deskPos.x, y: from.deskPos.y },
    { x: from.door.x, y: from.door.y },
    { x: from.door.x, y: CORRIDOR_Y },
    { x: to.door.x, y: CORRIDOR_Y },
    { x: to.door.x, y: to.door.y },
    { x: to.deskPos.x, y: to.deskPos.y },
  ];
  // Deduplicate adjacent identical waypoints
  return pts.filter((p, i) => i === 0 || p.x !== pts[i - 1].x || p.y !== pts[i - 1].y);
}

export interface AgentWorldCallbacks {
  onSelectStation: (station: WorkstationId) => void;
  onStepRendered?: (step: AnimationStep, index: number) => void;
  onFpsSample?: (fps: number) => void;
}

export class AgentWorldScene extends Phaser.Scene {
  private callbacks: AgentWorldCallbacks;
  private stationFrames = new Map<WorkstationId, Phaser.GameObjects.Rectangle>();
  private stationBeacons = new Map<WorkstationId, Phaser.GameObjects.Arc>();
  private charSprites = new Map<WorkstationId, Phaser.GameObjects.Image>();
  private courierSprite!: Phaser.GameObjects.Image;
  private courierPkg!: Phaser.GameObjects.Image;
  private courierLabel!: Phaser.GameObjects.Text;
  private statusBanner!: Phaser.GameObjects.Text;
  private preservedVaultBadge!: Phaser.GameObjects.Text;
  private selectedStation: WorkstationId = 'orchestrator';
  private activeStation: WorkstationId = 'orchestrator';

  private queue: AnimationStep[] = [];
  private pendingPreserved: string[] = [];
  private isSceneReady = false;
  private playedIndex = -1;
  private isAnimating = false;
  private isPaused = false;
  private speedMultiplier = 1.0;
  private reducedMotion = false;
  private walkAnimClock = 0;
  private fpsClock = 0;

  constructor(callbacks: AgentWorldCallbacks) {
    super('AgentWorldScene');
    this.callbacks = callbacks;
  }

  create(): void {
    registerPixelArtTextures(this);
    this.drawLaboratoryFloorAndCorridors();
    this.drawAllWorkstations();
    this.createCharacters();
    this.createCourierAndHUD();
    this.isSceneReady = true;
    this.highlightStation('orchestrator');
    this.events.once(Phaser.Scenes.Events.DESTROY, () => {
      this.isSceneReady = false;
    });
    if (this.queue.length > 0 || this.pendingPreserved.length > 0) {
      this.syncAnimationSteps(this.queue, this.pendingPreserved);
    }
  }

  private drawLaboratoryFloorAndCorridors(): void {
    const g = this.add.graphics();

    // Base dark lab tile background
    g.fillStyle(0x0b1020, 1);
    g.fillRect(0, 0, LAB_WIDTH, LAB_HEIGHT);

    // Subtle 16px pixel floor grid
    g.lineStyle(1, 0x162033, 0.7);
    for (let x = 0; x <= LAB_WIDTH; x += 24) {
      g.lineBetween(x, 0, x, LAB_HEIGHT);
    }
    for (let y = 0; y <= LAB_HEIGHT; y += 24) {
      g.lineBetween(0, y, LAB_WIDTH, y);
    }

    // Central horizontal cyber-corridor floor (walkable highway)
    g.fillStyle(0x131d33, 1);
    g.fillRect(142, 244, 676, 72);
    // Glowing cyan corridor lane tracks (inspired by reference image)
    g.lineStyle(2, 0x38bdf8, 0.55);
    g.strokeRect(142, 244, 676, 72);
    g.lineStyle(2, 0x0ea5e9, 0.3);
    g.lineBetween(152, CORRIDOR_Y, 808, CORRIDOR_Y);

    // Vertical doorway connectors to top & bottom rooms
    for (const cx of [152, 480, 808]) {
      g.fillStyle(0x131d33, 1);
      g.fillRect(cx - 22, 198, 44, 52);
      g.fillRect(cx - 22, 310, 44, 52);
      g.lineStyle(2, 0x38bdf8, 0.45);
      g.lineBetween(cx, 200, cx, 360);
    }

    // Decorative central corridor floor hub marker
    g.fillStyle(0x0f172a, 1);
    g.fillRoundedRect(410, 260, 140, 40, 6);
    g.lineStyle(1, 0x38bdf8, 0.65);
    g.strokeRoundedRect(410, 260, 140, 40, 6);
    this.add
      .text(480, 280, 'DATA & EVIDENCE BUS', {
        fontFamily: 'Consolas, monospace',
        fontSize: '10px',
        color: '#7DD3FC',
        fontStyle: 'bold',
      })
      .setOrigin(0.5);
  }

  private drawAllWorkstations(): void {
    const g = this.add.graphics();

    for (const st of Object.values(STATIONS)) {
      // Room floor
      g.fillStyle(0x111827, 1);
      g.fillRoundedRect(st.x, st.y, st.w, st.h, 8);

      // Subtle inner floor tile
      g.fillStyle(0x172033, 0.9);
      g.fillRoundedRect(st.x + 8, st.y + 28, st.w - 16, st.h - 36, 4);

      // Room furniture pixel props
      if (st.w >= 200) {
        // Workbench desk
        g.fillStyle(0x1e293b, 1);
        g.fillRect(st.x + 36, st.y + 52, st.w - 72, 26);
        g.lineStyle(1, st.accent, 0.55);
        g.strokeRect(st.x + 36, st.y + 52, st.w - 72, 26);

        // Twin pixel monitors on desk
        g.fillStyle(0x0b1020, 1);
        g.fillRect(st.x + 56, st.y + 56, 36, 16);
        g.fillRect(st.x + st.w - 92, st.y + 56, 36, 16);
        g.fillStyle(st.accent, 0.55);
        g.fillRect(st.x + 59, st.y + 59, 30, 10);
        g.fillRect(st.x + st.w - 89, st.y + 59, 30, 10);

        // Side equipment (whiteboard / racks / scanner / vault)
        g.fillStyle(0x0f172a, 1);
        g.fillRect(st.x + 16, st.y + 92, 24, 58);
        g.fillRect(st.x + st.w - 40, st.y + 92, 24, 58);
        g.fillStyle(st.accent, 0.7);
        g.fillRect(st.x + 20, st.y + 98, 16, 4);
        g.fillRect(st.x + 20, st.y + 108, 12, 4);
        g.fillRect(st.x + st.w - 36, st.y + 98, 16, 4);
        g.fillRect(st.x + st.w - 36, st.y + 108, 16, 4);
      } else {
        // Compact console for Budget & Audit Log
        g.fillStyle(0x1e293b, 1);
        g.fillRect(st.x + 14, st.y + 38, st.w - 28, 38);
        g.fillStyle(st.accent, 0.45);
        g.fillRect(st.x + 20, st.y + 44, st.w - 40, 12);
      }

      // Glowing doorway pad
      g.fillStyle(0x0ea5e9, 0.25);
      g.fillRect(st.door.x - 14, st.door.y - 4, 28, 8);

      // Interactive outer room border rectangle
      const borderRect = this.add
        .rectangle(st.x + st.w / 2, st.y + st.h / 2, st.w, st.h)
        .setStrokeStyle(2, 0x293548, 1)
        .setFillStyle(0x000000, 0.001)
        .setInteractive({ useHandCursor: true });

      borderRect.on('pointerdown', () => {
        this.selectedStation = st.id;
        this.refreshStationBorders();
        this.callbacks.onSelectStation(st.id);
      });
      borderRect.on('pointerover', () => {
        if (this.selectedStation !== st.id && this.activeStation !== st.id) {
          borderRect.setStrokeStyle(2, st.accent, 0.6);
        }
      });
      borderRect.on('pointerout', () => this.refreshStationBorders());
      this.stationFrames.set(st.id, borderRect);

      // Header label & role tag
      this.add.text(st.x + 12, st.y + 8, st.label, {
        fontFamily: 'Consolas, monospace',
        fontSize: st.w >= 200 ? '11px' : '10px',
        color: '#F1F5F9',
        fontStyle: 'bold',
      });
      if (st.w >= 200) {
        this.add
          .text(st.x + st.w - 24, st.y + 9, st.roleTag, {
            fontFamily: 'Consolas, monospace',
            fontSize: '9px',
            color: st.accentHex,
          })
          .setOrigin(1, 0);
      }

      // Status beacon LED in top-right corner
      const beacon = this.add.circle(st.x + st.w - 12, st.y + 14, 4, 0x334155, 1);
      this.stationBeacons.set(st.id, beacon);
    }
  }

  private createCharacters(): void {
    for (const st of Object.values(STATIONS)) {
      if (!st.charId) continue;
      const sprite = this.add
        .image(st.deskPos.x, st.deskPos.y, `char_${st.charId}_0`)
        .setDepth(5)
        .setInteractive({ useHandCursor: true });
      sprite.on('pointerdown', () => {
        this.selectedStation = st.id;
        this.refreshStationBorders();
        this.callbacks.onSelectStation(st.id);
      });
      this.charSprites.set(st.id, sprite);
    }
  }

  private createCourierAndHUD(): void {
    this.courierSprite = this.add
      .image(STATIONS.orchestrator.deskPos.x, STATIONS.orchestrator.deskPos.y, 'char_orchestrator_0')
      .setDepth(15)
      .setVisible(false);

    this.courierPkg = this.add
      .image(STATIONS.orchestrator.deskPos.x, STATIONS.orchestrator.deskPos.y - 24, 'pkg_plan_doc')
      .setDepth(16)
      .setVisible(false);

    this.courierLabel = this.add
      .text(STATIONS.orchestrator.deskPos.x, STATIONS.orchestrator.deskPos.y - 44, '', {
        fontFamily: 'Consolas, monospace',
        fontSize: '10px',
        color: '#F8FAFC',
        backgroundColor: '#0F172A',
        padding: { x: 5, y: 2 },
      })
      .setOrigin(0.5)
      .setDepth(17)
      .setVisible(false);

    this.preservedVaultBadge = this.add
      .text(STATIONS.state_store.x + 12, STATIONS.state_store.y + STATIONS.state_store.h - 20, '', {
        fontFamily: 'Consolas, monospace',
        fontSize: '10px',
        color: '#6EE7B7',
      })
      .setDepth(10);

    // Bottom floating status bar inside canvas
    this.add.rectangle(LAB_WIDTH / 2, LAB_HEIGHT - 12, LAB_WIDTH, 24, 0x070b16, 0.92).setDepth(20);
    this.statusBanner = this.add
      .text(14, LAB_HEIGHT - 12, 'Agent World ready — select a scenario or upload CSV/JSON to run.', {
        fontFamily: 'Consolas, monospace',
        fontSize: '11px',
        color: '#94A3B8',
      })
      .setOrigin(0, 0.5)
      .setDepth(21);
  }

  public syncAnimationSteps(steps: AnimationStep[], preservedSubtasks: string[]): void {
    this.queue = steps;
    this.pendingPreserved = preservedSubtasks;
    if (!this.isSceneReady) {
      return;
    }
    if (preservedSubtasks.length > 0) {
      this.preservedVaultBadge.setText(`LOCKED VERIFIED: ${preservedSubtasks.join(', ')}`);
    } else {
      this.preservedVaultBadge.setText('');
    }
    if (steps.length === 0) {
      this.resetVisualState();
      return;
    }
    if (!this.isAnimating && !this.isPaused && this.playedIndex < this.queue.length - 1) {
      this.playNextStep();
    }
  }

  public resetVisualState(): void {
    this.queue = [];
    this.pendingPreserved = [];
    this.playedIndex = -1;
    this.isAnimating = false;
    if (!this.isSceneReady) {
      return;
    }
    this.tweens?.killAll();
    this.courierSprite?.setVisible(false);
    this.courierPkg?.setVisible(false);
    this.courierLabel?.setVisible(false);
    this.preservedVaultBadge?.setText('');
    this.activeStation = 'orchestrator';
    this.statusBanner?.setText('Agent World ready — launch a run or select a historical run to replay.');
    this.refreshStationBorders();
  }

  public setPlaybackOptions(opts: { paused: boolean; speed: number; reducedMotion: boolean }): void {
    const wasPaused = this.isPaused;
    this.isPaused = opts.paused;
    this.speedMultiplier = Math.max(0.25, opts.speed);
    this.reducedMotion = opts.reducedMotion;
    if (
      this.isSceneReady &&
      wasPaused &&
      !this.isPaused &&
      !this.isAnimating &&
      this.playedIndex < this.queue.length - 1
    ) {
      this.playNextStep();
    }
  }

  public restartPlayback(): void {
    if (!this.isSceneReady) return;
    this.tweens?.killAll();
    this.playedIndex = -1;
    this.isAnimating = false;
    if (!this.isPaused && this.queue.length > 0) {
      this.playNextStep();
    }
  }

  public skipToLatest(): void {
    if (!this.isSceneReady || this.queue.length === 0) return;
    this.tweens?.killAll();
    this.isAnimating = false;
    this.playedIndex = this.queue.length - 1;
    const last = this.queue[this.playedIndex];
    this.applyInstantStep(last, this.playedIndex);
  }

  public stepForward(): void {
    if (!this.isSceneReady || this.isAnimating || this.playedIndex >= this.queue.length - 1) return;
    this.playNextStep(true);
  }

  private applyInstantStep(step: AnimationStep, index: number): void {
    this.highlightStation(step.activeStation, step.statusTone);
    const target = STATIONS[step.toStation];
    this.courierSprite.setVisible(false);
    this.courierPkg
      .setTexture(`pkg_${step.packageKind}`)
      .setPosition(target.deskPos.x + 26, target.deskPos.y - 10)
      .setVisible(true);
    this.courierLabel
      .setText(step.packageLabel)
      .setPosition(target.deskPos.x + 26, target.deskPos.y - 30)
      .setVisible(true);
    this.updateBanner(step, index);
    this.callbacks.onStepRendered?.(step, index);
  }

  private updateBanner(step: AnimationStep, index: number): void {
    const tag = step.isReplan ? '[REPLAN]' : step.isRetry ? '[RETRY]' : `[#${step.seq}]`;
    const colorMap: Record<AnimationStep['statusTone'], string> = {
      info: '#7DD3FC',
      warning: '#FCD34D',
      success: '#4ADE80',
      error: '#F87171',
      replan: '#C4B5FD',
    };
    this.statusBanner.setColor(colorMap[step.statusTone]);
    this.statusBanner.setText(
      `${tag} (${index + 1}/${this.queue.length}) ${step.caption.slice(0, 108)}`
    );
  }

  private playNextStep(singleStep = false): void {
    if (this.playedIndex >= this.queue.length - 1) {
      this.isAnimating = false;
      return;
    }
    this.isAnimating = true;
    const nextIdx = this.playedIndex + 1;
    const step = this.queue[nextIdx];
    this.playedIndex = nextIdx;

    if (this.reducedMotion) {
      this.applyInstantStep(step, nextIdx);
      this.isAnimating = false;
      if (!singleStep && !this.isPaused && this.playedIndex < this.queue.length - 1) {
        this.time.delayedCall(Math.max(80, 320 / this.speedMultiplier), () => this.playNextStep());
      }
      return;
    }

    this.highlightStation(step.activeStation, step.statusTone);
    this.updateBanner(step, nextIdx);
    this.callbacks.onStepRendered?.(step, nextIdx);

    const path = computeCorridorPath(step.fromStation, step.toStation);
    const charKey = STATIONS[step.fromStation].charId ?? 'orchestrator';
    const startPt = path[0];

    this.courierSprite
      .setTexture(`char_${charKey}_0`)
      .setPosition(startPt.x, startPt.y)
      .setVisible(path.length > 1);
    this.courierPkg
      .setTexture(`pkg_${step.packageKind}`)
      .setPosition(startPt.x, startPt.y - 24)
      .setVisible(true);
    this.courierLabel
      .setText(step.packageLabel)
      .setPosition(startPt.x, startPt.y - 44)
      .setVisible(true);

    // Build sequential corridor segment tweens
    const finishStep = () => {
      this.courierSprite.setVisible(false);
      // Brief arrival bounce on destination workstation character
      const destChar = this.charSprites.get(step.toStation);
      if (destChar) {
        this.tweens.add({
          targets: destChar,
          y: STATIONS[step.toStation].deskPos.y - 6,
          duration: Math.max(60, 110 / this.speedMultiplier),
          yoyo: true,
          ease: 'Sine.easeOut',
        });
      }
      this.time.delayedCall(Math.max(70, 260 / this.speedMultiplier), () => {
        this.isAnimating = false;
        if (!singleStep && !this.isPaused && this.playedIndex < this.queue.length - 1) {
          this.playNextStep();
        }
      });
    };

    if (path.length <= 1) {
      this.tweens.add({
        targets: [this.courierPkg],
        y: startPt.y - 30,
        duration: Math.max(90, 220 / this.speedMultiplier),
        yoyo: true,
        onComplete: finishStep,
      });
      return;
    }

    const animateSegment = (segIdx: number) => {
      if (segIdx >= path.length) {
        finishStep();
        return;
      }
      const prev = path[segIdx - 1];
      const next = path[segIdx];
      const dist = Phaser.Math.Distance.Between(prev.x, prev.y, next.x, next.y);
      const pxPerSec = 360 * this.speedMultiplier;
      const dur = Math.max(45, (dist / pxPerSec) * 1000);

      this.tweens.add({
        targets: this.courierSprite,
        x: next.x,
        y: next.y,
        duration: dur,
        ease: 'Linear',
        onUpdate: () => {
          this.courierPkg.setPosition(this.courierSprite.x, this.courierSprite.y - 24);
          this.courierLabel.setPosition(this.courierSprite.x, this.courierSprite.y - 44);
          const frame = Math.floor(this.walkAnimClock / 120) % 2 === 0 ? 1 : 2;
          this.courierSprite.setTexture(`char_${charKey}_${frame}`);
        },
        onComplete: () => animateSegment(segIdx + 1),
      });
    };

    animateSegment(1);
  }

  private highlightStation(stationId: WorkstationId, tone: AnimationStep['statusTone'] = 'info'): void {
    this.activeStation = stationId;
    const toneColor: Record<AnimationStep['statusTone'], number> = {
      info: STATIONS[stationId].accent,
      warning: 0xf59e0b,
      success: 0x22c55e,
      error: 0xef4444,
      replan: 0xa78bfa,
    };
    for (const [id, beacon] of this.stationBeacons.entries()) {
      beacon.setFillStyle(id === stationId ? toneColor[tone] : 0x334155, 1);
    }
    this.refreshStationBorders();
  }

  private refreshStationBorders(): void {
    for (const [id, rect] of this.stationFrames.entries()) {
      const st = STATIONS[id];
      if (id === this.activeStation) {
        rect.setStrokeStyle(3, st.accent, 1);
      } else if (id === this.selectedStation) {
        rect.setStrokeStyle(2, 0xe2e8f0, 0.9);
      } else {
        rect.setStrokeStyle(2, 0x293548, 1);
      }
    }
  }

  update(_time: number, delta: number): void {
    this.walkAnimClock += delta;
    this.fpsClock += delta;
    if (this.fpsClock >= 1000) {
      this.fpsClock = 0;
      this.callbacks.onFpsSample?.(Math.round(this.game.loop.actualFps));
    }
  }
}

export function createAgentWorldGame(
  parent: HTMLElement,
  callbacks: AgentWorldCallbacks
): { game: Phaser.Game; scene: AgentWorldScene } {
  const scene = new AgentWorldScene(callbacks);
  const game = new Phaser.Game({
    type: Phaser.CANVAS,
    parent,
    width: LAB_WIDTH,
    height: LAB_HEIGHT,
    backgroundColor: '#0B1020',
    pixelArt: true,
    antialias: false,
    scale: {
      mode: Phaser.Scale.FIT,
      autoCenter: Phaser.Scale.CENTER_BOTH,
    },
    scene: [scene],
  });
  return { game, scene };
}
