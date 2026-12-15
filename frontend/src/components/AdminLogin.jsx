
import { useState } from "react";

import {
  loginUser,
  verifyLoginOTP,
  resendOTP,
  getUserProfile,
  logoutUser
} from "../services/auth";

function AdminLogin({ onAuthSuccess }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [challengeId, setChallengeId] = useState(null);

  const [otpStep, setOtpStep] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();

    setError("");
    setMessage("");
    setLoading(true);

    try {
      const response = await loginUser({
        email: email.trim(),
        password
      });

      setChallengeId(response.challenge_id);
      setOtpStep(true);
      setMessage("Login OTP sent to your registered email.");
    } catch (err) {
      setError(
        typeof err.response?.data?.detail === "string"
          ? err.response.data.detail
          : "Admin login failed. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOTP = async (e) => {
    e.preventDefault();

    setError("");
    setMessage("");
    setLoading(true);

    try {
      await verifyLoginOTP({
        challenge_id: challengeId,
        otp
      });

      const user = await getUserProfile();

      if (user.role !== "admin") {
        logoutUser();
        setError("Access denied. Admin account required.");
        setOtpStep(false);
        setOtp("");
        setChallengeId(null);
        return;
      }

      onAuthSuccess(user);
    } catch (err) {
      logoutUser();

      const detail = err.response?.data?.detail;

      setError(
        typeof detail === "string"
          ? detail
          : "OTP verification failed. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleResendOTP = async () => {
    setError("");
    setMessage("");
    setLoading(true);

    try {
      const response = await resendOTP(challengeId);

      setChallengeId(response.challenge_id);
      setOtp("");
      setMessage("A new OTP has been sent to your email.");
    } catch (err) {
      setError(
        typeof err.response?.data?.detail === "string"
          ? err.response.data.detail
          : "Unable to resend OTP."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-card">
      <h2>{otpStep ? "Verify Admin OTP" : "Admin Login"}</h2>

      <p>
        {otpStep
          ? `Enter the six-digit OTP sent to ${email}`
          : "Sign in to access the Admin Dashboard"}
      </p>

      {!otpStep ? (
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
            <p className="error-message">{error}</p>
          )}

          <button
            type="submit"
            className="primary-btn"
            disabled={loading}
          >
            {loading ? "Please wait..." : "Admin Login"}
          </button>
        </form>
      ) : (
        <form onSubmit={handleVerifyOTP}>
          <input
            type="text"
            placeholder="Enter 6-digit OTP"
            value={otp}
            onChange={(e) =>
              setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))
            }
            inputMode="numeric"
            maxLength={6}
            pattern="[0-9]{6}"
            required
          />

          {error && (
            <p className="error-message">{error}</p>
          )}

          {message && <p>{message}</p>}

          <button
            type="submit"
            className="primary-btn"
            disabled={loading || otp.length !== 6}
          >
            {loading ? "Verifying..." : "Verify OTP"}
          </button>

          <button
            type="button"
            className="nav-btn"
            onClick={handleResendOTP}
            disabled={loading}
          >
            Resend OTP
          </button>

          <button
            type="button"
            className="nav-btn"
            onClick={() => {
              setOtpStep(false);
              setOtp("");
              setChallengeId(null);
              setError("");
              setMessage("");
            }}
          >
            Back
          </button>
        </form>
      )}

      {message && !otpStep && (
        <p>{message}</p>
      )}
    </div>
  );
}

export default AdminLogin;
