import type { Frame, Run, RunEvent } from './contracts'

export interface RunClient {
  startRun(sourceId: string, signal: AbortSignal): Promise<Run>
  subscribe(runId: string, onEvent: (event: RunEvent) => void): () => void
  stopRun(runId: string): Promise<void>
}

export type RunState = {
  run: Run | null
  status: 'idle' | 'starting' | 'running' | 'completed' | 'stopped' | 'failed'
  frames: ReadonlyMap<number, Frame>
  error: string | null
}

export const initialRun: RunState = {
  run: null, status: 'idle', frames: new Map(), error: null,
}

export function receive(state: RunState, event: RunEvent): RunState {
  const { run, frames } = state
  if (!run || run.run_id !== event.run_id || state.status !== 'running') return state

  if (event.type === 'end') {
    if (event.partial !== (event.status !== 'completed') ||
        (event.status === 'completed' && frames.size !== run.total_frames)) {
      return { ...state, status: 'failed', error: 'Incomplete or inconsistent run.' }
    }
    return { ...state, status: event.status, error: event.error }
  }

  const i = event.frame_index
  if (event.source_id !== run.source_id || frames.has(i) ||
      !Number.isInteger(i) || i < 1 || i > run.total_frames) return state

  return { ...state, frames: new Map(frames).set(i, event) }
}
