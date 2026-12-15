
import api from "./api";

// Student registration
export const registerUser = async (userData) => {
  const response = await api.post("/auth/register", userData);
  return response.data;
};

// Student and admin login
export const loginUser = async (userData) => {
  const response = await api.post("/auth/login", userData);
  return response.data;
};

// Verify registration OTP
export const verifyRegistrationOTP = async (otpData) => {
  const response = await api.post(
    "/auth/verify-registration",
    otpData
  );
  return response.data;
};

// Verify login OTP and store access token
export const verifyLoginOTP = async (otpData) => {
  const response = await api.post(
    "/auth/verify-login",
    otpData
  );

  localStorage.setItem(
    "access_token",
    response.data.access_token
  );

  return response.data;
};

// Resend OTP
export const resendOTP = async (challengeId) => {
  const response = await api.post("/auth/resend-otp", {
    challenge_id: challengeId
  });

  return response.data;
};

// Get logged-in user profile
export const getUserProfile = async () => {
  const response = await api.get("/auth/me");
  return response.data;
};

// Logout
export const logoutUser = () => {
  localStorage.removeItem("access_token");
};
