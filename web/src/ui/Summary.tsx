export function Summary({ rows }: { rows: [label: string, value: string][] }) {
  return (
    <dl className="summary">
      {rows.map(([label, value]) => (
        <div key={label} className="summary-row">
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}
