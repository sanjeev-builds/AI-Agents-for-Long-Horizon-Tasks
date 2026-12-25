import Phaser from 'phaser';
import type { AnimationStep } from '../state/eventReducer';
import type { WorkstationId } from '../types';
import { bot, laboratory } from './pixelArtFactory';
import { H, roles, route, STATIONS, W, type Point } from './stations';
type Role = WorkstationId;
type Frame = {
  step?: AnimationStep;
  speed: number;
  reduced: boolean;
  still: boolean;
  follow: boolean;
  workers: number;
  artifact?: string;
};
export class AgentWorldScene extends Phaser.Scene {
  ready = false;
  frame?: Frame;
  pick: (id: Role, artifact?: boolean) => void = () => {};
  private actors = new Map<Role, Phaser.GameObjects.Image>();
  private marker!: Phaser.GameObjects.Graphics;
  private cargo!: Phaser.GameObjects.Container;
  private effects: Phaser.GameObjects.Graphics[] = [];
  private extra: Phaser.GameObjects.Image[] = [];
  private origin?: Point;
  private minZoom = 1;
  private lastActivity = 0;
  wake() {
    if (!this.ready) return;
    this.lastActivity = performance.now();
    if (!this.game.loop.running && this.game.loop.started) this.game.loop.wake();
  }
  update() {
    if (performance.now() - this.lastActivity > 950 && !this.tweens.getTweens().length)
      this.game.loop.sleep();
  }
  preload() {
    this.load.image('deck', '/lab/deck.webp');
    this.load.spritesheet('crew', '/lab/robots.webp', { frameWidth: 240, frameHeight: 240 });
  }
  private atlas = false;
  create() {
    this.atlas = this.textures.exists('crew');
    if (!this.textures.exists('deck')) this.textures.addCanvas('deck', laboratory());
    this.add.image(0, 0, 'deck').setOrigin(0).setDisplaySize(W, H);
    this.marker = this.add.graphics();
    for (const id of Object.keys(STATIONS) as Role[]) {
      const a = STATIONS[id];
      if (roles.includes(id)) {
        this.add.ellipse(a.x, a.y - 12, 104, 43, 0x0b101c, 0.62).setDepth(1);
        const avatar = this.add
          .image(
            a.x,
            a.y,
            this.atlas ? 'crew' : this.textureKey(id, 'idle'),
            this.atlas ? roles.indexOf(id) : undefined,
          )
          .setOrigin(0.5, this.atlas ? 0.888 : 106 / 120)
          .setDisplaySize(this.atlas ? 148 : 114, this.atlas ? 148 : 120);
        this.actors.set(id, avatar);
      }
      const label = this.add
        .text(a.x, a.y + 27, a.label, {
          fontFamily: 'Segoe UI, sans-serif',
          fontStyle: 'bold',
          fontSize: '19px',
          color: a.color,
          backgroundColor: '#0d1421',
          padding: { x: 11, y: 4 },
          resolution: 2,
        })
        .setOrigin(0.5)
        .setDepth(5);
      this.add
        .zone(a.x, a.y - 34, Math.max(145, label.width), 154)
        .setInteractive({ useHandCursor: true })
        .on('pointerup', (p: Phaser.Input.Pointer) => {
          if (p.getDistance() < 6) this.pick(id);
        });
    }
    const crate = this.add.graphics();
    const icon = this.add
      .text(0, 0, '', {
        fontSize: '22px',
        fontFamily: 'Segoe UI',
        fontStyle: 'bold',
        color: '#101422',
        resolution: 2,
      })
      .setOrigin(0.5);
    this.cargo = this.add
      .container(0, 0, [crate, icon])
      .setSize(64, 54)
      .setVisible(false)
      .setDepth(12)
      .setInteractive({ useHandCursor: true })
      .on('pointerup', (p: Phaser.Input.Pointer) => {
        if (p.getDistance() < 6 && this.frame?.step) this.pick(this.frame.step.activeStation, true);
      });
    this.input.on('pointerdown', (p: Phaser.Input.Pointer) => {
      this.origin = [p.x, p.y];
    });
    this.input.on('pointerup', () => (this.origin = undefined));
    this.input.on('pointermove', (p: Phaser.Input.Pointer) => {
      if (!p.isDown || !this.origin) return;
      const cam = this.cameras.main;
      cam.panEffect.reset();
      cam.scrollX += (this.origin[0] - p.x) / cam.zoom;
      cam.scrollY += (this.origin[1] - p.y) / cam.zoom;
      this.origin = [p.x, p.y];
    });
    this.input.on('wheel', (_: unknown, __: unknown, ___: number, dy: number) =>
      this.zoom(dy < 0 ? 1.15 : 1 / 1.15),
    );
    this.scale.on('resize', this.fit, this);
    this.ready = true;
    this.wake();
    this.fit();
    if (this.frame) this.show(this.frame);
  }
  private pose(image: Phaser.GameObjects.Image, id: Role, pose: string, stride = 0) {
    if (!this.atlas) {
      image.setTexture(this.textureKey(id, pose, stride));
      return;
    }
    const row = stride
      ? stride > 0
        ? 1
        : 2
      : (({ idle: 0, work: 3, verify: 4, error: 5, wait: 6, success: 4 } as Record<string, number>)[pose] ??
        0);
    image.setFrame(roles.indexOf(id) + row * 6);
  }
  private textureKey(id: Role, pose: string, stride = 0) {
    const key = id + pose + stride;
    if (!this.textures.exists(key)) this.textures.addCanvas(key, bot(id, pose, stride));
    return key;
  }
  fit() {
    if (!this.ready) return;
    const cam = this.cameras.main;
    cam.resetFX();
    this.wake();
    this.minZoom = Math.min(cam.width / W, cam.height / H);
    cam
      .setBounds(-W * 0.65, -H * 0.65, W * 2.3, H * 2.3)
      .setZoom(this.minZoom)
      .centerOn(W / 2, H / 2);
  }
  zoom(mult: number) {
    this.wake();
    const cam = this.cameras.main;
    cam.zoomTo(
      Phaser.Math.Clamp(cam.zoom * mult, this.minZoom, Math.max(2, this.minZoom * 3)),
      this.frame?.reduced ? 0 : 190,
      'Sine.easeOut',
      true,
    );
  }
  focus(id?: Role) {
    if (!id) return;
    this.wake();
    const a = STATIONS[id],
      cam = this.cameras.main,
      d = this.frame?.reduced ? 0 : 310;
    cam.zoomTo(this.minZoom * 1.84, d, 'Sine.easeInOut', true);
    cam.pan(a.x, a.y - 30, d, 'Sine.easeInOut', true);
  }
  show(frame: Frame) {
    this.frame = frame;
    if (!this.ready) return;
    this.wake();
    this.tweens.killAll();
    this.effects.forEach((x) => x.destroy());
    this.effects = [];
    this.marker.clear();
    this.cargo.setVisible(false);
    this.extra.forEach((obj) => obj.destroy());
    this.extra = [];
    const { step: s, reduced, speed } = frame;
    for (const [id, bot] of this.actors) {
      const a = STATIONS[id];
      this.pose(bot, id, 'idle');
      bot
        .setPosition(a.x, a.y)
        .setDepth(2)
        .setTint(s && s.activeStation !== id ? 0xc2cbdb : 0xffffff);
    }
    if (!s) return;
    const a = STATIONS[s.activeStation],
      error = s.statusTone === 'error',
      success = s.statusTone === 'success';
    const color = error ? 0xff6776 : success ? 0x6aefb0 : parseInt(a.color.slice(1), 16);
    this.marker
      .fillStyle(color, 0.19)
      .fillEllipse(a.x, a.y - 15, 236, 108)
      .lineStyle(4, color)
      .strokeEllipse(a.x, a.y - 15, 226, 104);
    if (frame.follow) this.focus(s.activeStation);
    for (let i = 1; i < Math.min(frame.workers, 4); i++)
      this.extra.push(
        this.add
          .image(
            775 + (i - 1) * 55,
            366,
            this.atlas ? 'crew' : this.textureKey('executor', 'work'),
            this.atlas ? 20 : undefined,
          )
          .setDisplaySize(59, 62)
          .setDepth(7),
      );
    const path = route(s.fromStation, s.toStation);
    const [crate, icon] = this.cargo.list as [Phaser.GameObjects.Graphics, Phaser.GameObjects.Text];
    crate.clear().fillStyle(0x101521, 0.94).fillRoundedRect(-32, -24, 64, 52, 8).fillStyle(color);
    if (['verified_seal', 'rejected_folder'].includes(s.packageKind)) crate.fillCircle(0, 0, 22);
    else if (s.packageKind === 'plan_doc' || s.packageKind === 'evidence_file')
      crate.fillRoundedRect(-18, -21, 36, 42, 3);
    else if (s.eventType.includes('checkpoint'))
      crate.fillRoundedRect(-25, -17, 50, 34, 10).fillEllipse(0, -15, 50, 12);
    else crate.fillRoundedRect(-27, -17, 54, 36, 4).fillRect(-24, -21, 20, 6);

    icon.setText(
      s.eventType === 'task_initialized'
        ? '§'
        : s.eventType.includes('checkpoint')
          ? '▤'
          : {
              plan_doc: '≡',
              dataset_crate: '▥',
              untrusted_folder: '{ }',
              verified_seal: '✓',
              rejected_folder: '×',
              revised_blueprint: '↻',
              evidence_file: '▧',
              preserved_archive: '▣',
            }[s.packageKind],
    );
    const courier = this.actors.get(s.fromStation),
      worker = this.actors.get(s.activeStation);
    const pose = error
      ? 'error'
      : success
        ? 'success'
        : s.activeStation === 'verifier'
          ? 'verify'
          : s.eventType.includes('intervention')
            ? 'wait'
            : 'work';
    const [endX, endY] = path.at(-1)!;
    const finish = () => {
      if (courier) {
        const home = STATIONS[s.fromStation];
        courier.setPosition(home.x, home.y).setDepth(2);
        this.pose(courier, s.fromStation, 'idle');
      }
      if (worker) this.pose(worker, s.activeStation, pose);
      this.cargo.setVisible(true).setPosition(endX + 59, endY - 43);
    };
    if (reduced || frame.still) {
      finish();
      return;
    }
    const scanner = this.add.graphics().setDepth(10);
    this.effects.push(scanner);
    const activity = { t: 0 };
    this.tweens.add({
      targets: activity,
      t: 1,
      duration: 1200 / speed,
      onUpdate: () => {
        const t = activity.t;
        scanner
          .clear()
          .lineStyle(3, color, 1 - t)
          .strokeEllipse(a.x, a.y - 10, 130 + t * 126, 46 + t * 73);
        if (s.activeStation === 'verifier') {
          const y = a.y - 100 + t * 98;
          scanner
            .fillStyle(color, 0.25)
            .fillRect(a.x - 78, y - 5, 156, 10)
            .lineStyle(2, color, 0.96)
            .lineBetween(a.x - 78, y, a.x + 78, y);
        }
      },
      onComplete: () => scanner.clear(),
    });
    if (path.length === 1) {
      finish();
      if (worker)
        this.tweens.add({
          targets: worker,
          y: a.y - 8,
          duration: 135 / speed,
          yoyo: true,
          repeat: 1,
          ease: 'Sine.easeInOut',
        });
      return;
    }
    this.marker
      .lineStyle(4, color, 0.75)
      .beginPath()
      .moveTo(...path[0]);
    for (const p of path.slice(1)) this.marker.lineTo(...p);
    this.marker.strokePath();
    const curve = new Phaser.Curves.Path(...path[0]);
    for (const p of path.slice(1)) curve.lineTo(...p);
    const pos = { t: 0 };
    courier?.setDepth(9).clearTint();
    this.cargo.setPosition(path[0][0] + 31, path[0][1] - 37).setVisible(true);
    this.tweens.add({
      targets: pos,
      t: 1,
      duration: 1270 / speed,
      onUpdate: () => {
        const t = pos.t,
          progress = t < 0.58 ? t / 0.58 : (1 - t) / 0.42;
        const p = curve.getPoint(Phaser.Math.Clamp(progress, 0, 1));
        const offset = Math.min(1, progress * 4) * Math.sign(path[0][0] - endX || 1) * 57;
        if (courier) {
          courier.setPosition(p.x + offset, p.y - Math.abs(Math.sin(t * 15 * Math.PI)) * 5);
          this.pose(courier, s.fromStation, 'work', Math.floor(t * 15) % 2 ? 4 : -4);
        }
        if (t < 0.58) this.cargo.setPosition(p.x + offset + 31, p.y - 37);
        else {
          this.cargo.setPosition(endX + 59, endY - 43);
          if (courier !== worker) if (worker) this.pose(worker, s.activeStation, pose);
        }
      },
      onComplete: finish,
    });
  }
}
