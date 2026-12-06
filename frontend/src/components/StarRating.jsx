function StarRating({
  id,
  label,
  value,
  onChange,
  readOnly = false,
  required = false,
}) {
  if (readOnly) {
    const rating = Number(value) || 0;
    return (
      <span className="farmer-rating-display" aria-label={`${rating} out of 5`}>
        {[1, 2, 3, 4, 5].map((star) => (
          <span
            aria-hidden="true"
            className={star <= rating ? "is-filled" : ""}
            key={star}
          >
            ★
          </span>
        ))}
        <strong>{rating ? rating.toFixed(1) : "—"}</strong>
      </span>
    );
  }

  return (
    <fieldset className="farmer-rating-control">
      <legend>{label}</legend>
      <div className="farmer-rating-options" role="radiogroup">
        {[1, 2, 3, 4, 5].map((star) => (
          <label key={star} title={`${star} out of 5`}>
            <input
              type="radio"
              name={`${id}-${label}`}
              value={star}
              checked={Number(value) === star}
              onChange={() => onChange(star)}
              required={required}
            />
            <span
              aria-hidden="true"
              className={star <= Number(value) ? "is-filled" : ""}
            >
              ★
            </span>
            <span className="farmer-rating-sr-only">{star} out of 5</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export default StarRating;
