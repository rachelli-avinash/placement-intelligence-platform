import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api, { errorText } from "../api";
import { runPython, warmUp } from "../pyRunner";
import ReportView from "../ReportView";

const box = { padding: 12, margin: "12px 0", border: "1px solid #555", borderRadius: 8 };

function Aptitude({ questions, onSubmit, busy }) {
  const [answers, setAnswers] = useState(() => questions.map(() => null));
  const answered = answers.filter((a) => a !== null).length;

  return (
    <div>
      <h3>Round 1: Aptitude ({questions.length} questions, 1 mark each)</h3>
      {questions.map((q, i) => (
        <div key={i} style={box}>
          <b>{i + 1}. {q.text}</b>
          {q.options.map((o, j) => (
            <div key={j}>
              <label>
                <input type="radio" name={`q${i}`} checked={answers[i] === j}
                  onChange={() => setAnswers(answers.map((a, k) => (k === i ? j : a)))} /> {o}
              </label>
            </div>
          ))}
        </div>
      ))}
      <p>{answered} of {questions.length} answered</p>
      <button disabled={busy} onClick={() => onSubmit("aptitude", { answers })}>Submit aptitude round</button>
    </div>
  );
}

function Coding({ questions, onSubmit, busy }) {
  const [codes, setCodes] = useState(() => questions.map((q) => q.starter));
  const [results, setResults] = useState(() => questions.map(() => null));
  const [running, setRunning] = useState(null);
  const [errors, setErrors] = useState({});

  useEffect(() => {
    warmUp();
  }, []);

  const edit = (i, value) => {
    setCodes(codes.map((c, k) => (k === i ? value : c)));
    setResults(results.map((r, k) => (k === i ? null : r)));
  };

  const run = async (i) => {
    setRunning(i);
    setErrors((e) => ({ ...e, [i]: "" }));
    try {
      const res = await runPython(codes[i], questions[i].fn_name, questions[i].tests);
      setResults((r) => r.map((x, k) => (k === i ? res : x)));
    } catch (err) {
      setResults((r) => r.map((x, k) => (k === i ? questions[i].tests.map(() => false) : x)));
      setErrors((e) => ({ ...e, [i]: err.message }));
    } finally {
      setRunning(null);
    }
  };

  const ready = results.every((r) => r !== null);

  return (
    <div>
      <h3>Round 2: Machine test ({questions.length} questions, 10 marks each)</h3>
      <p><small>
        Write Python. Your code runs inside your own browser, so the first run takes a few seconds while Python loads.
        Use spaces for indentation. Run the tests for each question, then submit.
      </small></p>
      {questions.map((q, i) => (
        <div key={i} style={box}>
          <b>Question {i + 1}</b>
          <p>{q.text}</p>
          <textarea rows={10} style={{ width: "100%", fontFamily: "monospace" }} value={codes[i]}
            onChange={(e) => edit(i, e.target.value)} />
          <div>
            <button onClick={() => run(i)} disabled={running !== null}>
              {running === i ? "Running..." : "Run tests"}
            </button>
          </div>
          {errors[i] && <p style={{ color: "crimson" }}>Error: {errors[i]}</p>}
          {q.tests.map((t, k) => (
            <div key={k}><small>
              {results[i] ? (results[i][k] ? "✓" : "✗") : "·"} {q.fn_name}({t.args.map((a) => JSON.stringify(a)).join(", ")})
              should return {JSON.stringify(t.expected)}
            </small></div>
          ))}
        </div>
      ))}
      <button disabled={!ready || busy}
        onClick={() => onSubmit("coding", { submissions: questions.map((_, i) => ({ code: codes[i], results: results[i] })) })}>
        Submit machine test
      </button>
      {!ready && <small> Run the tests for every question first.</small>}
    </div>
  );
}

