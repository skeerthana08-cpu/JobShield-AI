
import { useState } from "react";
import {
  loginUser,
  registerUser,
  getUserProfile
} from "../services/auth";

function AuthForm({ onAuthSuccess }) {
  const [isRegister, setIsRegister] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      if (isRegister) {
        await registerUser({
          full_name: fullName,
          email,
          password
        });

        await loginUser({ email, password });
      } else {
        await loginUser({ email, password });
      }

      const user = await getUserProfile();
      onAuthSuccess(user);
    } catch (err) {
      setError(
        err.response?.data?.detail || "Authentication failed."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-card">
      <h2>{isRegister ? "Create Student Account" : "Student Login"}</h2>

      <form onSubmit={handleSubmit}>
        {isRegister && (
          <input
            type="text"
            placeholder="Full Name"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            minLength={2}
            required
          />
        )}

        <input
          type="email"
          placeholder="Email Address"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />

        <input
          type="password"
          placeholder="Password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          minLength={isRegister ? 8 : undefined}
          required
        />

        {error && <p className="error-message">{error}</p>}

        <button className="primary-btn" disabled={loading}>
          {loading ? "Please wait..." : isRegister ? "Register" : "Login"}
        </button>
      </form>

      <p>
        {isRegister ? "Already registered?" : "New student?"}
        <button
          type="button"
          className="nav-btn"
          onClick={() => {
            setIsRegister(!isRegister);
            setError("");
          }}
        >
          {isRegister ? "Login" : "Register"}
        </button>
      </p>
    </div>
  );
}

export default AuthForm;
