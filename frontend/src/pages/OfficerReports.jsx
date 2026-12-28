import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorText } from "../api";
import { downloadFile } from "../download";

const show = (v, suffix = "") => (v === null || v === undefined ? "not available yet" : `${v}${suffix}`);
const card = { padding: 12, border: "1px solid #555", borderRadius: 8, flex: "1 1 200px" };

export default function OfficerReports() {
  const [batch, setBatch] = useState("");
  const [branch, setBranch] = useState("");
  const [d, setD] = useState(null);
  const [mock, setMock] = useState(null);
  const [dimension, setDimension] = useState("gender");
  const [stage, setStage] = useState("shortlisted");
  const [fair, setFair] = useState(null);
  const [notes, setNotes] = useState({});
  const [msg, setMsg] = useState("");

  const params = () => ({ batch_year: batch || undefined, branch: branch || undefined });

  useEffect(() => {
    api.get("/api/dashboard", { params: params() }).then((r) => setD(r.data));
    setMock(null);
  }, [batch, branch]);

  useEffect(() => {
    api.get("/api/fairness", { params: { dimension, stage, batch_year: batch || undefined } }).then((r) => setFair(r.data));
  }, [dimension, stage, batch]);

  const loadMock = async () => setMock((await api.get("/api/dashboard/mock", { params: params() })).data);

  const record = async (group) => {
    try {
      await api.post("/api/fairness/review", { dimension, stage, group, note: notes[group] || "" });
      setMsg(`Review recorded for ${group}.`);
    } catch (err) {
      setMsg(errorText(err, "Write at least 10 characters for the review note"));
    }
  };

  if (!d) return <p>Loading...</p>;

  const metrics = [
    ["Placement rate", show(d.placement_rate, "%"), `${d.placed} of ${d.students} students have a recorded offer. Excluding students going for higher studies: ${show(d.placement_rate_excl_higher, "%")}.`],
    ["Verified skill coverage", show(d.verified_coverage, "%"), "Average share of the skills required by approved jobs that each student has verified."],
    ["Skill-gap closure rate", show(d.gap_closure.rate, "%"), `${d.gap_closure.closed} of ${d.gap_closure.total} gaps in learning paths are now verified.`],
    ["Shortlist-to-offer ratio", show(d.shortlist_to_offer, "%"), `${d.offers} offers from ${d.shortlisted} shortlisted entries.`],
    ["Time-to-shortlist", show(d.time_to_shortlist_days, " days"), "Average days from the drive's start date to the shortlisting record."],
    ["Recruiter engagement score", show(d.recruiter_engagement), "Needs recruiter accounts, which arrive with the next module."],
  ];

  return (
    <div style={{ maxWidth: 940, margin: "40px auto", padding: "0 16px" }}>
      <Link to="/">← Back</Link>
      <h2>Placement dashboard</h2>
      {msg && <p style={{ color: "crimson" }}>{msg}</p>}
      <p>
        Batch{" "}
        <select value={batch} onChange={(e) => setBatch(e.target.value)}>
          <option value="">All</option>
          {d.batch_options.map((b) => <option key={b}>{b}</option>)}
        </select>{" "}
        Branch{" "}
        <select value={branch} onChange={(e) => setBranch(e.target.value)}>
          <option value="">All</option>
          {d.branch_options.map((b) => <option key={b}>{b}</option>)}
        </select>
      </p>
      <p>
        <button onClick={() => downloadFile("/api/reports/cohort.xlsx", params(), "cohort_report.xlsx")}>Cohort report (Excel)</button>{" "}
        <button onClick={() => downloadFile("/api/reports/accreditation.xlsx", { batch_year: batch || undefined }, "placement_report.xlsx")}>Accreditation report (Excel)</button>{" "}
        <button onClick={() => downloadFile("/api/reports/accreditation.pdf", { batch_year: batch || undefined }, "placement_report.pdf")}>Accreditation report (PDF)</button>{" "}
        <Link to="/outcomes">Record shortlists and offers</Link>
      </p>

      <div style={{ display: "flex", flexWrap: "wrap", gap: 12 }}>
        {metrics.map(([label, value, help]) => (
          <div key={label} style={card}>
            <small>{label}</small>
            <div style={{ fontSize: 22 }}><b>{value}</b></div>
            <small>{help}</small>
          </div>
        ))}
      </div>
      <p><small>
        Salary (LPA): median {show(d.median_ctc)}, average {show(d.average_ctc)}, highest {show(d.highest_ctc)}.
        Higher studies: {d.higher_studies} students.
      </small></p>

      <h3>Skill heatmap: % of students with the skill verified</h3>
      {d.heatmap.skills.length === 0 ? (
        <p>Approve some job descriptions, or get some skills verified, to see the heatmap.</p>
      ) : (
        <div style={{ overflowX: "auto" }}>
          <table style={{ borderCollapse: "collapse" }}>
            <thead>
              <tr><th style={{ padding: 6 }}>Branch</th><th>Students</th>{d.heatmap.skills.map((s) => <th key={s} style={{ padding: 6 }}>{s}</th>)}</tr>
            </thead>
            <tbody>
              {d.heatmap.rows.map((r) => (
                <tr key={r.branch}>
                  <td style={{ padding: 6 }}>{r.branch}</td><td style={{ textAlign: "center" }}>{r.n}</td>
                  {r.cells.map((c) => (
                    <td key={c.skill} style={{ padding: 6, textAlign: "center", background: `hsl(${Math.round(c.pct * 1.2)}, 55%, 28%)` }}>{c.pct}%</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p><small>Red cells are skills many students still lack proof for. They are good candidates for workshops.</small></p>

      <h3>Mock drive analytics</h3>
      {!mock ? (
        <button onClick={loadMock}>Load mock drive analytics</button>
      ) : (
        <div>
          <p>{mock.attempts} finished attempts by {mock.students_with_attempts} students. Average score: aptitude {show(mock.round_avg_pct.aptitude, "%")}, machine test {show(mock.round_avg_pct.machine, "%")}, interview {show(mock.round_avg_pct.interview, "%")}.</p>
          <b>Top weak topics</b>
          {mock.top_weak_topics.length === 0 && <p>None yet.</p>}
          {mock.top_weak_topics.map((t) => <div key={t.topic}>{t.topic}: {t.pct}% of students ({t.students})</div>)}
          <p>Before vs after: among {mock.before_after.students} students with 2 or more attempts, the average overall score moved from {show(mock.before_after.avg_first, "%")} to {show(mock.before_after.avg_latest, "%")}.</p>
          <b>Students who may need support</b>
          <p><small>{mock.note}</small></p>
          {mock.suggestions.map((s) => <div key={s.user_id}>{s.full_name}: {s.reasons.join("; ")}</div>)}
        </div>
      )}

      <h3 style={{ marginTop: 32 }}>Fairness check</h3>
      <p>
        Group by{" "}
        <select value={dimension} onChange={(e) => setDimension(e.target.value)}>
          <option value="gender">Gender</option><option value="category">Category</option><option value="branch">Branch</option>
        </select>{" "}
        Stage{" "}
        <select value={stage} onChange={(e) => setStage(e.target.value)}>
          <option value="shortlisted">Shortlisted</option><option value="offered">Offered</option>
        </select>
      </p>
      {fair && !fair.enough_data && <p>Not enough data yet: at least two groups with 5 or more eligible students are needed.</p>}
      {fair && fair.groups.map((g) => (
        <div key={g.group} style={{ padding: "6px 0", borderBottom: "1px solid #333" }}>
          <b>{g.group}</b>{" "}
          {g.assessable ? (
            <>
              {g.selected} of {g.n} ({g.rate}%) | impact ratio {g.ratio ?? "-"}{" "}
              {g.flag && fair.enough_data && <b style={{ color: "orange" }}>Below 0.8, needs human review</b>}
            </>
          ) : <small>{g.reason}</small>}
          {g.flag && fair.enough_data && (
            <div>
              <input style={{ width: "60%" }} placeholder="Your review note (at least 10 characters)"
                value={notes[g.group] || ""} onChange={(e) => setNotes({ ...notes, [g.group]: e.target.value })} />{" "}
              <button onClick={() => record(g.group)}>Record review</button>
            </div>
          )}
        </div>
      ))}
      <p><small>The check never changes any result. It flags differences for you to investigate. The impact ratio compares each group's rate to the highest group's rate, and 0.8 is the four-fifths benchmark.</small></p>
    </div>
  );
}