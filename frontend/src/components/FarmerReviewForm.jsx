import { useState } from "react";
import API from "../api";
import StarRating from "./StarRating";
import "./FarmerFeedback.css";

const RATING_FIELDS = [
  ["overall_rating", "Overall", true],
  ["quality_rating", "Product quality", false],
  ["freshness_rating", "Freshness", false],
  ["packaging_rating", "Packaging", false],
  ["communication_rating", "Communication", false],
];

function FarmerReviewForm({ orderId, farmerId, farmerName, onSubmitted }) {
  const [ratings, setRatings] = useState({});
  const [comment, setComment] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(false);
  const [formOpen, setFormOpen] = useState(false);

  const submitReview = async (event) => {
    event.preventDefault();
    if (loading || !ratings.overall_rating) {
      setError("Choose a 1–5 star overall rating.");
      return;
    }

    setLoading(true);
    setError("");
    try {
      const response = await API.post(
        "reviews/",
        {
          order: orderId,
          farmer: farmerId,
          ...ratings,
          comment: comment.trim(),
        },
        {
          headers: {
            Authorization: `Token ${localStorage.getItem("token")}`,
          },
        },
      );
      setSuccess(true);
      onSubmitted(response.data);
    } catch (requestError) {
      console.error("Submitting farmer review failed:", requestError);
      const details = requestError.response?.data;
      const message =
        typeof details?.detail === "string"
          ? details.detail
          : Object.values(details || {})
              .flat()
              .filter(Boolean)
              .join(" ");
      setError(message || "Unable to submit your review. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  if (success) {
    return (
      <p className="farmer-review-submitted" role="status">
        ✓ Review submitted for {farmerName}
      </p>
    );
  }

  return (
    <section className="farmer-review-entry">
      {!formOpen ? (
        <div className="farmer-review-entry-heading">
          <strong>{farmerName}</strong>
          <button
            type="button"
            className="farmer-feedback-secondary"
            onClick={() => setFormOpen(true)}
          >
            Write Review
          </button>
        </div>
      ) : (
        <form className="farmer-review-form" onSubmit={submitReview}>
          <h4>Rate {farmerName}</h4>
          <div className="farmer-review-rating-grid">
            {RATING_FIELDS.map(([field, label, required]) => (
              <StarRating
                id={`order-${orderId}-farmer-${farmerId}`}
                key={field}
                label={label}
                value={ratings[field]}
                required={required}
                onChange={(value) =>
                  setRatings((current) => ({ ...current, [field]: value }))
                }
              />
            ))}
          </div>
          <label className="farmer-review-comment">
            Optional comment
            <textarea
              value={comment}
              maxLength={1000}
              rows={3}
              onChange={(event) => setComment(event.target.value)}
              placeholder="Share your experience with this farmer"
            />
          </label>
          {error && (
            <p className="farmer-feedback-error" role="alert">
              {error}
            </p>
          )}
          <button
            className="farmer-feedback-primary"
            type="submit"
            disabled={loading}
          >
            {loading ? "Submitting review…" : "Submit review"}
          </button>
        </form>
      )}
    </section>
  );
}

export default FarmerReviewForm;
