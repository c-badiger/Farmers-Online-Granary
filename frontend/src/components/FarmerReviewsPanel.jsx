import { useEffect, useState } from "react";
import API from "../api";
import StarRating from "./StarRating";
import "./FarmerFeedback.css";

const CATEGORY_LABELS = [
  ["overall", "Overall"],
  ["quality", "Product quality"],
  ["freshness", "Freshness"],
  ["packaging", "Packaging"],
  ["communication", "Communication"],
];

function FarmerReviewsPanel() {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let active = true;
    API.get("reviews/farmer-dashboard/", {
      headers: { Authorization: `Token ${localStorage.getItem("token")}` },
    })
      .then((response) => {
        if (active) {
          setSummary(response.data);
          setError("");
        }
      })
      .catch((requestError) => {
        console.error("Loading farmer reviews failed:", requestError);
        if (active) {
          setError("Unable to load your reviews. Please try again.");
        }
      })
      .finally(() => {
        if (active) {
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [refreshKey]);

  const retry = () => {
    setLoading(true);
    setError("");
    setRefreshKey((key) => key + 1);
  };

  return (
    <section className="farmer-feedback-page">
      <header className="farmer-feedback-heading">
        <p className="farmer-feedback-eyebrow">CUSTOMER FEEDBACK</p>
        <h1>My Reviews</h1>
        <p>Ratings are from customers who completed an order with you.</p>
      </header>

      {loading && (
        <p className="farmer-feedback-state" role="status">
          Loading your reviews…
        </p>
      )}
      {!loading && error && (
        <div className="farmer-feedback-alert" role="alert">
          <p>{error}</p>
          <button
            type="button"
            className="farmer-feedback-secondary"
            onClick={retry}
          >
            Retry
          </button>
        </div>
      )}
      {!loading && !error && summary && (
        <>
          <section className="farmer-review-summary-grid">
            <article className="farmer-feedback-card farmer-review-total">
              <span>Visible customer reviews</span>
              <strong>{summary.total_reviews}</strong>
              <p>Hidden reviews are excluded from these totals.</p>
            </article>
            {CATEGORY_LABELS.map(([key, label]) => (
              <article className="farmer-feedback-card" key={key}>
                <span>{label} average</span>
                <StarRating
                  id={`farmer-average-${key}`}
                  label={label}
                  value={summary.averages?.[key]}
                  readOnly
                />
              </article>
            ))}
          </section>

          <section className="farmer-feedback-card">
            <h2>Rating distribution</h2>
            <div className="farmer-rating-distribution">
              {[5, 4, 3, 2, 1].map((rating) => {
                const count =
                  Number(summary.rating_distribution?.[String(rating)]) || 0;
                const total = Number(summary.total_reviews) || 0;
                const width = total ? `${(count / total) * 100}%` : "0%";
                return (
                  <div className="farmer-rating-distribution-row" key={rating}>
                    <span>{rating} stars</span>
                    <div className="farmer-rating-bar" aria-hidden="true">
                      <span style={{ width }} />
                    </div>
                    <strong>{count}</strong>
                  </div>
                );
              })}
            </div>
          </section>

          <section className="farmer-feedback-card">
            <h2>Recent customer comments</h2>
            {summary.reviews?.length ? (
              <div className="farmer-review-cards">
                {summary.reviews.map((review) => (
                  <article className="farmer-review-card" key={review.id}>
                    <div className="farmer-review-card-heading">
                      <strong>Verified customer</strong>
                      <time dateTime={review.created_at}>
                        {new Date(review.created_at).toLocaleDateString()}
                      </time>
                    </div>
                    <StarRating
                      id={`farmer-review-${review.id}`}
                      label="Overall rating"
                      value={review.overall_rating}
                      readOnly
                    />
                    {review.comment ? (
                      <p>{review.comment}</p>
                    ) : (
                      <p className="farmer-feedback-muted">
                        No written comment was left.
                      </p>
                    )}
                  </article>
                ))}
              </div>
            ) : (
              <p className="farmer-feedback-state">
                No visible reviews yet. Customers can review after their orders
                are completed.
              </p>
            )}
          </section>
        </>
      )}
    </section>
  );
}

export default FarmerReviewsPanel;
