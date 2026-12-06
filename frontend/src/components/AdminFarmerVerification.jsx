import { useEffect, useMemo, useState } from "react";
import API from "../api";
import "./AdminFarmerTools.css";

const STATUSES = [
  ["pending", "Pending"],
  ["approved", "Approved"],
  ["rejected", "Rejected"],
  ["more_info_required", "More information required"],
  ["suspended", "Suspended"],
];

const STATUS_ACTIONS = {
  pending: [
    ["approved", "Approve farmer"],
    ["rejected", "Reject"],
    ["more_info_required", "Request more information"],
  ],
  more_info_required: [
    ["approved", "Approve farmer"],
    ["rejected", "Reject"],
    ["more_info_required", "Request more information"],
  ],
  rejected: [["pending", "Reopen review"]],
  approved: [["suspended", "Suspend farmer"]],
  suspended: [["approved", "Restore approval"]],
};

const REASON_REQUIRED = new Set([
  "rejected",
  "more_info_required",
  "suspended",
  "pending",
]);

const statusLabel = (status) =>
  STATUSES.find(([value]) => value === status)?.[1] || status;

function AdminFarmerVerification() {
  const [farmers, setFarmers] = useState([]);
  const [counts, setCounts] = useState({});
  const [selectedFarmer, setSelectedFarmer] = useState(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [savingStatus, setSavingStatus] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [reason, setReason] = useState("");

  useEffect(() => {
    let active = true;
    const params = {};
    if (statusFilter) params.status = statusFilter;
    if (appliedSearch.trim()) params.search = appliedSearch.trim();
    API.get("accounts/admin/farmer-verifications/", {
      params,
      headers: { Authorization: `Token ${localStorage.getItem("token")}` },
    })
      .then((response) => {
        if (active) {
          setFarmers(response.data.results || []);
          setCounts(response.data.counts || {});
          setError("");
        }
      })
      .catch((requestError) => {
        console.error("Loading farmer verification queue failed:", requestError);
        if (active) {
          setError("Unable to load the farmer verification queue.");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [statusFilter, appliedSearch, refreshKey]);

  const selectedDetails = useMemo(
    () =>
      farmers.find((farmer) => farmer.id === selectedFarmer?.id) ||
      selectedFarmer,
    [farmers, selectedFarmer],
  );

  const selectFarmer = async (farmer) => {
    setSelectedFarmer(farmer);
    setDetailLoading(true);
    setError("");
    try {
      const response = await API.get(
        `accounts/admin/farmer-verifications/${farmer.id}/`,
        {
          headers: { Authorization: `Token ${localStorage.getItem("token")}` },
        },
      );
      setSelectedFarmer(response.data);
    } catch (requestError) {
      console.error("Loading farmer verification details failed:", requestError);
      setError("Unable to load this farmer’s submitted details.");
    } finally {
      setDetailLoading(false);
    }
  };

  const applyDecision = async (nextStatus) => {
    if (savingStatus) return;
    if (REASON_REQUIRED.has(nextStatus) && !reason.trim()) {
      setError("Enter a reason for this verification decision.");
      return;
    }
    if (!selectedDetails) return;

    setSavingStatus(true);
    setError("");
    setSuccess("");
    try {
      const response = await API.post(
        `accounts/admin/farmer-verifications/${selectedDetails.id}/decision/`,
        { status: nextStatus, reason: reason.trim() },
        {
          headers: { Authorization: `Token ${localStorage.getItem("token")}` },
        },
      );
      setSelectedFarmer(response.data);
      setFarmers((current) =>
        current.map((farmer) =>
          farmer.id === response.data.id ? response.data : farmer,
        ),
      );
      setReason("");
      setSuccess(`Verification status updated to ${statusLabel(nextStatus)}.`);
      setLoading(true);
      setRefreshKey((key) => key + 1);
    } catch (requestError) {
      console.error("Saving farmer verification decision failed:", requestError);
      const message = requestError.response?.data?.reason?.[0] ||
        requestError.response?.data?.status?.[0] ||
        requestError.response?.data?.detail;
      setError(
        typeof message === "string"
          ? message
          : "Unable to update verification status.",
      );
    } finally {
      setSavingStatus(false);
    }
  };

  const downloadDocument = async (documentRecord) => {
    setError("");
    try {
      const response = await API.get(
        `accounts/verification/documents/${documentRecord.id}/download/`,
        {
          responseType: "blob",
          headers: { Authorization: `Token ${localStorage.getItem("token")}` },
        },
      );
      const objectUrl = URL.createObjectURL(response.data);
      const link = window.document.createElement("a");
      link.href = objectUrl;
      link.download = documentRecord.original_filename;
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
    } catch (requestError) {
      console.error("Loading private farmer document failed:", requestError);
      setError("Unable to open this verification document.");
    }
  };

  const applySearch = (event) => {
    event.preventDefault();
    setLoading(true);
    setAppliedSearch(search);
  };

  return (
    <main className="admin-farmer-tools-page">
      <header className="admin-farmer-tools-header">
        <div>
          <p className="admin-farmer-tools-eyebrow">FARMER ACCOUNTS</p>
          <h1>Farmer Verification</h1>
          <p>Review submitted farm details and record auditable decisions.</p>
        </div>
        <button
          type="button"
          className="admin-farmer-secondary"
          onClick={() => {
            setLoading(true);
            setRefreshKey((key) => key + 1);
          }}
          disabled={loading}
        >
          {loading ? "Refreshing…" : "Refresh"}
        </button>
      </header>

      <section className="admin-verification-counts" aria-label="Verification status counts">
        {STATUSES.map(([value, label]) => (
          <button
            type="button"
            className={`admin-verification-count${statusFilter === value ? " is-active" : ""}`}
            key={value}
            onClick={() => {
              setLoading(true);
              setStatusFilter(statusFilter === value ? "" : value);
            }}
          >
            <span>{label}</span>
            <strong>{counts[value] || 0}</strong>
          </button>
        ))}
      </section>

      <div className="admin-farmer-tools-layout">
        <section className="admin-farmer-queue">
          <form className="admin-farmer-search" onSubmit={applySearch}>
            <label htmlFor="verification-search">Search farmers</label>
            <div>
              <input
                id="verification-search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Name, farm, mobile, or district"
              />
              <button type="submit" className="admin-farmer-secondary">
                Search
              </button>
            </div>
            <select
              aria-label="Filter by verification status"
              value={statusFilter}
              onChange={(event) => {
                setLoading(true);
                setStatusFilter(event.target.value);
              }}
            >
              <option value="">All statuses</option>
              {STATUSES.map(([value, label]) => (
                <option value={value} key={value}>
                  {label}
                </option>
              ))}
            </select>
          </form>

          {loading && (
            <p className="admin-farmer-state" role="status">
              Loading verification requests…
            </p>
          )}
          {!loading && error && (
            <p className="admin-farmer-error" role="alert">
              {error}
            </p>
          )}
          {!loading && !error && farmers.length === 0 && (
            <p className="admin-farmer-state">
              No farmers match this status or search.
            </p>
          )}
          {!loading && !error && farmers.length > 0 && (
            <div className="admin-farmer-table-wrap">
              <table className="admin-farmer-table">
                <thead>
                  <tr>
                    <th>Farmer / Farm</th>
                    <th>District</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {farmers.map((farmer) => (
                    <tr
                      key={farmer.id}
                      className={
                        selectedFarmer?.id === farmer.id ? "is-selected" : ""
                      }
                    >
                      <td>
                        <button
                          type="button"
                          className="admin-farmer-row-link"
                          onClick={() => selectFarmer(farmer)}
                        >
                          <strong>{farmer.farmer_name}</strong>
                          <span>{farmer.farm_name || "Farm name not provided"}</span>
                        </button>
                      </td>
                      <td>{farmer.district || "—"}</td>
                      <td>
                        <span
                          className={`admin-status-pill admin-status-pill--${farmer.verification_status}`}
                        >
                          {statusLabel(farmer.verification_status)}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="admin-farmer-detail">
          {!selectedDetails ? (
            <p className="admin-farmer-state">
              Select a farmer to review their submitted details and documents.
            </p>
          ) : detailLoading ? (
            <p className="admin-farmer-state" role="status">
              Loading farmer details…
            </p>
          ) : (
            <>
              <div className="admin-farmer-detail-heading">
                <div>
                  <p className="admin-farmer-tools-eyebrow">REVIEW DETAILS</p>
                  <h2>{selectedDetails.farmer_name}</h2>
                  <p>{selectedDetails.farm_name || "Farm name not provided"}</p>
                </div>
                <span
                  className={`admin-status-pill admin-status-pill--${selectedDetails.verification_status}`}
                >
                  {statusLabel(selectedDetails.verification_status)}
                </span>
              </div>
              <dl className="admin-farmer-detail-grid">
                {[
                  ["Username", selectedDetails.username],
                  ["Mobile", selectedDetails.mobile],
                  ["Village", selectedDetails.village],
                  ["Taluk", selectedDetails.taluk],
                  ["District", selectedDetails.district],
                  ["Farming type", selectedDetails.farming_type],
                  ["Crops grown", selectedDetails.crops_grown],
                  [
                    "Farm size",
                    selectedDetails.farm_size
                      ? `${selectedDetails.farm_size} acres`
                      : "",
                  ],
                ].map(([label, value]) => (
                  <div key={label}>
                    <dt>{label}</dt>
                    <dd>{value || "Not provided"}</dd>
                  </div>
                ))}
              </dl>

              <section className="admin-farmer-documents">
                <h3>Submitted documents</h3>
                {selectedDetails.documents?.length ? (
                  <ul>
                    {selectedDetails.documents.map((documentRecord) => (
                      <li key={documentRecord.id}>
                        <div>
                          <strong>{documentRecord.original_filename}</strong>
                          <span>
                            {documentRecord.status} ·{" "}
                            {new Date(
                              documentRecord.uploaded_at,
                            ).toLocaleDateString()}
                          </span>
                        </div>
                        <button
                          type="button"
                          className="admin-farmer-secondary"
                          onClick={() => downloadDocument(documentRecord)}
                        >
                          Review document
                        </button>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p>No verification documents were submitted.</p>
                )}
              </section>

              <section className="admin-farmer-audit">
                <h3>Verification audit history</h3>
                {selectedDetails.history?.length ? (
                  <ol>
                    {selectedDetails.history.map((entry) => (
                      <li key={entry.id}>
                        <strong>
                          {statusLabel(entry.previous_status)} →{" "}
                          {statusLabel(entry.new_status)}
                        </strong>
                        <span>
                          {entry.actor_name} ·{" "}
                          {new Date(entry.created_at).toLocaleString()}
                        </span>
                        <p>{entry.reason || "No reason recorded."}</p>
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p>No admin decisions have been recorded.</p>
                )}
              </section>

              <section className="admin-farmer-decision">
                <h3>Record decision</h3>
                <label htmlFor="verification-reason">
                  Reason (required for rejection, more information, suspension,
                  and reopening)
                </label>
                <textarea
                  id="verification-reason"
                  rows={3}
                  maxLength={2000}
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                  placeholder="Explain the verification decision"
                />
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
                <div className="admin-farmer-actions">
                  {(STATUS_ACTIONS[selectedDetails.verification_status] || []).map(
                    ([nextStatus, label]) => (
                      <button
                        type="button"
                        key={nextStatus}
                        className={
                          nextStatus === "approved"
                            ? "admin-farmer-primary"
                            : "admin-farmer-secondary"
                        }
                        onClick={() => applyDecision(nextStatus)}
                        disabled={savingStatus}
                      >
                        {savingStatus ? "Saving…" : label}
                      </button>
                    ),
                  )}
                </div>
              </section>
            </>
          )}
        </section>
      </div>
    </main>
  );
}

export default AdminFarmerVerification;
