import { useEffect, useMemo, useRef, useState } from "react";
import API from "../api";
import "./FarmerProductQuality.css";

const INITIAL_FORM = {
  product: "",
  farmer_grade: "",
  harvest_date: "",
  variety: "",
  storage_method: "",
  cleaning_status: "not_specified",
  packaging_information: "",
  moisture_percentage: "",
  description: "",
};

const MAX_PHOTOS = 5;
const MAX_PHOTO_SIZE = 10 * 1024 * 1024;
const PHOTO_EXTENSIONS = /\.(jpe?g|png|webp)$/i;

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

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function formatLabel(value) {
  return value
    .replace(/_/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function statusLabel(status) {
  const labels = {
    pending_review: "Pending admin review",
    approved: "Approved",
    rejected: "Rejected",
    reinspection_requested: "Reinspection requested",
  };
  return labels[status] || formatLabel(status || "unknown");
}

function hasMoistureValue(value) {
  return value !== null && value !== undefined && value !== "";
}

function requestFarmerProducts(token) {
  return API.get("products/", {
    params: { mine: "true" },
    headers: { Authorization: `Token ${token}` },
  });
}

function requestFarmerReports(token) {
  return API.get("products/quality-reports/", {
    headers: { Authorization: `Token ${token}` },
  });
}

function photoLoadError(error) {
  const status = error.response?.status;
  if (status === 401) return "Your session has expired. Sign in again to view this photo.";
  if (status === 403) return "You do not have permission to view this photo.";
  if (status === 404) return "This photo is missing or no longer available.";
  return "This photo could not be loaded. Refresh the report and try again.";
}

export function AuthenticatedQualityPhoto({ image, token }) {
  const photoPath = image.image;
  const [loadedImage, setLoadedImage] = useState(null);
  const requestUrl = useMemo(() => {
    if (!photoPath) return "";
    try {
      return new URL(photoPath, API.defaults.baseURL).toString();
    } catch {
      return "";
    }
  }, [photoPath]);

  useEffect(() => {
    if (!token || !requestUrl) return undefined;

    let active = true;
    let objectUrl = "";
    const controller = new AbortController();

    API.get(requestUrl, {
      responseType: "blob",
      signal: controller.signal,
      headers: { Authorization: `Token ${token}` },
    })
      .then((response) => {
        if (!(response.data instanceof Blob) || response.data.size === 0) {
          throw new Error("The photo response was empty.");
        }
        const url = URL.createObjectURL(response.data);
        if (!active) {
          URL.revokeObjectURL(url);
          return;
        }
        objectUrl = url;
        setLoadedImage({ url, error: "" });
      })
      .catch((error) => {
        if (active && !controller.signal.aborted) {
          console.error("Loading quality report photo failed:", error);
          setLoadedImage({
            url: "",
            error: photoLoadError(error),
          });
        }
      });

    return () => {
      active = false;
      controller.abort();
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [requestUrl, token]);

  if (!photoPath) {
    return <div className="quality-photo-placeholder">Photo unavailable</div>;
  }
  if (!token) {
    return (
      <div className="quality-photo-placeholder" role="status">
        Sign in to view this photo
      </div>
    );
  }
  if (!requestUrl) {
    return <div className="quality-photo-placeholder">Invalid photo URL</div>;
  }

  if (loadedImage?.error) {
    return (
      <div className="quality-photo-placeholder quality-photo-error" role="alert">
        {loadedImage.error}
      </div>
    );
  }
  if (!loadedImage?.url) {
    return (
      <div className="quality-photo-placeholder" role="status">
        Loading photo...
      </div>
    );
  }

  return (
    <a
      className="quality-photo-link"
      href={loadedImage.url}
      target="_blank"
      rel="noreferrer"
      aria-label={`Open quality report photo ${image.id}`}
    >
      <img src={loadedImage.url} alt={`Product photo ${image.id}`} />
    </a>
  );
}

function VisualObservations({ report }) {
  const analysis = report.visual_quality_indicators;
  const analyses = Array.isArray(analysis?.images) ? analysis.images : [];

  return (
    <section className="quality-observations" aria-label="Automated image observations">
      <h4>Automated image observations</h4>
      <p className="quality-observation-notice">
        These are limited observations about image pixels only. They are not a
        product grade, certification, freshness assessment, or food-safety
        result. Final verification always requires manual admin review.
      </p>

      {analysis?.assessment_reliability && (
        <p className="quality-reliability">
          Reliability limitation: {formatLabel(analysis.assessment_reliability)}
        </p>
      )}

      {report.images?.map((image) => {
        const imageAnalysis = analyses.find(
          (item) => Number(item.image_id) === Number(image.id),
        )?.result;
        const measurements = imageAnalysis?.indicators?.measurements || {};
        const interpretations = imageAnalysis?.indicators?.interpretations || {};
        const warnings = Array.isArray(imageAnalysis?.warnings)
          ? imageAnalysis.warnings
          : [];
        const limitations = Array.isArray(imageAnalysis?.limitations)
          ? imageAnalysis.limitations
          : [];

        return (
          <div className="quality-observation-card" key={image.id}>
            <h5>Photo {image.id}</h5>
            {Object.keys(measurements).length > 0 && (
              <dl className="quality-indicator-list">
                {Object.entries(measurements).map(([name, value]) => (
                  <div key={name}>
                    <dt>{formatLabel(name)}</dt>
                    <dd>{String(value)}</dd>
                  </div>
                ))}
              </dl>
            )}
            {Object.keys(interpretations).length > 0 && (
              <dl className="quality-indicator-list">
                {Object.entries(interpretations).map(([name, value]) => (
                  <div key={name}>
                    <dt>{formatLabel(name)}</dt>
                    <dd>{String(value)}</dd>
                  </div>
                ))}
              </dl>
            )}
            {warnings.length > 0 && (
              <div className="quality-analysis-warning">
                <strong>Image limitations noted</strong>
                <ul>
                  {warnings.map((warning, index) => (
                    <li key={warning.code || index}>
                      {warning.message || String(warning)}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {limitations.length > 0 && (
              <div className="quality-analysis-limitations">
                <strong>What these observations cannot tell you</strong>
                <ul>
                  {limitations.map((limitation, index) => (
                    <li key={`${image.id}-limitation-${index}`}>{limitation}</li>
                  ))}
                </ul>
              </div>
            )}
            {!imageAnalysis && (
              <p className="quality-no-observation">
                No image observations are available for this photo.
              </p>
            )}
          </div>
        );
      })}

      {analysis?.manual_review_required !== false && (
        <p className="quality-manual-review">
          Final verification requires manual admin review.
        </p>
      )}
    </section>
  );
}

function FarmerProductQuality() {
  const token = localStorage.getItem("token");
  const fileInputRef = useRef(null);
  const [products, setProducts] = useState([]);
  const [reports, setReports] = useState([]);
  const [form, setForm] = useState(INITIAL_FORM);
  const [photos, setPhotos] = useState([]);
  const [editingReport, setEditingReport] = useState(null);
  const [productsLoading, setProductsLoading] = useState(true);
  const [reportsLoading, setReportsLoading] = useState(true);
  const [productsError, setProductsError] = useState("");
  const [reportsError, setReportsError] = useState("");
  const [photoError, setPhotoError] = useState("");
  const [submitError, setSubmitError] = useState("");
  const [success, setSuccess] = useState("");
  const [saving, setSaving] = useState(false);

  const fetchReports = async () => {
    setReportsLoading(true);
    setReportsError("");
    try {
      const response = await requestFarmerReports(token);
      setReports(response.data);
    } catch (error) {
      console.error("Fetching farmer quality reports failed:", error);
      setReportsError(getApiError(error, "Unable to load your quality reports."));
    } finally {
      setReportsLoading(false);
    }
  };

  useEffect(() => {
    let active = true;

    requestFarmerProducts(token)
      .then((response) => {
        if (active) setProducts(response.data);
      })
      .catch((error) => {
        console.error("Fetching products for quality reports failed:", error);
        if (active) {
          setProductsError(getApiError(error, "Unable to load your products."));
        }
      })
      .finally(() => {
        if (active) setProductsLoading(false);
      });

    requestFarmerReports(token)
      .then((response) => {
        if (active) setReports(response.data);
      })
      .catch((error) => {
        console.error("Fetching farmer quality reports failed:", error);
        if (active) {
          setReportsError(
            getApiError(error, "Unable to load your quality reports."),
          );
        }
      })
      .finally(() => {
        if (active) setReportsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [token]);

  const resetForm = () => {
    setForm(INITIAL_FORM);
    setPhotos([]);
    setEditingReport(null);
    setPhotoError("");
    setSubmitError("");
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handlePhotoChange = (event) => {
    const selected = Array.from(event.target.files || []);
    setPhotoError("");

    if (selected.length > MAX_PHOTOS) {
      setPhotos([]);
      setPhotoError(`Choose no more than ${MAX_PHOTOS} photos at a time.`);
      event.target.value = "";
      return;
    }
    const invalidPhoto = selected.find(
      (photo) =>
        !PHOTO_EXTENSIONS.test(photo.name) ||
        photo.size <= 0 ||
        photo.size > MAX_PHOTO_SIZE,
    );
    if (invalidPhoto) {
      setPhotos([]);
      setPhotoError(
        "Photos must be non-empty JPG, PNG, or WebP files no larger than 10 MB each.",
      );
      event.target.value = "";
      return;
    }
    setPhotos(selected);
  };

  const handleEditReinspection = (report) => {
    setEditingReport(report);
    setForm({
      product: report.product ? String(report.product) : "",
      farmer_grade: report.farmer_grade || "",
      harvest_date: report.harvest_date || "",
      variety: report.variety || "",
      storage_method: report.storage_method || "",
      cleaning_status: report.cleaning_status || "not_specified",
      packaging_information: report.packaging_information || "",
      moisture_percentage: report.moisture_percentage ?? "",
      description: report.description || "",
    });
    setPhotos([]);
    setPhotoError("");
    setSubmitError("");
    setSuccess("");
    if (fileInputRef.current) fileInputRef.current.value = "";
    document.getElementById("quality-report-form")?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitError("");
    setSuccess("");

    if (!photos.length) {
      setPhotoError(
        editingReport
          ? "Add at least one new photo before submitting your reinspection."
          : "Upload at least one product quality photo.",
      );
      return;
    }

    const data = new FormData();
    data.append("product", form.product);
    data.append("farmer_grade", form.farmer_grade);
    data.append("harvest_date", form.harvest_date);
    data.append("variety", form.variety.trim());
    data.append("storage_method", form.storage_method.trim());
    data.append("cleaning_status", form.cleaning_status);
    data.set(
      "packaging_information",
      String(form.packaging_information ?? "").trim(),
    );
    const moisturePercentage = String(form.moisture_percentage ?? "").trim();
    data.set("moisture_percentage", moisturePercentage);
    data.append("description", form.description.trim());
    photos.forEach((photo) => data.append("photos", photo));

    setSaving(true);
    try {
      if (editingReport) {
        await API.patch(
          `products/quality-reports/${editingReport.id}/`,
          data,
          { headers: { Authorization: `Token ${token}` } },
        );
        setSuccess("Your additional photos and report details were submitted for review.");
      } else {
        await API.post("products/quality-reports/", data, {
          headers: { Authorization: `Token ${token}` },
        });
        setSuccess("Your quality report was submitted for manual review.");
      }
      resetForm();
      await fetchReports();
    } catch (error) {
      console.error("Submitting farmer quality report failed:", error);
      setSubmitError(
        getApiError(error, "Unable to submit your report. Please try again."),
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="quality-section">
      <div className="quality-intro">
        <h2>Request product verification</h2>
        <p>
          Share details about your product and upload clear photographs. An
          administrator reviews every report before any product is verified.
        </p>
      </div>

      <form
        id="quality-report-form"
        className="quality-form"
        onSubmit={handleSubmit}
      >
        <div className="quality-form-heading">
          <div>
            <h3>{editingReport ? "Update for reinspection" : "New quality report"}</h3>
            <p>
              {editingReport
                ? "Add new photos and update the report details requested for reinspection."
                : "Fields marked with * are required. Upload one or more product photos."}
            </p>
          </div>
          {editingReport && (
            <button
              type="button"
              className="quality-secondary-button"
              onClick={resetForm}
            >
              Cancel update
            </button>
          )}
        </div>

        <div className="quality-form-grid">
          <div className="quality-field">
            <label htmlFor="quality-product">Your product *</label>
            <select
              id="quality-product"
              name="product"
              value={form.product}
              onChange={(event) =>
                setForm((current) => ({ ...current, product: event.target.value }))
              }
              disabled={
                productsLoading ||
                Boolean(editingReport && editingReport.product)
              }
              required
            >
              <option value="">
                {productsLoading ? "Loading your products..." : "Select a product"}
              </option>
              {products.map((product) => (
                <option key={product.id} value={product.id}>
                  {product.name}
                </option>
              ))}
            </select>
            {editingReport?.product && (
              <small>The product linked to this report cannot be changed here.</small>
            )}
            {editingReport && !editingReport.product && (
              <small>Select one of your products to link it to this report.</small>
            )}
          </div>

          <div className="quality-field">
            <label htmlFor="quality-grade">Farmer-provided grade *</label>
            <select
              id="quality-grade"
              value={form.farmer_grade}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  farmer_grade: event.target.value,
                }))
              }
              required
            >
              <option value="">Select a grade</option>
              <option value="A">A</option>
              <option value="B">B</option>
              <option value="C">C</option>
            </select>
            <small>This is your submitted grade, not an admin decision.</small>
          </div>

          <div className="quality-field">
            <label htmlFor="quality-harvest-date">Harvest date *</label>
            <input
              id="quality-harvest-date"
              type="date"
              value={form.harvest_date}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  harvest_date: event.target.value,
                }))
              }
              required
            />
          </div>

          <div className="quality-field">
            <label htmlFor="quality-variety">Variety *</label>
            <input
              id="quality-variety"
              value={form.variety}
              onChange={(event) =>
                setForm((current) => ({ ...current, variety: event.target.value }))
              }
              maxLength={150}
              required
            />
          </div>

          <div className="quality-field">
            <label htmlFor="quality-storage">Storage method *</label>
            <input
              id="quality-storage"
              value={form.storage_method}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  storage_method: event.target.value,
                }))
              }
              maxLength={150}
              required
            />
          </div>

          <div className="quality-field">
            <label htmlFor="quality-cleaning">Cleaning status *</label>
            <select
              id="quality-cleaning"
              value={form.cleaning_status}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  cleaning_status: event.target.value,
                }))
              }
              required
            >
              <option value="cleaned">Cleaned</option>
              <option value="not_cleaned">Not cleaned</option>
              <option value="not_specified">Not specified</option>
            </select>
          </div>

          <div className="quality-field">
            <label htmlFor="quality-moisture">Moisture percentage (optional)</label>
            <input
              id="quality-moisture"
              type="number"
              min="0"
              max="100"
              step="0.01"
              value={form.moisture_percentage}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  moisture_percentage: event.target.value,
                }))
              }
            />
          </div>

          <div className="quality-field quality-photo-field">
            <label htmlFor="quality-photos">
              {editingReport ? "Additional product photos *" : "Product quality photos *"}
            </label>
            <input
              ref={fileInputRef}
              id="quality-photos"
              type="file"
              accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
              multiple
              onChange={handlePhotoChange}
              aria-describedby="quality-photo-help"
            />
            <small id="quality-photo-help">
              JPG, PNG, or WebP; up to {MAX_PHOTOS} per submission and 10 MB each.
            </small>
            {photos.length > 0 && (
              <span className="quality-selected-photos">
                Selected: {photos.map((photo) => photo.name).join(", ")}
              </span>
            )}
            {photoError && (
              <span className="quality-field-error" role="alert">
                {photoError}
              </span>
            )}
          </div>

          <div className="quality-field quality-field-wide">
            <label htmlFor="quality-packaging">Packaging information *</label>
            <textarea
              id="quality-packaging"
              rows="3"
              value={form.packaging_information}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  packaging_information: event.target.value,
                }))
              }
              required
            />
          </div>

          <div className="quality-field quality-field-wide">
            <label htmlFor="quality-description">Additional description (optional)</label>
            <textarea
              id="quality-description"
              rows="3"
              value={form.description}
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  description: event.target.value,
                }))
              }
            />
          </div>
        </div>

        {productsError && (
          <p className="quality-error" role="alert">{productsError}</p>
        )}
        {submitError && (
          <p className="quality-error" role="alert">{submitError}</p>
        )}
        {success && (
          <p className="quality-success" role="status">{success}</p>
        )}

        <div className="quality-submit-row">
          <button
            type="submit"
            className="quality-submit-button"
            disabled={
              saving ||
              productsLoading ||
              Boolean(productsError) ||
              products.length === 0
            }
          >
            {saving
              ? "Submitting..."
              : editingReport
                ? "Submit updated report"
                : "Submit for manual review"}
          </button>
          {!productsLoading && !productsError && products.length === 0 && (
            <span className="quality-empty-products">
              Add a product in My Products before submitting a report.
            </span>
          )}
        </div>
      </form>

      <div className="quality-reports-heading">
        <div>
          <h2>Your quality reports</h2>
          <p>Track report status and any review remarks below.</p>
        </div>
        <button
          type="button"
          className="quality-secondary-button"
          onClick={fetchReports}
          disabled={reportsLoading}
        >
          {reportsLoading ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      {reportsError && (
        <div className="quality-error quality-reports-error" role="alert">
          <span>{reportsError}</span>
          <button type="button" onClick={fetchReports} disabled={reportsLoading}>
            Try again
          </button>
        </div>
      )}

      {reportsLoading ? (
        <div className="quality-state" role="status">Loading your reports...</div>
      ) : reportsError ? null : reports.length === 0 ? (
        <div className="quality-state quality-empty-state">
          <h3>No quality reports yet</h3>
          <p>Submit a report above to request a manual product review.</p>
        </div>
      ) : (
        <div className="quality-report-list">
          {reports.map((report) => (
            <article className="quality-report-card" key={report.id}>
              <header className="quality-report-header">
                <div>
                  <h3>{report.product_name || "Product report"}</h3>
                  <p>Submitted {formatDate(report.submitted_at)}</p>
                </div>
                <span
                  className={`quality-status quality-status-${report.status || "unknown"}`}
                >
                  {statusLabel(report.status)}
                </span>
              </header>

              <dl className="quality-report-details">
                <div><dt>Your grade</dt><dd>{report.farmer_grade || "—"}</dd></div>
                <div><dt>Harvest date</dt><dd>{report.harvest_date || "—"}</dd></div>
                <div><dt>Variety</dt><dd>{report.variety || "—"}</dd></div>
                <div><dt>Storage method</dt><dd>{report.storage_method || "—"}</dd></div>
                <div><dt>Cleaning status</dt><dd>{formatLabel(report.cleaning_status || "not specified")}</dd></div>
                <div>
                  <dt>Moisture</dt>
                  <dd>
                    {hasMoistureValue(report.moisture_percentage)
                      ? `${report.moisture_percentage}%`
                      : "Not provided"}
                  </dd>
                </div>
                <div className="quality-detail-wide">
                  <dt>Packaging information</dt>
                  <dd>{report.packaging_information || "—"}</dd>
                </div>
                {report.description && (
                  <div className="quality-detail-wide">
                    <dt>Description</dt><dd>{report.description}</dd>
                  </div>
                )}
              </dl>

              {Array.isArray(report.images) && (
                <div className="quality-report-photos">
                  <h4>Uploaded photos</h4>
                  <div className="quality-photo-list">
                    {report.images.length > 0 ? (
                      report.images.map((image) => (
                        <AuthenticatedQualityPhoto
                          key={image.id}
                          image={image}
                          token={token}
                        />
                      ))
                    ) : (
                      <p className="quality-photo-placeholder">
                        No photos are available for this report.
                      </p>
                    )}
                  </div>
                </div>
              )}

              <VisualObservations report={report} />

              {Array.isArray(report.review_history) && report.review_history.length > 0 && (
                <section className="quality-review-history">
                  <h4>Review history</h4>
                  <ol>
                    {report.review_history.map((review, index) => (
                      <li key={`${report.id}-review-${index}`}>
                        <strong>{statusLabel(review.action)}</strong>
                        <time dateTime={review.created_at}>
                          {formatDate(review.created_at)}
                        </time>
                        <p>{review.remarks || "No remarks provided."}</p>
                      </li>
                    ))}
                  </ol>
                </section>
              )}

              {report.status === "reinspection_requested" && (
                <button
                  type="button"
                  className="quality-reinspection-button"
                  onClick={() => handleEditReinspection(report)}
                  disabled={saving}
                >
                  Update details and add photos
                </button>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

export default FarmerProductQuality;
