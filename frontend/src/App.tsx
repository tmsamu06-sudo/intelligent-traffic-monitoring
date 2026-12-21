import { useEffect, useState } from 'react'
import type { Layers, Section } from './data/contracts'
import { SnapshotView, RunSummary } from './preview/SnapshotView'
import { useVideoSelection } from './hooks/useVideoSelection'
import { VideoLibrary } from './preview/VideoLibrary'
import styles from './App.module.css'

const sections = ['tracking', 'library', 'evaluation'] as const

function currentSection(): Section {
  return sections.find(section => location.hash === '#' + section) ?? 'tracking'
}

export default function App() {
  const [active, setActive] = useState<Section>(currentSection)
  const { items, selected, selection, loading, error, select, retry } = useVideoSelection()
  const [finished, setFinished] = useState<number | null>(0)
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
      <header className={styles.bar}>
        <div className={styles.brand}>
          <svg width="43" height="24" viewBox="0 0 43 24" aria-hidden="true">
            <path fill="currentColor" d="M0 23 22 1h9L12 23zm19 0L34 1h9L31 23z"/>
          </svg>
          Traffic Monitor
        </div>
        <nav aria-label="Main">
          {sections.map(id => <a key={id} href={'#' + id}
            aria-current={active === id ? 'location' : undefined}>{id}</a>)}
        </nav>
        <span className={styles.dataset}>UA-DETRAC</span>
      </header>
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
          <h2 id="library-title">Video library <small>{items.length} videos</small></h2>
          <VideoLibrary items={items} selectedId={selected?.source_id} onSelect={select}
            loading={loading} error={error} onRetry={retry} />
        </section>
        <section id="evaluation" aria-labelledby="evaluation-title">
          <h2 id="evaluation-title">Evaluation <small>{selected?.source_id}</small></h2>
          {selected?.snapshot && finished === selection.revision
            ? <RunSummary clip={selected.snapshot} />
            : <p>{selected?.snapshot ? 'Summary available after playback.' : 'No saved summary available.'}</p>}
        </section>
      </main>
    </>
  )
}
