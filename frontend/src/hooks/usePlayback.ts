import { useEffect, useRef, useState } from "react";
import type { Frame } from "../data/contracts";
import type { RunState } from "../data/runs";

export function usePlayback({ frames, status, run }: RunState) {
  const [shown, setShown] = useState<Frame | null>(null);
  const [paused, setPaused] = useState(false);
  const [target, setTarget] = useState<number | null>(null);
  const [imageError, setImageError] = useState(false);
  const clock = useRef<number | null>(null);
  const playable = status === "running" || status === "completed";
  const index = shown?.frame_index ?? 0;
  let available = 0;
  while (frames.has(available + 1)) available++;
  const requested = target ?? (paused ? 0 : index + 1);
  const next = requested <= available ? frames.get(requested) : undefined;

  useEffect(() => {
    if (!playable || !next || imageError) return;
    const image = new Image();
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout>;
    const now = performance.now();
    const origin =
      clock.current ?? now - (shown?.timestamp_s ?? next.timestamp_s) * 1000;
    const due = target === null ? origin + next.timestamp_s * 1000 : now;
    image.src = next.image_url;
    image
      .decode()
      .then(() => {
        if (cancelled) return;
        timer = setTimeout(
          () => {
            clock.current =
              paused || performance.now() - due > 100 ? null : origin;
            setShown(next);
            setTarget(null);
          },
          Math.max(0, due - performance.now()),
        );
      })
      .catch(() => {
        if (!cancelled) setImageError(true);
      });
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [next, shown, playable, paused, target, imageError]);

  function seek(value: number) {
    if (!playable || !Number.isInteger(value) || value < 1 || value > available)
      return;
    clock.current = null;
    setPaused(true);
    setTarget(value === index ? null : value);
  }

  function reset() {
    clock.current = null;
    setShown(null);
    setTarget(null);
    setImageError(false);
    setPaused(false);
  }

  function togglePause() {
    clock.current = null;
    setPaused((value) => !value);
  }

  const history = Array.from({ length: index }, (_, i) => frames.get(i + 1)!);
  return {
    shown,
    history,
    paused,
    available,
    imageError,
    reset,
    togglePause,
    seek,
    seeking: playable && !imageError && target !== null,
    playable,
    ended: index === run?.total_frames,
  };
}

export type Playback = ReturnType<typeof usePlayback>;