function Interview({ questions, onSubmit, busy }) {
  const [answers, setAnswers] = useState(() => questions.map(() => ""));

  return (
    <div>
      <h3>Round 3: Interview ({questions.length} questions)</h3>
      <p><small>Answer in your own words, in a few sentences. Mention the key terms you know.</small></p>
      {questions.map((q, i) => (
        <div key={i} style={box}>
          <b>{i + 1}. {q.text}</b>
          <textarea rows={4} style={{ width: "100%" }} value={answers[i]}
            onChange={(e) => setAnswers(answers.map((a, k) => (k === i ? e.target.value : a)))} />
        </div>
      ))}
      <button disabled={busy} onClick={() => onSubmit("interview", { answers })}>Finish and see my report</button>
    </div>
  );
}

export default function MockDrive() {
  const [roles, setRoles] = useState([]);
  const [role, setRole] = useState("");
  const [history, setHistory] = useState([]);
  const [attempt, setAttempt] = useState(null);
  const [report, setReport] = useState(null);
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const loadHome = async () => {
    const [r, h] = await Promise.all([api.get("/api/mock/roles"), api.get("/api/mock/mine")]);
    setRoles(r.data);
    setHistory(h.data);
    setRole((cur) => cur || r.data[0] || "");
  };

  useEffect(() => {
    loadHome();
  }, []);

  const open = async (id) => {
    const { data } = await api.get(`/api/mock/${id}`);
    if (data.status === "completed") {
      const rep = await api.get(`/api/mock/${id}/report`);
      setAttempt(null);
      setReport(rep.data);
      loadHome();
    } else {
      setReport(null);
      setAttempt(data);
    }
  };

  const start = async () => {
    setBusy(true);
    setMsg("");
    try {
      const { data } = await api.post("/api/mock/start", { role });
      await open(data.id);
    } catch (err) {
      setMsg(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  const submit = async (round, body) => {
    setBusy(true);
    setMsg("");
    try {
      await api.post(`/api/mock/${attempt.id}/${round}`, body);
      await open(attempt.id);
    } catch (err) {
      setMsg(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  const home = () => {
    setReport(null);
    setAttempt(null);
    loadHome();
  };

  return (
    <div style={{ maxWidth: 760, margin: "40px auto", padding: "0 16px" }}>
      {attempt || report ? <button onClick={home}>← Mock drive home</button> : <Link to="/">← Back</Link>}
      <h2>Mock drive</h2>
      {msg && <p style={{ color: "crimson" }}>{msg}</p>}

      {report && <ReportView report={report} />}

      {attempt && attempt.next_round === "aptitude" && (
        <Aptitude key={`${attempt.id}-a`} questions={attempt.questions} onSubmit={submit} busy={busy} />
      )}
      {attempt && attempt.next_round === "coding" && (
        <Coding key={`${attempt.id}-c`} questions={attempt.questions} onSubmit={submit} busy={busy} />
      )}
      {attempt && attempt.next_round === "interview" && (
        <Interview key={`${attempt.id}-i`} questions={attempt.questions} onSubmit={submit} busy={busy} />
      )}

      {!attempt && !report && (
        <>
          <p>Three practice rounds: aptitude, a machine test and an interview. Mock scores are only for you and
            your officer. They never affect drive eligibility.</p>
          {roles.length === 0 ? (
            <p>Your officer has not set up the mock drive questions yet.</p>
          ) : (
            <p>
              Target role{" "}
              <select value={role} onChange={(e) => setRole(e.target.value)}>
                {roles.map((r) => <option key={r}>{r}</option>)}
              </select>{" "}
              <button onClick={start} disabled={busy}>Start or continue mock drive</button>
            </p>
          )}

          <h3>My attempts</h3>
          {history.length === 0 && <p>No attempts yet.</p>}
          {history.map((h) => (
            <div key={h.id} style={{ padding: "6px 0", borderBottom: "1px solid #333" }}>
              {new Date(h.started_at).toLocaleDateString()} | {h.role} |{" "}
              {h.rounds
                ? `Aptitude ${h.rounds.aptitude.score}/${h.rounds.aptitude.total}, Machine ${h.rounds.machine.score}/${h.rounds.machine.total}, Interview ${h.rounds.interview.score}/${h.rounds.interview.total}`
                : "in progress"}{" "}
              <button onClick={() => open(h.id)}>{h.rounds ? "View report" : "Continue"}</button>
            </div>
          ))}
        </>
      )}
    </div>
  );
}