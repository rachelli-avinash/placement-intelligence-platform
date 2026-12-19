import { useAuth } from "../AuthContext";

export default function Dashboard() {
  const { user, logout } = useAuth();

  return (
    <div style={{ maxWidth: 500, margin: "60px auto" }}>
      <h2>Welcome, {user.full_name}</h2>
      <p>Role: {user.role}</p>
      <p>College ID: {user.college_id}</p>
      {user.role === "officer" && <p>You can see officer tools here later.</p>}
      {user.role === "student" && <p>Your skill profile will appear here later.</p>}
      <button onClick={logout}>Logout</button>
    </div>
  );
}