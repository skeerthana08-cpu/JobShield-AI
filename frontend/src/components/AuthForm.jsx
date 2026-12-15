
import { useState } from "react";
import {
  loginUser,
  registerUser,
  verifyLoginOTP,
  verifyRegistrationOTP,
  resendOTP,
  getUserProfile
} from "../services/auth";

function AuthForm({ onAuthSuccess }) {
  const [isRegister, setIsRegister] = useState(false);
  const [otpStep, setOtpStep] = useState(false);

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [otp, setOtp] = useState("");
  const [challengeId, setChallengeId] = useState(null);
  const [otpPurpose, setOtpPurpose] = useState("");

  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setMessage("");
    setLoading(true);

    try {
      let response;

      if (isRegister) {
        response = await registerUser({
          full_name: fullName,
          email,
          password
        });
      } else {
        response = await loginUser({
          email,
          password
        });
      }

      setChallengeId(response.challenge_id);
      setOtpPurpose(response.purpose);
      setOtpStep(true);
      setMessage("OTP sent to your registered email address.");
    } catch (err) {
      setError(
        err.response?.data?.detail || "Authentication failed."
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
      if (otpPurpose === "registration") {
        await verifyRegistrationOTP({
          challenge_id: challengeId,
          otp
        });

        setIsRegister(false);
        setOtpStep(false);
        setOtp("");
        setPassword("");
        setChallengeId(null);
        setOtpPurpose("");
        setMessage("Email verified successfully! Please log in.");
      } else {
        await verifyLoginOTP({
          challenge_id: challengeId,
          otp
        });

        const user = await getUserProfile();
        onAuthSuccess(user);
      }
    } catch (err) {
      setError(
        err.response?.data?.detail || "OTP verification failed."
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
        err.response?.data?.detail || "Unable to resend OTP."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-card">
      <h2>
        {otpStep
          ? "Verify Email OTP"
          : isRegister
          ? "Create Student Account"
          : "Student Login"}
      </h2>

      {!otpStep ? (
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
          {message && <p>{message}</p>}

          <button className="primary-btn" disabled={loading}>
            {loading
              ? "Please wait..."
              : isRegister
              ? "Register"
              : "Login"}
          </button>
        </form>
      ) : (
        <form onSubmit={handleVerifyOTP}>
          <p>
            Enter the six-digit OTP sent to your email:
            <strong> {email}</strong>
          </p>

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

          {error && <p className="error-message">{error}</p>}
          {message && <p>{message}</p>}

          <button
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
              setError("");
              setMessage("");
              setChallengeId(null);
              setOtpPurpose("");
            }}
          >
            Back
          </button>
        </form>
      )}

      {!otpStep && (
        <p>
          {isRegister ? "Already registered?" : "New student?"}
          <button
            type="button"
            className="nav-btn"
            onClick={() => {
              setIsRegister(!isRegister);
              setError("");
              setMessage("");
            }}
          >
            {isRegister ? "Login" : "Register"}
          </button>
        </p>
      )}
    </div>
  );
}

export default AuthForm;
