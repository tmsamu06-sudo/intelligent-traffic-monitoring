import type { Evaluation } from "../data/contracts";
import { percent } from "../evaluation/MetricStrip";
import { classes } from "../evaluation/exportCsv";
import s from "../evaluation/Evaluation.module.css";

export function ClassTable({ rows }: { rows: Evaluation["by_class"] }) {
  return (
    <div className={s.table}>
      <h3>Performance by class</h3>
      <div tabIndex={0} role="region" aria-label="Performance by class">
        <table>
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
            {[...rows]
              .sort((a, b) => a.class_id - b.class_id)
              .map((row) => (
                <tr key={row.class_id}>
                  <th scope="row">{classes[row.class_id]}</th>
                  <td>{row.tp}</td>
                  <td>{row.fp}</td>
                  <td>{row.fn}</td>
                  <td>{percent(row.precision)}</td>
                  <td>{percent(row.recall)}</td>
                  <td>
                    <div className={s.score}>
                      {row.f1 != null && (
                        <progress aria-hidden="true" value={row.f1} max={1} />
                      )}
                      {percent(row.f1)}
                    </div>
                  </td>
                  <td>{percent(row.mean_iou)}</td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
