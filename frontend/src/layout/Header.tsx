import type { Section } from "../data/contracts";
import styles from "../App.module.css";

export const sections = ["tracking", "library", "evaluation"] as const;

export function Header({
  activeSection,
  onNavigate,
}: {
  activeSection: Section;
  onNavigate: (section: Section) => void;
}) {
  return (
    <header className={styles.bar}>
      <div className={styles.brand}>
        <svg width="43" height="24" viewBox="0 0 43 24" aria-hidden="true">
          <path
            fill="currentColor"
            d="M0 23 22 1h9L12 23zm19 0L34 1h9L31 23z"
          />
        </svg>
        Traffic Monitor
      </div>
      <nav aria-label="Main">
        {sections.map((id) => (
          <a
            key={id}
            onClick={() => onNavigate(id)}
            href={"#" + id}
            aria-current={activeSection === id ? "location" : undefined}
          >
            {id}
          </a>
        ))}
      </nav>
      <span className={styles.dataset}>UA-DETRAC</span>
    </header>
  );
}
