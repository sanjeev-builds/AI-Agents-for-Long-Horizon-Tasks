import { lazy, Suspense, useCallback } from 'react';
import { Box, List, Waypoints } from 'lucide-react';
import { buildTrace, type Checkpoint } from '../state/evidence';
import { Timeline, StationEvidence, Guide, EventList } from './Trace';
const OrbitLab = lazy(() => import('./OrbitLab'));
const empty: Checkpoint[] = [];
import {
  Focus,
  LocateFixed,
  PanelRightOpen,
  Pause,
  Play,
  Radio,
  RotateCcw,
  Scan,
  StepBack,
  StepForward,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import Phaser from 'phaser';
import { useEffect, useMemo, useRef, useState } from 'react';
import { AgentWorldScene } from '../game/AgentWorldScene';
import { STATIONS } from '../game/stations';
import { indexPlayback } from '../state/playback';
import type { LogEntryEvent, WorkstationId } from '../types';
import { Full, human, Raw, Status } from './common';
type Props = {
  initial?: number;
  present: boolean;
  setPresent: (v: boolean) => void;
  checkpoints?: Checkpoint[];
  runId: string;
  events: LogEntryEvent[];
  status?: string;
  connected: boolean;
  reduced: boolean;
  onSelectStation: (id: WorkstationId) => void;
  onRecovery: () => void;
  onNew: () => void;
};
export default function AgentWorldCanvas({
  initial,
  present,
  setPresent,
  checkpoints = empty,
  runId,
  events,
  status,
  connected,
  reduced,
  onSelectStation,
  onRecovery,
  onNew,
}: Props) {
  const live = status === 'running' || status === 'queued';
  const [cursor, setCursor] = useState<number | null>(initial ?? (live ? null : 1));
  const [speed, setSpeed] = useState(1);
  const [playing, play] = useState(false);
  const [track, follow] = useState(false);
  const [selected, select] = useState<WorkstationId>('orchestrator');
  const [inspect, open] = useState(false);
  const [pinned, pin] = useState(false);
  const [system, setSystem] = useState(matchMedia('(prefers-reduced-motion:reduce)').matches);
  const [orbit, tour] = useState(false),
    [log, list] = useState(false);
  // Only newly arriving frames are queued. Attaching to an existing run starts at the head.
  const [head, advance] = useState<number | null>(null);
  const count = Math.min(cursor ?? head ?? events.length, events.length);
  const backlog = cursor === null && count < events.length;
  const delay = backlog ? Math.max(225, 1480 / Math.min(6, events.length - count) / speed) : 1620 / speed;
  useEffect(() => {
    if (cursor !== null) return;
    if (head === null && events.length) {
      advance(events.length);
      return;
    }
    if (!backlog) return;
    const timer = window.setTimeout(() => advance(count + 1), delay);
    return () => clearTimeout(timer);
  }, [cursor, head, backlog, count, delay]);
  const trace = useMemo(() => buildTrace(events, checkpoints), [events, checkpoints]);
  const cache = useRef<ReturnType<typeof indexPlayback>>();
  const project = useMemo(() => indexPlayback(events, cache.current), [events]);
  useEffect(() => {
    cache.current = project;
  }, [project]);
  const { state, tasks, batch, file } = useMemo(() => project(count), [project, count]);
  const step = state.animationSteps.at(-1),
    event = state.events.at(-1);
  const inspected = pinned ? selected : state.activeStation;
  const viewport = useRef<HTMLDivElement>(null),
    container = useRef<HTMLDivElement>(null),
    scene = useRef<AgentWorldScene>();
  const position = useRef(count);
  position.current = count;
  const choose = (id: WorkstationId) => {
    select(id);
    onSelectStation(id);
  };
  const pickAgent = useCallback(
    (id: WorkstationId) => {
      pin(true);
      select(id);
      onSelectStation(id);
      list(false);
      open(true);
    },
    [onSelectStation],
  );
  useEffect(() => {
    if (present) {
      follow(false);
      scene.current?.fit();
      open(false);
      list(false);
    } else {
      follow(false);
      scene.current?.fit();
    }
  }, [present]);
  useEffect(() => {
    const host = viewport.current!,
      s = new AgentWorldScene();
    const stopScroll = (e: WheelEvent) => e.preventDefault();
    host.addEventListener('wheel', stopScroll, { passive: false });
    const media = matchMedia('(prefers-reduced-motion:reduce)');
    const motion = () => setSystem(media.matches);
    media.addEventListener('change', motion);
    scene.current = s;
    s.pick = (id, artifact) => {
      pickAgent(id);
      if (artifact) {
        play(false);
        setCursor(position.current);
      }
    };
    const game = new Phaser.Game({
      type: Phaser.CANVAS,
      parent: host,
      width: host.clientWidth,
      height: host.clientHeight,
      transparent: true,
      scene: s,
      banner: false,
      audio: { noAudio: true },
      fps: { target: 45, forceSetTimeOut: true },
      input: { keyboard: false },
    });
    const wake = () => s.wake();
    host.addEventListener('pointerdown', wake);
    host.addEventListener('pointermove', wake);
    host.addEventListener('wheel', wake);
    const observer = new ResizeObserver(() => {
      if (game.isBooted && host.clientWidth) {
        wake();
        game.scale.resize(host.clientWidth, host.clientHeight);
      }
    });
    observer.observe(host);
    return () => {
      observer.disconnect();
      host.removeEventListener('wheel', stopScroll);
      host.removeEventListener('pointerdown', wake);
      host.removeEventListener('pointermove', wake);
      host.removeEventListener('wheel', wake);
      s.wake();
      media.removeEventListener('change', motion);
      game.destroy(true);
      game.canvas?.remove();
      scene.current = undefined;
    };
  }, []);
  useEffect(() => {
    scene.current?.show({
      step,
      speed: backlog ? Math.max(speed, 1340 / delay) : speed,
      reduced: system || reduced,
      still: orbit || (!playing && cursor !== null),
      follow: track,
      workers: batch.length,
    });
  }, [event, speed, system, reduced, track, batch.length, playing, cursor === null, orbit]);
  useEffect(() => {
    if (!playing) return;
    if (count >= events.length) {
      play(false);
      return;
    }
    const timer = setTimeout(() => setCursor(count + 1), 1620 / speed);
    return () => clearTimeout(timer);
  }, [count, speed, playing, count >= events.length]);
  function seek(n: number) {
    play(false);
    setCursor(n);
  }
  function toggle() {
    if (!count) return;
    if (playing || (cursor === null && (live || backlog))) {
      seek(count);
      return;
    }
    setCursor(count === events.length ? 1 : count);
    play(true);
  }
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (
        !events.length ||
        e.metaKey ||
        e.ctrlKey ||
        e.altKey ||
        document.querySelector('dialog[open],.drawer') ||
        (e.target as HTMLElement).closest('input,select,textarea,[contenteditable=true]')
      )
        return;
      if (e.key === 'ArrowLeft') seek(Math.max(1, count - 1));
      else if (e.key === 'ArrowRight') seek(Math.min(events.length, count + 1));
      else if (e.code === 'Space' && !(e.target as HTMLElement).closest('button')) toggle();
      else if (e.key === 'Home') seek(1);
      else if (e.key === 'End') seek(events.length);
      else if (e.key === 'Escape' && !document.fullscreenElement) {
        open(false);
        list(false);
      } else return;
      e.preventDefault();
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  });
  const context = { trace, events, count, seek };
  return (
    <div className={'lab studio ' + (present ? 'projector' : '')} ref={container}>
      <div className="studioBar">
        <div className="switcher" aria-label="Workspace mode" role="group">
          <button
            aria-pressed={!present && !inspect && !log}
            onClick={() => {
              setPresent(false);
              open(false);
              list(false);
            }}
          >
            Operate
          </button>
          <button
            aria-pressed={inspect || log}
            onClick={() => {
              setPresent(false);
              list(false);
              pin(false);
              open(true);
            }}
          >
            Investigate
          </button>
          <button
            aria-pressed={present && !inspect && !log}
            onClick={() => {
              setPresent(true);
              open(false);
              list(false);
            }}
          >
            Present
          </button>
        </div>
        <div className="line">
          <button
            title={orbit ? 'Switch to Phaser laboratory' : 'Explore in 3D'}
            className="btn"
            aria-pressed={orbit}
            onClick={() => tour(!orbit)}
          >
            {orbit ? <Waypoints /> : <Box />}
            {orbit ? 'Lab' : '3D'}
          </button>
          <button
            className="btn"
            title="Event history"
            aria-pressed={log}
            onClick={() => {
              list(!log);
              open(false);
            }}
          >
            <List />
          </button>
          <Full target={container} />
        </div>
      </div>
      <div className={inspect || log ? 'stage inspecting' : 'stage'}>
        <div
          className="viewport"
          style={{ visibility: orbit ? 'hidden' : 'visible' }}
          ref={viewport}
          role="img"
          aria-label="Agent laboratory. Use Inspect to select a workstation or read event details."
        />
        {orbit && (
          <Suspense fallback={<span>Preparing model…</span>}>
            <OrbitLab
              step={step}
              animate={!system && !reduced && (playing || cursor === null)}
              speed={backlog ? Math.max(speed, 1340 / delay) : speed}
              track={track}
              choose={pickAgent}
            />
          </Suspense>
        )}
        <div className="stageState">
          <span className="kicker">
            {cursor == null && live
              ? connected
                ? 'Live stream'
                : 'Latest snapshot'
              : !status
                ? 'Standby'
                : cursor === null
                  ? 'Latest event'
                  : playing
                    ? 'Playing'
                    : 'Replay'}
          </span>
          {backlog && <small>{events.length - count} queued</small>}
          {status && (
            <small>
              {live ? 'Backend' : 'Recorded'} · {human(status)}
            </small>
          )}
        </div>
        {!orbit && (
          <div className="camera">
            <button className="btn" title="Zoom in" onClick={() => scene.current?.zoom(1.25)}>
              <ZoomIn />
            </button>
            <button className="btn" title="Zoom out" onClick={() => scene.current?.zoom(0.8)}>
              <ZoomOut />
            </button>
            <button
              className="btn"
              title="Reset and fit scene"
              onClick={() => {
                follow(false);
                scene.current?.fit();
              }}
            >
              <Scan />
            </button>
            <button
              className="btn"
              title="Focus current operation"
              onClick={() => scene.current?.focus(step?.activeStation)}
            >
              <LocateFixed />
            </button>
            <button
              className="btn"
              title="Track activity"
              aria-pressed={track}
              onClick={() => follow(!track)}
            >
              <Focus />
            </button>
          </div>
        )}
        {log && (
          <div className="eventInfo stack">
            <div className="row">
              <h2>Event history</h2>
              <button className="btn" title="Close" onClick={() => list(false)}>
                <X />
              </button>
            </div>
            <EventList {...context} />
          </div>
        )}
        {inspect && (
          <div className="eventInfo stack">
            <div className="row">
              <select
                aria-label="Select agent"
                className="field"
                value={inspected}
                onChange={(e) => {
                  pin(true);
                  choose(e.target.value as WorkstationId);
                }}
              >
                {Object.entries(STATIONS).map(([k, v]) => (
                  <option key={k} value={k}>
                    {v.label}
                  </option>
                ))}
              </select>
              <button
                title="Focus selected agent"
                className="btn"
                onClick={() => scene.current?.focus(inspected)}
              >
                <Focus />
              </button>
              <button title="Close" className="btn" onClick={() => open(false)}>
                <X />
              </button>
            </div>
            <p>{STATIONS[inspected].responsibility}</p>
            {pinned && (
              <button className="link" onClick={() => pin(false)}>
                Follow current agent
              </button>
            )}
            <StationEvidence {...context} id={inspected} />
            {event && step && (
              <>
                <div className="kicker">
                  Event {count} · {STATIONS[step.activeStation].label} · {human(state.terminalStatus)}
                </div>
                <b>{step.caption}</b>
                {file && <Raw label={String(file.payload.path)} value={file} />}
                <Raw label={step.packageLabel || 'Event metadata'} value={event} />
                {Array.from(tasks, ([k, t]) => (
                  <div key={k} className="row">
                    <span>
                      {t.title}
                      {!!t.attempt && <small>Attempt {t.attempt}</small>}
                    </span>
                    <Status value={t.status} />
                  </div>
                ))}
                {state.planVersion > 0 && (
                  <small>
                    Plan v{state.planVersion} · {state.retryCount} retries · {state.replanCount} replans
                  </small>
                )}
              </>
            )}
          </div>
        )}
      </div>
      {present && <Guide {...context} />}
      <div className="transport">
        <div className="row">
          <div className="line">
            <strong style={{ color: step ? STATIONS[step.activeStation].color : undefined }}>
              {step ? STATIONS[step.activeStation].label : 'Laboratory ready'}
            </strong>
            <span className={step?.statusTone === 'error' ? 'bad' : ''}>
              {step
                ? human(step.eventType) +
                  (event?.payload.passed === false
                    ? ' · Failed'
                    : event?.payload.passed === true
                      ? ' · Passed'
                      : '') +
                  (event?.subtask_id ? ' · ' + human(event.subtask_id) : '')
                : status
                  ? 'No recorded events'
                  : 'Select a workflow to replay'}
            </span>
          </div>
          <div className="line">
            <button className="btn" onClick={status ? onRecovery : onNew}>
              {status ? 'Recovery' : 'New Workflow'}
            </button>
            <button
              className="btn"
              aria-pressed={inspect}
              onClick={() => {
                list(false);
                pin(false);
                choose(state.activeStation);
                open(!inspect);
              }}
            >
              <PanelRightOpen />
              Inspect
            </button>
          </div>
        </div>
        {events.length > 0 && (
          <div className="line timelineControls">
            <button
              className="btn flat"
              disabled={count <= 1}
              title="Previous event"
              onClick={() => seek(count - 1)}
            >
              <StepBack />
            </button>
            <button
              className="btn primary"
              title={
                playing || (cursor === null && (live || backlog)) ? 'Pause visualization' : 'Play events'
              }
              onClick={toggle}
            >
              {playing || (cursor === null && (live || backlog)) ? (
                <Pause />
              ) : count === events.length ? (
                <RotateCcw />
              ) : (
                <Play />
              )}
            </button>
            <button
              className="btn flat"
              title="Next event"
              disabled={count >= events.length}
              onClick={() => seek(count + 1)}
            >
              <StepForward />
            </button>
            <span>
              Event {count} / {events.length}
            </span>
            <Timeline {...context} runId={runId} />
            <select
              aria-label="Playback speed"
              className="field"
              value={speed}
              onChange={(e) => setSpeed(+e.target.value)}
            >
              {[0.25, 0.5, 1, 1.5, 2, 4, 8].map((n) => (
                <option value={n} key={n}>
                  {n}×
                </option>
              ))}
            </select>
            {(live || backlog) && (
              <button
                className="btn"
                aria-pressed={cursor === null}
                onClick={() => {
                  play(false);
                  advance(events.length);
                  setCursor(null);
                }}
              >
                <Radio />
                {live ? 'Follow live' : 'Latest event'}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
