const phases = [
  { id: "P0", label: "Domain contract and foundation", status: "in progress" },
  { id: "P1", label: "DSL compiler and IR", status: "planned" },
  { id: "P2", label: "Pattern engine", status: "planned" },
  { id: "P3", label: "Validation engine", status: "planned" },
  { id: "P4", label: "Draft generation", status: "planned" },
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
        The UI is a vertical-slice shell until the P7 workspace lands.
      </footer>
    </main>
  );
}
