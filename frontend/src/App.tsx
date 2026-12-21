import { useEffect, useState } from 'react'
import type { Layers, Section } from './data/contracts'
import { SnapshotView, RunSummary, type Snapshot, duration } from './preview/SnapshotView'
import styles from './App.module.css'

const sections = ['tracking', 'library', 'evaluation'] as const

function currentSection(): Section {
  return sections.find(section => location.hash === '#' + section) ?? 'tracking'
}

export default function App() {
  const [active, setActive] = useState<Section>(currentSection)
  const [samples, setSamples] = useState<Snapshot[]>([])
  const [loading, setLoading] = useState(true)
  const [selected, setSelected] = useState(0)
  const [layers, setLayers] = useState<Layers>({ boxes: true, labels: true, trails: true })
  const clip = samples[selected]

  useEffect(() => {
    const controller = new AbortController()
    fetch('/snapshots/index.json', { signal: controller.signal })
      .then(response => response.json())
      .then(data => { if (Array.isArray(data)) setSamples(data) })
      .catch(() => { if (!controller.signal.aborted) setSamples([]) })
      .finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [])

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

  const onNavigate = (section: Section) => {
    if (location.hash === '#' + section) document.getElementById(section)?.scrollIntoView()
    else location.hash = section
  }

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
          {clip ? <SnapshotView key={clip.id} clip={clip} layers={layers} onToggle={key =>
            setLayers(prev => ({ ...prev, [key]: !prev[key] }))} />
            : <div className={styles.empty}><h1>Tracking</h1>
              {loading ? 'Loading snapshots…' : <>Run <code>python scripts/snapshots.py</code> with local validation data, then reload.</>}
            </div>}
        </section>
        <section id="library" aria-labelledby="library-title">
          <h2 id="library-title">Video library <small>{samples.length} validation snapshots</small></h2>
          <div className={styles.list}>
            {samples.map((item, i) => <button type="button" key={item.id}
              aria-pressed={i === selected} onClick={() => { setSelected(i); onNavigate('tracking') }}>
              <span><img src={item.image} alt="" /><time>{duration(item)}</time></span>
              {item.id}
            </button>)}
          </div>
        </section>
        <section id="evaluation" aria-labelledby="evaluation-title">
          <h2 id="evaluation-title">Evaluation <small>{clip?.id}</small></h2>
          {clip ? <RunSummary clip={clip} /> : <p>Select a validation snapshot to see its run summary.</p>}
        </section>
      </main>
    </>
  )
}
