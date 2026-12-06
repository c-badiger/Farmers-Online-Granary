import { useEffect, useRef, useState } from "react";
import API from "../api";
import "./FarmerFeedback.css";

const MAX_DOCUMENT_SIZE = 10 * 1024 * 1024;
const ALLOWED_DOCUMENT_EXTENSIONS = new Set([
  ".pdf",
  ".jpg",
  ".jpeg",
  ".png",
  ".webp",
]);

const STATUS_LABELS = {
  pending: "Pending",
  approved: "Approved",
  rejected: "Rejected",
  more_info_required: "More Information Required",
  suspended: "Suspended",
};

function getRequestErrorMessage(requestError, fallback) {
  const data = requestError.response?.data;
  const fileError = data?.file;
  if (Array.isArray(fileError) && typeof fileError[0] === "string") {
    return fileError[0];
  }
  if (typeof fileError === "string") {
    return fileError;
  }
  if (typeof data?.detail === "string") {
    return data.detail;
  }
  return fallback;
}

function formatDate(value) {
  return new Date(value).toLocaleString();
}

function FarmerVerificationPanel({ onEditProfile }) {
  const [verification, setVerification] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [actionError, setActionError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [documentFile, setDocumentFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(null);
  const [message, setMessage] = useState("");
  const fileInputRef = useRef(null);

  useEffect(() => {
    let active = true;
    API.get("accounts/verification/", {
      headers: { Authorization: `Token ${localStorage.getItem("token")}` },
    })
      .then((response) => {
        if (active) {
          setVerification(response.data);
          setLoadError("");
        }
      })
      .catch((requestError) => {
        console.error("Loading farmer verification status failed:", requestError);
        if (active) {
          setLoadError(
            getRequestErrorMessage(
              requestError,
              "Unable to load your verification status.",
            ),
          );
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

  const handleDocumentChange = (event) => {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }

    const extension = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
    let validationError = "";
    if (!ALLOWED_DOCUMENT_EXTENSIONS.has(extension)) {
      validationError = "Choose a PDF, JPG, PNG, or WEBP document.";
    } else if (file.size === 0) {
      validationError = "The verification document cannot be empty.";
    } else if (file.size > MAX_DOCUMENT_SIZE) {
      validationError = "The verification document must be 10 MB or smaller.";
    }

    setMessage("");
    setActionError(validationError);
    setDocumentFile(validationError ? null : file);
    if (validationError) {
      event.target.value = "";
    }
  };

  const uploadDocument = async (event) => {
    event.preventDefault();
    if (!documentFile || uploading) {
      setMessage("");
      setActionError("Choose a verification document to upload.");
      return;
    }

    const formData = new FormData();
    formData.append("file", documentFile);
    setUploading(true);
    setUploadProgress(0);
    setActionError("");
    setMessage("");
    try {
      const response = await API.post(
        "accounts/verification/documents/",
        formData,
        {
          headers: {
            Authorization: `Token ${localStorage.getItem("token")}`,
          },
          onUploadProgress: (progressEvent) => {
            if (progressEvent.total) {
              setUploadProgress(
                Math.min(
                  100,
                  Math.round((progressEvent.loaded / progressEvent.total) * 100),
                ),
              );
            }
          },
        },
      );
      setVerification((current) =>
        current
          ? {
              ...current,
              documents: [response.data, ...(current.documents || [])],
            }
          : current,
      );
      setDocumentFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
      setMessage("Your verification document was submitted for review.");
    } catch (requestError) {
      console.error("Uploading farmer verification document failed:", requestError);
      setActionError(
        getRequestErrorMessage(
          requestError,
          "Unable to upload the document. Please check the file and retry.",
        ),
      );
    } finally {
      setUploading(false);
      setUploadProgress(null);
    }
  };

  const downloadDocument = async (documentRecord) => {
    setActionError("");
    try {
      const response = await API.get(
        `accounts/verification/documents/${documentRecord.id}/download/`,
        {
          responseType: "blob",
          headers: {
            Authorization: `Token ${localStorage.getItem("token")}`,
          },
        },
      );
      const objectUrl = URL.createObjectURL(response.data);
      const link = window.document.createElement("a");
      link.href = objectUrl;
      link.download = documentRecord.original_filename;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
    } catch (requestError) {
      console.error("Downloading farmer verification document failed:", requestError);
      setActionError("Unable to download this private document.");
    }
  };

  const latestStatusUpdate = verification?.history?.[0]?.created_at;

  return (
    <section className="farmer-feedback-page">
      <header className="farmer-feedback-heading">
        <p className="farmer-feedback-eyebrow">FARMER ACCOUNT</p>
        <h1>Verification Status</h1>
        <p>
          Administrator verification is separate from whether your public farm
          profile is visible.
        </p>
      </header>

      {loading && (
        <p className="farmer-feedback-state" role="status">
          Loading your verification details…
        </p>
      )}
      {!loading && loadError && (
        <div className="farmer-feedback-alert" role="alert">
          <p>{loadError}</p>
          <button
            type="button"
            className="farmer-feedback-secondary"
            onClick={() => {
              setLoading(true);
              setLoadError("");
              setRefreshKey((key) => key + 1);
            }}
          >
            Retry
          </button>
        </div>
      )}
      {!loading && !loadError && !verification && (
        <div className="farmer-feedback-alert" role="alert">
          <p>Your verification details are not available right now.</p>
        </div>
      )}
      {!loading && !loadError && verification && (
        <>
          <section className="farmer-feedback-card verification-status-card">
            <div className="verification-status-header">
              <span
                className={`verification-status-badge verification-status-badge--${verification.status}`}
              >
                {STATUS_LABELS[verification.status] || "Status unavailable"}
              </span>
              {verification.status === "approved" && (
                <span className="farmer-feedback-verified">
                  ✓ Verified Farmer
                </span>
              )}
            </div>
            <p>
              {verification.explanation ||
                "Your verification status will appear here after your account is reviewed."}
            </p>
            <p className="verification-last-updated">
              {latestStatusUpdate
                ? `Latest status update: ${formatDate(latestStatusUpdate)}`
                : "No administrator status update has been recorded yet."}
            </p>
            {verification.latest_reason && (
              <div className="verification-reason">
                <strong>Administrator’s explanation</strong>
                <p>{verification.latest_reason}</p>
              </div>
            )}
            {verification.status === "approved" && (
              <p className="verification-guidance verification-guidance--approved">
                Your farmer verification is approved. You can continue using
                verified-farmer features.
              </p>
            )}
            {verification.status === "rejected" && (
              <p className="verification-guidance verification-guidance--rejected">
                Your verification was not approved. Review the administrator’s
                explanation above and contact the administrator if you need to
                discuss the decision. Only an administrator can change this
                status.
              </p>
            )}
          </section>

          <section className="farmer-feedback-card">
            <div className="farmer-feedback-section-heading">
              <div>
                <h2>Farm details submitted</h2>
                <p>Update these details from your Farmer Profile if needed.</p>
              </div>
              <button
                type="button"
                className="farmer-feedback-secondary"
                onClick={onEditProfile}
              >
                Update farm details
              </button>
            </div>
            <dl className="verification-detail-grid">
              {[
                ["Farmer name", verification.profile?.farmer_name],
                ["Farm name", verification.profile?.farm_name],
                ["Mobile", verification.profile?.mobile],
                ["Village", verification.profile?.village],
                ["Taluk", verification.profile?.taluk],
                ["District", verification.profile?.district],
                ["Farming type", verification.profile?.farming_type],
                ["Crops grown", verification.profile?.crops_grown],
                [
                  "Farm size",
                  verification.profile?.farm_size
                    ? `${verification.profile.farm_size} acres`
                    : "",
                ],
              ].map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{value || "Not provided"}</dd>
                </div>
              ))}
            </dl>
          </section>

          <section className="farmer-feedback-card">
            <div className="farmer-feedback-section-heading">
              <div>
                <h2>Verification documents</h2>
                <p>
                  Documents are private and visible only to you and authorized
                  administrators. No government ID is required.
                </p>
              </div>
            </div>
            <form className="verification-upload-form" onSubmit={uploadDocument}>
              <label>
                Add a document or replacement
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png,.webp"
                  onChange={handleDocumentChange}
                  disabled={uploading}
                />
              </label>
              <span>PDF, JPG, PNG, or WEBP · maximum 10 MB</span>
              <button
                type="submit"
                className="farmer-feedback-primary"
                disabled={uploading || !documentFile}
              >
                {uploading ? "Uploading…" : "Submit document"}
              </button>
            </form>
            {uploading && (
              <div className="verification-upload-progress">
                <span>
                  {uploadProgress === null
                    ? "Uploading document…"
                    : `Uploading document… ${uploadProgress}%`}
                </span>
                <progress
                  aria-label="Document upload progress"
                  max="100"
                  value={uploadProgress ?? undefined}
                />
              </div>
            )}
            {message && (
              <p className="farmer-feedback-success" role="status">
                {message}
              </p>
            )}
            {actionError && (
              <p className="farmer-feedback-error" role="alert">
                {actionError}
              </p>
            )}
            {verification.documents?.length ? (
              <ul className="verification-document-list">
                {verification.documents.map((documentRecord) => (
                  <li key={documentRecord.id}>
                    <div>
                      <strong>{documentRecord.original_filename}</strong>
                      <span>
                        {documentRecord.status === "reviewed"
                          ? "Reviewed by an administrator"
                          : "Submitted · awaiting review"}
                        {" · "}
                        {formatDate(documentRecord.uploaded_at)}
                      </span>
                    </div>
                    <button
                      type="button"
                      className="farmer-feedback-secondary"
                      onClick={() => downloadDocument(documentRecord)}
                    >
                      Download
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="farmer-feedback-state">
                No verification documents have been submitted.
              </p>
            )}
          </section>

          {verification.status === "more_info_required" && (
            <p className="farmer-feedback-note" role="note">
              The administrator requested more information. Submit additional
              or replacement documents above; your status remains unchanged
              until the administrator reviews them.
            </p>
          )}

          <section className="farmer-feedback-card">
            <h2>Verification history</h2>
            {verification.history?.length ? (
              <ol className="verification-history">
                {verification.history.map((entry) => (
                  <li key={entry.id}>
                    <div className="verification-history-heading">
                      <strong>
                        {STATUS_LABELS[entry.previous_status] ||
                          entry.previous_status}{" "}
                        <span aria-hidden="true">→</span>{" "}
                        {STATUS_LABELS[entry.new_status] || entry.new_status}
                      </strong>
                      <time dateTime={entry.created_at}>
                        {formatDate(entry.created_at)}
                      </time>
                    </div>
                    <p>Updated by {entry.actor_name}</p>
                    {entry.reason && (
                      <p className="verification-history-reason">
                        {entry.reason}
                      </p>
                    )}
                  </li>
                ))}
              </ol>
            ) : (
              <p className="farmer-feedback-state">
                No administrator status changes have been recorded yet.
              </p>
            )}
          </section>
        </>
      )}
    </section>
  );
}

export default FarmerVerificationPanel;
