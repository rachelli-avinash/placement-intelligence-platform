import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorText } from "../api";

export default function OfficerOutcomes() {
  const [drives, setDrives] = useState([]);
  const [driveId, setDriveId] = useState("");
  const [cands, setCands] = useState([]);
  const [ctc, setCtc] = useState({});
  const [students, setStudents] = useState([]);
  const [study, setStudy] = useState({});
  const [msg, setMsg] = useState("");

  const loadStudents = () => api.get("/api/outcomes/students").then((r) => setStudents(r.data));
  const loadCands = (id) => (id ? api.get(`/api/drives/${id}/candidates`).then((r) => setCands(r.data)) : setCands([]));

  useEffect(() => {
    api.get("/api/drives").then((r) => {
      setDrives(r.data);
      if (r.data[0]) setDriveId(String(r.data[0].id));
    });
    loadStudents();
  }, []);

  useEffect(() => {
    loadCands(driveId);
  }, [driveId]);

  const run = async (fn) => {
    try {
      setMsg("");
      await fn();
    } catch (err) {
      setMsg(errorText(err));
    }
  };

  const setStage = (c, stage) =>
    run(async () => {
      await api.put(`/api/drives/${driveId}/candidates/${c.user_id}`, {
        stage, ctc_lpa: stage === "offered" ? Number(ctc[c.user_id]) || null : null,
      });
      loadCands(driveId);
    });

  const saveStudy = (s) =>
    run(async () => {
      const v = study[s.user_id] || {};
      await api.put(`/api/outcomes/higher-studies/${s.user_id}`, { institution: v.institution || "", program: v.program || null });
      loadStudents();
    });

  const clearStudy = (s) =>
    run(async () => {
      await api.delete(`/api/outcomes/higher-studies/${s.user_id}`);
      loadStudents();
    });

  return (
    <div style={{ maxWidth: 820, margin: "40px auto", padding: "0 16px" }}>
      <Link to="/">← Back</Link>
      <h2>Shortlists and offers</h2>
      <p><small>Only students with a published, eligible decision for the drive appear here. Every change is written to the audit log.</small></p>
      {msg && <p style={{ color: "crimson" }}>{msg}</p>}
      <select value={driveId} onChange={(e) => setDriveId(e.target.value)}>
        {drives.map((d) => <option key={d.id} value={d.id}>{d.company_name} - {d.role_title}</option>)}
      </select>
      {cands.length === 0 && <p>No eligible students with published decisions for this drive.</p>}
      {cands.map((c) => (
        <div key={c.user_id} style={{ padding: "6px 0", borderBottom: "1px solid #333" }}>
          <b>{c.full_name}</b> <small>currently: {c.stage}{c.ctc_lpa && ` (${c.ctc_lpa} LPA)`}</small>
          <div>
            <button onClick={() => setStage(c, "shortlisted")}>Shortlist</button>{" "}
            <input style={{ width: 90 }} placeholder="LPA" value={ctc[c.user_id] ?? ""}
              onChange={(e) => setCtc({ ...ctc, [c.user_id]: e.target.value })} />{" "}
            <button onClick={() => setStage(c, "offered")}>Offer</button>{" "}
            <button onClick={() => setStage(c, "rejected")}>Reject</button>{" "}
            <button onClick={() => setStage(c, "none")}>Clear</button>
          </div>
        </div>
      ))}

      <h2 style={{ marginTop: 32 }}>Higher studies</h2>
      {students.map((s) => (
        <div key={s.user_id} style={{ padding: "6px 0", borderBottom: "1px solid #333" }}>
          <b>{s.full_name}</b>{" "}
          {s.institution ? (
            <>
              <small>{s.institution}{s.program && `, ${s.program}`}</small>{" "}
              <button onClick={() => clearStudy(s)}>Remove</button>
            </>
          ) : (
            <>
              <input placeholder="Institution" onChange={(e) => setStudy({ ...study, [s.user_id]: { ...study[s.user_id], institution: e.target.value } })} />{" "}
              <input placeholder="Program" onChange={(e) => setStudy({ ...study, [s.user_id]: { ...study[s.user_id], program: e.target.value } })} />{" "}
              <button onClick={() => saveStudy(s)}>Record</button>
            </>
          )}
        </div>
      ))}
    </div>
  );
}