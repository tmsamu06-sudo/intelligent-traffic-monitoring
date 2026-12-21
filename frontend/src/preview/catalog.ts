import type { VideoItem } from '../data/contracts'
import type { Snapshot } from './SnapshotView'

export type PreviewItem = VideoItem & { snapshot?: Snapshot }

async function readList(path: string, signal: AbortSignal) {
  const response = await fetch(path, { signal })
  // Vite serves the SPA shell for unknown paths.
  if (response.status === 404 || (response.ok && response.headers.get('content-type')?.includes('text/html'))) return null
  if (!response.ok) throw new Error('Library request failed')
  const data = await response.json()
  if (!Array.isArray(data)) throw new Error('Invalid library')
  return data
}

// Temporary adapter for local validation runs while the shared catalog is being built.
export async function listVideos(signal: AbortSignal): Promise<PreviewItem[]> {
  const catalog = await readList('/demo/catalog.json', signal)
  if (catalog) return catalog
  const snapshots: Snapshot[] | null = await readList('/snapshots/index.json', signal)
  if (!snapshots) throw new Error('Missing snapshot index')
  return Promise.all(snapshots.map(async (snapshot): Promise<PreviewItem> => {
    const item = { source_id: snapshot.id, thumbnail_url: snapshot.image,
      fps: snapshot.fps, total_frames: snapshot.counts.length, snapshot }
    const files = await Promise.all(['run', 'frames'].map(name =>
      fetch(`/demo/${encodeURIComponent(snapshot.id)}/${name}.json`, { method: 'HEAD', signal })
        .then(res => res.ok && res.headers.get('content-type')?.includes('application/json'))
        .catch(() => false)))
    return files.every(Boolean) ? { ...item, available: true, reason: null }
      : { ...item, available: false, reason: 'Replay data missing' }
  }))
}
