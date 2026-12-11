
import api from "./api";

// Student registration
export const registerUser = async (userData) => {
  const response = await api.post("/auth/register", userData);
  return response.data;
};

// Student login
export const loginUser = async (userData) => {
  const response = await api.post("/auth/login", userData);

  localStorage.setItem(
    "access_token",
    response.data.access_token
  );

  return response.data;
};

// Get logged-in student profile
export const getUserProfile = async () => {
  const response = await api.get("/auth/me");
  return response.data;
};

// Logout
export const logoutUser = () => {
  localStorage.removeItem("access_token");
};
