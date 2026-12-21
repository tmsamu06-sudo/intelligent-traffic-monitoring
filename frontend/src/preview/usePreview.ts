import { useEffect } from 'react'
import { useRun } from '../hooks/useRun'
import { usePlayback } from '../hooks/usePlayback'

export function usePreview(sourceId: string, autoStart: boolean, isCurrent: () => boolean) {
  const stream = useRun(sourceId, undefined, isCurrent)
  const playback = usePlayback(stream)
  const { start: startRun, stop } = stream
  useEffect(() => {
    if (!autoStart) return
    let cancelled = false
    queueMicrotask(() => { if (!cancelled) void startRun() })
    return () => { cancelled = true }
  }, [autoStart, startRun])

  useEffect(() => {
    if (playback.imageError) void stop()
  }, [playback.imageError, stop])

  function start() {
    playback.reset()
    void startRun()
  }

  return { stream, playback, start }
}
