import { useEffect, useState } from "react";
import API from "../api";
import "./AdminFarmerTools.css";

const RATING_LABELS = [
  ["overall_rating", "Overall"],
  ["quality_rating", "Quality"],
  ["freshness_rating", "Freshness"],
  ["packaging_rating", "Packaging"],
  ["communication_rating", "Communication"],
];

function AdminReviewModeration() {
  const [activeTab, setActiveTab] = useState("reviews");
  const [reviews, setReviews] = useState([]);
  const [reports, setReports] = useState([]);
  const [history, setHistory] = useState([]);
  const [search, setSearch] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [visibility, setVisibility] = useState("");
  const [reportStatus, setReportStatus] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [loading, setLoading] = useState(true);
  const [savingId, setSavingId] = useState(null);
  const [reasons, setReasons] = useState({});
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    let active = true;
    const params = {};
    if (appliedSearch.trim()) params.search = appliedSearch.trim();
    if (activeTab === "reviews" && visibility) {
      params.is_visible = visibility;
    }
    if (activeTab === "reports" && reportStatus) {
      params.status = reportStatus;
    }
    const endpoint =
      activeTab === "reviews"
        ? "reviews/admin/reviews/"
        : activeTab === "reports"
          ? "reviews/admin/reports/"
          : "reviews/admin/moderation-history/";

    API.get(endpoint, {
      params,
      headers: { Authorization: `Token ${localStorage.getItem("token")}` },
    })
      .then((response) => {
        if (!active) return;
        if (activeTab === "reviews") setReviews(response.data);
        else if (activeTab === "reports") setReports(response.data);
        else setHistory(response.data);
        setError("");
      })
      .catch((requestError) => {
        console.error("Loading farmer review moderation data failed:", requestError);
        if (active) {
          setError("Unable to load review moderation data.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [activeTab, appliedSearch, visibility, reportStatus, refreshKey]);

  const runModeration = async (reviewId, isVisible) => {
    const reason = (reasons[reviewId] || "").trim();
    if (!reason) {
      setError("Enter a reason before hiding or restoring a review.");
      return;
    }

    setSavingId(reviewId);
    setError("");
    setSuccess("");
    try {
      await API.post(
        `reviews/admin/reviews/${reviewId}/moderate/`,
        { is_visible: isVisible, reason },
        {
          headers: { Authorization: `Token ${localStorage.getItem("token")}` },
        },
      );
      setReasons((current) => ({ ...current, [reviewId]: "" }));
      setSuccess(
        isVisible ? "Review restored." : "Review hidden and reports resolved.",
      );
      setLoading(true);
      setRefreshKey((key) => key + 1);
    } catch (requestError) {
      console.error("Moderating farmer review failed:", requestError);
      setError(
        requestError.response?.data?.detail ||
          "Unable to update review visibility.",
      );
    } finally {
      setSavingId(null);
    }
  };

  const applySearch = (event) => {
    event.preventDefault();
    setLoading(true);
    setAppliedSearch(search);
  };

  const selectTab = (nextTab) => {
    setLoading(true);
    setError("");
    setSuccess("");
    setActiveTab(nextTab);
  };

  const renderReview = (review, report = null) => (
    <article className="admin-review-record" key={`${report ? "report-" : ""}${review.id}`}>
      <header className="admin-review-record-heading">
        <div>
          <strong>{review.farmer_name || "Farmer"}</strong>
          <span>
            {report
              ? `Reported by ${report.reporter_name} · ${report.status}`
              : `Customer ${review.customer_name} · Order #${review.order_id}`}
          </span>
        </div>
        <span
          className={`admin-status-pill ${
            review.is_visible ? "admin-status-pill--approved" : "admin-status-pill--rejected"
          }`}
        >
          {review.is_visible ? "Visible" : "Hidden"}
        </span>
      </header>
      <div className="admin-review-ratings">
        {RATING_LABELS.map(([field, label]) => (
          <span key={field}>
            {label}: <strong>{review[field] ?? "—"}/5</strong>
          </span>
        ))}
      </div>
      <p className="admin-review-comment">
        {review.comment || "No comment provided."}
      </p>
      {report && (
        <p className="admin-review-report-reason">
          <strong>Report reason:</strong> {report.reason}
        </p>
      )}
      {!report && (
        <p className="admin-review-report-count">
          {review.report_count} report{review.report_count === 1 ? "" : "s"}
        </p>
      )}
      <div className="admin-review-moderation-controls">
        <label>
          Moderation reason
          <textarea
            rows={2}
            maxLength={1000}
            value={reasons[review.id] || ""}
            onChange={(event) =>
              setReasons((current) => ({
                ...current,
                [review.id]: event.target.value,
              }))
            }
          />
        </label>
        <button
          type="button"
          className="admin-farmer-secondary"
          disabled={savingId === review.id}
          onClick={() => runModeration(review.id, !review.is_visible)}
        >
          {savingId === review.id
            ? "Saving…"
            : review.is_visible
              ? "Hide review"
              : "Restore review"}
        </button>
      </div>
    </article>
  );

  return (
    <main className="admin-farmer-tools-page">
      <header className="admin-farmer-tools-header">
        <div>
          <p className="admin-farmer-tools-eyebrow">CUSTOMER FEEDBACK</p>
          <h1>Farmer Reviews</h1>
          <p>Review reports and moderate visibility without changing ratings or comments.</p>
        </div>
        <button
          type="button"
          className="admin-farmer-secondary"
          disabled={loading}
          onClick={() => {
            setLoading(true);
            setRefreshKey((key) => key + 1);
          }}
        >
          {loading ? "Loading…" : "Refresh"}
        </button>
      </header>

      <nav className="admin-review-tabs" aria-label="Review moderation sections">
        {[
          ["reviews", "All reviews"],
          ["reports", "Reported reviews"],
          ["history", "Moderation history"],
        ].map(([tab, label]) => (
          <button
            type="button"
            key={tab}
            className={activeTab === tab ? "is-active" : ""}
            onClick={() => selectTab(tab)}
          >
            {label}
          </button>
        ))}
      </nav>

      <section className="admin-review-moderation-card">
        <form className="admin-farmer-search" onSubmit={applySearch}>
          <label htmlFor="admin-review-search">Search reviews</label>
          <div>
            <input
              id="admin-review-search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Comment, farmer, customer, or report reason"
            />
            <button type="submit" className="admin-farmer-secondary">
              Search
            </button>
          </div>
          {activeTab === "reviews" && (
            <select
              aria-label="Filter reviews by visibility"
              value={visibility}
              onChange={(event) => {
                setLoading(true);
                setVisibility(event.target.value);
              }}
            >
              <option value="">All visibility states</option>
              <option value="true">Visible</option>
              <option value="false">Hidden</option>
            </select>
          )}
          {activeTab === "reports" && (
            <select
              aria-label="Filter reports by status"
              value={reportStatus}
              onChange={(event) => {
                setLoading(true);
                setReportStatus(event.target.value);
              }}
            >
              <option value="">All report states</option>
              <option value="pending">Pending</option>
              <option value="resolved">Resolved</option>
              <option value="dismissed">Dismissed</option>
            </select>
          )}
        </form>

        {error && (
          <p className="admin-farmer-error" role="alert">
            {error}
          </p>
        )}
        {success && (
          <p className="admin-farmer-success" role="status">
            {success}
          </p>
        )}
        {loading && (
          <p className="admin-farmer-state" role="status">
            Loading {activeTab === "history" ? "moderation history" : activeTab}…
          </p>
        )}
        {!loading && !error && activeTab === "reviews" && reviews.length === 0 && (
          <p className="admin-farmer-state">No reviews match these filters.</p>
        )}
        {!loading && !error && activeTab === "reviews" && (
          <div className="admin-review-list">
            {reviews.map((review) => renderReview(review))}
          </div>
        )}
        {!loading && !error && activeTab === "reports" && reports.length === 0 && (
          <p className="admin-farmer-state">No reported reviews match these filters.</p>
        )}
        {!loading && !error && activeTab === "reports" && (
          <div className="admin-review-list">
            {reports.map((report) =>
              renderReview(
                {
                  id: report.review_id,
                  order_id: report.order_id,
                  farmer_name: report.farmer_name,
                  is_visible: report.review_is_visible,
                  overall_rating: report.overall_rating,
                  quality_rating: report.quality_rating,
                  freshness_rating: report.freshness_rating,
                  packaging_rating: report.packaging_rating,
                  communication_rating: report.communication_rating,
                  comment: report.review_comment,
                },
                report,
              ),
            )}
          </div>
        )}
        {!loading && !error && activeTab === "history" && (
          history.length ? (
            <ol className="admin-review-history">
              {history.map((entry) => (
                <li key={entry.id}>
                  <strong>Review #{entry.review_id}</strong>
                  <span>
                    {entry.actor_name} ·{" "}
                    {new Date(entry.created_at).toLocaleString()}
                  </span>
                  <p>{entry.reason}</p>
                </li>
              ))}
            </ol>
          ) : (
            <p className="admin-farmer-state">No moderation actions recorded.</p>
          )
        )}
      </section>
    </main>
  );
}

export default AdminReviewModeration;
