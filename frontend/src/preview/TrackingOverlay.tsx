import type { Frame, Layers } from '../data/contracts'
import type { Snapshot } from './SnapshotView'

const colors = ['#49eab1', '#fd75ce', '#53cafa', '#517aff', '#fbe43a', '#cd95ff', '#ff935d']

// Preview adapter until the shared overlay replaces the snapshot renderer.
export function TrackingOverlay({frame, history, width, height, layers, snapshot}: {
  frame: Frame | null; history: Frame[]; width: number; height: number; layers: Layers; snapshot?: Snapshot
}) {
  const index = frame?.frame_index ?? 30
  const tracks = frame ? history.slice(-30).flatMap(point => point.observations.map(obs => ({
    frame: point.frame_index, id: obs.track_id, box: obs.bbox_xyxy, label: obs.class_name, score: obs.confidence,
  }))) : snapshot?.tracks ?? []
  const visible = tracks.filter(track => track.frame === index)
  const labels: [number, number][] = []
  function placeLabel(x: number, y: number) {
    const left = Math.min(x, width - 96)
    for (let step = 0; step <= Math.ceil(height / 23); step++) {
      for (const top of [y - 21 - step * 23, y + step * 23]) {
        if (top < 0 || top + 21 > height) continue
        if (labels.some(([a, b]) => Math.abs(a - left) < 98 && Math.abs(b - top) < 23)) continue
        labels.push([left, top])
        return 'translate(' + left + ' ' + top + ')'
      }
    }
    return 'translate(' + left + ' 0)'
  }
  return <svg viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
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
}
