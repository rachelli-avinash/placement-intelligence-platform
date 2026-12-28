import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorText } from "../api";
import ReportView from "../ReportView";

const blankApt = { topic: "", text: "", o0: "", o1: "", o2: "", o3: "", correct: "0" };
const blankInt = { role: "", topic: "", text: "", keywords: "" };

export default function OfficerMock() {
  const [attempts, setAttempts] = useState([]);
  const [questions, setQuestions] = useState([]);
  const [kind, setKind] = useState("");
  const [report, setReport] = useState(null);
  const [apt, setApt] = useState(blankApt);
  const [intq, setIntq] = useState(blankInt);
  const [msg, setMsg] = useState("");

  const loadAttempts = () => api.get("/api/mock-admin/attempts").then((r) => setAttempts(r.data));
  const loadQuestions = () =>
    api.get("/api/mock-admin/questions", { params: kind ? { kind } : {} }).then((r) => setQuestions(r.data));

  useEffect(() => {
    loadAttempts();
  }, []);
  useEffect(() => {
    loadQuestions();
  }, [kind]);

  const view = async (id) => {
    const { data } = await api.get(`/api/mock-admin/attempts/${id}`);
    setReport(data);
    window.scrollTo(0, 0);
  };

  const toggle = async (q) => {
    await api.put(`/api/mock-admin/questions/${q.id}/active`, { active: !q.active });
    loadQuestions();
  };

  const add = async (body, reset) => {
    try {
      await api.post("/api/mock-admin/questions", body);
      reset();
      setMsg("Question added.");
      loadQuestions();
    } catch (err) {
      setMsg(errorText(err, "Please check the question details"));
    }
  };

  const addApt = () =>
    add({
      kind: "aptitude", topic: apt.topic, text: apt.text,
      options: [apt.o0, apt.o1, apt.o2, apt.o3], correct_index: Number(apt.correct),
    }, () => setApt(blankApt));

  const addInt = () =>
    add({
      kind: "interview", topic: intq.topic, role: intq.role || null, text: intq.text,
      keywords: intq.keywords.split(",").map((k) => k.trim()).filter(Boolean),
    }, () => setIntq(blankInt));

  return (
    <div style={{ maxWidth: 820, margin: "40px auto", padding: "0 16px" }}>
      <Link to="/">← Back</Link>
      {report && (
        <div style={{ margin: "16px 0", padding: 12, border: "1px solid #555", borderRadius: 8 }}>
          <button onClick={() => setReport(null)}>Close report</button>
          <ReportView report={report} />
        </div>
      )}

      <h2>Student mock drive results</h2>
      {attempts.length === 0 && <p>No attempts yet.</p>}
      {attempts.map((a) => (
        <div key={a.id} style={{ padding: "6px 0", borderBottom: "1px solid #333" }}>
          <b>{a.student}</b> | {a.role} | {new Date(a.started_at).toLocaleDateString()} |{" "}
          {a.rounds
            ? `A ${a.rounds.aptitude.score}/${a.rounds.aptitude.total}, M ${a.rounds.machine.score}/${a.rounds.machine.total}, I ${a.rounds.interview.score}/${a.rounds.interview.total}`
            : "in progress"}{" "}
          {a.rounds && <button onClick={() => view(a.id)}>View report</button>}
        </div>
      ))}

      <h2 style={{ marginTop: 32 }}>Question bank</h2>
      {msg && <p style={{ color: "crimson" }}>{msg}</p>}
      <p>
        <select value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="">All questions</option>
          <option value="aptitude">Aptitude</option>
          <option value="coding">Machine test (coding)</option>
          <option value="interview">Interview</option>
        </select>
        <small> Aptitude questions you add are mixed with randomly generated ones. Coding questions can be added through /docs.</small>
      </p>
      {questions.map((q) => (
        <div key={q.id} style={{ padding: "6px 0", borderBottom: "1px solid #333", opacity: q.active ? 1 : 0.5 }}>
          <small>[{q.kind}] {q.topic}{q.role && ` | ${q.role}`}{q.tests > 0 && ` | ${q.tests} tests`}</small>
          <div>{q.text} <button onClick={() => toggle(q)}>{q.active ? "Disable" : "Enable"}</button></div>
        </div>
      ))}

      <h3 style={{ marginTop: 24 }}>Add an aptitude question</h3>
      <div style={{ display: "grid", gap: 6 }}>
        <input placeholder="Topic (e.g. Logical reasoning)" value={apt.topic} onChange={(e) => setApt({ ...apt, topic: e.target.value })} />
        <textarea placeholder="Question" value={apt.text} onChange={(e) => setApt({ ...apt, text: e.target.value })} />
        {[0, 1, 2, 3].map((i) => (
          <input key={i} placeholder={`Option ${i + 1}`} value={apt[`o${i}`]} onChange={(e) => setApt({ ...apt, [`o${i}`]: e.target.value })} />
        ))}
        <label>Correct option{" "}
          <select value={apt.correct} onChange={(e) => setApt({ ...apt, correct: e.target.value })}>
            {[0, 1, 2, 3].map((i) => <option key={i} value={i}>Option {i + 1}</option>)}
          </select>
        </label>
        <button onClick={addApt}>Add aptitude question</button>
      </div>

      <h3 style={{ marginTop: 24 }}>Add an interview question</h3>
      <div style={{ display: "grid", gap: 6 }}>
        <input placeholder="Role (e.g. Backend Developer)" value={intq.role} onChange={(e) => setIntq({ ...intq, role: e.target.value })} />
        <input placeholder="Topic (e.g. SQL)" value={intq.topic} onChange={(e) => setIntq({ ...intq, topic: e.target.value })} />
        <textarea placeholder="Question" value={intq.text} onChange={(e) => setIntq({ ...intq, text: e.target.value })} />
        <input placeholder="Keywords, comma separated. Use | for alternatives (e.g. index, faster|speed, unique)"
          value={intq.keywords} onChange={(e) => setIntq({ ...intq, keywords: e.target.value })} />
        <button onClick={addInt}>Add interview question</button>
      </div>
    </div>
  );
}