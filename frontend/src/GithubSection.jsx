import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import api from "./api";

const topLanguages = (languages = {}) =>
  Object.entries(languages)
    .sort((a, b) => b[1] - a[1])
    .slice(0, 3)
    .map(([name]) => name)
    .join(", ");

export default function GithubSection() {
  const [status, setStatus] = useState(null);
  const [repos, setRepos] = useState([]);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [params, setParams] = useSearchParams();

  const load = async () => {
    const s = await api.get("/api/github/status");
    setStatus(s.data);
    if (s.data.connected) {
      const r = await api.get("/api/github/repos");
      setRepos(r.data);
    } else {
      setRepos([]);
    }
  };

  useEffect(() => {
    const result = params.get("github");
    if (result === "connected") setMsg("GitHub connected and repositories imported.");
    if (result === "error") setMsg("GitHub connection failed. Please try again.");
    if (result) setParams({}, { replace: true });
    load();
  }, []);

  const connect = async () => {
    const res = await api.get("/api/github/connect");
    window.location.href = res.data.url;
  };

  const refresh = async () => {
    setBusy(true);
    try {
      await api.post("/api/github/sync");
      await load();
      setMsg("Repositories refreshed.");
    } catch (err) {
      setMsg(err.response?.data?.detail || "Refresh failed.");
    } finally {
      setBusy(false);
    }
  };

  const disconnect = async () => {
    if (!window.confirm("Disconnect GitHub? Imported repositories will be deleted from your profile.")) return;
    await api.delete("/api/github/connection");
    setMsg("GitHub disconnected. Your data was removed.");
    load();
  };

  if (!status) return null;

  return (
    <div style={{ margin: "24px 0", padding: 16, border: "1px solid #666", borderRadius: 8 }}>
      <h3>GitHub</h3>
      {msg && <p>{msg}</p>}

      {!status.connected ? (
        <>
          <p>
            If you connect, we get <b>read-only</b> access to your <b>public</b> repositories. We read repository
            names, languages and activity to build skill evidence. We never read private repositories and never
            change anything. You can disconnect at any time, and your imported data is deleted.
          </p>
          <button onClick={connect}>Connect GitHub</button>
        </>
      ) : (
        <>
          <p>
            Connected as <b>{status.github_login}</b> | {status.repo_count} repositories imported
            {status.last_synced_at && <> | Last updated {new Date(status.last_synced_at).toLocaleString()}</>}
          </p>
          <button onClick={refresh} disabled={busy}>{busy ? "Refreshing..." : "Refresh"}</button>{" "}
          <button onClick={disconnect}>Disconnect</button>
          {repos.map((r) => (
            <div key={r.id} style={{ marginTop: 8 }}>
              <a href={r.url} target="_blank" rel="noreferrer"><b>{r.title}</b></a>{" "}
              <small>{topLanguages(r.data.languages)}</small>
              {r.data.description && <div><small>{r.data.description}</small></div>}
            </div>
          ))}
        </>
      )}
    </div>
  );
}