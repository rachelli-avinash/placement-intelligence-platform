import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorText } from "../api";

const empty = { company_name: "", role_title: "", venue: "", description: "", starts_at: "", ends_at: "" };

export default function OfficerDrives() {
  const [drives, setDrives] = useState([]);
  const [form, setForm] = useState(empty);
  const [error, setError] = useState("");

  const load = () => api.get("/api/drives").then((r) => setDrives(r.data));
  useEffect(() => {
    load();
  }, []);

  const set = (name) => (e) => setForm({ ...form, [name]: e.target.value });

  const create = async (e) => {
    e.preventDefault();
    setError("");
    if (!form.starts_at || !form.ends_at) return setError("Please choose start and end times");
    try {
      await api.post("/api/drives", {
        ...form,
        venue: form.venue || null,
        description: form.description || null,
        starts_at: new Date(form.starts_at).toISOString(),
        ends_at: new Date(form.ends_at).toISOString(),
      });
      setForm(empty);
      load();
    } catch (err) {
      setError(errorText(err, "Please check the details"));
    }
  };

  return (
    <div style={{ maxWidth: 700, margin: "40px auto", padding: "0 16px" }}>
      <Link to="/">← Back</Link>
      <h2>Placement drives</h2>

      <form onSubmit={create} style={{ display: "grid", gap: 8, marginBottom: 24 }}>
        <h3>New drive</h3>
        {error && <p style={{ color: "crimson" }}>{error}</p>}
        <input placeholder="Company" value={form.company_name} onChange={set("company_name")} />
        <input placeholder="Role (e.g. Backend Developer)" value={form.role_title} onChange={set("role_title")} />
        <input placeholder="Venue" value={form.venue} onChange={set("venue")} />
        <textarea placeholder="Description" value={form.description} onChange={set("description")} />
        <label>Starts <input type="datetime-local" value={form.starts_at} onChange={set("starts_at")} /></label>
        <label>Ends <input type="datetime-local" value={form.ends_at} onChange={set("ends_at")} /></label>
        <button type="submit">Create drive</button>
      </form>

      {drives.length === 0 && <p>No drives yet.</p>}
      {drives.map((d) => (
        <div key={d.id} style={{ padding: 12, margin: "10px 0", border: "1px solid #555", borderRadius: 8 }}>
          <b>{d.company_name}</b> - {d.role_title} <small>[{d.status}]</small>
          <div><small>
            {new Date(d.starts_at).toLocaleString()} to {new Date(d.ends_at).toLocaleString()}
            {d.venue && ` | ${d.venue}`} | Rules: {d.rule_version ? `version ${d.rule_version}` : "not set"}
          </small></div>
          <Link to={`/drives/${d.id}`}>Manage</Link>
        </div>
      ))}
    </div>
  );
}