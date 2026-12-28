import Profile from "./pages/Profile";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./AuthContext";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import Skills from "./pages/Skills";
import OfficerDrives from "./pages/OfficerDrives";
import DriveManage from "./pages/DriveManage";
import MyDrives from "./pages/MyDrives";
import OfficerReview from "./pages/OfficerReview";
import MyActivity from "./pages/MyActivity";
import OfficerJobs from "./pages/OfficerJobs";
import MyJobs from "./pages/MyJobs";
import MyPaths from "./pages/MyPaths";
import MockDrive from "./pages/MockDrive";
import OfficerMock from "./pages/OfficerMock";
import OfficerReports from "./pages/OfficerReports";
import OfficerOutcomes from "./pages/OfficerOutcomes";

function Protected({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <p>Loading...</p>;
  return user ? children : <Navigate to="/login" replace />;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/" element={<Protected><Dashboard /></Protected>} />
          <Route path="/profile" element={<Protected><Profile /></Protected>} />
          <Route path="/skills" element={<Protected><Skills /></Protected>} />
          <Route path="/drives" element={<Protected><OfficerDrives /></Protected>} />
          <Route path="/drives/:id" element={<Protected><DriveManage /></Protected>} />
          <Route path="/my-drives" element={<Protected><MyDrives /></Protected>} />
          <Route path="/review" element={<Protected><OfficerReview /></Protected>} />
          <Route path="/my-activity" element={<Protected><MyActivity /></Protected>} />
          <Route path="/jobs" element={<Protected><OfficerJobs /></Protected>} />
          <Route path="/my-jobs" element={<Protected><MyJobs /></Protected>} />
          <Route path="/my-paths" element={<Protected><MyPaths /></Protected>} />
          <Route path="/mock" element={<Protected><MockDrive /></Protected>} />
          <Route path="/mock-admin" element={<Protected><OfficerMock /></Protected>} />
          <Route path="/reports" element={<Protected><OfficerReports /></Protected>} />
          <Route path="/outcomes" element={<Protected><OfficerOutcomes /></Protected>} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
