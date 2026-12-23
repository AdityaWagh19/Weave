const phases = [
  { id: "P0", label: "Domain contract and foundation", status: "done" },
  { id: "P1", label: "DSL compiler and IR", status: "done" },
  { id: "P2", label: "Pattern engine", status: "done" },
  { id: "P3", label: "Validation engine", status: "done" },
  { id: "P4", label: "Draft generation", status: "done" },
  { id: "P5", label: "Digital loom simulator", status: "done" },
  { id: "P6", label: "NL intelligence and SLM", status: "in progress" },
  { id: "P7", label: "Visualization", status: "planned" },
  { id: "P8", label: "Integration", status: "planned" },
];

export function App() {
  return (
    <main className="shell">
      <header>
        <p className="eyebrow">Deterministic textile design compiler</p>
        <h1>WEAVE</h1>
        <p className="lede">
          Write a woven design. Validate it. Watch it run on a loom.
        </p>
      </header>

      <section aria-labelledby="status-heading">
        <h2 id="status-heading">Implementation status</h2>
        <ol className="phases">
          {phases.map((phase) => (
            <li key={phase.id}>
              <span className="phase-id">{phase.id}</span>
              <span>{phase.label}</span>
              <span className={phase.status === "in progress" ? "active" : "muted"}>
                {phase.status}
              </span>
            </li>
          ))}
        </ol>
      </section>

      <footer>
        The deterministic core (P0–P5), creative weaving layer and P6 language
        layer are implemented; the full P7 workspace is paused until the
        design MD lands.
      </footer>
    </main>
  );
}
