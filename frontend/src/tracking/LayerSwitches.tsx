import type { Layers } from "../data/contracts";
import s from "../App.module.css";

const switches = [
  ["boxes", "Bounding boxes"],
  ["labels", "ID labels"],
  ["trails", "Trails"],
] as const;

export function LayerSwitches({
  layers,
  onToggle,
}: {
  layers: Layers;
  onToggle: (key: keyof Layers) => void;
}) {
  return switches.map(([key, label]) => (
    <button
      type="button"
      className={s.row}
      key={key}
      role="switch"
      aria-checked={layers[key]}
      onClick={() => onToggle(key)}
    >
      {label}
      <i aria-hidden="true" />
    </button>
  ));
}
