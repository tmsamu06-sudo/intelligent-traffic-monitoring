import { useEffect, useState } from 'react'
import type { Frame } from '../data/contracts'
import { useRun } from '../hooks/useRun'

// Temporary consumer for the preview. Receiving frames never moves a paused cursor.
export function usePreview(sourceId: string, autoStart: boolean, isCurrent: () => boolean) {
  const stream = useRun(sourceId, undefined, isCurrent)
  const startRun = stream.start
  useEffect(() => {
    if (!autoStart) return
    // Skip the discarded mount in React Strict Mode.
    let cancelled = false
    queueMicrotask(() => { if (!cancelled) void startRun() })
    return () => { cancelled = true }
  }, [autoStart, startRun])

  const [paused, setPaused] = useState(false)
  const [shown, setShown] = useState<Frame | null>(null)
  const [imageError, setImageError] = useState(false)
  const next = stream.frames.get((shown?.frame_index ?? 0) + 1)
  const playable = stream.status === 'running' || stream.status === 'completed'
  const fps = stream.run?.fps ?? 25
  const stop = stream.stop

  useEffect(() => {
    if (!next || paused || !playable || imageError) return
    const image = new Image()
    let cancelled = false
    const start = performance.now()
    let timer: ReturnType<typeof setTimeout>
    image.src = next.image_url
    image.decode().then(() => {
      if (cancelled) return
      const delay = next.frame_index === 1 ? 0 : 1000 / fps - (performance.now() - start)
      timer = setTimeout(() => setShown(next), Math.max(0, delay))
    }).catch(() => {
      if (cancelled) return
      setImageError(true)
      void stop()
    })
    return () => { cancelled = true; clearTimeout(timer) }
  }, [next, fps, paused, playable, imageError, stop])

  const start = () => {
    setShown(null)
    setPaused(false)
    setImageError(false)
    void stream.start()
  }

  return {
    stream, start, shown, paused,
    togglePause: () => setPaused(value => !value),
    error: imageError ? 'Frame image unavailable.' : stream.error,
  }
}
