import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../api";

import GithubSection from "../GithubSection";
import DiversitySection from "../DiversitySection";

const emptyForm = {
  roll_no: "", branch: "", batch_year: "", cgpa: "", backlogs: 0,
  phone: "", github_username: "", leetcode_username: "", bio: "",
};
const fields = [
  ["roll_no", "Roll number"], ["branch", "Branch (e.g. CSE)"],
  ["batch_year", "Batch year (e.g. 2027)"], ["cgpa", "CGPA"],
  ["backlogs", "Active backlogs"], ["phone", "Phone"],
  ["github_username", "GitHub username"], ["leetcode_username", "LeetCode username"],
];
const num = (v) => (v === "" || v === null ? null : Number(v));
const text = (v) => (v === "" ? null : v);
const box = { display: "grid", gap: 8, marginBottom: 24 };

export default function Profile() {
  const [data, setData] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [msg, setMsg] = useState("");
  const [skill, setSkill] = useState("");
  const [project, setProject] = useState({ title: "", description: "", repo_url: "", tech_stack: "" });
  const [cert, setCert] = useState({ title: "", issuer: "", issue_date: "", credential_url: "" });

  const load = async () => {
    const res = await api.get("/api/profile/me");
    setData(res.data);
    const next = { ...emptyForm };
    for (const key of Object.keys(emptyForm)) next[key] = res.data[key] ?? "";
    setForm(next);
  };

  useEffect(() => {
    load();
  }, []);

  const fail = (err) => {
    const detail = err.response?.data?.detail;
    setMsg(typeof detail === "string" ? detail : "Please check the values you entered");
  };

  const saveProfile = async (e) => {
    e.preventDefault();
    try {
      await api.put("/api/profile/me", {
        roll_no: text(form.roll_no), branch: text(form.branch),
        batch_year: num(form.batch_year), cgpa: num(form.cgpa),
        backlogs: num(form.backlogs) ?? 0, phone: text(form.phone),
        github_username: text(form.github_username),
        leetcode_username: text(form.leetcode_username), bio: text(form.bio),
      });
      setMsg("Profile saved");
      load();
    } catch (err) {
      fail(err);
    }
  };

  const add = async (url, body, reset) => {
    try {
      await api.post(url, body);
      reset();
      setMsg("");
      load();
    } catch (err) {
      fail(err);
    }
  };

  const remove = async (url) => {
    await api.delete(url);
    load();
  };

  const downloadResume = async () => {
    const res = await api.get("/api/profile/resume", { responseType: "blob" });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = "resume.pdf";
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!data) return <p>Loading...</p>;

  return (
    <div style={{ maxWidth: 640, margin: "40px auto", padding: "0 16px" }}>
      <Link to="/">← Back</Link>
      <h2>My Profile</h2>
      {msg && <p style={{ color: "crimson" }}>{msg}</p>}
      <button onClick={downloadResume}>Download resume (PDF)</button>
      <GithubSection />
      <DiversitySection />

      <h3>Details</h3>
      <form onSubmit={saveProfile} style={box}>
        {fields.map(([name, label]) => (
          <input key={name} placeholder={label} value={form[name]}
            onChange={(e) => setForm({ ...form, [name]: e.target.value })} />
        ))}
        <textarea placeholder="Short summary about you" value={form.bio}
          onChange={(e) => setForm({ ...form, bio: e.target.value })} />
        <button type="submit">Save details</button>
      </form>

      <h3>Skills</h3>
      <div style={box}>
        <div>
          {data.skills.map((s) => (
            <span key={s.id} style={{ marginRight: 12 }}>
              {s.name} <small>({s.state})</small>{" "}
              <button onClick={() => remove(`/api/profile/skills/${s.id}`)}>x</button>
            </span>
          ))}
        </div>
        <input placeholder="Add a skill, e.g. Python" value={skill} onChange={(e) => setSkill(e.target.value)} />
        <button onClick={() => skill.trim() && add("/api/profile/skills", { name: skill }, () => setSkill(""))}>
          Add skill
        </button>
      </div>

      <h3>Projects</h3>
      <div style={box}>
        {data.projects.map((p) => (
          <div key={p.id}>
            <b>{p.title}</b> {p.tech_stack && <small>({p.tech_stack})</small>}{" "}
            <button onClick={() => remove(`/api/profile/projects/${p.id}`)}>Delete</button>
          </div>
        ))}
        <input placeholder="Project title" value={project.title} onChange={(e) => setProject({ ...project, title: e.target.value })} />
        <input placeholder="Tech stack" value={project.tech_stack} onChange={(e) => setProject({ ...project, tech_stack: e.target.value })} />
        <input placeholder="Repo URL (https://...)" value={project.repo_url} onChange={(e) => setProject({ ...project, repo_url: e.target.value })} />
        <textarea placeholder="Description" value={project.description} onChange={(e) => setProject({ ...project, description: e.target.value })} />
        <button onClick={() => add("/api/profile/projects",
          { title: project.title, description: text(project.description), repo_url: text(project.repo_url), tech_stack: text(project.tech_stack) },
          () => setProject({ title: "", description: "", repo_url: "", tech_stack: "" }))}>
          Add project
        </button>
      </div>

      <h3>Certificates</h3>
      <div style={box}>
        {data.certificates.map((c) => (
          <div key={c.id}>
            <b>{c.title}</b> {c.issuer && <small>({c.issuer})</small>}{" "}
            <button onClick={() => remove(`/api/profile/certificates/${c.id}`)}>Delete</button>
          </div>
        ))}
        <input placeholder="Certificate title" value={cert.title} onChange={(e) => setCert({ ...cert, title: e.target.value })} />
        <input placeholder="Issued by" value={cert.issuer} onChange={(e) => setCert({ ...cert, issuer: e.target.value })} />
        <input type="date" value={cert.issue_date} onChange={(e) => setCert({ ...cert, issue_date: e.target.value })} />
        <input placeholder="Credential URL (https://...)" value={cert.credential_url} onChange={(e) => setCert({ ...cert, credential_url: e.target.value })} />
        <button onClick={() => add("/api/profile/certificates",
          { title: cert.title, issuer: text(cert.issuer), issue_date: text(cert.issue_date), credential_url: text(cert.credential_url) },
          () => setCert({ title: "", issuer: "", issue_date: "", credential_url: "" }))}>
          Add certificate
        </button>
      </div>
    </div>
  );
}