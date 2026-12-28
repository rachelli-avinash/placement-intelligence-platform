const NAMES = { aptitude: "Aptitude", machine: "Machine test", interview: "Interview" };
const sub = { margin: "14px 0 6px" };

export default function ReportView({ report }) {
  const d = report.details;
  const wrong = d.aptitude.filter((x) => !x.ok);

  return (
    <div>
      <h2>Report: {report.role}{report.student && ` (${report.student})`}</h2>
      <p><small>Completed {new Date(report.completed_at).toLocaleString()}</small></p>

      {Object.entries(report.rounds).map(([key, r]) => (
        <div key={key}><b>{NAMES[key]}:</b> {r.score} / {r.total}</div>
      ))}
      <div><b>Overall:</b> {report.overall.score} / {report.overall.total}</div>

      <h3 style={sub}>Summary</h3>
      <p><b>{report.summary}</b></p>
      {report.suggested_skills.length > 0 && (
        <p>Skills worth practising: {report.suggested_skills.join(", ")}. Build proof for them with a project on GitHub.</p>
      )}

      <h3 style={sub}>Topics</h3>
      {report.topics.map((t) => (
        <div key={t.topic}>
          <span style={{ color: t.pct < 50 ? "orange" : "inherit" }}>{t.topic}</span>: {t.earned} / {t.max} ({t.pct}%)
        </div>
      ))}

      <h3 style={sub}>Where marks were lost</h3>
      {report.lost.length === 0 && <p>No marks were lost.</p>}
      {report.lost.map((l) => <div key={l.topic}>{l.topic}: {l.lost} marks</div>)}

      <h3 style={sub}>Aptitude mistakes ({wrong.length})</h3>
      {wrong.length === 0 && <p>All correct.</p>}
      {wrong.map((w, i) => (
        <div key={i} style={{ margin: "6px 0" }}>
          <small>{w.topic}</small>
          <div>{w.text}</div>
          <small>Your answer: {w.your ?? "not answered"} | Correct: {w.correct}</small>
        </div>
      ))}

      <h3 style={sub}>Machine test</h3>
      {d.machine.map((m, i) => (
        <details key={i} style={{ margin: "6px 0" }}>
          <summary>{m.text.slice(0, 80)}... passed {m.passed} of {m.total} tests ({m.marks} / {m.max})</summary>
          <pre style={{ overflowX: "auto" }}>{m.code}</pre>
        </details>
      ))}

      <h3 style={sub}>Interview</h3>
      {d.interview.map((q, i) => (
        <div key={i} style={{ margin: "8px 0" }}>
          <b>{q.text}</b> <small>({q.marks} / {q.max})</small>
          {q.missed.length > 0 && <div><small>Ideas missing from your answer: {q.missed.join(", ")}</small></div>}
          <details><summary><small>Your answer</small></summary><p>{q.answer || "(empty)"}</p></details>
        </div>
      ))}
    </div>
  );
}