import type { VideoItem } from '../data/contracts'
import s from '../App.module.css'

interface Props {
  items: VideoItem[]
  selectedId?: string
  onSelect: (id: string) => void
  loading: boolean
  error: string | null
  onRetry: () => void
}

export function VideoLibrary({ items, selectedId, onSelect, loading, error, onRetry }: Props) {
  if (loading) return <p role="status">Loading videos…</p>
  if (error) return <p role="alert">{error} <button onClick={onRetry}>Retry</button></p>
  if (!items.length) return <p>No videos available.</p>
  return <div className={s.list}>
    {items.map(item => {
      const seconds = Math.round(item.total_frames / item.fps)
      return <button type="button" key={item.source_id} disabled={!item.available}
        aria-pressed={item.source_id === selectedId} onClick={() => onSelect(item.source_id)}>
        <span><img src={item.thumbnail_url} alt="" loading="lazy" />
          {Number.isFinite(seconds) && seconds > 0 && <time>
            {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, '0')}
          </time>}
        </span>
        {item.source_id}
        {!item.available && <small>{item.reason}</small>}
      </button>
    })}
  </div>
}
