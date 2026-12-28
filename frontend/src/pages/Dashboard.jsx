import { useAuth } from "../AuthContext";
import { Link } from "react-router-dom";

export default function Dashboard() {
  const { user, logout } = useAuth();

  return (
    <div style={{ maxWidth: 500, margin: "60px auto" }}>
      <h2>Welcome, {user.full_name}</h2>
      <p>Role: {user.role}</p>
      <p>College ID: {user.college_id}</p>
      {user.role === "officer" && (
        <p>
          <Link to="/reports">Placement dashboard</Link> | <Link to="/drives">Manage drives</Link> |{" "}
          <Link to="/outcomes">Shortlists and offers</Link> | <Link to="/jobs">Jobs and skill demand</Link> |{" "}
          <Link to="/mock-admin">Mock drive</Link> | <Link to="/review">Review queue and audit log</Link>
        </p>
      )}
      {user.role === "student" && (
        <p>
          <Link to="/profile">My profile</Link> | <Link to="/skills">My skills</Link> |{" "}
          <Link to="/my-jobs">Best-fit companies</Link> | <Link to="/my-paths">My learning paths</Link> |{" "}
          <Link to="/mock">Mock drive</Link> | <Link to="/my-drives">My drives</Link> | <Link to="/my-activity">My activity</Link>
        </p>
      )}
      <button onClick={logout}>Logout</button>
    </div>
  );
}
