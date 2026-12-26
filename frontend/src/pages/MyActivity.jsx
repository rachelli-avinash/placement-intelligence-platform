import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../api";

export default function MyActivity() {
  const [rows, setRows] = useState(null);

  useEffect(() => {
    api.get("/api/audit/mine").then((r) => setRows(r.data));
  }, []);

  if (!rows) return <p>Loading...</p>;

  return (
    <div style={{ maxWidth: 700, margin: "40px auto", padding: "0 16px" }}>
      <Link to="/">← Back</Link>
      <h2>Activity on my data</h2>
      <p>Everything that was done with your data, and by whom. This record cannot be edited.</p>
      {rows.length === 0 && <p>No activity yet.</p>}
      {rows.map((r) => (
        <div key={r.seq} style={{ padding: "6px 0", borderBottom: "1px solid #333" }}>
          <small>{new Date(r.created_at).toLocaleString()}</small>
          <div>
            {r.summary}
            <small>
              {" "}| by {r.actor_type === "agent" ? `${r.agent_name} (automated)` : r.actor_role || "system"}
            </small>
          </div>
        </div>
      ))}
    </div>
  );
}