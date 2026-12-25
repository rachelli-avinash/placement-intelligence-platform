import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorText } from "../api";

export default function MyDrives() {
  const [drives, setDrives] = useState(null);
  const [reasons, setReasons] = useState({});
  const [msg, setMsg] = useState("");

  const load = () => api.get("/api/my/drives").then((r) => setDrives(r.data));
  useEffect(() => {
    load();
  }, []);

  const appeal = async (driveId) => {
    try {
      await api.post(`/api/drives/${driveId}/appeal`, { reason: reasons[driveId] || "" });
      setMsg("");
      load();
    } catch (err) {
      setMsg(errorText(err, "Please write at least 10 characters"));
    }
  };

  if (!drives) return <p>Loading...</p>;

  return (
    <div style={{ maxWidth: 700, margin: "40px auto", padding: "0 16px" }}>
      <Link to="/">← Back</Link>
      <h2>My drives</h2>
      {msg && <p style={{ color: "crimson" }}>{msg}</p>}
      {drives.length === 0 && <p>No upcoming drives right now.</p>}
      {drives.map((d) => (
        <div key={d.id} style={{ padding: 12, margin: "12px 0", border: "1px solid #555", borderRadius: 8 }}>
          <b>{d.company_name}</b> - {d.role_title}
          <div><small>
            {new Date(d.starts_at).toLocaleString()}{d.venue && ` | ${d.venue}`}
          </small></div>
          {d.description && <p>{d.description}</p>}

          {!d.decision ? (
            <p><i>Your eligibility has not been published yet.</i></p>
          ) : (
            <>
              <p>
                <b style={{ color: d.decision.eligible ? "limegreen" : "orange" }}>
                  {d.decision.eligible ? "You are eligible" : "You are not eligible"}
                </b>{" "}
                <small>(rules version {d.decision.rule_version})</small>
              </p>
              {d.decision.overridden && <p><small>Decision changed by an officer: {d.decision.override_note}</small></p>}
              {d.decision.checks.map((c, i) => (
                <div key={i}><small>{c.passed ? "✓" : "✗"} {c.message}</small></div>
              ))}

              {!d.decision.eligible && !d.appeal && (
                <div style={{ marginTop: 8 }}>
                  <textarea placeholder="Why should this be reviewed? (at least 10 characters)"
                    value={reasons[d.id] || ""} onChange={(e) => setReasons({ ...reasons, [d.id]: e.target.value })} />
                  <button onClick={() => appeal(d.id)}>Appeal</button>
                </div>
              )}
              {d.appeal && (
                <p><small>
                  Appeal {d.appeal.status}.{d.appeal.officer_note && ` Officer says: ${d.appeal.officer_note}`}
                </small></p>
              )}
            </>
          )}
        </div>
      ))}
    </div>
  );
}