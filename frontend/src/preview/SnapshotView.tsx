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

export function duration(clip: Snapshot) {
  const seconds = Math.round(clip.counts.length / clip.fps)
  return [Math.floor(seconds / 60), seconds % 60].map(x => String(x).padStart(2, '0')).join(':')
}

function Chart({ counts }: { counts: number[] }) {
  const max = Math.max(1, ...counts)
  const points = counts.map((count, i) =>
    `${i * 360 / Math.max(1, counts.length - 1)},${110 - 105 * count / max}`).join(' ')
  return <svg className={s.plot} viewBox="0 0 360 110" preserveAspectRatio="none"
    role="img" aria-label={`Tracks by frame, peak ${max}`}>
    <polygon points={`0,110 ${points} 360,110`} fill="#2458f51b"/>
    <polyline points={points} fill="none" stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke"/>
  </svg>
}

const controls = { boxes: 'Bounding boxes', labels: 'ID labels', trails: 'Trails' }

export function SnapshotView({ item, clip, layers, onToggle, revision, isCurrent, onFinished }: {
  item: VideoItem; clip?: Snapshot; layers: Layers; onToggle: (key: keyof Layers) => void
  revision: number; isCurrent: () => boolean; onFinished: (value: number | null) => void
}) {
  const autoStart = revision > 0
  const { stream, start, playback } = usePreview(item.source_id, autoStart, isCurrent)
  const { shown, history } = playback
  const snapshot = !autoStart && stream.status === 'idle' ? clip : undefined
  const complete = stream.status === 'completed' && shown?.frame_index === stream.run?.total_frames
  useEffect(() => {
    if (isCurrent()) onFinished(snapshot || complete ? revision : null)
  }, [snapshot, complete, revision, isCurrent, onFinished])

  const index = shown?.frame_index ?? (snapshot ? 30 : 0)
  const timestamp = shown?.timestamp_s ?? (snapshot ? 29 / snapshot.fps : 0)
  const counts = shown ? history.map(point => point.tracked_count) : snapshot?.counts.slice(0,30) ?? []
  const count = shown?.tracked_count ?? snapshot?.tracks.filter(track => track.frame === index).length ?? 0
  return <div className={s.workspace}>
    <Player item={item} snapshot={snapshot} stream={stream} playback={playback}
      layers={layers} start={start} stop={stream.stop}/>
    <aside className={s.panel}>
      <h1>{item.source_id}</h1>
      <p>YOLO11n + ByteTrack · V0</p>
      <div className={s.count}><strong>{String(count).padStart(2, '0')}</strong>Active tracks</div>
      <Chart counts={counts}/>
      <div className={s.times}><span>0.00 s</span><span>{timestamp.toFixed(2)} s</span></div>
      <div className={s.row}>Frame <span>{index} / {stream.run?.total_frames ?? item.total_frames}</span></div>
      <div className={s.row}>Source FPS <span>{stream.run?.fps ?? item.fps}</span></div>
      {(Object.keys(controls) as (keyof Layers)[]).map(key =>
        <button className={s.row} type="button" key={key} role="switch" aria-checked={layers[key]} onClick={() => onToggle(key)}>
          {controls[key]}<i/>
        </button>)}
    </aside>
  </div>
}

export function RunSummary({clip}: {clip: Snapshot}) {
  const summary = clip.summary
  return <div className={s.summary}>
    <div>
      <h3>Tracked objects per frame</h3>
      <Chart counts={clip.counts}/>
      <div className={s.times}><span>00:00</span><span>{duration(clip)}</span></div>
    </div>
    <div>
      <h3>Run summary</h3>
      <div className={s.row}>Distinct track IDs <b>{summary.distinct_track_ids}</b></div>
      <div className={s.row}>Peak active tracks <b>{summary.max_simultaneous_tracks}</b></div>
      <div className={s.row}>Tracked boxes <b>{summary.tracked_observations.toLocaleString('en-US')}</b></div>
      <div className={s.row}>Mean frame time <b>{summary.average_processing_ms == null ? '—' : summary.average_processing_ms.toFixed(1)+' ms'}</b></div>
    </div>
  </div>
}
