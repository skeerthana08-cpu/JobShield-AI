
import { useEffect, useState } from "react";
import "./App.css";

import AuthForm from "./components/AuthForm";
import ResultCard from "./components/ResultCard";
import AdminLogin from "./components/AdminLogin";
import AdminDashboard from "./components/AdminDashboard";

import {
  analyzeJob,
  extractJobText,
  getAnalysisHistory,
  getHistoryDetails
} from "./services/prediction";

import {
  getUserProfile,
  logoutUser
} from "./services/auth";

function App() {
  const [user, setUser] = useState(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [loginMode, setLoginMode] = useState("student");

  const [jobTitle, setJobTitle] = useState("");
  const [description, setDescription] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [websiteUrl, setWebsiteUrl] = useState("");
  const [recruiterEmail, setRecruiterEmail] = useState("");
  const [careersUrl, setCareersUrl] = useState("");

  const [selectedFile, setSelectedFile] = useState(null);
  const [extracting, setExtracting] = useState(false);
  const [uploadError, setUploadError] = useState("");
  const [uploadMessage, setUploadMessage] = useState("");

  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [activeSection, setActiveSection] = useState("analyzer");

  const [history, setHistory] = useState([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");

  const [selectedDetails, setSelectedDetails] = useState(null);
  const [detailsLoading, setDetailsLoading] = useState(false);
  const [detailsError, setDetailsError] = useState("");

  // Load analysis history and restore the latest result
  const fetchHistory = async () => {
    setHistoryLoading(true);
    setHistoryError("");

    try {
      const data = await getAnalysisHistory();

      const sortedData = [...data].sort(
        (a, b) =>
          new Date(b.checked_at).getTime() -
          new Date(a.checked_at).getTime()
      );

      setHistory(sortedData);

      if (sortedData.length > 0) {
        try {
          const latestDetails = await getHistoryDetails(
            sortedData[0].history_id
          );

          const predictionValue = String(
            latestDetails.prediction || ""
          ).toLowerCase();

          const mlPrediction =
            predictionValue === "genuine"
              ? "0"
              : predictionValue === "fake"
                ? "1"
                : latestDetails.prediction;

          setResult({
            risk_level: latestDetails.risk_level,
            risk_score: latestDetails.risk_score,

            ml_prediction: {
              prediction: mlPrediction,
              confidence_score: latestDetails.confidence_score
            },

            pattern_analysis: {
              suspicious_patterns:
                latestDetails.suspicious_patterns || []
            },

            warnings: latestDetails.warnings || [],
            job_id: latestDetails.job_id,

            company_name: latestDetails.company_name,
            company_verification:
              latestDetails.company_verification || []
          });
        } catch (detailsErr) {
          console.error(
            "LATEST RESULT RESTORE ERROR:",
            detailsErr
          );
          setResult(null);
        }
      } else {
        setResult(null);
      }
    } catch (err) {
      setHistoryError(
        err.response?.data?.detail ||
        "Could not load analysis history."
      );
    } finally {
      setHistoryLoading(false);
    }
  };

  // Load details of a selected analysis
  const handleViewDetails = async (historyId) => {
    setSelectedDetails(null);
    setDetailsError("");
    setDetailsLoading(true);

    try {
      const data = await getHistoryDetails(historyId);
      setSelectedDetails(data);
    } catch (err) {
      console.error("DETAILS ERROR:", err);

      setDetailsError(
        err.response?.data?.detail ||
        "Could not load analysis details."
      );
    } finally {
      setDetailsLoading(false);
    }
  };

  // Check login status
  useEffect(() => {
    const checkLogin = async () => {
      if (localStorage.getItem("access_token")) {
        try {
          const profile = await getUserProfile();
          setUser(profile);
        } catch {
          logoutUser();
        }
      }

      setCheckingAuth(false);
    };

    checkLogin();
  }, []);

  // Load history after login
  useEffect(() => {
    if (user) {
      fetchHistory();
    }
  }, [user]);

  // Handle selected image or PDF
  const handleFileChange = (e) => {
    const file = e.target.files?.[0];

    setUploadError("");
    setUploadMessage("");
    setSelectedFile(null);

    if (!file) return;

    const allowedTypes = [
      "image/jpeg",
      "image/png",
      "application/pdf"
    ];

    if (!allowedTypes.includes(file.type)) {
      setUploadError("Please select a JPG, PNG or PDF file.");
      e.target.value = "";
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setUploadError("File size must be less than 10 MB.");
      e.target.value = "";
      return;
    }

    setSelectedFile(file);
  };

  // Extract text from selected file
  const handleExtractText = async () => {
    if (!selectedFile) {
      setUploadError("Please select an image or PDF first.");
      return;
    }

    setExtracting(true);
    setUploadError("");
    setUploadMessage("");

    try {
      const data = await extractJobText(selectedFile);

      setDescription(data.extracted_text);
      setUploadMessage(
        "Text extracted successfully. Please review it before analysis."
      );
    } catch (err) {
      const detail = err.response?.data?.detail;

      let errorMessage = "Could not extract text from this file.";

      if (typeof detail === "string") {
        errorMessage = detail;
      } else if (Array.isArray(detail)) {
        errorMessage = detail
          .map((item) => item.msg || JSON.stringify(item))
          .join(", ");
      } else if (detail && typeof detail === "object") {
        errorMessage = detail.msg || JSON.stringify(detail);
      }

      setUploadError(errorMessage);
    } finally {
      setExtracting(false);
    }
  };

  // Analyze a job offer
  const handleAnalyze = async (e) => {
    e.preventDefault();

    setError("");
    setResult(null);
    setSelectedDetails(null);
    setLoading(true);

    const jobData = {
      job_title: jobTitle.trim() || "Job opportunity",
      company_name: companyName.trim() || null,
      description,
      website_url: websiteUrl.trim() || null,
      recruiter_email: recruiterEmail.trim() || null,
      careers_url: careersUrl.trim() || null
    };

    try {
      const data = await analyzeJob(jobData);

      setResult(data);
      setActiveSection("results");
      await fetchHistory();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        "Could not analyze the job. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  // Logout
  const handleLogout = () => {
    logoutUser();

    setUser(null);
    setResult(null);
    setHistory([]);
    setSelectedDetails(null);
    setSelectedFile(null);
    setDescription("");
    setError("");
    setUploadError("");
    setUploadMessage("");
    setActiveSection("analyzer");
  };

  if (checkingAuth) {
    return (
      <div className="app-loading">
        <div className="loading-shield">✦</div>
        <p>Securing your session...</p>
      </div>
    );
  }

  // Admin dashboard
  if (user?.role === "admin") {
    return (
      <AdminDashboard
        user={user}
        onLogout={handleLogout}
      />
    );
  }

  return (
    <div className="app">

      {/* Main navigation */}
      <nav className="navbar">
        <a href="#home" className="brand">
          <span className="brand-icon">⬡</span>
          <span>
            JobShield <span className="brand-ai">AI</span>
          </span>
        </a>

        {user ? (
          <div className="navbar-user">
            <span>Welcome, {user.full_name}</span>

            <button
              className="nav-btn logout-btn"
              onClick={handleLogout}
            >
              Logout
            </button>
          </div>
        ) : (
          <div className="nav-links">
            <a href="#features">Features</a>
            <a href="#how-it-works">How it works</a>
            <a href="#signin" className="nav-login-link">
              Sign in
            </a>
          </div>
        )}
      </nav>

      {!user ? (
        <>
          {/* Landing page */}
          <main id="home">

            <section className="landing-hero">
              <div className="hero-content">

                <div className="security-label">
                  <span className="status-dot"></span>
                  AI-POWERED JOB SAFETY PLATFORM
                </div>

                <h1>
                  Find Opportunities.
                  <span> Avoid Job Scams.</span>
                </h1>

                <p className="hero-description">
                  Make smarter career decisions. Analyze job and
                  internship offers with machine learning and
                  company verification checks before you apply.
                </p>

                <div className="hero-actions">
                  <a href="#signin" className="hero-primary-link">
                    Check a Job Offer <span>→</span>
                  </a>

                  <a
                    href="#how-it-works"
                    className="hero-secondary-link"
                  >
                    Discover how it works
                  </a>
                </div>

                <div className="hero-trust-points">
                  <div>
                    <span className="trust-check">✓</span>
                    Job description analysis
                  </div>

                  <div>
                    <span className="trust-check">✓</span>
                    Company verification signals
                  </div>

                  <div>
                    <span className="trust-check">✓</span>
                    Suspicious pattern detection
                  </div>
                </div>
              </div>

              {/* Cybersecurity visual */}
              <div className="hero-visual">
                <div className="visual-glow"></div>

                <div className="security-orbit orbit-one"></div>
                <div className="security-orbit orbit-two"></div>

                <div className="security-shield">
                  <div className="shield-inner">
                    <span className="shield-symbol">✓</span>
                  </div>
                </div>

                <div className="floating-card scan-card">
                  <div className="floating-icon">⌕</div>
                  <div>
                    <strong>Job Offer Scan</strong>
                    <small>Analyze suspicious signals</small>
                  </div>
                </div>

                <div className="floating-card protection-card">
                  <span className="protection-check">✓</span>
                  <div>
                    <strong>Stay Informed</strong>
                    <small>Review risk indicators</small>
                  </div>
                </div>

                <div className="visual-caption">
                  <span className="caption-dot"></span>
                  Smarter job offer awareness
                </div>
              </div>
            </section>

            {/* Feature section */}
            <section id="features" className="features-section">
              <div className="section-heading">
                <span className="section-label">WHAT WE CHECK</span>

                <h2>More confidence before you apply</h2>

                <p>
                  Understand potential warning signs in a job offer
                  using multiple analysis signals.
                </p>
              </div>

              <div className="feature-grid">
                <article className="feature-card">
                  <div className="feature-icon blue-icon">⌕</div>
                  <h3>AI Job Analysis</h3>
                  <p>
                    Machine learning analyzes job descriptions
                    to identify patterns associated with
                    potentially fraudulent postings.
                  </p>
                </article>

                <article className="feature-card">
                  <div className="feature-icon cyan-icon">◎</div>
                  <h3>Company Checks</h3>
                  <p>
                    Review available website, email domain,
                    and careers-page verification signals.
                  </p>
                </article>

                <article className="feature-card">
                  <div className="feature-icon purple-icon">⌁</div>
                  <h3>Suspicious Patterns</h3>
                  <p>
                    Identify warning signs such as payment
                    requests, urgency pressure, and unrealistic
                    job promises.
                  </p>
                </article>

                <article className="feature-card">
                  <div className="feature-icon green-icon">▤</div>
                  <h3>Document Scanning</h3>
                  <p>
                    Upload a job offer screenshot or PDF
                    and extract its text for analysis.
                  </p>
                </article>
              </div>
            </section>

            {/* How it works */}
            <section id="how-it-works" className="how-section">
              <div className="section-heading">
                <span className="section-label">SIMPLE PROCESS</span>

                <h2>How JobShield AI works</h2>

                <p>
                  Review a job offer in three simple steps.
                </p>
              </div>

              <div className="steps-grid">
                <article className="step-card">
                  <span className="step-number">01</span>
                  <h3>Submit the offer</h3>
                  <p>
                    Paste the job description or upload
                    a screenshot or PDF.
                  </p>
                </article>

                <article className="step-card">
                  <span className="step-number">02</span>
                  <h3>Run the analysis</h3>
                  <p>
                    The system checks job text patterns
                    and available company information.
                  </p>
                </article>

                <article className="step-card">
                  <span className="step-number">03</span>
                  <h3>Review the result</h3>
                  <p>
                    Examine the risk level, suspicious patterns,
                    and verification warnings.
                  </p>
                </article>
              </div>
            </section>

            {/* Login section */}
            <section id="signin" className="signin-section">
              <div className="signin-intro">
                <span className="section-label">GET STARTED</span>

                <h2>
                  Your next opportunity
                  deserves a closer look.
                </h2>

                <p>
                  Sign in to analyze job and internship offers,
                  review risk indicators, and access your
                  previous analysis history.
                </p>

                <div className="signin-note">
                  <span>✦</span>
                  <p>
                    JobShield AI provides risk indicators to
                    support your decisions. Always verify an
                    employer independently before sharing
                    personal information or making payments.
                  </p>
                </div>
              </div>

              <div className="signin-panel">
                <div className="signin-panel-heading">
                  <div className="signin-panel-icon">⬡</div>

                  <div>
                    <h2>
                      {loginMode === "student"
                        ? "Student Access"
                        : "Administrator Access"}
                    </h2>

                    <p>
                      {loginMode === "student"
                        ? "Sign in to protect your job search."
                        : "Sign in to manage the platform."}
                    </p>
                  </div>
                </div>

                {loginMode === "student" ? (
                  <>
                    <AuthForm onAuthSuccess={setUser} />

                    <button
                      className="admin-switch-btn"
                      onClick={() => setLoginMode("admin")}
                    >
                      Administrator? Sign in here
                    </button>
                  </>
                ) : (
                  <>
                    <AdminLogin onAuthSuccess={setUser} />

                    <button
                      className="admin-switch-btn"
                      onClick={() => setLoginMode("student")}
                    >
                      ← Back to Student Login
                    </button>
                  </>
                )}
              </div>
            </section>
          </main>

          {/* Footer */}
          <footer className="site-footer">
            <div className="footer-brand">
              <span className="brand-icon">⬡</span>
              <strong>JobShield AI</strong>
            </div>

            <p>
              Helping job seekers recognize potential
              recruitment warning signs.
            </p>

            <span>© {new Date().getFullYear()} JobShield AI</span>
          </footer>
        </>
      ) : (
        /* Student dashboard */
        <main className="dashboard">

          <div className="dashboard-welcome">
            <div>
              <span className="section-label">STUDENT WORKSPACE</span>
              <h1>Job Analysis Dashboard</h1>

              <p>
                Review job opportunities and identify
                potential recruitment warning signs.
              </p>
            </div>

            <div className="dashboard-user-icon">
              {user.full_name?.charAt(0)?.toUpperCase() || "U"}
            </div>
          </div>

          {/* Dashboard navigation */}
          <nav className="dashboard-tabs">
            <button
              type="button"
              className={
                activeSection === "analyzer"
                  ? "dashboard-tab active"
                  : "dashboard-tab"
              }
              onClick={() => setActiveSection("analyzer")}
            >
              Job Analyzer
            </button>

            <button
              type="button"
              className={
                activeSection === "results"
                  ? "dashboard-tab active"
                  : "dashboard-tab"
              }
              onClick={() => setActiveSection("results")}
            >
              Analysis Results
            </button>

            <button
              type="button"
              className={
                activeSection === "history"
                  ? "dashboard-tab active"
                  : "dashboard-tab"
              }
              onClick={() => setActiveSection("history")}
            >
              Analysis History
            </button>
          </nav>

          {/* Job Analysis Form */}
          {activeSection === "analyzer" && (
            <form
              className="analyzer"
              onSubmit={handleAnalyze}
            >
              <div className="analyzer-heading">
                <div className="analyzer-heading-icon">⌕</div>

                <div>
                  <h2>Analyze a Job Offer</h2>
                  <p>
                    Enter job details to start your safety analysis.
                  </p>
                </div>
              </div>

              <label>Job Title</label>

              <input
                type="text"
                placeholder="Example: Software Developer Intern"
                value={jobTitle}
                onChange={(e) => setJobTitle(e.target.value)}
              />

              <label>Company Name (Optional)</label>

              <input
                type="text"
                placeholder="Example: Google, Infosys, TCS"
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
              />

              {/* Image and PDF Upload */}
              <div className="upload-section">
                <div className="upload-heading">
                  <span className="upload-icon">▤</span>

                  <div>
                    <h3>Upload Job Offer</h3>
                    <p>
                      Upload a job offer screenshot or PDF
                      to extract its text.
                    </p>
                  </div>
                </div>

                <label htmlFor="job-file">
                  Select Image or PDF
                </label>

                <input
                  id="job-file"
                  type="file"
                  accept=".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf"
                  onChange={handleFileChange}
                />

                {selectedFile && (
                  <p>
                    Selected file: <strong>{selectedFile.name}</strong>
                  </p>
                )}

                <button
                  type="button"
                  className="primary-btn extract-btn"
                  onClick={handleExtractText}
                  disabled={!selectedFile || extracting}
                >
                  {extracting ? "Extracting Text..." : "Extract Text"}
                </button>

                {uploadMessage && (
                  <p className="success-message">
                    {uploadMessage}
                  </p>
                )}

                {uploadError && (
                  <p className="error-message">
                    {uploadError}
                  </p>
                )}
              </div>

              <label>Job Description *</label>

              <textarea
                placeholder="Paste the complete job or internship description here, or extract it from an uploaded file..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                minLength={20}
                required
              />

              <label>Company Website (Optional)</label>

              <input
                type="url"
                placeholder="https://company.com"
                value={websiteUrl}
                onChange={(e) => setWebsiteUrl(e.target.value)}
              />

              <label>Recruiter Email (Optional)</label>

              <input
                type="email"
                placeholder="hr@company.com"
                value={recruiterEmail}
                onChange={(e) => setRecruiterEmail(e.target.value)}
              />

              <label>Company Careers Page (Optional)</label>

              <input
                type="url"
                placeholder="https://company.com/careers"
                value={careersUrl}
                onChange={(e) => setCareersUrl(e.target.value)}
              />

              {error && (
                <p className="error-message">{error}</p>
              )}

              <button
                type="submit"
                className="primary-btn analyze-btn"
                disabled={
                  loading || description.trim().length < 20
                }
              >
                {loading ? "Analyzing..." : "Analyze Job"}
              </button>
            </form>
          )}

          {/* Latest Analysis Result */}
          {activeSection === "results" && (
            <section className="results-section">
              <h2>Latest Analysis Results</h2>

              {result ? (
                <ResultCard result={result} />
              ) : (
                <p>
                  No analysis results available yet.
                  Please analyze a job first.
                </p>
              )}
            </section>
          )}

          {/* Analysis History */}
          {activeSection === "history" && (
            <section className="history-section">
              <h2>My Analysis History</h2>

              <p className="subtitle">
                View your previously analyzed job offers.
              </p>

              {historyLoading && (
                <p>Loading history...</p>
              )}

              {historyError && (
                <p className="error-message">{historyError}</p>
              )}

              {!historyLoading &&
                !historyError &&
                history.length === 0 && (
                  <p>No analysis history available yet.</p>
                )}

              {history.map((item, index) => (
                <div
                  className="history-card"
                  key={item.history_id}
                >
                  <h3>{item.job_title}</h3>

                  {index === 0 && (
                    <p><strong>Latest Analysis</strong></p>
                  )}

                  <p>
                    <strong>History ID:</strong>{" "}
                    {item.history_id}
                  </p>

                  <p>
                    Prediction: <strong>{item.prediction}</strong>
                  </p>

                  <p>
                    Risk Level: <strong>{item.risk_level}</strong>
                  </p>

                  <p>
                    Confidence: {item.confidence_score}%
                  </p>

                  <p>
                    Analyzed:{" "}
                    {item.checked_at
                      ? new Date(item.checked_at).toLocaleString()
                      : "Date unavailable"}
                  </p>

                  <p>Job ID: {item.job_id}</p>

                  <button
                    type="button"
                    className="primary-btn"
                    onClick={() => handleViewDetails(item.history_id)}
                  >
                    View Details
                  </button>
                </div>
              ))}

              {/* Loading and Error Messages */}
              {detailsLoading && (
                <p>Loading analysis details...</p>
              )}

              {detailsError && (
                <p className="error-message">
                  {detailsError}
                </p>
              )}

              {/* Detailed Analysis */}
              {selectedDetails && (
                <div className="history-card">
                  <h2>Detailed Job Analysis</h2>

                  <p>
                    <strong>History ID:</strong>{" "}
                    {selectedDetails.history_id}
                  </p>

                  <p>
                    <strong>Job Title:</strong>{" "}
                    {selectedDetails.job_title}
                  </p>

                  <p>
                    <strong>Job Description:</strong>
                  </p>

                  <p>{selectedDetails.job_description}</p>

                  <p>
                    <strong>Company Website:</strong>{" "}
                    {selectedDetails.application_url ? (
                      <a
                        href={selectedDetails.application_url}
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        {selectedDetails.application_url}
                      </a>
                    ) : (
                      "Not provided"
                    )}
                  </p>

                  {/* Company Verification */}
                  <h3>Company Verification</h3>

                  <p>
                    <strong>Company Name:</strong>{" "}
                    {selectedDetails.company_name || "Not provided"}
                  </p>

                  {Array.isArray(selectedDetails.company_verification) &&
                  selectedDetails.company_verification.length > 0 ? (
                    selectedDetails.company_verification.map(
                      (verification, index) => (
                        <div key={index}>
                          <p>
                            <strong>Verification Source:</strong>{" "}
                            {verification.verification_source}
                          </p>

                          <p>
                            <strong>Verification Status:</strong>{" "}
                            {verification.verification_status}
                          </p>

                          <h4>Verification Evidence</h4>

                          {(() => {
                            const evidence = verification.evidence || {};
                            const website =
                              evidence.website_verification || {};
                            const domain =
                              evidence.domain_verification || {};
                            const email = evidence.email_verification;
                            const careers = evidence.careers_verification;
                            const identity =
                              website.identity_verification || {};

                            const successStyle = {
                              display: "inline-block",
                              padding: "5px 10px",
                              borderRadius: "6px",
                              background: "#e8f5e9",
                              color: "#2e7d32",
                              fontWeight: "600"
                            };

                            const warningStyle = {
                              display: "inline-block",
                              padding: "5px 10px",
                              borderRadius: "6px",
                              background: "#fff0f0",
                              color: "#c62828",
                              fontWeight: "600"
                            };

                            const neutralStyle = {
                              display: "inline-block",
                              padding: "5px 10px",
                              borderRadius: "6px",
                              background: "#eeeeee",
                              color: "#555",
                              fontWeight: "600"
                            };

                            const Section = ({ title, children }) => (
                              <div
                                style={{
                                  background: "#ffffff",
                                  padding: "12px",
                                  borderRadius: "8px",
                                  marginBottom: "12px",
                                  border: "1px solid #e0e0e0"
                                }}
                              >
                                <h4>{title}</h4>
                                {children}
                              </div>
                            );

                            const identityStatus =
                              identity.status === "mismatch"
                                ? "Not Matched"
                                : identity.status === "match"
                                  ? "Name Consistent with Website Metadata"
                                  : identity.status === "inconclusive"
                                    ? "Inconclusive"
                                    : "Not Checked";

                            const identityStyle =
                              identity.status === "mismatch"
                                ? warningStyle
                                : identity.status === "match"
                                  ? successStyle
                                  : neutralStyle;

                            return (
                              <div
                                style={{
                                  background: "#f5f7fa",
                                  padding: "15px",
                                  borderRadius: "10px",
                                  marginTop: "10px"
                                }}
                              >
                                <Section title="Website Verification">
                                  <p>
                                    <strong>Status:</strong>{" "}
                                    <span
                                      style={
                                        website.status === "accessible"
                                          ? successStyle
                                          : neutralStyle
                                      }
                                    >
                                      {website.status || "Not available"}
                                    </span>
                                  </p>

                                  <p>
                                    <strong>HTTP Status Code:</strong>{" "}
                                    {website.status_code ?? "Not available"}
                                  </p>

                                  <p>
                                    <strong>Final URL:</strong>{" "}
                                    {website.final_url || "Not available"}
                                  </p>

                                  <p>
                                    <strong>Message:</strong>{" "}
                                    {website.message || "Not available"}
                                  </p>
                                </Section>

                                {/* Company Identity Verification */}
                                <Section title="Company Identity Verification">
                                  <p>
                                    <strong>Status:</strong>{" "}
                                    <span style={identityStyle}>
                                      {identityStatus}
                                    </span>
                                  </p>

                                  <p>
                                    <strong>Company Name:</strong>{" "}
                                    {selectedDetails.company_name ||
                                      "Not provided"}
                                  </p>

                                  <p>
                                    <strong>Verification Message:</strong>{" "}
                                    {identity.message ||
                                      "Company identity could not be fully verified."}
                                  </p>

                                  <p
                                    style={{
                                      fontSize: "13px",
                                      color: "#666",
                                      marginTop: "10px"
                                    }}
                                  >
                                    This check compares the entered company
                                    name with available website metadata.
                                    A match does not independently prove
                                    company ownership or legitimacy.
                                  </p>
                                </Section>

                                <Section title="Domain Verification">
                                  <p>
                                    <strong>Status:</strong>{" "}
                                    <span
                                      style={
                                        domain.status === "active"
                                          ? successStyle
                                          : neutralStyle
                                      }
                                    >
                                      {domain.status || "Not available"}
                                    </span>
                                  </p>

                                  <p>
                                    <strong>Domain:</strong>{" "}
                                    {domain.domain || "Not available"}
                                  </p>

                                  <p>
                                    <strong>IP Addresses:</strong>{" "}
                                    {Array.isArray(domain.ip_addresses)
                                      ? domain.ip_addresses.join(", ")
                                      : "Not available"}
                                  </p>

                                  <p>
                                    <strong>Email DNS Status:</strong>{" "}
                                    {domain.email_dns_status || "Not available"}
                                  </p>

                                  <p>
                                    <strong>Mail Servers:</strong>{" "}
                                    {Array.isArray(domain.mail_servers)
                                      ? domain.mail_servers.join(", ")
                                      : "Not available"}
                                  </p>
                                </Section>

                                <Section title="Email Verification">
                                  {email ? (
                                    <pre
                                      style={{
                                        whiteSpace: "pre-wrap",
                                        overflowWrap: "anywhere"
                                      }}
                                    >
                                      {JSON.stringify(email, null, 2)}
                                    </pre>
                                  ) : (
                                    <span style={neutralStyle}>
                                      Not provided
                                    </span>
                                  )}
                                </Section>

                                <Section title="Careers Page Verification">
                                  {careers ? (
                                    <pre
                                      style={{
                                        whiteSpace: "pre-wrap",
                                        overflowWrap: "anywhere"
                                      }}
                                    >
                                      {JSON.stringify(careers, null, 2)}
                                    </pre>
                                  ) : (
                                    <span style={neutralStyle}>
                                      Not provided
                                    </span>
                                  )}
                                </Section>

                                <p
                                  style={{
                                    fontSize: "13px",
                                    color: "#666"
                                  }}
                                >
                                  Website accessibility and domain activity
                                  do not independently prove that a company
                                  is genuine.
                                </p>
                              </div>
                            );
                          })()}
                        </div>
                      )
                    )
                  ) : (
                    <p>No company verification evidence available.</p>
                  )}

                  <p>
                    <strong>Prediction:</strong>{" "}
                    {selectedDetails.prediction}
                  </p>

                  <p>
                    <strong>Risk Level:</strong>{" "}
                    {selectedDetails.risk_level}
                  </p>

                  <p>
                    <strong>Risk Score:</strong>{" "}
                    {selectedDetails.risk_score !== null &&
                    selectedDetails.risk_score !== undefined
                      ? `${selectedDetails.risk_score}/100`
                      : "Not available for older analyses"}
                  </p>

                  <p>
                    <strong>Confidence:</strong>{" "}
                    {selectedDetails.confidence_score}%
                  </p>

                  <h3>Suspicious Patterns</h3>

                  {Array.isArray(selectedDetails.suspicious_patterns) &&
                  selectedDetails.suspicious_patterns.length > 0 ? (
                    <ul>
                      {selectedDetails.suspicious_patterns.map(
                        (pattern, index) => (
                          <li key={index}>
                            {String(pattern).replaceAll("_", " ")}
                          </li>
                        )
                      )}
                    </ul>
                  ) : (
                    <p>No suspicious patterns detected.</p>
                  )}

                  <h3>Risk Warnings</h3>

                  {Array.isArray(selectedDetails.warnings) &&
                  selectedDetails.warnings.length > 0 ? (
                    <ul>
                      {selectedDetails.warnings.map(
                        (warning, index) => (
                          <li key={index}>{warning}</li>
                        )
                      )}
                    </ul>
                  ) : (
                    <p>No warnings reported.</p>
                  )}

                  <p>
                    <strong>Analysis Date:</strong>{" "}
                    {selectedDetails.checked_at
                      ? new Date(
                          selectedDetails.checked_at
                        ).toLocaleString()
                      : "Date unavailable"}
                  </p>

                  <button
                    type="button"
                    className="primary-btn"
                    onClick={() => setSelectedDetails(null)}
                  >
                    Close Details
                  </button>
                </div>
              )}
            </section>
          )}
        </main>
      )}
    </div>
  );
}

export default App;
