import { useEffect, useRef, useState } from "react";
import { listVideos, type PreviewItem } from "../data/catalog";

export function useVideoSelection() {
  const [items, setItems] = useState<PreviewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [request, setRequest] = useState(0);
  const revision = useRef(0);
  const [selection, setSelection] = useState({
    id: "",
    revision: 0,
    isCurrent: () => revision.current === 0,
  });

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    listVideos(signal)
      .then((videos) => {
        if (!signal.aborted) setItems(videos);
      })
      .catch(() => {
        if (!signal.aborted) setError("Could not load the video library.");
      })
      .finally(() => {
        if (!signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [request]);

  function retry() {
    setError(null);
    setLoading(true);
    setRequest((value) => value + 1);
  }

  function select(id: string) {
    if (!items.find((item) => item.source_id === id)?.available) return;
    const next = ++revision.current;
    setSelection({
      id,
      revision: next,
      isCurrent: () => revision.current === next,
    });
    if (location.hash === "#tracking")
      document.getElementById("tracking")?.scrollIntoView();
    else location.hash = "tracking";
  }

  const selected = selection.id
    ? items.find((item) => item.source_id === selection.id)
    : (items.find((item) => item.available) ??
      items.find((item) => item.snapshot));
  return { items, selected, selection, loading, error, select, retry };
}
