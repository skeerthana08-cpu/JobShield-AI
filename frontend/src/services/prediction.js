
import api from "./api";

export const analyzeJob = async (jobData) => {
  const response = await api.post(
    "/predictions/analyze",
    jobData
  );

  return response.data;
};

export const extractJobText = async (file) => {
  const formData = new FormData();
  formData.append("file", file);

  const response = await api.post(
    "/predictions/extract-text",
    formData
  );

  return response.data;
};

export const getAnalysisHistory = async () => {
  const response = await api.get("/predictions/history");
  return response.data;
};

export const getHistoryDetails = async (historyId) => {
  const response = await api.get(
    `/predictions/history/${historyId}`
  );

  return response.data;
};
