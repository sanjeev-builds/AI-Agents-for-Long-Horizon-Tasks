import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { STATIONS, roles, route } from '../game/stations';
import type { AnimationStep } from '../state/eventReducer';
import type { WorkstationId } from '../types';

type Props = {
  step?: AnimationStep;
  animate: boolean;
  track: boolean;
  speed: number;
  choose: (id: WorkstationId) => void;
};
function release(group: THREE.Object3D) {
  group.traverse((child) => {
    if (child instanceof THREE.Mesh) {
      child.geometry.dispose();
      for (const m of [child.material].flat()) m.dispose();
    }
  });
}
const point = ([x, y]: number[], height = 0.25) => new THREE.Vector3((x - 600) / 100, height, (y - 385) / 55);
function station(id: WorkstationId) {
  const a = STATIONS[id];
  return point([a.x, a.y]);
}
export default function OrbitLab(props: Props) {
  const host = useRef<HTMLDivElement>(null);
  const latest = useRef(props);
  const [status, set] = useState('Loading 3D environment…');
  const sync = useRef<() => void>(),
    reset = useRef<() => void>();
  useEffect(() => {
    latest.current = props;
    sync.current?.();
  }, [props.step, props.animate, props.track, props.speed, props.choose]);
  useEffect(() => {
    const el = host.current!;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: 'low-power' });
    } catch {
      set('WebGL 2 is unavailable. Switch to Lab for 2.5D playback.');
      return;
    }
    el.appendChild(renderer.domElement);
    const scene = new THREE.Scene(),
      camera = new THREE.PerspectiveCamera(39, 1, 0.1, 100);
    const sun = new THREE.DirectionalLight(0xffede0, 2.55);
    sun.position.set(-3, 9, 5);
    scene.add(sun, new THREE.HemisphereLight(0xdbeeff, 0x7890ad, 2.3));
    const orbit = new OrbitControls(camera, renderer.domElement);
    orbit.maxPolarAngle = Math.PI * 0.49;
    orbit.maxDistance = 32;
    orbit.minDistance = 3;
    const draw = () => renderer.render(scene, camera);
    orbit.addEventListener('change', draw);
    const home = () => {
      camera.position.set(5, 10, 13).setLength(Math.max(15.5, 17 / camera.aspect));
      orbit.target.set(0, 0.35, 1.05);
      orbit.update();
      draw();
    };
    reset.current = home;
    let scale = Math.min(window.devicePixelRatio, 1.6);
    const resize = () => {
      if (!el.clientHeight || !el.clientWidth) return;
      camera.aspect = el.clientWidth / el.clientHeight;
      camera.updateProjectionMatrix();
      renderer.setPixelRatio(scale);
      renderer.setSize(el.clientWidth, el.clientHeight);
      home();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(el);
    resize();
    const ring = new THREE.Mesh(new THREE.TorusGeometry(0.71, 0.033, 8, 48), new THREE.MeshBasicMaterial());
    ring.rotation.x = Math.PI / 2;
    const packet = new THREE.Mesh(
      new THREE.BoxGeometry(0.31, 0.31, 0.31),
      new THREE.MeshStandardMaterial({ emissiveIntensity: 0.58 }),
    );
    scene.add(ring, packet);
    ring.visible = packet.visible = false;
    const ray = new THREE.Raycaster();
    let origin = [0, 0];
    const start = (e: PointerEvent) => {
      origin = [e.clientX, e.clientY];
    };
    const end = (e: PointerEvent) => {
      if (Math.hypot(e.clientX - origin[0], e.clientY - origin[1]) > 6) return;
      const r = el.getBoundingClientRect();
      ray.setFromCamera(
        new THREE.Vector2(((e.clientX - r.left) * 2) / r.width - 1, 1 - ((e.clientY - r.top) * 2) / r.height),
        camera,
      );
      const hit = ray.intersectObjects(scene.children)[0];
      if (!hit) return;
      const id = roles.find((id) => {
        const p = station(id);
        return Math.hypot(p.x - hit.point.x, p.z - hit.point.z) < 1.44;
      });
      if (id) latest.current.choose(id);
    };
    el.addEventListener('pointerdown', start);
    el.addEventListener('pointerup', end);
    let disposed = false,
      raf = 0;
    const origins = new Map<THREE.Object3D, THREE.Vector3>();
    const loader = new GLTFLoader();
    loader.load(
      '/lab/studio.glb',
      (model) => {
        if (disposed) {
          release(model.scene);
          return;
        }
        scene.add(model.scene);
        for (const id of roles) {
          const mesh = model.scene.getObjectByName(id);
          if (mesh) origins.set(mesh, mesh.position.clone());
        }
        set('');
        sync.current = () => {
          cancelAnimationFrame(raf);
          for (const [actor, pos] of origins) actor.position.copy(pos);
          const { step: s, animate, track, speed } = latest.current;
          ring.visible = packet.visible = !!s;
          if (!s) {
            draw();
            return;
          }
          const c = s.statusTone === 'error' ? '#ff404c' : STATIONS[s.activeStation].color;
          const target = station(s.activeStation);
          ring.position.copy(target);
          ring.material.color.set(c);
          packet.material.color.set(c);
          packet.material.emissive.set(c);
          const courier = model.scene.getObjectByName(s.fromStation);
          const path = route(s.fromStation, s.toStation).map((p) => point(p, 0.81));
          const dest = path
            .at(-1)!
            .clone()
            .add(new THREE.Vector3(0.52, 0.03, 0.35));
          packet.position.copy(dest);
          if (track) {
            camera.position.sub(orbit.target).setLength(7).add(target);
            orbit.target.copy(target);
            orbit.update();
          }
          if (!animate || path.length < 2) {
            draw();
            return;
          }
          const curve = new THREE.CurvePath<THREE.Vector3>();
          path.slice(1).forEach((p, i) => curve.add(new THREE.LineCurve3(path[i], p)));
          let last = performance.now(),
            begin = last,
            slow = 0;
          function tick(time: number) {
            const t = Math.min(1, Math.max(0, ((time - begin) * speed) / 1270));
            if (time - last > 47 && ++slow === 5 && scale > 1) {
              scale = 1;
              renderer.setPixelRatio(1);
            }
            last = time;
            const u = t < 0.58 ? t / 0.58 : (1 - t) / 0.42;
            const p = curve.getPoint(u);
            if (t < 0.58) packet.position.copy(p).add(new THREE.Vector3(0.3, 0, 0.32));
            else packet.position.copy(dest);
            if (courier)
              courier.position
                .copy(origins.get(courier)!)
                .add(p)
                .sub(path[0])
                .add(new THREE.Vector3(0.55 * u, 0.06 * Math.abs(Math.sin(t * 14 * Math.PI)), 0));
            draw();
            if (t < 1) raf = requestAnimationFrame(tick);
          }
          raf = requestAnimationFrame(tick);
        };
        sync.current();
      },
      undefined,
      () => {
        if (!disposed) set('Model unavailable. Switch to Lab to keep exploring.');
      },
    );
    return () => {
      disposed = true;
      sync.current = undefined;
      cancelAnimationFrame(raf);
      observer.disconnect();
      el.removeEventListener('pointerdown', start);
      el.removeEventListener('pointerup', end);
      orbit.dispose();
      release(scene);
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, []);
  return (
    <>
      <div
        className="orbitModel"
        ref={host}
        role="img"
        aria-label="3D laboratory. Drag to orbit, wheel to zoom, select a robot to inspect."
      />
      {status && <div className="orbitLoading">{status}</div>}
      <button className="btn orbitReset" onClick={() => reset.current?.()}>
        Reset orbit
      </button>
    </>
  );
}
