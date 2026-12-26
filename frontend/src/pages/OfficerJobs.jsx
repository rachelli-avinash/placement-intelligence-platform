import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorText } from "../api";

const list = (t) => t.split(",").map((x) => x.trim()).filter(Boolean);
const names = (skills, imp) => skills.filter((s) => s.importance === imp).map((s) => s.name).join(", ");

function JobCard({ job, reload, setMsg }) {
  const [must, setMust] = useState("");
  const [nice, setNice] = useState("");

  useEffect(() => {
    setMust(names(job.required_skills, "must"));
    setNice(names(job.required_skills, "nice"));
  }, [job]);

  const run = async (fn, ok) => {
    try {
      await fn();
      setMsg(ok);
      reload();
    } catch (err) {
      setMsg(errorText(err));
    }
  };

  const save = () =>
    run(
      () => api.put(`/api/jobs/${job.id}/skills`, {
        required_skills: [
          ...list(must).map((name) => ({ name, importance: "must" })),
          ...list(nice).map((name) => ({ name, importance: "nice" })),
        ],
      }),
      "Skills saved. Approve the job again so students can see it."
    );

  const approve = () => run(() => api.post(`/api/jobs/${job.id}/approve`), "Approved. Students can now see this job.");

  return (
    <div style={{ padding: 12, margin: "12px 0", border: "1px solid #555", borderRadius: 8 }}>
      <b>{job.company_name}</b> - {job.role_title}{" "}
      <small>[{job.status}] skills found by {job.extracted_by === "ai" ? "AI" : "keyword rules"}</small>
      <div style={{ display: "grid", gap: 6, marginTop: 8 }}>
        <label>Must have (comma separated)
          <input style={{ width: "100%" }} value={must} onChange={(e) => setMust(e.target.value)} />
        </label>
        <label>Nice to have
          <input style={{ width: "100%" }} value={nice} onChange={(e) => setNice(e.target.value)} />
        </label>
        <div>
          <button onClick={save}>Save skills</button>{" "}
          {job.status === "draft" && <button onClick={approve}>Approve for students</button>}
        </div>
      </div>
    </div>
  );
}

export default function OfficerJobs() {
  const [jobs, setJobs] = useState([]);
  const [demand, setDemand] = useState(null);
  const [form, setForm] = useState({ company_name: "", role_title: "", jd_text: "" });
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const [j, d] = await Promise.all([api.get("/api/jobs"), api.get("/api/demand")]);
    setJobs(j.data);
    setDemand(d.data);
  };

  useEffect(() => {
    load();
  }, []);

  const create = async (e) => {
    e.preventDefault();
    setBusy(true);
    setMsg("");
    try {
      await api.post("/api/jobs", form);
      setForm({ company_name: "", role_title: "", jd_text: "" });
      setMsg("Job description analysed. Check the skills below, then approve.");
      load();
    } catch (err) {
      setMsg(errorText(err, "Please check the details (the description needs at least 30 characters)"));
    } finally {
      setBusy(false);
    }
  };

  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  return (
    <div style={{ maxWidth: 780, margin: "40px auto", padding: "0 16px" }}>
      <Link to="/">← Back</Link>
      <h2>Industry demand vs your batch</h2>
      {demand && demand.jobs === 0 && <p>Approve some job descriptions below to see which skills the industry asks for.</p>}
      {demand && demand.jobs > 0 && (
        <>
          <p><small>
            Based on {demand.jobs} approved jobs and {demand.students} students. A skill is flagged when at least
            30% of jobs ask for it but fewer than 25% of students have it verified.
          </small></p>
          {demand.skills.map((r) => (
            <div key={r.skill} style={{ padding: "6px 0", borderBottom: "1px solid #333" }}>
              <b style={{ color: r.alert ? "orange" : "inherit" }}>{r.skill}</b>{" "}
              asked in {r.jobs_pct}% of jobs | verified in {r.verified_pct}% of students ({r.verified} of {demand.students})
              | evidence-linked or better {r.linked_pct}%
              {r.alert && <b style={{ color: "orange" }}> | Consider training</b>}
            </div>
          ))}
        </>
      )}

      <h2 style={{ marginTop: 32 }}>Job descriptions</h2>
      {msg && <p style={{ color: "crimson" }}>{msg}</p>}
      <form onSubmit={create} style={{ display: "grid", gap: 8 }}>
        <input placeholder="Company" value={form.company_name} onChange={set("company_name")} />
        <input placeholder="Role (e.g. Backend Developer)" value={form.role_title} onChange={set("role_title")} />
        <textarea rows={6} placeholder="Paste the job description here" value={form.jd_text} onChange={set("jd_text")} />
        <button type="submit" disabled={busy}>{busy ? "Analysing..." : "Analyse job description"}</button>
      </form>
      {jobs.map((j) => <JobCard key={j.id} job={j} reload={load} setMsg={setMsg} />)}
    </div>
  );
}