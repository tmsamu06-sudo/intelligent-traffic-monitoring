import type { Evaluation } from "../data/contracts";
import s from "./ClassTable.module.css";

const names = ["Car", "Bus", "Van", "Other"];
const percent = (x?: number | null) =>
  x == null ? "—" : (100 * x).toFixed(1) + "%";

export function ClassTable({ rows }: { rows: Evaluation["by_class"] }) {
  return (
    <div
      className={s.scroll}
      tabIndex={0}
      role="region"
      aria-label="Class results"
    >
      <table>
        <caption>Performance by class</caption>
        <thead>
          <tr>
            {[
              "Class",
              "Matched",
              "Extra",
              "Missed",
              "Precision",
              "Recall",
              "F1 score",
              "Mean IoU",
            ].map((name) => (
              <th scope="col" key={name}>
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {names.map((name, id) => {
            const row = rows.find((r) => r.class_id === id);
            return (
              <tr key={name}>
                <th scope="row">{name}</th>
                {[row?.tp, row?.fp, row?.fn].map((v, i) => (
                  <td key={i}>{v?.toLocaleString("en-US") ?? "—"}</td>
                ))}
                <td>{percent(row?.precision)}</td>
                <td>{percent(row?.recall)}</td>
                <td>
                  <div className={s.score}>
                    {row?.f1 == null ? (
                      <div />
                    ) : (
                      <span>
                        <i style={{ width: 100 * row.f1 + "%" }} />
                      </span>
                    )}
                    {percent(row?.f1)}
                  </div>
                </td>
                <td>{percent(row?.mean_iou)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
