import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../api";

const LABEL = { claimed: "Claimed", observed: "Observed", evidence_linked: "Evidence-linked", verified: "Verified", expired: "Expired" };

export default function MyPaths() {
  const [paths, setPaths] = useState(null);

  useEffect(() => {
    api.get("/api/my/paths").then((r) => setPaths(r.data));
  }, []);

  if (!paths) return <p>Loading...</p>;

  return (
    <div style={{ maxWidth: 720, margin: "40px auto", padding: "0 16px" }}>
      <Link to="/">← Back</Link>
      <h2>My learning paths</h2>
      <p><small>
        Tasks are suggestions. A skill only changes when real proof appears: push your code to GitHub, then press
        "Re-check my skills" on the <Link to="/skills">My skills</Link> page.
      </small></p>
      {paths.length === 0 && <p>No paths yet. Open <Link to="/my-jobs">Best-fit companies</Link> and build one.</p>}

      {paths.map((p) => (
        <div key={p.id} style={{ padding: 12, margin: "14px 0", border: "1px solid #555", borderRadius: 8 }}>
          <b style={{ fontSize: 18 }}>{p.role_title} at {p.company_name}</b>
          <div><small>
            {p.closed} of {p.total} gaps closed | tasks suggested by {p.source === "ai" ? "AI" : "a built-in template"} on{" "}
            {new Date(p.created_at).toLocaleDateString()}
          </small></div>

          {p.items.map((it) => (
            <div key={it.skill} style={{ margin: "12px 0", paddingTop: 8, borderTop: "1px solid #333" }}>
              <b>{it.skill}</b>{" "}
              <small>
                ({it.importance === "must" ? "must have" : "nice to have"}) | now: {LABEL[it.current_state] || "Not on profile"}
                {it.closed && " | gap closed"}
              </small>
              <div><small><i>{it.proof_hint}</i></small></div>
              {it.tasks.map((t, i) => (
                <div key={i} style={{ marginTop: 6 }}>
                  <b>{t.title}</b> <small>({t.type}, about {t.hours} hours)</small>
                  <div><small>{t.description}</small></div>
                </div>
              ))}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}