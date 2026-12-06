import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import API from "../api";
import { AuthenticatedQualityPhoto } from "../components/FarmerProductQuality";
import AdminFPOConnect from "../components/AdminFPOConnect";
import AdminSupermarketPrices from "../components/AdminSupermarketPrices";
import AdminFarmerVerification from "../components/AdminFarmerVerification";
import AdminReviewModeration from "../components/AdminReviewModeration";
import "./AdminDashboard.css";

const REVIEW_ACTIONS = [
  { value: "approved", label: "Approve report" },
  { value: "rejected", label: "Reject report" },
  { value: "reinspection_requested", label: "Request reinspection" },
];

function getApiError(error, fallback) {
  const data = error.response?.data;
  if (!data) return fallback;
  if (typeof data === "string") return data;
  if (typeof data.detail === "string") return data.detail;

  const messages = Object.entries(data).flatMap(([field, value]) => {
    const items = Array.isArray(value) ? value : [value];
    return items
      .filter(Boolean)
      .map((item) => `${field.replace(/_/g, " ")}: ${String(item)}`);
  });

  return messages.length ? messages.join("\n") : fallback;
}

function formatLabel(value) {
  if (!value) return "Not provided";
  return String(value)
    .replace(/_/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function formatDate(value) {
  if (!value) return "Not provided";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString();
}

function statusLabel(status) {
  const labels = {
    pending_review: "Pending review",
    approved: "Approved",
    rejected: "Rejected",
    reinspection_requested: "Reinspection requested",
  };
  return labels[status] || formatLabel(status);
}

function displayObservation(value) {
  if (value === null || value === undefined || value === "") {
    return "Not available";
  }
  if (Array.isArray(value)) {
    return value.length ? (
      <ul className="admin-quality-observation-list">
        {value.map((item, index) => (
          <li key={`${index}-${String(item)}`}>{displayObservation(item)}</li>
        ))}
      </ul>
    ) : (
      "None returned"
    );
  }
  if (typeof value === "object") {
    const entries = Object.entries(value);
    return entries.length ? (
      <dl className="admin-quality-observation-details">
        {entries.map(([key, item]) => (
          <div key={key}>
            <dt>{formatLabel(key)}</dt>
            <dd>{displayObservation(item)}</dd>
          </div>
        ))}
      </dl>
    ) : (
      "None returned"
    );
  }
  if (typeof value === "boolean") return value ? "Yes" : "No";
  return String(value);
}

function VisualIndicators({ report }) {
  const indicators = report.visual_quality_indicators || {};
  const analysisImages = Array.isArray(indicators.images)
    ? indicators.images
    : [];
  const reportImages = Array.isArray(report.images) ? report.images : [];

  return (
    <section className="admin-quality-section">
      <div className="admin-quality-section-heading">
        <div>
          <p className="admin-quality-eyebrow">Image observations</p>
          <h3>Visual quality indicators</h3>
        </div>
        <span className="admin-quality-reliability">
          Reliability: {formatLabel(indicators.assessment_reliability || "limited")}
        </span>
      </div>

      <div className="admin-quality-notice" role="note">
        These are automated image observations only. They are not a quality
        grade, certification, freshness assessment, or food-safety result.
        Final verification always requires manual admin review.
      </div>

      {reportImages.length ? (
        <div className="admin-quality-photo-grid">
          {reportImages.map((image) => (
            <div className="admin-quality-photo-card" key={image.id}>
              <AuthenticatedQualityPhoto
                image={image}
                token={localStorage.getItem("token")}
              />
              <p>Photo uploaded {formatDate(image.uploaded_at)}</p>
            </div>
          ))}
        </div>
      ) : (
        <p className="admin-quality-muted">No photos are attached to this report.</p>
      )}

      {analysisImages.length ? (
        <div className="admin-quality-analysis-list">
          {analysisImages.map((item) => {
            const result = item.result || {};
            const visualData = result.indicators || {};
            const warnings = Array.isArray(result.warnings)
              ? result.warnings
              : [];
            const limitations = Array.isArray(result.limitations)
              ? result.limitations
              : [];

            return (
              <article
                className="admin-quality-analysis-card"
                key={item.image_id}
              >
                <h4>Photo {item.image_id} observations</h4>
                <p className="admin-quality-analysis-status">
                  Analysis status: {formatLabel(result.status || "Not available")}
                  {result.assessment_reliability
                    ? ` · Reliability: ${formatLabel(result.assessment_reliability)}`
                    : ""}
                </p>
                <div className="admin-quality-observations">
                  {displayObservation(visualData)}
                </div>

                <div className="admin-quality-caveats">
                  <h5>Warnings returned</h5>
                  {warnings.length ? (
                    <ul>
                      {warnings.map((warning, index) => (
                        <li key={`${warning.code || "warning"}-${index}`}>
                          {warning.message || warning.code || String(warning)}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p>No warnings returned for this image.</p>
                  )}
                  <h5>Limitations returned</h5>
                  {limitations.length ? (
                    <ul>
                      {limitations.map((limitation, index) => (
                        <li key={`${index}-${String(limitation)}`}>
                          {String(limitation)}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p>No limitations were provided for this image.</p>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      ) : (
        <p className="admin-quality-muted">
          No image observations were returned. Manual review is still required.
        </p>
      )}
    </section>
  );
}

function AdminQualityReview() {
  const navigate = useNavigate();
  const token = localStorage.getItem("token");
  const [reports, setReports] = useState([]);
  const [selectedReportId, setSelectedReportId] = useState(null);
  const [selectedReport, setSelectedReport] = useState(null);
  const [queueLoading, setQueueLoading] = useState(Boolean(token));
  const [queueError, setQueueError] = useState("");
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [remarks, setRemarks] = useState("");
  const [reviewError, setReviewError] = useState("");
  const [reviewMessage, setReviewMessage] = useState("");
  const [submittingAction, setSubmittingAction] = useState("");
  const detailController = useRef(null);

  useEffect(() => {
    let active = true;

    if (!token) return () => {
      active = false;
    };

    API.get("products/quality-reports/admin/", {
      headers: { Authorization: `Token ${token}` },
    })
      .then((response) => {
        if (!active) return;
        if (!Array.isArray(response.data)) {
          throw new Error("The quality report list response was not a list.");
        }
        setReports(response.data);
      })
      .catch((error) => {
        if (active) {
          console.error("Loading pending quality reports failed:", error);
          setQueueError(
            getApiError(error, "Unable to load pending quality reports.")
          );
        }
      })
      .finally(() => {
        if (active) setQueueLoading(false);
      });

    return () => {
      active = false;
    };
  }, [token]);

  useEffect(
    () => () => {
      detailController.current?.abort();
    },
    []
  );

  const openReport = async (reportId) => {
    detailController.current?.abort();
    const controller = new AbortController();
    detailController.current = controller;
    setSelectedReportId(reportId);
    setSelectedReport(null);
    setDetailLoading(true);
    setDetailError("");
    setRemarks("");
    setReviewError("");
    setReviewMessage("");

    try {
      const response = await API.get(
        `products/quality-reports/admin/${reportId}/`,
        {
          signal: controller.signal,
          headers: { Authorization: `Token ${token}` },
        }
      );
      if (!controller.signal.aborted) setSelectedReport(response.data);
    } catch (error) {
      if (!controller.signal.aborted) {
        console.error("Loading quality report details failed:", error);
        setDetailError(getApiError(error, "Unable to load report details."));
      }
    } finally {
      if (!controller.signal.aborted) setDetailLoading(false);
    }
  };

  const submitReview = async (action) => {
    const trimmedRemarks = remarks.trim();
    if (action !== "approved" && !trimmedRemarks) {
      setReviewError(
        action === "rejected"
          ? "Add remarks explaining why this report is being rejected."
          : "Add remarks explaining what the farmer should address during reinspection."
      );
      return;
    }

    setSubmittingAction(action);
    setReviewError("");
    setReviewMessage("");
    try {
      const response = await API.post(
        `products/quality-reports/admin/${selectedReport.id}/review/`,
        { action, remarks: trimmedRemarks },
        { headers: { Authorization: `Token ${token}` } }
      );
      const reviewedReport = response.data.report;
      setSelectedReport(reviewedReport);
      setReports((currentReports) =>
        currentReports.filter((report) => report.id !== reviewedReport.id)
      );
      setRemarks("");
      setReviewMessage(
        `Review recorded. Current status: ${statusLabel(reviewedReport.status)}.`
      );
    } catch (error) {
      console.error("Submitting quality report review failed:", error);
      setReviewError(getApiError(error, "Unable to submit this review."));
    } finally {
      setSubmittingAction("");
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("role");
    localStorage.removeItem("username");
    navigate("/login", { replace: true });
  };

  return (
    <main className="admin-quality-page">
      <header className="admin-quality-header">
        <div>
          <p className="admin-quality-eyebrow">Staff workspace</p>
          <h1>Product Quality Review</h1>
          <p>Review farmer submissions and record a manual decision.</p>
        </div>
        <div className="admin-quality-header-actions">
          <span>
            Signed in as <strong>{localStorage.getItem("username") || "Admin"}</strong>
          </span>
          <Link to="/" className="admin-quality-secondary-button">
            Marketplace
          </Link>
          <button
            type="button"
            className="admin-quality-secondary-button"
            onClick={handleLogout}
          >
            Log out
          </button>
        </div>
      </header>

      <div className="admin-quality-layout">
        <section className="admin-quality-queue" aria-labelledby="admin-quality-queue-title">
          <div className="admin-quality-queue-heading">
            <div>
              <p className="admin-quality-eyebrow">Review queue</p>
              <h2 id="admin-quality-queue-title">Pending reports</h2>
            </div>
            <span className="admin-quality-count">{reports.length}</span>
          </div>

          {queueLoading && (
            <p className="admin-quality-state" role="status">
              Loading pending reports…
            </p>
          )}
          {!queueLoading && !token && (
            <p className="admin-quality-error" role="alert">
              Sign in as an admin to load quality reports.
            </p>
          )}
          {queueError && (
            <p className="admin-quality-error" role="alert">
              {queueError}
            </p>
          )}
          {!queueLoading && token && !queueError && reports.length === 0 && (
            <p className="admin-quality-state">
              There are no pending quality reports to review.
            </p>
          )}
          {!queueLoading && token && !queueError && reports.length > 0 && (
            <div className="admin-quality-report-list">
              {reports.map((report) => (
                <button
                  type="button"
                  key={report.id}
                  className={`admin-quality-report-item${
                    selectedReportId === report.id ? " is-selected" : ""
                  }`}
                  disabled={Boolean(submittingAction)}
                  onClick={() => openReport(report.id)}
                >
                  <span className="admin-quality-report-item-title">
                    {report.product_name || "Unnamed product"}
                  </span>
                  <span>Farmer: {report.farmer_username || "Not available"}</span>
                  <span>Submitted {formatDate(report.submitted_at)}</span>
                  <span className="admin-quality-status admin-quality-status--pending_review">
                    {statusLabel(report.status)}
                  </span>
                </button>
              ))}
            </div>
          )}
        </section>

        <section className="admin-quality-detail" aria-live="polite">
          {!selectedReportId && (
            <div className="admin-quality-empty-detail">
              <span aria-hidden="true">📋</span>
              <h2>Select a report</h2>
              <p>Choose a pending report to inspect its details and photos.</p>
            </div>
          )}

          {detailLoading && (
            <p className="admin-quality-state" role="status">
              Loading report details…
            </p>
          )}
          {detailError && (
            <p className="admin-quality-error" role="alert">
              {detailError}
            </p>
          )}

          {selectedReport && (
            <>
              <div className="admin-quality-report-heading">
                <div>
                  <p className="admin-quality-eyebrow">
                    Report #{selectedReport.id}
                  </p>
                  <h2>{selectedReport.product_name || "Unnamed product"}</h2>
                </div>
                <span
                  className={`admin-quality-status admin-quality-status--${selectedReport.status}`}
                >
                  {statusLabel(selectedReport.status)}
                </span>
              </div>

              <section className="admin-quality-section">
                <div className="admin-quality-section-heading">
                  <div>
                    <p className="admin-quality-eyebrow">Submission</p>
                    <h3>Farmer-provided details</h3>
                  </div>
                </div>
                <dl className="admin-quality-details-grid">
                  <div>
                    <dt>Product</dt>
                    <dd>
                      {selectedReport.product_name || "Not provided"}
                      {selectedReport.product_id
                        ? ` (ID ${selectedReport.product_id})`
                        : ""}
                    </dd>
                  </div>
                  <div>
                    <dt>Farmer</dt>
                    <dd>{selectedReport.farmer_username || "Not provided"}</dd>
                  </div>
                  <div>
                    <dt>Submitted</dt>
                    <dd>{formatDate(selectedReport.submitted_at)}</dd>
                  </div>
                  <div>
                    <dt>Farmer grade</dt>
                    <dd>{selectedReport.farmer_grade || "Not provided"}</dd>
                  </div>
                  <div>
                    <dt>Harvest date</dt>
                    <dd>{formatDate(selectedReport.harvest_date)}</dd>
                  </div>
                  <div>
                    <dt>Variety</dt>
                    <dd>{selectedReport.variety || "Not provided"}</dd>
                  </div>
                  <div>
                    <dt>Storage method</dt>
                    <dd>{selectedReport.storage_method || "Not provided"}</dd>
                  </div>
                  <div>
                    <dt>Cleaning status</dt>
                    <dd>{formatLabel(selectedReport.cleaning_status)}</dd>
                  </div>
                  <div>
                    <dt>Packaging information</dt>
                    <dd>{selectedReport.packaging_information || "Not provided"}</dd>
                  </div>
                  <div>
                    <dt>Moisture percentage</dt>
                    <dd>
                      {selectedReport.moisture_percentage === null ||
                      selectedReport.moisture_percentage === undefined ||
                      selectedReport.moisture_percentage === ""
                        ? "Not provided"
                        : `${selectedReport.moisture_percentage}%`}
                    </dd>
                  </div>
                  <div className="admin-quality-details-full">
                    <dt>Description</dt>
                    <dd>{selectedReport.description || "Not provided"}</dd>
                  </div>
                </dl>
              </section>

              <VisualIndicators report={selectedReport} />

              <section className="admin-quality-section">
                <div className="admin-quality-section-heading">
                  <div>
                    <p className="admin-quality-eyebrow">Audit trail</p>
                    <h3>Review history</h3>
                  </div>
                </div>
                {selectedReport.review_history?.length ? (
                  <ol className="admin-quality-history">
                    {selectedReport.review_history.map((review) => (
                      <li key={review.id}>
                        <div>
                          <strong>{statusLabel(review.action)}</strong>
                          <span>
                            {review.reviewer_username || "Admin"} ·{" "}
                            {formatDate(review.created_at)}
                          </span>
                        </div>
                        <p>{review.remarks || "No remarks recorded."}</p>
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="admin-quality-muted">
                    No review history has been recorded.
                  </p>
                )}
              </section>

              {selectedReport.status === "pending_review" && (
                <section className="admin-quality-review-panel">
                  <h3>Record manual review</h3>
                  <p>
                    Visual observations do not make a decision. Review the
                    submission and record your decision below.
                  </p>
                  <label htmlFor="admin-quality-remarks">
                    Review remarks
                  </label>
                  <textarea
                    id="admin-quality-remarks"
                    rows="4"
                    maxLength="2000"
                    value={remarks}
                    onChange={(event) => setRemarks(event.target.value)}
                    placeholder="Required for rejection or reinspection; optional for approval."
                  />
                  {reviewError && (
                    <p className="admin-quality-error" role="alert">
                      {reviewError}
                    </p>
                  )}
                  {reviewMessage && (
                    <p className="admin-quality-success" role="status">
                      {reviewMessage}
                    </p>
                  )}
                  <div className="admin-quality-review-actions">
                    {REVIEW_ACTIONS.map((action) => (
                      <button
                        type="button"
                        key={action.value}
                        className={`admin-quality-action admin-quality-action--${action.value}`}
                        disabled={Boolean(submittingAction)}
                        onClick={() => submitReview(action.value)}
                      >
                        {submittingAction === action.value
                          ? "Saving…"
                          : action.label}
                      </button>
                    ))}
                  </div>
                </section>
              )}
              {reviewMessage && selectedReport.status !== "pending_review" && (
                <p className="admin-quality-success" role="status">
                  {reviewMessage}
                </p>
              )}
            </>
          )}
        </section>
      </div>
    </main>
  );
}

function AdminDashboard() {
  const [activeWorkspace, setActiveWorkspace] = useState("quality");

  return (
    <div className="admin-dashboard-shell">
      <nav
        className="admin-dashboard-workspaces"
        role="tablist"
        aria-label="Admin workspaces"
      >
        <button
          type="button"
          role="tab"
          aria-selected={activeWorkspace === "quality"}
          className={activeWorkspace === "quality" ? "is-active" : ""}
          onClick={() => setActiveWorkspace("quality")}
        >
          Product Quality
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeWorkspace === "fpos"}
          className={activeWorkspace === "fpos" ? "is-active" : ""}
          onClick={() => setActiveWorkspace("fpos")}
        >
          FPO Connect
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeWorkspace === "supermarket-prices"}
          className={
            activeWorkspace === "supermarket-prices" ? "is-active" : ""
          }
          onClick={() => setActiveWorkspace("supermarket-prices")}
        >
          Supermarket Prices
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeWorkspace === "farmer-verification"}
          className={
            activeWorkspace === "farmer-verification" ? "is-active" : ""
          }
          onClick={() => setActiveWorkspace("farmer-verification")}
        >
          Farmer Verification
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeWorkspace === "farmer-reviews"}
          className={activeWorkspace === "farmer-reviews" ? "is-active" : ""}
          onClick={() => setActiveWorkspace("farmer-reviews")}
        >
          Farmer Reviews
        </button>
      </nav>
      {activeWorkspace === "quality" ? (
        <AdminQualityReview />
      ) : activeWorkspace === "fpos" ? (
        <AdminFPOConnect />
      ) : activeWorkspace === "farmer-verification" ? (
        <AdminFarmerVerification />
      ) : activeWorkspace === "farmer-reviews" ? (
        <AdminReviewModeration />
      ) : (
        <AdminSupermarketPrices />
      )}
    </div>
  );
}

export default AdminDashboard;
