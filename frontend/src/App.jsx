import { useEffect, useState } from "react";
import axios from "axios";

function App() {
  const [message, setMessage] = useState("Loading...");

  useEffect(() => {
    axios
      .get("http://localhost:8000/api/health")
      .then((res) => setMessage(res.data.message))
      .catch(() => setMessage("Cannot reach backend"));
  }, []);

  return <h1>{message}</h1>;
}

export default App;