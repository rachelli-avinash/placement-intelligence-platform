import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../api";

const GROUPS = [
  ["", "All events"], ["skill", "Skills"], ["eligibility", "Eligibility decisions"],
  ["decisions", "Publishing"], ["appeal", "Appeals"], ["drive", "Drives"], ["rules", "Rules"],
  ["github", "GitHub and consent"], ["profile", "Profile changes"], ["data", "Data access"],
  ["auth", "Sign-ins"], ["user", "Accounts"],
];
const PAGE = 30;

const who = (e) => {
  if (e.actor_type === "agent") {
    return `${e.agent_name}${e.actor_name ? ` (run by ${e.actor_name})` : ""}`;
  }
  return e.actor_name ? `${e.actor_name} (${e.actor_role})` : "System";
};

export default function OfficerReview() {
  const [queue, setQueue] = useState(null);
  const [logs, setLogs] = useState([]);
  const [filter, setFilter] = useState("");
  const [more, setMore] = useState(false);
  const [check, setCheck] = useState(null);
  const [busy, setBusy] = useState(false);

  const loadLogs = async (reset, before) => {
    const params = { limit: PAGE };
    if (filter) params.action = filter;
    if (before) params.before_seq = before;
    const { data } = await api.get("/api/audit", { params });
    setLogs((old) => (reset ? data : [...old, ...data]));
    setMore(data.length === PAGE);
  };

  useEffect(() => {
    api.get("/api/approvals").then((r) => setQueue(r.data));
  }, []);

  useEffect(() => {
    loadLogs(true);
  }, [filter]);

  const verify = async () => {
    setBusy(true);
    try {
      const { data } = await api.get("/api/audit/verify");
      setCheck(data);
    } finally {
      setBusy(false);
    }
  };

  const empty = queue && queue.appeals.length === 0 && queue.unpublished.length === 0;

  return (
    <div style={{ maxWidth: 820, margin: "40px auto", padding: "0 16px" }}>
      <Link to="/">← Back</Link>
      <h2>Review queue</h2>
      {!queue && <p>Loading...</p>}
      {empty && <p>Nothing is waiting for your review.</p>}

      {queue?.unpublished.map((u) => (
        <div key={u.drive_id} style={{ padding: 10, margin: "8px 0", border: "1px solid #555", borderRadius: 8 }}>
          <b>{u.company_name}</b> - {u.role_title}: {u.drafts} draft decisions ({u.eligible} eligible) wait for your approval.{" "}
          <Link to={`/drives/${u.drive_id}`}>Review and publish</Link>
        </div>
      ))}
      {queue?.appeals.map((a) => (
        <div key={a.appeal_id} style={{ padding: 10, margin: "8px 0", border: "1px solid #555", borderRadius: 8 }}>
          <b>Appeal</b> from {a.student} for {a.company_name}: <i>{a.reason}</i>{" "}
          <Link to={`/drives/${a.drive_id}`}>Decide</Link>
        </div>
      ))}

      <h2 style={{ marginTop: 32 }}>Audit log</h2>
      <p>
        <button onClick={verify} disabled={busy}>{busy ? "Checking..." : "Verify log integrity"}</button>{" "}
        <select value={filter} onChange={(e) => setFilter(e.target.value)}>
          {GROUPS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
      </p>
      {check && (
        check.ok ? (
          <p style={{ color: "limegreen" }}>
            Chain intact: {check.checked} entries verified.
            {check.head_hash && <> Latest hash: <code>{check.head_hash.slice(0, 16)}...</code></>}
          </p>
        ) : (
          <p style={{ color: "crimson" }}>
            Tampering detected at entry #{check.first_bad_seq}: {check.problem}
          </p>
        )
      )}

      {logs.map((e) => (
        <div key={e.seq} style={{ padding: "6px 0", borderBottom: "1px solid #333" }}>
          <small>#{e.seq} | {new Date(e.created_at).toLocaleString()} | <code>{e.action}</code> | {e.hash}</small>
          <div>
            {e.summary}
            <small>
              {" "}| by {who(e)}{e.subject_name && ` | about ${e.subject_name}`}
            </small>
          </div>
        </div>
      ))}
      {logs.length === 0 && <p>No events.</p>}
      {more && (
        <p><button onClick={() => loadLogs(false, logs[logs.length - 1].seq)}>Load older</button></p>
      )}
    </div>
  );
}