import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api, { errorText } from "../api";

export default function MyJobs() {
  const navigate = useNavigate();
  const [jobs, setJobs] = useState(null);
  const [busy, setBusy] = useState(null);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    api.get("/api/my/jobs").then((r) => setJobs(r.data));
  }, []);

  const build = async (id) => {
    setBusy(id);
    setMsg("");
    try {
      await api.post(`/api/my/jobs/${id}/path`);
      navigate("/my-paths");
    } catch (err) {
      setMsg(errorText(err));
    } finally {
      setBusy(null);
    }
  };

  if (!jobs) return <p>Loading...</p>;

  return (
    <div style={{ maxWidth: 720, margin: "40px auto", padding: "0 16px" }}>
      <Link to="/">← Back</Link>
      <h2>Best-fit companies</h2>
      <p><small>
        Match is worked out from your proof, not from what you claim: Verified counts 100%, Evidence-linked 60%,
        Observed 30%, Expired 30%, and Claimed 0%. Must-have skills count double.
      </small></p>
      {msg && <p style={{ color: "crimson" }}>{msg}</p>}
      {jobs.length === 0 && <p>No jobs have been published for your college yet.</p>}

      {jobs.map((j) => (
        <div key={j.id} style={{ padding: 12, margin: "14px 0", border: "1px solid #555", borderRadius: 8 }}>
          <div>
            <b style={{ fontSize: 18 }}>{j.company_name}</b> - {j.role_title}{" "}
            <b style={{ color: j.match >= 70 ? "limegreen" : j.match >= 40 ? "orange" : "tomato" }}>{j.match}% match</b>
          </div>
          {j.skills.map((s) => (
            <div key={s.skill}>
              <small>
                {s.closed ? "✓" : "✗"} <b>{s.skill}</b> ({s.importance === "must" ? "must have" : "nice to have"}): {s.message}
              </small>
            </div>
          ))}
          {j.gaps > 0 ? (
            <p>
              <button onClick={() => build(j.id)} disabled={busy === j.id}>
                {busy === j.id ? "Building..." : j.has_path ? "Rebuild my learning path" : "Build my learning path"}
              </button>
            </p>
          ) : (
            <p><small>You have verified proof for every skill this role needs.</small></p>
          )}
        </div>
      ))}
    </div>
  );
}