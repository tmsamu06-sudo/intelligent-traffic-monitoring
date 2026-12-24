import { useEffect, useState } from "react";
import type { Layers, Section } from "./data/contracts";
import { SnapshotView } from "./preview/SnapshotView";
import { useVideoSelection } from "./hooks/useVideoSelection";
import { VideoLibrary } from "./library/VideoLibrary";
import styles from "./App.module.css";

import { Header, sections } from "./layout/Header";

function currentSection(): Section {
  return (
    sections.find((section) => location.hash === "#" + section) ?? "tracking"
  );
}

export default function App() {
  const [active, setActive] = useState<Section>(currentSection);
  const { items, selected, selection, loading, error, select, retry } =
    useVideoSelection();
  const [layers, setLayers] = useState<Layers>({
    boxes: true,
    labels: true,
    trails: true,
  });

  useEffect(() => {
    const followHash = () => {
      const section = currentSection();
      setActive(section);
      document.getElementById(section)?.scrollIntoView();
    };
    if (!loading && location.hash) followHash();
    window.addEventListener("hashchange", followHash);
    const onScroll = () => {
      const top =
        document.querySelector("header")!.getBoundingClientRect().bottom + 2;
      const current = sections.filter(
        (id) => document.getElementById(id)!.getBoundingClientRect().top <= top,
      );
      setActive(current.at(-1) ?? "tracking");
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("hashchange", followHash);
      window.removeEventListener("scroll", onScroll);
    };
  }, [loading]);

  const [expanded, expand] = useState(false);
  const [available, filter] = useState(false);
  const library = (
    <section id="library" aria-labelledby="library-title">
      <VideoLibrary
        expanded={expanded}
        expand={expand}
        available={available}
        filter={filter}
        items={items}
        selectedId={selected?.source_id}
        onSelect={select}
        loading={loading}
        error={error}
        onRetry={retry}
      />
    </section>
  );

  return (
    <>
      <Header activeSection={active} onNavigate={setActive} />
      <main>
        {selected ? (
          <SnapshotView
            key={selection.revision}
            item={selected}
            autoReplay={selection.revision > 0}
            clip={selected.snapshot}
            isCurrent={selection.isCurrent}
            layers={layers}
            onToggle={(key) =>
              setLayers((prev) => ({ ...prev, [key]: !prev[key] }))
            }
          >
            {library}
          </SnapshotView>
        ) : (
          <>
            <section id="tracking" className={styles.empty}>
              <h1>Tracking</h1>
              {loading ? "Loading videos…" : "No playable video available."}
            </section>
            {library}
            <section id="evaluation">
              <h2>Evaluation</h2>
              <p>Select a video to begin.</p>
            </section>
          </>
        )}
      </main>
    </>
  );
}
