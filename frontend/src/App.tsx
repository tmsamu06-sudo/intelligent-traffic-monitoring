import { RunSummary } from './evaluation/RunSummary'
import { useEffect, useState } from 'react'
import type { Layers, Section } from './data/contracts'
import { SnapshotView } from './preview/SnapshotView'
import { useVideoSelection } from './hooks/useVideoSelection'
import { VideoLibrary } from './library/VideoLibrary'
import styles from './App.module.css'

import { Header, sections } from './layout/Header'

function currentSection(): Section {
  return sections.find(section => location.hash === '#' + section) ?? 'tracking'
}

export default function App() {
  const [active, setActive] = useState<Section>(currentSection)
  const { items, selected, selection, loading, error, select, retry } = useVideoSelection()
  const [finished, setFinished] = useState<{ revision: number; runId: string } | null>(null)
  const [layers, setLayers] = useState<Layers>({ boxes: true, labels: true, trails: true })

  useEffect(() => {
    const followHash = () => {
      const section = currentSection()
      setActive(section)
      document.getElementById(section)?.scrollIntoView()
    }
    if (!loading && location.hash) followHash()
    window.addEventListener('hashchange', followHash)
    const onScroll = () => {
      const top = document.querySelector('header')!.getBoundingClientRect().bottom + 2
      const current = sections.filter(id => document.getElementById(id)!.getBoundingClientRect().top <= top)
      setActive(current.at(-1) ?? 'tracking')
    }
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => {
      window.removeEventListener('hashchange', followHash)
      window.removeEventListener('scroll', onScroll)
    }
  }, [loading])

  return (
    <>
      <Header activeSection={active} onNavigate={setActive} />
      <main>
        <section id="tracking" aria-label="Tracking">
          {selected ? <SnapshotView key={selection.revision} item={selected} clip={selected.snapshot}
            revision={selection.revision} isCurrent={selection.isCurrent} onFinished={setFinished}
            layers={layers} onToggle={key => setLayers(prev => ({ ...prev, [key]: !prev[key] }))} />
            : <div className={styles.empty}><h1>Tracking</h1>
              {loading ? 'Loading videos…' : 'No playable video available.'}
            </div>}
        </section>
        <section id="library" aria-labelledby="library-title">
          <VideoLibrary items={items} selectedId={selected?.source_id} onSelect={select}
            loading={loading} error={error} onRetry={retry} />
        </section>
        <section id="evaluation" aria-labelledby="evaluation-title">
          <h2 id="evaluation-title">Evaluation <small>{selected?.source_id}</small></h2>
          {selected?.snapshot && finished?.revision === selection.revision
            ? <RunSummary key={finished.runId} runId={finished.runId} clip={selected.snapshot} />
            : <p>{selected?.snapshot ? 'Summary available after playback.' : 'No saved summary available.'}</p>}
        </section>
      </main>
    </>
  )
}
