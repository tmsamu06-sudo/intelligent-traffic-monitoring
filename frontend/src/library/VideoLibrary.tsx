import type { VideoItem } from "../data/contracts";
import { VideoCard } from "./VideoCard";
import s from "./VideoLibrary.module.css";

interface Props {
  expanded: boolean;
  expand: (value: boolean) => void;
  available: boolean;
  filter: (value: boolean) => void;
  items: VideoItem[];
  selectedId?: string;
  onSelect: (id: string) => void;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
}

export function VideoLibrary({
  items,
  selectedId,
  onSelect,
  loading,
  error,
  onRetry,
  expanded,
  expand,
  available,
  filter,
}: Props) {
  const videos = available ? items.filter((item) => item.available) : items;
  return (
    <>
      <div className={s.tools}>
        <h2 id="library-title">
          Video library{" "}
          <small>
            {videos.length} video{videos.length === 1 ? "" : "s"}
          </small>
        </h2>
        {!!items.length && (
          <button
            aria-pressed={available}
            title="Playable videos only"
            aria-label="Playable videos only"
            onClick={() => filter(!available)}
          >
            <svg width="24" height="24" viewBox="0 0 24 24" aria-hidden="true">
              <path
                d="M2 4h20l-8 9v6l-4 2v-8Z"
                stroke="currentColor"
                fill="none"
                strokeWidth="1.6"
              />
            </svg>
          </button>
        )}
        {videos.length > 5 && (
          <button aria-expanded={expanded} onClick={() => expand(!expanded)}>
            {expanded ? "Show less ↑" : "Show all ↓"}
          </button>
        )}
      </div>
      {loading ? (
        <p role="status">Loading videos…</p>
      ) : error ? (
        <p role="alert">
          {error} <button onClick={onRetry}>Retry</button>
        </p>
      ) : !videos.length ? (
        <p role="status">
          {available ? "No playable videos." : "No videos available."}
        </p>
      ) : (
        <div className={s.list}>
          {(expanded ? videos : videos.slice(0, 5)).map((item) => (
            <VideoCard
              key={item.source_id}
              item={item}
              selected={item.source_id === selectedId}
              onSelect={onSelect}
            />
          ))}
        </div>
      )}
    </>
  );
}
