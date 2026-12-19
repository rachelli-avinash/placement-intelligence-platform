import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api from "../api";

export default function Register() {
  const navigate = useNavigate();
  const [colleges, setColleges] = useState([]);
  const [form, setForm] = useState({ full_name: "", email: "", password: "", college_id: "" });
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/api/colleges").then((res) => setColleges(res.data));
  }, []);

  const change = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    try {
      await api.post("/api/auth/register", { ...form, college_id: Number(form.college_id) });
      navigate("/login");
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(typeof detail === "string" ? detail : "Please check your details");
    }
  };

  return (
    <form onSubmit={submit} style={{ maxWidth: 320, margin: "60px auto", display: "grid", gap: 10 }}>
      <h2>Student Registration</h2>
      {error && <p style={{ color: "red" }}>{error}</p>}
      <input name="full_name" placeholder="Full name" onChange={change} />
      <input name="email" placeholder="Email" onChange={change} />
      <input name="password" type="password" placeholder="Password (min 8 characters)" onChange={change} />
      <select name="college_id" onChange={change} defaultValue="">
        <option value="" disabled>Select your college</option>
        {colleges.map((c) => (
          <option key={c.id} value={c.id}>{c.name}</option>
        ))}
      </select>
      <button type="submit">Register</button>
      <p>Already registered? <Link to="/login">Login</Link></p>
    </form>
  );
}