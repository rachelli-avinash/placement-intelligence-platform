import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import api, { errorText } from "../api";

const LEVELS = [["observed", "Observed"], ["evidence_linked", "Evidence-linked"], ["verified", "Verified"]];
const num = (v) => (v === "" || v === null || v === undefined ? null : Number(v));
const blank = { min_cgpa: "", max_backlogs: "", batch_year: "", branches: "", skills: "", min_state: "verified" };

export default function DriveManage() {
  const { id } = useParams();
  const [drive, setDrive] = useState(null);
  const [versions, setVersions] = useState([]);
  const [decisions, setDecisions] = useState([]);
  const [form, setForm] = useState(blank);
  const [notes, setNotes] = useState({});
  const [msg, setMsg] = useState("");

  const load = async () => {
    const [d, v, dec] = await Promise.all([
      api.get(`/api/drives/${id}`),
      api.get(`/api/drives/${id}/rules`),
      api.get(`/api/drives/${id}/decisions`),
    ]);
    setDrive(d.data);
    setVersions(v.data);
    setDecisions(dec.data);
    return v.data;
  };

  const fill = (r) =>
    setForm({
      min_cgpa: r.min_cgpa ?? "",
      max_backlogs: r.max_backlogs ?? "",
      batch_year: r.batch_year ?? "",
      branches: (r.branches || []).join(", "),
      skills: (r.required_skills || []).map((s) => s.name).join(", "),
      min_state: r.required_skills?.[0]?.min_state || "verified",
    });

  useEffect(() => {
    load().then((v) => v[0] && fill(v[0].rules));
  }, []);

  const attempt = async (fn) => {
    try {
      await fn();
      await load();
    } catch (err) {
      setMsg(errorText(err));
    }
  };

  const saveRules = () =>
    attempt(async () => {
      const list = (text) => text.split(",").map((x) => x.trim()).filter(Boolean);
      const res = await api.put(`/api/drives/${id}/rules`, {
        min_cgpa: num(form.min_cgpa),
        max_backlogs: num(form.max_backlogs),
        batch_year: num(form.batch_year),
        branches: list(form.branches),
        required_skills: list(form.skills).map((name) => ({ name, min_state: form.min_state })),
      });
      setMsg(res.data.created
        ? `Saved as version ${res.data.version}. Run Evaluate to apply it.`
        : `No changes. Still version ${res.data.version}.`);
    });

  const evaluate = () =>
    attempt(async () => {
      const r = (await api.post(`/api/drives/${id}/evaluate`)).data;
      setMsg(`Checked ${r.evaluated} students against version ${r.rule_version}: ${r.eligible} eligible. Review, then publish.`);
    });

  const publish = () =>
    attempt(async () => {
      const r = (await api.post(`/api/drives/${id}/publish`)).data;
      setMsg(`Published ${r.published} decisions. Students can now see them.`);
    });

  const setStatus = (status) =>
    attempt(async () => {
      await api.put(`/api/drives/${id}/status`, { status });
      setMsg(`Drive is now ${status}.`);
    });

  const resolve = (appealId, outcome) =>
    attempt(async () => {
      await api.post(`/api/appeals/${appealId}/resolve`, { outcome, note: notes[appealId] || "" });
      setMsg(`Appeal ${outcome}.`);
    });

  if (!drive) return <p>Loading...</p>;
  const set = (name) => (e) => setForm({ ...form, [name]: e.target.value });

  return (
    <div style={{ maxWidth: 760, margin: "40px auto", padding: "0 16px" }}>
      <Link to="/drives">← All drives</Link>
      <h2>{drive.company_name} - {drive.role_title}</h2>
      <p>
        {new Date(drive.starts_at).toLocaleString()} to {new Date(drive.ends_at).toLocaleString()}{" "}
        | Status:{" "}
        <select value={drive.status} onChange={(e) => setStatus(e.target.value)}>
          <option value="draft">draft</option>
          <option value="open">open</option>
          <option value="closed">closed</option>
        </select>
      </p>
      {msg && <p style={{ color: "crimson" }}>{msg}</p>}

      <h3>Eligibility rules {versions[0] && <small>(current: version {versions[0].version})</small>}</h3>
      <div style={{ display: "grid", gap: 8, marginBottom: 12 }}>
        <input placeholder="Minimum CGPA (e.g. 7)" value={form.min_cgpa} onChange={set("min_cgpa")} />
        <input placeholder="Maximum backlogs (e.g. 0)" value={form.max_backlogs} onChange={set("max_backlogs")} />
        <input placeholder="Batch year (e.g. 2027)" value={form.batch_year} onChange={set("batch_year")} />
        <input placeholder="Allowed branches, comma separated (e.g. CSE, IT)" value={form.branches} onChange={set("branches")} />
        <input placeholder="Required skills, comma separated (e.g. Python, SQL)" value={form.skills} onChange={set("skills")} />
        <label>
          Minimum level for those skills{" "}
          <select value={form.min_state} onChange={set("min_state")}>
            {LEVELS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </label>
        <button onClick={saveRules}>Save rules</button>
      </div>
      {versions.length > 1 && (
        <details style={{ marginBottom: 16 }}>
          <summary>Rule history ({versions.length} versions)</summary>
          {versions.map((v) => (
            <div key={v.version}><small>
              v{v.version} ({new Date(v.created_at).toLocaleString()}): CGPA {v.rules.min_cgpa ?? "-"}, backlogs {v.rules.max_backlogs ?? "-"},
              batch {v.rules.batch_year ?? "-"}, branches {v.rules.branches.join("/") || "-"},
              skills {v.rules.required_skills.map((s) => `${s.name}(${s.min_state})`).join(", ") || "-"}
            </small></div>
          ))}
        </details>
      )}

      <h3>Decisions</h3>
      <button onClick={evaluate}>Evaluate all students</button>{" "}
      <button onClick={publish}>Publish results</button>
      {decisions.length === 0 && <p>No decisions yet.</p>}
      {decisions.map((d) => (
        <div key={d.decision_id} style={{ padding: 10, margin: "10px 0", border: "1px solid #555", borderRadius: 8 }}>
          <b>{d.full_name}</b> <small>{d.email}</small>{" "}
          <span style={{ color: d.eligible ? "limegreen" : "orange" }}>{d.eligible ? "Eligible" : "Not eligible"}</span>{" "}
          <small>| v{d.rule_version} | {d.status}{d.overridden && " | overridden by officer"}</small>
          {d.checks.filter((c) => !c.passed).map((c, i) => <div key={i}><small>✗ {c.message}</small></div>)}
          {d.override_note && <div><small>Officer note: {d.override_note}</small></div>}
          {d.appeal && (
            <div style={{ marginTop: 6 }}>
              <small>Appeal ({d.appeal.status}): {d.appeal.reason}</small>
              {d.appeal.status === "pending" ? (
                <div>
                  <input placeholder="Your note to the student" value={notes[d.appeal.id] || ""}
                    onChange={(e) => setNotes({ ...notes, [d.appeal.id]: e.target.value })} />{" "}
                  <button onClick={() => resolve(d.appeal.id, "overturned")}>Overturn (make eligible)</button>{" "}
                  <button onClick={() => resolve(d.appeal.id, "upheld")}>Uphold decision</button>
                </div>
              ) : (
                d.appeal.officer_note && <div><small>Note: {d.appeal.officer_note}</small></div>
              )}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}