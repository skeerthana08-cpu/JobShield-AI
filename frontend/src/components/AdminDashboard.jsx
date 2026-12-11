
import { useEffect, useMemo, useState } from "react";
import api from "../services/api";
import { logoutUser } from "../services/auth";

function AdminDashboard({ user, onLogout }) {
  const [statistics, setStatistics] = useState(null);
  const [users, setUsers] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [companies, setCompanies] = useState([]);

  const [loading, setLoading] = useState(true);
  const [usersLoading, setUsersLoading] = useState(true);
  const [jobsLoading, setJobsLoading] = useState(true);
  const [companiesLoading, setCompaniesLoading] = useState(true);

  const [error, setError] = useState("");
  const [usersError, setUsersError] = useState("");
  const [jobsError, setJobsError] = useState("");
  const [companiesError, setCompaniesError] = useState("");

  const [searchTerm, setSearchTerm] = useState("");
  const [predictionFilter, setPredictionFilter] = useState("all");
  const [riskFilter, setRiskFilter] = useState("all");

  useEffect(() => {
    const fetchDashboard = async () => {
      try {
        const response = await api.get("/admin/dashboard");
        setStatistics(response.data.statistics);
      } catch (err) {
        setError(err.response?.data?.detail || "Unable to load dashboard.");
      } finally {
        setLoading(false);
      }
    };

    const fetchUsers = async () => {
      try {
        const response = await api.get("/admin/users");
        setUsers(response.data.users || []);
      } catch (err) {
        setUsersError(err.response?.data?.detail || "Unable to load users.");
      } finally {
        setUsersLoading(false);
      }
    };

    const fetchJobs = async () => {
      try {
        const response = await api.get("/admin/jobs");
        setJobs(response.data.jobs || []);
      } catch (err) {
        setJobsError(err.response?.data?.detail || "Unable to load jobs.");
      } finally {
        setJobsLoading(false);
      }
    };

    const fetchCompanies = async () => {
      try {
        const response = await api.get("/admin/companies");
        setCompanies(response.data.companies || []);
      } catch (err) {
        setCompaniesError(
          err.response?.data?.detail ||
          "Unable to load company verification history."
        );
      } finally {
        setCompaniesLoading(false);
      }
    };

    fetchDashboard();
    fetchUsers();
    fetchJobs();
    fetchCompanies();
  }, []);

  const handleLogout = () => {
    logoutUser();
    onLogout();
  };

  const filteredJobs = useMemo(() => {
    return jobs.filter((job) => {
      const title = String(job.job_title || "").toLowerCase();
      const company = String(
        job.company?.company_name || ""
      ).toLowerCase();

      const search = searchTerm.trim().toLowerCase();

      const matchesSearch =
        !search ||
        title.includes(search) ||
        company.includes(search);

      const prediction = String(
        job.prediction?.label || "not analyzed"
      ).toLowerCase();

      const matchesPrediction =
        predictionFilter === "all" ||
        prediction === predictionFilter;

      const risk = String(
        job.prediction?.risk_level || ""
      ).toLowerCase();

      const matchesRisk =
        riskFilter === "all" || risk === riskFilter;

      return matchesSearch && matchesPrediction && matchesRisk;
    });
  }, [jobs, searchTerm, predictionFilter, riskFilter]);

  const resetFilters = () => {
    setSearchTerm("");
    setPredictionFilter("all");
    setRiskFilter("all");
  };

  const suspiciousJobs = jobs.filter((job) => {
    const prediction = String(job.prediction?.label || "").toLowerCase();
    const risk = String(job.prediction?.risk_level || "").toLowerCase();

    return prediction === "fake" || ["high", "medium"].includes(risk);
  });

  return (
    <div className="dashboard-container">
      <header className="dashboard-header">
        <div>
          <h1>JobShield AI - Admin Dashboard</h1>
          <p>Welcome, {user?.full_name || "Admin"}</p>
        </div>

        <button className="primary-btn" onClick={handleLogout}>
          Logout
        </button>
      </header>

      <main>
        {/* SYSTEM OVERVIEW */}
        <section>
          <h2>System Overview</h2>

          {loading && <p>Loading dashboard statistics...</p>}
          {error && <p className="error-message">{error}</p>}

          {statistics && (
            <div className="dashboard-stats">
              {[
                ["Total Users", statistics.total_users],
                ["Total Jobs", statistics.total_jobs],
                ["Total Predictions", statistics.total_predictions],
                ["Total Reports", statistics.total_reports],
                ["Total Companies", statistics.total_companies],
                ["Verifications", statistics.total_verifications]
              ].map(([label, value]) => (
                <div className="history-card" key={label}>
                  <h3>{label}</h3>
                  <h2>{value ?? 0}</h2>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* USER MANAGEMENT */}
        <section style={{ marginTop: "35px" }}>
          <h2>User Management</h2>
          <p>View all registered users.</p>

          {usersLoading && <p>Loading users...</p>}
          {usersError && <p className="error-message">{usersError}</p>}

          {!usersLoading && !usersError && (
            <>
              <h3>Registered Users: {users.length}</h3>

              <div style={{ overflowX: "auto" }}>
                <table style={tableStyle}>
                  <thead>
                    <tr>
                      {[
                        "ID", "Full Name", "Email",
                        "Role", "Status", "Registered Date"
                      ].map((heading) => (
                        <th key={heading} style={headerStyle}>
                          {heading}
                        </th>
                      ))}
                    </tr>
                  </thead>

                  <tbody>
                    {users.map((item) => (
                      <tr key={item.id}>
                        <td style={cellStyle}>{item.id}</td>
                        <td style={cellStyle}>{item.full_name || "Not available"}</td>
                        <td style={cellStyle}>{item.email || "Not available"}</td>
                        <td style={cellStyle}>{item.role || "Not available"}</td>
                        <td style={cellStyle}>
                          <Status value={item.is_active ? "Active" : "Inactive"} />
                        </td>
                        <td style={cellStyle}>{formatDate(item.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>

                {users.length === 0 && <p>No registered users found.</p>}
              </div>
            </>
          )}
        </section>

        {/* JOB MANAGEMENT */}
        <section style={{ marginTop: "35px" }}>
          <h2>Job Management</h2>
          <p>Search and filter submitted jobs and review detection results.</p>

          {jobsLoading && <p>Loading jobs...</p>}
          {jobsError && <p className="error-message">{jobsError}</p>}

          {!jobsLoading && !jobsError && (
            <>
              <div style={filterContainerStyle}>
                <div style={{ flex: "1 1 220px" }}>
                  <label style={labelStyle}>Search Jobs</label>
                  <input
                    type="text"
                    placeholder="Search job title or company..."
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                    style={inputStyle}
                  />
                </div>

                <div style={{ flex: "1 1 160px" }}>
                  <label style={labelStyle}>Prediction</label>
                  <select
                    value={predictionFilter}
                    onChange={(e) => setPredictionFilter(e.target.value)}
                    style={inputStyle}
                  >
                    <option value="all">All Predictions</option>
                    <option value="genuine">Genuine</option>
                    <option value="fake">Fake</option>
                    <option value="not analyzed">Not Analyzed</option>
                  </select>
                </div>

                <div style={{ flex: "1 1 160px" }}>
                  <label style={labelStyle}>Risk Level</label>
                  <select
                    value={riskFilter}
                    onChange={(e) => setRiskFilter(e.target.value)}
                    style={inputStyle}
                  >
                    <option value="all">All Risk Levels</option>
                    <option value="low">Low Risk</option>
                    <option value="medium">Medium Risk</option>
                    <option value="high">High Risk</option>
                  </select>
                </div>

                <button
                  type="button"
                  onClick={resetFilters}
                  className="primary-btn"
                >
                  Reset Filters
                </button>
              </div>

              <h3>
                Showing {filteredJobs.length} of {jobs.length} Jobs
              </h3>

              <div style={{ overflowX: "auto", marginTop: "15px" }}>
                <table style={tableStyle}>
                  <thead>
                    <tr>
                      {[
                        "Job ID",
                        "Job Title",
                        "Company",
                        "Website",
                        "Prediction",
                        "Risk Level",
                        "Risk Score",
                        "Company Verification",
                        "Verification Checks",
                        "Submitted Date"
                      ].map((heading) => (
                        <th key={heading} style={headerStyle}>
                          {heading}
                        </th>
                      ))}
                    </tr>
                  </thead>

                  <tbody>
                    {filteredJobs.map((job) => (
                      <tr key={job.job_id}>
                        <td style={cellStyle}>{job.job_id}</td>
                        <td style={cellStyle}>{job.job_title || "Not available"}</td>

                        <td style={cellStyle}>
                          {job.company?.company_name || "Not available"}
                        </td>

                        <td style={cellStyle}>
                          {job.company?.website ? (
                            <a
                              href={job.company.website}
                              target="_blank"
                              rel="noreferrer"
                            >
                              Visit website
                            </a>
                          ) : "Not available"}
                        </td>

                        <td style={cellStyle}>
                          <Status value={job.prediction?.label || "Not Analyzed"} />
                        </td>

                        <td style={cellStyle}>
                          <Status value={job.prediction?.risk_level || "Not assessed"} />
                        </td>

                        <td style={cellStyle}>
                          {job.prediction?.risk_score ?? "Not calculated"}
                        </td>

                        <td style={cellStyle}>
                          <Status
                            value={job.company?.verification_status || "Not checked"}
                          />
                        </td>

                        <td style={cellStyle}>
                          {job.company?.verification_details ? (
                            <details>
                              <summary style={{ cursor: "pointer" }}>
                                View checks
                              </summary>
                              <EvidenceView
                                evidence={job.company.verification_details.evidence}
                              />
                            </details>
                          ) : "No verification record"}
                        </td>

                        <td style={cellStyle}>
                          {formatDate(job.created_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>

                {filteredJobs.length === 0 && (
                  <p style={{ marginTop: "15px" }}>
                    No jobs match your search or selected filters.
                  </p>
                )}
              </div>

              {/* SUSPICIOUS JOB REVIEW */}
              <h3 style={{ marginTop: "30px" }}>
                Suspicious Job Review
              </h3>

              <p>
                Jobs are listed here when the ML prediction is fake or when
                the risk assessment is medium or high. A genuine prediction
                does not automatically mean that every risk indicator is clear.
              </p>

              {suspiciousJobs.length === 0 ? (
                <p>No suspicious jobs identified.</p>
              ) : (
                suspiciousJobs.map((job) => (
                  <div
                    className="history-card"
                    key={job.job_id}
                    style={{ marginTop: "15px" }}
                  >
                    <h3>{job.job_title || "Untitled job"}</h3>

                    <p>
                      <strong>Company:</strong>{" "}
                      {job.company?.company_name || "Not available"}
                    </p>

                    <p>
                      <strong>Prediction:</strong>{" "}
                      <Status value={job.prediction?.label || "Not analyzed"} />
                    </p>

                    <p>
                      <strong>Risk level:</strong>{" "}
                      <Status value={job.prediction?.risk_level || "Not assessed"} />
                    </p>

                    <p>
                      <strong>Risk score:</strong>{" "}
                      {job.prediction?.risk_score ?? "Not calculated"}
                    </p>

                    <p>
                      <strong>Suspicious patterns:</strong>{" "}
                      {formatPatterns(job.prediction?.suspicious_patterns) ||
                        "No suspicious patterns recorded"}
                    </p>

                    <p>
                      <strong>Detection explanation:</strong>
                    </p>

                    <p style={{ whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>
                      {formatPatterns(job.prediction?.explanation) ||
                        "No detailed explanation was saved for this prediction."}
                    </p>

                    {String(job.prediction?.label || "").toLowerCase() === "genuine" &&
                      ["medium", "high"].includes(
                        String(job.prediction?.risk_level || "").toLowerCase()
                      ) && (
                        <p style={warningStyle}>
                          Note: The ML model predicted this job as genuine,
                          but the risk assessment found warning indicators.
                          Review the suspicious patterns and evidence before
                          trusting the job. This is not proof of fraud.
                        </p>
                      )}

                    {String(job.prediction?.label || "").toLowerCase() === "fake" && (
                      <p style={warningStyle}>
                        Warning: The ML model classified this job as potentially
                        fake. Avoid sharing money or sensitive personal
                        information until it has been independently verified.
                      </p>
                    )}
                  </div>
                ))
              )}
            </>
          )}
        </section>

        {/* COMPANY VERIFICATION HISTORY */}
        <section style={{ marginTop: "35px" }}>
          <h2>Company Verification History</h2>
          <p>
            Review automated website, domain, email and careers-page checks.
          </p>

          {companiesLoading && <p>Loading company verification history...</p>}
          {companiesError && <p className="error-message">{companiesError}</p>}

          {!companiesLoading && !companiesError && (
            <>
              <h3>Total Companies: {companies.length}</h3>

              {companies.length === 0 ? (
                <p>No companies have been recorded yet.</p>
              ) : (
                companies.map((company) => (
                  <div
                    className="history-card"
                    key={company.company_id}
                    style={{ marginTop: "15px" }}
                  >
                    <h3>{company.company_name}</h3>

                    <p>
                      Website: {company.website || "Not available"}
                    </p>

                    <p>
                      Email domain: {company.email_domain || "Not available"}
                    </p>

                    <p>
                      Registration number:{" "}
                      {company.registration_number || "Not provided"}
                    </p>

                    <p>
                      Overall verification status:{" "}
                      <Status value={company.verification_status || "Not checked"} />
                    </p>

                    <p style={infoStyle}>
                      Unable to verify means the automated checks could not
                      establish sufficient evidence. It does not mean that
                      the company is fake.
                    </p>

                    <h4>
                      Verification Records:{" "}
                      {company.verification_history?.length || 0}
                    </h4>

                    {company.verification_history?.length ? (
                      company.verification_history.map((record) => (
                        <details
                          key={record.verification_id}
                          style={recordStyle}
                        >
                          <summary style={{ cursor: "pointer" }}>
                            Verification #{record.verification_id} —{" "}
                            {record.verification_status} —{" "}
                            {formatDate(record.created_at)}
                          </summary>

                          <p>
                            Source: {record.verification_source || "Not available"}
                          </p>

                          <p>
                            Verified at: {formatDate(record.verified_at)}
                          </p>

                          <EvidenceView evidence={record.evidence} />
                        </details>
                      ))
                    ) : (
                      <p>No verification records available.</p>
                    )}
                  </div>
                ))
              )}
            </>
          )}
        </section>
      </main>
    </div>
  );
}

function Status({ value }) {
  const normalized = String(value).toLowerCase();

  let color = "#666";

  if (
    ["active", "verified", "genuine", "match", "accessible", "configured"].includes(normalized)
  ) {
    color = "green";
  } else if (
    ["fake", "inactive", "not_verified", "failed", "error"].includes(normalized)
  ) {
    color = "red";
  } else if (
    ["unable_to_verify", "unknown", "job_title_not_found", "not_assessed"].includes(normalized)
  ) {
    color = "#b7791f";
  }

  return (
    <strong style={{ color }}>
      {String(value).replaceAll("_", " ").toUpperCase()}
    </strong>
  );
}

function EvidenceView({ evidence }) {
  if (!evidence) {
    return <p>No evidence recorded.</p>;
  }

  if (typeof evidence === "string") {
    try {
      evidence = JSON.parse(evidence);
    } catch {
      return <p style={{ whiteSpace: "pre-wrap" }}>{evidence}</p>;
    }
  }

  if (typeof evidence !== "object") {
    return <p>{String(evidence)}</p>;
  }

  return (
    <div style={{ marginTop: "10px", paddingLeft: "10px" }}>
      {Object.entries(evidence).map(([key, value]) => (
        <div key={key} style={{ marginBottom: "12px" }}>
          <strong>{key.replaceAll("_", " ").toUpperCase()}</strong>

          {value && typeof value === "object" && !Array.isArray(value) ? (
            <div style={{ paddingLeft: "12px" }}>
              <EvidenceView evidence={value} />
            </div>
          ) : (
            <p
              style={{
                margin: "5px 0",
                whiteSpace: "pre-wrap",
                overflowWrap: "anywhere"
              }}
            >
              {Array.isArray(value)
                ? value.join(", ")
                : String(value ?? "Not available")}
            </p>
          )}
        </div>
      ))}
    </div>
  );
}

function formatPatterns(value) {
  if (value === null || value === undefined || value === "") return "";

  if (Array.isArray(value)) {
    return value.map(String).join(", ");
  }

  if (typeof value === "string") {
    try {
      const parsed = JSON.parse(value);

      if (Array.isArray(parsed)) return parsed.join(", ");
      if (parsed && typeof parsed === "object") {
        return Object.entries(parsed)
          .map(([key, item]) => `${key}: ${item}`)
          .join("\n");
      }

      return String(parsed);
    } catch {
      return value;
    }
  }

  return String(value);
}

function formatDate(value) {
  if (!value) return "Not available";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? "Not available"
    : date.toLocaleString();
}

const tableStyle = {
  width: "100%",
  borderCollapse: "collapse",
  textAlign: "left"
};

const headerStyle = {
  padding: "12px",
  borderBottom: "2px solid #ccc",
  whiteSpace: "nowrap"
};

const cellStyle = {
  padding: "12px",
  borderBottom: "1px solid #ddd",
  whiteSpace: "nowrap",
  verticalAlign: "top"
};

const recordStyle = {
  marginTop: "12px",
  padding: "12px",
  border: "1px solid #ddd",
  borderRadius: "8px"
};

const filterContainerStyle = {
  display: "flex",
  flexWrap: "wrap",
  gap: "15px",
  alignItems: "flex-end",
  padding: "18px",
  marginTop: "15px",
  marginBottom: "15px",
  border: "1px solid #ddd",
  borderRadius: "10px"
};

const labelStyle = {
  display: "block",
  marginBottom: "7px",
  fontWeight: "600"
};

const inputStyle = {
  width: "100%",
  padding: "11px",
  border: "1px solid #ccc",
  borderRadius: "6px",
  fontSize: "14px",
  boxSizing: "border-box"
};

const warningStyle = {
  padding: "10px",
  borderLeft: "4px solid #d97706",
  background: "#fff7ed",
  color: "#92400e",
  lineHeight: "1.6"
};

const infoStyle = {
  fontSize: "14px",
  color: "#666",
  lineHeight: "1.6"
};

export default AdminDashboard;
