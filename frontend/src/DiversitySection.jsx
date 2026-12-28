import { useEffect, useState } from "react";
import api from "./api";

const GENDERS = [["", "Not selected"], ["female", "Female"], ["male", "Male"], ["other", "Other"], ["prefer_not_to_say", "Prefer not to say"]];
const CATEGORIES = [["", "Not selected"], ["general", "General"], ["ews", "EWS"], ["obc", "OBC"], ["sc", "SC"], ["st", "ST"], ["other", "Other"], ["prefer_not_to_say", "Prefer not to say"]];

export default function DiversitySection() {
  const [form, setForm] = useState({ gender: "", category: "" });
  const [msg, setMsg] = useState("");

  useEffect(() => {
    api.get("/api/profile/demographics").then((r) =>
      setForm({ gender: r.data.gender || "", category: r.data.category || "" }));
  }, []);

  const save = async () => {
    await api.put("/api/profile/demographics", { gender: form.gender || null, category: form.category || null });
    setMsg("Saved.");
  };

  const select = (key, options) => (
    <select value={form[key]} onChange={(e) => setForm({ ...form, [key]: e.target.value })}>
      {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
    </select>
  );

  return (
    <div style={{ margin: "24px 0", padding: 16, border: "1px solid #666", borderRadius: 8 }}>
      <h3>Optional: fairness information</h3>
      <p><small>
        You do not have to fill this in. If you do, it is used only for anonymous group statistics that check
        whether placement results are fair. It is never used to decide eligibility, never shown to recruiters and
        never added to your resume. You can change or remove it at any time.
      </small></p>
      <div style={{ display: "grid", gap: 8 }}>
        <label>Gender {select("gender", GENDERS)}</label>
        <label>Category {select("category", CATEGORIES)}</label>
        <div><button onClick={save}>Save</button> {msg && <small>{msg}</small>}</div>
      </div>
    </div>
  );
}