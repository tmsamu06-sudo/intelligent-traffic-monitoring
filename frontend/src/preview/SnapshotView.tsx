import { useEffect } from 'react'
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
const colors = ['#49eab1', '#fd75ce', '#53cafa', '#517aff', '#fbe43a', '#cd95ff', '#ff935d']

export function SnapshotView({ item, clip, layers, onToggle, revision, isCurrent, onFinished }: {
  item: VideoItem; clip?: Snapshot; layers: Layers; onToggle: (key: keyof Layers) => void
  revision: number; isCurrent: () => boolean; onFinished: (value: number | null) => void
}) {
  const autoStart = revision > 0
  const { stream, start, paused, togglePause, shown, error } = usePreview(item.source_id, autoStart, isCurrent)
  const snapshot = !autoStart && stream.status === 'idle' ? clip : undefined
  const complete = stream.status === 'completed' && shown?.frame_index === stream.run?.total_frames
  useEffect(() => {
    if (isCurrent()) onFinished(snapshot || complete ? revision : null)
  }, [snapshot, complete, revision, isCurrent, onFinished])

  const size = stream.run ?? snapshot
  const image = shown?.image_url ?? snapshot?.image
  const active = stream.status === 'starting' || stream.status === 'running'
  const canPause = !!shown && (active || stream.status === 'completed') &&
    shown.frame_index < (stream.run?.total_frames ?? 0)
  const index = shown?.frame_index ?? (snapshot ? 30 : 0)
  const timestamp = shown?.timestamp_s ?? (snapshot ? 29 / snapshot.fps : 0)
  const recent: Track[] = []
  const counts: number[] = []
  if (shown) {
    for (let i = 1; i <= index; i++) {
      const frame = stream.frames.get(i)!
      counts.push(frame.tracked_count)
      if (i <= index - 30) continue
      for (const obs of frame.observations) {
        recent.push({ frame: i, id: obs.track_id, box: obs.bbox_xyxy,
          label: obs.class_name, score: obs.confidence })
      }
    }
  }
  const tracks = shown ? recent : snapshot?.tracks ?? []
  const visible = tracks.filter(track => track.frame === index)
  const labels: [number, number][] = []
  function placeLabel(x: number, y: number) {
    if (!size) return
    const left = Math.min(x, size.width - 96)
    for (let step = 0; step <= Math.ceil(size.height / 23); step++) {
      for (const top of [y - 21 - step * 23, y + step * 23]) {
        if (top < 0 || top + 21 > size.height) continue
        if (labels.some(([a, b]) => Math.abs(a - left) < 98 && Math.abs(b - top) < 23)) continue
        labels.push([left, top])
        return 'translate(' + left + ' ' + top + ')'
      }
    }
    return 'translate(' + left + ' 0)'
  }
  return <div className={s.workspace}>
    <figure className={s.player}>
      <div className={s.stage}>
        {image && size ? <>
        <img src={image} alt={`Traffic in ${item.source_id}, frame ${index}`} />
        <svg viewBox={`0 0 ${size.width} ${size.height}`} aria-hidden="true">
          {visible.map(({id, box: [x,y,right,bottom], label, score}, position) => {
            const color = id === null ? '#ddd' : colors[id % colors.length]
            const points = tracks.filter(t => t.id === id)
              .map(({box:b}) => `${(b[0]+b[2])/2},${(b[1]+b[3])/2}`).join(' ')
            return <g key={id ?? -position - 1}>
              {layers.trails && id !== null && <polyline points={points} fill="none" stroke={color} strokeWidth="3"/>}
              {layers.boxes && <rect x={x} y={y} width={right-x} height={bottom-y} stroke={color} strokeWidth="2.5" fill="none"/>}
              {layers.labels && <g transform={placeLabel(x, y)}>
                <rect width="96" height="21" rx="2" fill="#101828ed"/>
                <rect width="3" height="21" fill={color}/>
                <text x="7" y="15" fontSize="12" fontWeight="600" fill="#fff">{label} #{id ?? '?'} {Math.round(score*100)}%</text>
              </g>}
            </g>
          })}
        </svg>
        </> : <div className={s.placeholder} role="status">
          {error ? 'Replay unavailable' : stream.status === 'stopped' ? 'Stopped'
            : active || autoStart ? 'Loading replay…' : 'Ready to play'}
        </div>}
      </div>
      <figcaption className={s.controls}>
        {canPause && !error && <button type="button" onClick={togglePause}>
          {paused ? 'Resume' : 'Pause'}
        </button>}
        {!item.available ? <span>{item.reason}</span> : active || (autoStart && stream.status === 'idle')
          ? <button type="button" onClick={stream.stop}>Stop</button>
          : <button type="button" onClick={start}>
              {error ? 'Retry' : stream.status === 'idle' ? 'Start replay' : 'Replay'}
            </button>}
        {error ? <span role="alert">{error}</span> : <>
          <span className={s.status} role="status">
            {stream.status === 'idle' ? (snapshot ? 'Validation snapshot' : 'Preparing replay') :
              stream.status === 'starting' ? 'Loading replay…' :
              stream.status === 'running' ? 'Receiving' :
              stream.status === 'completed' ? 'Received' : 'Stopped'}
            {stream.run && (' · ' + stream.frames.size + ' / ' + stream.run.total_frames)}
          </span>
          <span className={s.clock}>{paused && canPause && 'Paused · '}{timestamp.toFixed(2)} s</span>
        </>}
      </figcaption>
    </figure>
    <aside className={s.panel}>
      <h1>{item.source_id}</h1>
      <p>YOLO11n + ByteTrack · V0</p>
      <div className={s.count}><strong>{String(shown?.tracked_count ?? visible.length).padStart(2, '0')}</strong>Active tracks</div>
      <Chart counts={shown ? counts : snapshot?.counts.slice(0,30) ?? []}/>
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
