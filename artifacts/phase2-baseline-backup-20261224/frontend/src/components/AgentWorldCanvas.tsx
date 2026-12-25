import React, { useEffect, useRef, useState } from 'react';
import { FastForward, Pause, Play, RotateCcw, SkipForward, Sparkles } from 'lucide-react';
import { createAgentWorldGame, AgentWorldScene } from '../game/AgentWorldScene';
import type { AnimationStep } from '../state/eventReducer';
import type { WorkstationId } from '../types';

interface Props {
  steps: AnimationStep[];
  preservedSubtasks: string[];
  backendStatus: string;
  isHistoricalReplay: boolean;
  onSelectStation: (station: WorkstationId) => void;
}

export const AgentWorldCanvas: React.FC<Props> = ({
  steps,
  preservedSubtasks,
  backendStatus,
  isHistoricalReplay,
  onSelectStation,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const sceneRef = useRef<AgentWorldScene | null>(null);
  const [paused, setPaused] = useState(false);
  const [speed, setSpeed] = useState(1.25);
  const [reducedMotion, setReducedMotion] = useState(false);
  const [renderedIdx, setRenderedIdx] = useState(-1);
  const [fps, setFps] = useState<number | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    const { game, scene } = createAgentWorldGame(containerRef.current, {
      onSelectStation,
      onStepRendered: (_step, idx) => setRenderedIdx(idx),
      onFpsSample: (sample) => setFps(sample),
    });
    sceneRef.current = scene;
    return () => {
      sceneRef.current = null;
      game.destroy(true);
    };
  }, [onSelectStation]);

  useEffect(() => {
    sceneRef.current?.setPlaybackOptions({ paused, speed, reducedMotion });
  }, [paused, speed, reducedMotion]);

  useEffect(() => {
    sceneRef.current?.syncAnimationSteps(steps, preservedSubtasks);
    if (steps.length === 0) setRenderedIdx(-1);
  }, [steps, preservedSubtasks]);

  const playbackDone = steps.length > 0 && renderedIdx >= steps.length - 1;

  return (
    <div className="flex flex-col rounded-xl border border-[#293548] bg-[#111827] overflow-hidden shadow-lg">
      {/* Agent World Control Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 border-b border-[#293548] bg-[#172033]">
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-[#38BDF8]" />
          <span className="text-xs font-semibold tracking-wider uppercase text-slate-200">
            Agent World Laboratory
          </span>
          {isHistoricalReplay && (
            <span className="px-2 py-0.5 text-[10px] font-mono font-semibold rounded bg-violet-500/20 text-violet-300 border border-violet-500/40">
              HISTORICAL REPLAY
            </span>
          )}
          <span className="text-[11px] font-mono text-slate-400">
            Playback: {Math.max(0, renderedIdx + 1)}/{steps.length}
            {!playbackDone && backendStatus !== 'running' && backendStatus !== 'queued' && steps.length > 0
              ? ` (Backend: ${backendStatus.toUpperCase()})`
              : ''}
          </span>
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setPaused((p) => !p)}
            title={paused ? 'Resume visual playback' : 'Pause visual playback (does not pause backend)'}
            className="inline-flex items-center gap-1 px-2 py-1 text-xs rounded bg-[#0B1020] hover:bg-slate-800 border border-[#293548] text-slate-200"
          >
            {paused ? <Play className="w-3.5 h-3.5 text-emerald-400" /> : <Pause className="w-3.5 h-3.5 text-amber-400" />}
            <span>{paused ? 'Play' : 'Pause'}</span>
          </button>

          <button
            type="button"
            onClick={() => sceneRef.current?.stepForward()}
            title="Step forward one event"
            className="px-2 py-1 text-xs rounded bg-[#0B1020] hover:bg-slate-800 border border-[#293548] text-slate-300"
          >
            Step
          </button>

          <button
            type="button"
            onClick={() => {
              setRenderedIdx(-1);
              setPaused(false);
              sceneRef.current?.restartPlayback();
            }}
            title="Replay animation from event #1"
            className="p-1.5 rounded bg-[#0B1020] hover:bg-slate-800 border border-[#293548] text-slate-300"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>

          <button
            type="button"
            onClick={() => sceneRef.current?.skipToLatest()}
            title="Skip visual queue to latest authoritative event"
            className="p-1.5 rounded bg-[#0B1020] hover:bg-slate-800 border border-[#293548] text-slate-300"
          >
            <SkipForward className="w-3.5 h-3.5" />
          </button>

          <div className="flex items-center gap-1 pl-1 text-[11px] font-mono text-slate-400">
            <FastForward className="w-3.5 h-3.5 text-sky-400" />
            {[0.75, 1.25, 2.5, 4].map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setSpeed(s)}
                className={`px-1.5 py-0.5 rounded border text-[10px] ${
                  speed === s
                    ? 'bg-sky-500/20 border-sky-400 text-sky-300'
                    : 'bg-[#0B1020] border-[#293548] text-slate-400 hover:text-slate-200'
                }`}
              >
                {s}x
              </button>
            ))}
          </div>

          <label className="ml-1 inline-flex items-center gap-1 text-[11px] text-slate-400 cursor-pointer">
            <input
              type="checkbox"
              checked={reducedMotion}
              onChange={(e) => setReducedMotion(e.target.checked)}
              className="rounded border-slate-600 bg-[#0B1020]"
            />
            Reduced motion
          </label>

          {fps !== null && (
            <span className="ml-1 text-[10px] font-mono text-slate-500">{fps} FPS</span>
          )}
        </div>
      </div>

      {/* Phaser 2D Pixel-Art Viewport */}
      <div
        ref={containerRef}
        className="w-full aspect-[960/560] bg-[#0B1020] max-h-[540px]"
        data-testid="agent-world-canvas"
      />

      {/* Compact Legend */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-1.5 bg-[#0B1020] border-t border-[#293548] text-[11px] text-slate-400">
        <div className="flex flex-wrap items-center gap-3">
          <span><span className="inline-block w-2.5 h-2.5 rounded-sm bg-[#2563EB] mr-1" />Plan Doc</span>
          <span><span className="inline-block w-2.5 h-2.5 rounded-sm bg-[#D97706] mr-1" />Untrusted Output</span>
          <span><span className="inline-block w-2.5 h-2.5 rounded-sm bg-[#059669] mr-1" />Verified Sealed</span>
          <span><span className="inline-block w-2.5 h-2.5 rounded-sm bg-[#DC2626] mr-1" />Rejected</span>
          <span><span className="inline-block w-2.5 h-2.5 rounded-sm bg-[#7C3AED] mr-1" />Revised Blueprint (Replan)</span>
        </div>
        <span className="font-mono text-[10px] text-slate-500">
          Click any workstation to inspect authoritative backend evidence
        </span>
      </div>
    </div>
  );
};
