import { useEffect } from "react";
import { apiClient } from "../data/runs";
import type { VideoItem } from "../data/contracts";
import { useRun } from "../hooks/useRun";
import { usePlayback } from "../hooks/usePlayback";

export function usePreview(
  item: VideoItem,
  autoStart: boolean,
  isCurrent: () => boolean,
  modelId: string,
) {
  const useApi = import.meta.env.VITE_RUN_MODE !== "demo";
  const stream = useRun(
    item.source_id,
    useApi ? apiClient : undefined,
    isCurrent,
  );
  const playback = usePlayback(stream);
  const { start: startRun, stop } = stream;
  useEffect(() => {
    if (!autoStart) return;
    let cancelled = false;
    queueMicrotask(() => {
      if (!cancelled) void startRun(modelId);
    });
    return () => {
      cancelled = true;
    };
  }, [autoStart, startRun, modelId]);

  useEffect(() => {
    if (playback.imageError) void stop();
  }, [playback.imageError, stop]);

  function start() {
    playback.reset();
    void startRun(modelId);
  }

  return { stream, playback, start };
}
