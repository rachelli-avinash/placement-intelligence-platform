import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../api";

const LABEL = {
  claimed: "Claimed", observed: "Observed", evidence_linked: "Evidence-linked",
  verified: "Verified", expired: "Expired",
};
const COLOR = {
  claimed: "#6b7280", observed: "#2563eb", evidence_linked: "#7c3aed",
  verified: "#16a34a", expired: "#d97706",
};
const fmt = (d) => (d ? new Date(d).toLocaleDateString() : "");

export default function Skills() {
  const [skills, setSkills] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const res = await api.get("/api/skills/me");
    setSkills(res.data);
  };

  useEffect(() => {
    load();
  }, []);

  const recheck = async () => {
    setBusy(true);
    try {
      const res = await api.post("/api/skills/refresh");
      setSkills(res.data);
    } finally {
      setBusy(false);
    }
  };

  if (!skills) return <p>Loading...</p>;

  return (
    <div style={{ maxWidth: 700, margin: "40px auto", padding: "0 16px" }}>
      <Link to="/">← Back</Link>
      <h2>My skills</h2>
      <p>
        A skill is only <b>Verified</b> when there is proof behind it. Add skills on your{" "}
        <Link to="/profile">profile</Link> and connect GitHub to collect evidence.
      </p>
      <button onClick={recheck} disabled={busy}>{busy ? "Checking..." : "Re-check my skills"}</button>

      {skills.length === 0 && <p>No skills yet. Add some on your profile.</p>}

      {skills.map((s) => (
        <div key={s.id} style={{ margin: "16px 0", padding: 12, border: "1px solid #555", borderRadius: 8 }}>
          <div>
            <b style={{ fontSize: 18 }}>{s.name}</b>{" "}
            <span style={{ background: COLOR[s.state], color: "white", padding: "2px 8px", borderRadius: 12, fontSize: 13 }}>
              {LABEL[s.state]}
            </span>{" "}
            <small>Confidence {Math.round(s.confidence * 100)}%</small>
            {s.source === "detected" && <small> | found by the system</small>}
          </div>
          <p style={{ margin: "6px 0" }}>{s.reason}</p>
          {s.attested_by && <small>Attested by {s.attested_by}. </small>}
          {s.expires_at && <small>Expires {fmt(s.expires_at)}</small>}
          {s.evidence.map((e, i) => (
            <div key={i}>
              <small>
                <a href={e.url} target="_blank" rel="noreferrer">{e.title}</a>{" "}
                {e.code_bytes > 0 ? `(${(e.code_bytes / 1024).toFixed(1)} KB)` : "(keyword match)"}
              </small>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}