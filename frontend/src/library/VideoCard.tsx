import { useState } from "react";
import type { VideoItem } from "../data/contracts";

export function VideoCard({
  item,
  selected,
  onSelect,
}: {
  item: VideoItem;
  selected: boolean;
  onSelect: (id: string) => void;
}) {
  const [failed, setFailed] = useState("");
  const seconds = Math.round(item.total_frames / item.fps);
  return (
    <button
      type="button"
      disabled={!item.available}
      aria-pressed={selected}
      onClick={() => onSelect(item.source_id)}
    >
      <span>
        {failed !== item.thumbnail_url && (
          <img
            src={item.thumbnail_url}
            alt=""
            loading="lazy"
            onError={() => setFailed(item.thumbnail_url)}
          />
        )}
        {Number.isFinite(seconds) && seconds > 0 && (
          <time>
            {String(Math.floor(seconds / 60)).padStart(2, "0")}:
            {String(seconds % 60).padStart(2, "0")}
          </time>
        )}
      </span>
      {item.source_id}
      {!item.available && <small>{item.reason}</small>}
    </button>
  );
}
