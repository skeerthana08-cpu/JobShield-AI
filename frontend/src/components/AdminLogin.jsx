
import { useState } from "react";

import {
  loginUser,
  getUserProfile,
  logoutUser
} from "../services/auth";

function AdminLogin({ onAuthSuccess }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();

    setError("");
    setLoading(true);

    try {
      // Login using email and password
      await loginUser({
        email: email.trim(),
        password: password
      });

      // Get logged-in user details
      const user = await getUserProfile();

      // Allow only admin accounts
      if (user.role !== "admin") {
        logoutUser();
        setError("Access denied. Admin account required.");
        return;
      }

      // Open Admin Dashboard
      onAuthSuccess(user);

    } catch (err) {
      logoutUser();

      const detail = err.response?.data?.detail;

      let errorMessage = "Admin login failed. Please try again.";

      if (Array.isArray(detail)) {
        errorMessage = detail
          .map((item) => item.msg || "Invalid input")
          .join(", ");
      } else if (typeof detail === "string") {
        errorMessage = detail;
      } else if (detail && typeof detail === "object") {
        errorMessage = JSON.stringify(detail);
      }

      setError(errorMessage);

    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-card">

      <h2>Admin Login</h2>

      <p>Sign in to access the Admin Dashboard</p>

      <form onSubmit={handleSubmit}>

        <input
          type="email"
          placeholder="Admin Email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />

        <input
          type="password"
          placeholder="Admin Password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        {error && (
          <p className="error-message">
            {error}
          </p>
        )}

        <button
          type="submit"
          className="primary-btn"
          disabled={loading}
        >
          {loading ? "Please wait..." : "Admin Login"}
        </button>

      </form>

    </div>
  );
}

export default AdminLogin;
