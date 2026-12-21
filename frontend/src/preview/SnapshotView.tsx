import { useEffect } from 'react'
import { TrackingPanel } from '../tracking/TrackingPanel'
import { CountChart } from './CountChart'
import { Player } from '../player/Player'
import { usePreview } from './usePreview'
import type { Layers, SeriesPoint, Summary, VideoItem } from '../data/contracts'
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

function snapshotPoints(clip: Snapshot, limit = clip.counts.length): SeriesPoint[] {
  return clip.counts.slice(0, limit).map((tracked_count, i) => ({
    frame_index: i + 1, timestamp_s: i / clip.fps, tracked_count, gt_count: null,
  }))
}

function panelStatus({ stream, playback }: ReturnType<typeof usePreview>, preview: boolean, autoStart: boolean) {
  if (stream.status === 'failed' || playback.imageError) return 'Failed'
  if (stream.status === 'stopped') return 'Stopped'
  if (preview) return 'Snapshot'
  if (stream.status === 'idle' && !autoStart) return 'Ready'
  if (!playback.shown) return 'Loading'
  if (playback.ended && stream.status === 'completed') return 'Completed'
  if (playback.paused) return 'Paused'
  return 'Playing'
}

export function SnapshotView({ item, clip, layers, onToggle, revision, isCurrent, onFinished }: {
  item: VideoItem; clip?: Snapshot; layers: Layers; onToggle: (key: keyof Layers) => void
  revision: number; isCurrent: () => boolean; onFinished: (value: number | null) => void
}) {
  const autoStart = revision > 0
  const preview = usePreview(item.source_id, autoStart, isCurrent)
  const { stream, start, playback } = preview
  const { shown, history } = playback
  const snapshot = !autoStart && stream.status === 'idle' ? clip : undefined
  const complete = stream.status === 'completed' && shown?.frame_index === stream.run?.total_frames
  useEffect(() => {
    if (isCurrent()) onFinished(snapshot || complete ? revision : null)
  }, [snapshot, complete, revision, isCurrent, onFinished])

  const { run } = stream
  const points = snapshot ? snapshotPoints(snapshot, 30)
    : history.map(({ frame_index, timestamp_s, tracked_count }) => ({
      frame_index, timestamp_s, tracked_count, gt_count: null,
    }))
  return <div className={s.workspace}>
    <Player item={item} snapshot={snapshot} stream={stream} playback={playback}
      layers={layers} start={start} stop={stream.stop}/>
    <TrackingPanel sourceId={run?.source_id ?? item.source_id}
      status={panelStatus(preview, !!snapshot, autoStart)}
      model={run ? [run.model_name, run.tracker_name].join(' + ') : 'YOLO11n + ByteTrack'}
      points={points} totalFrames={run?.total_frames ?? item.total_frames}
      fps={run?.fps ?? item.fps} layers={layers} onToggle={onToggle}/>
  </div>
}

export function RunSummary({clip}: {clip: Snapshot}) {
  const summary = clip.summary
  return <div className={s.summary}>
    <div>
      <h3>Tracked objects per frame</h3>
      <CountChart points={snapshotPoints(clip)} mode="evaluation"/>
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
