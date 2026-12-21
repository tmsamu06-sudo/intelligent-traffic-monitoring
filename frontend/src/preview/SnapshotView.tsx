import { CountChart } from '../charts/CountChart'
import grid from '../layout/Workspace.module.css'
import { useEffect } from 'react'
import { Player } from '../player/Player'
import { usePreview } from './usePreview'
import type { Layers, Summary, VideoItem } from '../data/contracts'
import s from '../App.module.css'

type Track = { frame: number; id: number | null; box: number[]; label: string; score: number }
export interface Snapshot {
  id: string
  image: string
  width: number
  height: number
  fps: number
  counts: number[]
  tracks: Track[]
  summary: Summary
}

const controls = { boxes: 'Bounding boxes', labels: 'ID labels', trails: 'Trails' }

export function SnapshotView({ item, clip, layers, onToggle, revision, isCurrent, onFinished }: {
  item: VideoItem; clip?: Snapshot; layers: Layers; onToggle: (key: keyof Layers) => void
  revision: number; isCurrent: () => boolean; onFinished: (value: { revision: number; runId: string } | null) => void
}) {
  const autoStart = revision > 0
  const { stream, start, playback } = usePreview(item.source_id, autoStart, isCurrent)
  const { shown, history } = playback
  const snapshot = !autoStart && stream.status === 'idle' ? clip : undefined
  const complete = stream.status === 'completed' && shown?.frame_index === stream.run?.total_frames
  useEffect(() => {
    const runId = snapshot?.id ?? (complete ? stream.run?.run_id : undefined)
    if (isCurrent()) onFinished(runId ? { revision, runId } : null)
  }, [snapshot, complete, revision, stream.run?.run_id, isCurrent, onFinished])

  const index = shown?.frame_index ?? (snapshot ? 30 : 0)
  const points = shown ? history.map(p => ({ ...p, gt_count: null }))
    : snapshot?.counts.slice(0,30).map((tracked_count, i) => ({
      frame_index: i+1, tracked_count, timestamp_s: i/snapshot.fps, gt_count: null,
    })) ?? []
  const count = shown?.tracked_count ?? snapshot?.tracks.filter(track => track.frame === index).length ?? 0
  return <div className={grid.workspace}>
    <Player item={item} snapshot={snapshot} stream={stream} playback={playback}
      layers={layers} start={start} stop={stream.stop}/>
    <aside className={s.panel}>
      <h1>{item.source_id}</h1>
      <p>{stream.run?.model_name ?? 'YOLO11'} + {stream.run?.tracker_name ?? 'ByteTrack'}</p>
      <div className={s.count}><strong>{String(count).padStart(2, '0')}</strong>Active tracks</div>
      <CountChart mode="live" points={points}/>
      <div className={s.row}>Frame <span>{index} / {stream.run?.total_frames ?? item.total_frames}</span></div>
      <div className={s.row}>Source FPS <span>{stream.run?.fps ?? item.fps}</span></div>
      {(Object.keys(controls) as (keyof Layers)[]).map(key =>
        <button className={s.row} type="button" key={key} role="switch" aria-checked={layers[key]} onClick={() => onToggle(key)}>
          {controls[key]}<i/>
        </button>)}
    </aside>
  </div>
}
