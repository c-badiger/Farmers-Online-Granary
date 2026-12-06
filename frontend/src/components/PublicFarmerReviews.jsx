import { useEffect, useState } from "react";
import API from "../api";
import StarRating from "./StarRating";
import "./FarmerFeedback.css";

const CATEGORY_LABELS = [
  ["quality_rating", "Quality"],
  ["freshness_rating", "Freshness"],
  ["packaging_rating", "Packaging"],
  ["communication_rating", "Communication"],
];

function PublicReviewCard({ review }) {
  const [reporting, setReporting] = useState(false);
  const [reason, setReason] = useState("");
  const [reportLoading, setReportLoading] = useState(false);
  const [reportMessage, setReportMessage] = useState("");
  const [reportError, setReportError] = useState("");
  const isLoggedIn = Boolean(localStorage.getItem("token"));

  const submitReport = async (event) => {
    event.preventDefault();
    if (!reason.trim()) {
      setReportError("Add a short reason for reporting this review.");
      return;
    }

    setReportLoading(true);
    setReportError("");
    try {
      await API.post(
        `reviews/${review.id}/report/`,
        { review: review.id, reason: reason.trim() },
        {
          headers: {
            Authorization: `Token ${localStorage.getItem("token")}`,
          },
        },
      );
      setReportMessage("Thank you. The review was reported for admin review.");
      setReporting(false);
    } catch (requestError) {
      console.error("Reporting farmer review failed:", requestError);
      setReportError(
        (typeof requestError.response?.data?.detail === "string" &&
          requestError.response.data.detail) ||
          "Unable to submit this report. Please sign in and retry.",
      );
    } finally {
      setReportLoading(false);
    }
  };

  return (
    <article className="public-farmer-review-card">
      <header className="public-farmer-review-heading">
        <div>
          <strong>{review.reviewer_label}</strong>
          {review.verified_purchase && (
            <span className="public-farmer-purchase-badge">
              Verified purchase
            </span>
          )}
        </div>
        <time dateTime={review.created_at}>
          {new Date(review.created_at).toLocaleDateString()}
        </time>
      </header>
      <StarRating
        id={`public-farmer-review-${review.id}`}
        label="Overall rating"
        value={review.overall_rating}
        readOnly
      />
      <div className="public-farmer-review-categories">
        {CATEGORY_LABELS.map(([field, label]) => (
          review[field] != null && (
            <span key={field}>
              {label}: {review[field]}/5
            </span>
          )
        ))}
      </div>
      {review.comment && <p>{review.comment}</p>}
      {isLoggedIn && !reportMessage && (
        <div className="public-farmer-report">
          {!reporting ? (
            <button type="button" onClick={() => setReporting(true)}>
              Report review
            </button>
          ) : (
            <form onSubmit={submitReport}>
              <label>
                Why are you reporting this?
                <textarea
                  maxLength={1000}
                  rows={2}
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                />
              </label>
              {reportError && (
                <span className="farmer-feedback-error" role="alert">
                  {reportError}
                </span>
              )}
              <div>
                <button type="submit" disabled={reportLoading}>
                  {reportLoading ? "Submitting…" : "Submit report"}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setReporting(false);
                    setReportError("");
                  }}
                  disabled={reportLoading}
                >
                  Cancel
                </button>
              </div>
            </form>
          )}
        </div>
      )}
      {reportMessage && (
        <p className="farmer-feedback-success" role="status">
          {reportMessage}
        </p>
      )}
    </article>
  );
}

function PublicFarmerReviews({ farmerId }) {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retryCount, setRetryCount] = useState(0);

  useEffect(() => {
    let active = true;
    API.get(`reviews/farmers/${farmerId}/`)
      .then((response) => {
        if (active) {
          setSummary(response.data);
          setError("");
        }
      })
      .catch((requestError) => {
        console.error("Loading public farmer reviews failed:", requestError);
        if (active) {
          setError("Customer reviews could not be loaded.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [farmerId, retryCount]);

  return (
    <section className="public-farmer-reviews-section">
      <div className="fpp-section-heading">
        <div>
          <p className="fpp-eyebrow">CUSTOMER FEEDBACK</p>
          <h2>Farmer reviews</h2>
        </div>
        {!loading && !error && summary && (
          <span className="fpp-product-count">
            {summary.total_reviews} visible review
            {summary.total_reviews === 1 ? "" : "s"}
          </span>
        )}
      </div>
      {loading && (
        <div className="fpp-state-card" role="status">
          <p>Loading customer reviews…</p>
        </div>
      )}
      {!loading && error && (
        <div className="fpp-state-card fpp-error-card" role="alert">
          <p>{error}</p>
          <button
            type="button"
            className="fpp-button"
            onClick={() => {
              setLoading(true);
              setRetryCount((count) => count + 1);
            }}
          >
            Retry
          </button>
        </div>
      )}
      {!loading && !error && summary && (
        <>
          <div className="public-farmer-rating-summary">
            <div className="public-farmer-overall-rating">
              <span>Overall rating</span>
              <StarRating
                id={`farmer-public-rating-${farmerId}`}
                label="Overall rating"
                value={summary.averages?.overall}
                readOnly
              />
            </div>
            <div className="public-farmer-category-averages">
              {CATEGORY_LABELS.map(([field, label]) => {
                const averageKey = field.replace("_rating", "");
                return (
                  <div key={field}>
                    <span>{label}</span>
                    <strong>
                      {summary.averages?.[averageKey] ?? "—"}
                      {summary.averages?.[averageKey] !== null &&
                      summary.averages?.[averageKey] !== undefined
                        ? "/5"
                        : ""}
                    </strong>
                  </div>
                );
              })}
            </div>
          </div>
          {summary.reviews?.length ? (
            <div className="public-farmer-review-list">
              {summary.reviews.map((review) => (
                <PublicReviewCard review={review} key={review.id} />
              ))}
            </div>
          ) : (
            <div className="fpp-state-card">
              <p>No visible customer reviews yet.</p>
            </div>
          )}
        </>
      )}
    </section>
  );
}

export default PublicFarmerReviews;
