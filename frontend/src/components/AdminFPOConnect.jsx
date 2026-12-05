import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import API from "../api";
import "./AdminFPOConnect.css";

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

function getPage(data) {
  if (!data || !Array.isArray(data.results)) {
    throw new Error("The FPO API returned an unexpected list response.");
  }
  return data;
}

function formatDate(value) {
  if (!value) return "Not available";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? String(value)
    : date.toLocaleString("en-IN");
}

function formatLabel(value) {
  if (!value) return "Not provided";
  return String(value)
    .replace(/_/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function StatusBadge({ status }) {
  return (
    <span className={`admin-fpo-status admin-fpo-status--${status || "unknown"}`}>
      {formatLabel(status)}
    </span>
  );
}

function AdminFPOConnect() {
  const token = localStorage.getItem("token");
  const navigate = useNavigate();
  const [activeSection, setActiveSection] = useState("registrations");

  const [registrations, setRegistrations] = useState([]);
  const [registrationsPage, setRegistrationsPage] = useState(1);
  const [registrationsHasMore, setRegistrationsHasMore] = useState(false);
  const [registrationsLoading, setRegistrationsLoading] = useState(Boolean(token));
  const [registrationsMoreLoading, setRegistrationsMoreLoading] =
    useState(false);
  const [registrationsError, setRegistrationsError] = useState(
    token ? "" : "Sign in as an admin to review FPO registrations."
  );
  const [selectedRegistration, setSelectedRegistration] = useState(null);
  const [registrationRemarks, setRegistrationRemarks] = useState("");
  const [registrationAction, setRegistrationAction] = useState("");
  const [registrationMessage, setRegistrationMessage] = useState("");

  const [joinRequests, setJoinRequests] = useState([]);
  const [joinRequestsPage, setJoinRequestsPage] = useState(1);
  const [joinRequestsHasMore, setJoinRequestsHasMore] = useState(false);
  const [joinRequestsLoading, setJoinRequestsLoading] = useState(false);
  const [joinRequestsMoreLoading, setJoinRequestsMoreLoading] =
    useState(false);
  const [joinRequestsError, setJoinRequestsError] = useState("");
  const [joinRequestStatus, setJoinRequestStatus] = useState("pending");
  const [selectedJoinRequest, setSelectedJoinRequest] = useState(null);
  const [joinRemarks, setJoinRemarks] = useState("");
  const [joinAction, setJoinAction] = useState("");
  const [joinMessage, setJoinMessage] = useState("");

  const [documentLoading, setDocumentLoading] = useState(false);
  const [documentError, setDocumentError] = useState("");
  const [documentUrl, setDocumentUrl] = useState("");
  const documentUrlRef = useRef("");
  const documentControllerRef = useRef(null);

  useEffect(() => {
    if (!token) return undefined;

    let active = true;
    const controller = new AbortController();
    API.get("fpos/registrations/admin/", {
      params: { status: "pending", page: 1 },
      signal: controller.signal,
      headers: { Authorization: `Token ${token}` },
    })
      .then((response) => {
        const page = getPage(response.data);
        if (!active) return;
        setRegistrations(page.results);
        setRegistrationsPage(1);
        setRegistrationsHasMore(Boolean(page.next));
        setSelectedRegistration(page.results[0] || null);
      })
      .catch((error) => {
        if (!active || controller.signal.aborted) return;
        console.error("Loading pending FPO registrations failed:", error);
        setRegistrationsError(
          getApiError(error, "Unable to load pending FPO registrations.")
        );
      })
      .finally(() => {
        if (active) setRegistrationsLoading(false);
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [token]);

  const fetchJoinRequests = async (
    statusFilter,
    pageNumber = 1,
    append = false
  ) => {
    setJoinRequestsLoading(!append);
    setJoinRequestsMoreLoading(append);
    setJoinRequestsError("");
    try {
      const response = await API.get("fpos/join-requests/admin/", {
        params: { status: statusFilter, page: pageNumber },
        headers: { Authorization: `Token ${token}` },
      });
      const page = getPage(response.data);
      setJoinRequests((current) =>
        append ? [...current, ...page.results] : page.results
      );
      setJoinRequestsPage(pageNumber);
      setJoinRequestsHasMore(Boolean(page.next));
      if (!append) {
        setSelectedJoinRequest(page.results[0] || null);
        setJoinRemarks("");
        setJoinMessage("");
      }
    } catch (error) {
      console.error("Loading FPO join requests for admin failed:", error);
      setJoinRequestsError(
        getApiError(error, "Unable to load FPO join requests.")
      );
    } finally {
      setJoinRequestsLoading(false);
      setJoinRequestsMoreLoading(false);
    }
  };

  useEffect(
    () => () => {
      documentControllerRef.current?.abort();
      if (documentUrlRef.current) {
        URL.revokeObjectURL(documentUrlRef.current);
      }
    },
    []
  );

  const clearDocument = () => {
    documentControllerRef.current?.abort();
    documentControllerRef.current = null;
    if (documentUrlRef.current) {
      URL.revokeObjectURL(documentUrlRef.current);
      documentUrlRef.current = "";
    }
    setDocumentUrl("");
    setDocumentError("");
    setDocumentLoading(false);
  };

  const selectRegistration = (registration) => {
    clearDocument();
    setSelectedRegistration(registration);
    setRegistrationRemarks("");
    setRegistrationMessage("");
  };

  const loadDocument = async () => {
    if (!selectedRegistration || !token) return;
    clearDocument();
    const controller = new AbortController();
    documentControllerRef.current = controller;
    setDocumentLoading(true);
    try {
      const response = await API.get(
        `fpos/registrations/${selectedRegistration.id}/document/`,
        {
          responseType: "blob",
          signal: controller.signal,
          headers: { Authorization: `Token ${token}` },
        }
      );
      if (!(response.data instanceof Blob) || response.data.size === 0) {
        throw new Error("The document response was empty.");
      }
      const url = URL.createObjectURL(response.data);
      if (controller.signal.aborted) {
        URL.revokeObjectURL(url);
        return;
      }
      documentUrlRef.current = url;
      setDocumentUrl(url);
    } catch (error) {
      if (controller.signal.aborted) return;
      console.error("Loading the private FPO registration document failed:", error);
      const status = error.response?.status;
      setDocumentError(
        status === 401
          ? "Your admin session has expired. Sign in again."
          : status === 403
            ? "Your account is not permitted to view this document."
            : status === 404
              ? "The registration document is missing."
              : getApiError(error, "Unable to load the registration document.")
      );
    } finally {
      if (!controller.signal.aborted) setDocumentLoading(false);
    }
  };

  const loadMoreRegistrations = async () => {
    const pageNumber = registrationsPage + 1;
    setRegistrationsMoreLoading(true);
    setRegistrationsError("");
    try {
      const response = await API.get("fpos/registrations/admin/", {
        params: { status: "pending", page: pageNumber },
        headers: { Authorization: `Token ${token}` },
      });
      const page = getPage(response.data);
      setRegistrations((current) => [...current, ...page.results]);
      setRegistrationsPage(pageNumber);
      setRegistrationsHasMore(Boolean(page.next));
    } catch (error) {
      console.error("Loading more FPO registrations failed:", error);
      setRegistrationsError(
        getApiError(error, "Unable to load more FPO registrations.")
      );
    } finally {
      setRegistrationsMoreLoading(false);
    }
  };

  const loadMoreJoinRequests = async () => {
    await fetchJoinRequests(joinRequestStatus, joinRequestsPage + 1, true);
  };

  const reviewRegistration = async (action) => {
    if (!selectedRegistration) return;
    setRegistrationAction(action);
    setRegistrationsError("");
    setRegistrationMessage("");
    try {
      const response = await API.post(
        `fpos/registrations/admin/${selectedRegistration.id}/review/`,
        { action, remarks: registrationRemarks.trim() },
        { headers: { Authorization: `Token ${token}` } }
      );
      setSelectedRegistration(response.data);
      setRegistrations((current) =>
        current.filter((item) => item.id !== selectedRegistration.id)
      );
      clearDocument();
      setRegistrationRemarks("");
      setRegistrationMessage(
        `Registration ${action}. Current status: ${formatLabel(response.data.status)}.`
      );
    } catch (error) {
      console.error("Reviewing an FPO registration failed:", error);
      setRegistrationsError(
        getApiError(error, "Unable to save the FPO registration review.")
      );
    } finally {
      setRegistrationAction("");
    }
  };

  const reviewJoinRequest = async (action) => {
    if (!selectedJoinRequest) return;
    setJoinAction(action);
    setJoinRequestsError("");
    setJoinMessage("");
    try {
      const response = await API.post(
        `fpos/join-requests/${selectedJoinRequest.id}/review/`,
        { action, remarks: joinRemarks.trim() },
        { headers: { Authorization: `Token ${token}` } }
      );
      setSelectedJoinRequest(response.data);
      setJoinRequests((current) =>
        joinRequestStatus === "pending"
          ? current.filter((item) => item.id !== selectedJoinRequest.id)
          : current.map((item) =>
              item.id === selectedJoinRequest.id ? response.data : item
            )
      );
      setJoinRemarks("");
      setJoinMessage(`Join request ${action}.`);
    } catch (error) {
      console.error("Reviewing an FPO join request failed:", error);
      setJoinRequestsError(
        getApiError(error, "Unable to save the join-request review.")
      );
    } finally {
      setJoinAction("");
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("role");
    localStorage.removeItem("username");
    navigate("/login", { replace: true });
  };

  const openDocumentAvailable = Boolean(
    selectedRegistration?.registration_document_url
  );

  return (
    <main className="admin-fpo-page">
      <header className="admin-fpo-header">
        <div>
          <p className="admin-fpo-eyebrow">Staff workspace</p>
          <h1>FPO Connect Review</h1>
          <p>Review registrations and oversee farmer join requests.</p>
        </div>
        <div className="admin-fpo-header-actions">
          <span>
            Signed in as <strong>{localStorage.getItem("username") || "Admin"}</strong>
          </span>
          <Link to="/" className="admin-fpo-secondary-button">Marketplace</Link>
          <button type="button" className="admin-fpo-secondary-button" onClick={handleLogout}>
            Log out
          </button>
        </div>
      </header>

      <div className="admin-fpo-tabs" role="tablist" aria-label="FPO review sections">
        <button
          type="button"
          role="tab"
          aria-selected={activeSection === "registrations"}
          className={activeSection === "registrations" ? "is-active" : ""}
          onClick={() => setActiveSection("registrations")}
        >
          FPO registrations
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeSection === "join-requests"}
          className={activeSection === "join-requests" ? "is-active" : ""}
          onClick={() => {
            clearDocument();
            setActiveSection("join-requests");
            fetchJoinRequests(joinRequestStatus);
          }}
        >
          Join-request oversight
        </button>
      </div>

      {activeSection === "registrations" && (
        <div className="admin-fpo-layout">
          <section className="admin-fpo-queue">
            <div className="admin-fpo-queue-heading">
              <div>
                <p className="admin-fpo-eyebrow">Review queue</p>
                <h2>Pending registrations</h2>
              </div>
              <span className="admin-fpo-count">{registrations.length}</span>
            </div>
            {registrationsLoading && (
              <p className="admin-fpo-state" role="status">Loading registrations…</p>
            )}
            {registrationsError && (
              <p className="admin-fpo-error" role="alert">{registrationsError}</p>
            )}
            {!registrationsLoading && !registrationsError && registrations.length === 0 && (
              <p className="admin-fpo-state">There are no pending FPO registrations.</p>
            )}
            <div className="admin-fpo-list">
              {registrations.map((item) => (
                <button
                  type="button"
                  className={`admin-fpo-list-item${
                    selectedRegistration?.id === item.id ? " is-selected" : ""
                  }`}
                  key={item.id}
                  onClick={() => selectRegistration(item)}
                >
                  <strong>{item.name}</strong>
                  <span>{[item.taluk, item.district].filter(Boolean).join(", ")}</span>
                  <span>Submitted {formatDate(item.created_at)}</span>
                  <StatusBadge status={item.status} />
                </button>
              ))}
            </div>
            {registrationsHasMore && (
              <button
                type="button"
                className="admin-fpo-secondary-button admin-fpo-load-more"
                disabled={registrationsMoreLoading}
                onClick={loadMoreRegistrations}
              >
                {registrationsMoreLoading ? "Loading…" : "Load more"}
              </button>
            )}
          </section>

          <section className="admin-fpo-detail" aria-live="polite">
            {!selectedRegistration && !registrationsLoading && (
              <div className="admin-fpo-empty-detail">
                <span aria-hidden="true">📋</span>
                <h2>Select a registration</h2>
                <p>Choose an item from the queue to review its details.</p>
              </div>
            )}
            {selectedRegistration && (
              <>
                <div className="admin-fpo-detail-heading">
                  <div>
                    <p className="admin-fpo-eyebrow">Registration #{selectedRegistration.id}</p>
                    <h2>{selectedRegistration.name}</h2>
                  </div>
                  <StatusBadge status={selectedRegistration.status} />
                </div>
                {registrationMessage && (
                  <p className="admin-fpo-success" role="status">{registrationMessage}</p>
                )}
                <dl className="admin-fpo-details-grid">
                  <div><dt>Organisation type</dt><dd>{formatLabel(selectedRegistration.legal_organisation_type)}</dd></div>
                  <div><dt>Registration number</dt><dd>{selectedRegistration.registration_number || "Not provided"}</dd></div>
                  <div><dt>Location</dt><dd>{[selectedRegistration.village, selectedRegistration.taluk, selectedRegistration.district].filter(Boolean).join(", ")}</dd></div>
                  <div><dt>Main crops</dt><dd>{selectedRegistration.main_crops?.join(", ") || "Not provided"}</dd></div>
                  <div><dt>Contact mobile</dt><dd>{selectedRegistration.contact_mobile}</dd></div>
                  <div><dt>Contact email</dt><dd>{selectedRegistration.contact_email || "Not provided"}</dd></div>
                  <div><dt>Authorised person</dt><dd>{selectedRegistration.authorised_person_name}</dd></div>
                  <div><dt>Authorised mobile</dt><dd>{selectedRegistration.authorised_person_mobile}</dd></div>
                  <div className="admin-fpo-details-full"><dt>Description</dt><dd>{selectedRegistration.description}</dd></div>
                  <div><dt>Submitted</dt><dd>{formatDate(selectedRegistration.created_at)}</dd></div>
                </dl>

                <section className="admin-fpo-document">
                  <div>
                    <h3>Supporting registration document</h3>
                    <p>Document access is authenticated and is not public.</p>
                  </div>
                  {!documentUrl && (
                    <button
                      type="button"
                      className="admin-fpo-secondary-button"
                      disabled={!openDocumentAvailable || documentLoading}
                      onClick={loadDocument}
                    >
                      {documentLoading ? "Loading document…" : "Open document"}
                    </button>
                  )}
                  {documentError && (
                    <p className="admin-fpo-error" role="alert">{documentError}</p>
                  )}
                  {documentUrl && (
                    <div className="admin-fpo-document-ready">
                      <p>Document loaded securely for this session.</p>
                      <a href={documentUrl} target="_blank" rel="noreferrer">
                        View or download document
                      </a>
                      <button type="button" onClick={clearDocument}>Close document</button>
                    </div>
                  )}
                </section>

                {selectedRegistration.status === "pending" && (
                  <section className="admin-fpo-review-panel">
                    <h3>Record registration decision</h3>
                    <label htmlFor="admin-fpo-registration-remarks">Review remarks (optional)</label>
                    <textarea
                      id="admin-fpo-registration-remarks"
                      rows={3}
                      maxLength={4000}
                      value={registrationRemarks}
                      onChange={(event) => setRegistrationRemarks(event.target.value)}
                      placeholder="Add guidance or a reason for rejection."
                    />
                    <div className="admin-fpo-action-row">
                      <button
                        type="button"
                        className="admin-fpo-action admin-fpo-action--approve"
                        disabled={Boolean(registrationAction)}
                        onClick={() => reviewRegistration("approved")}
                      >
                        {registrationAction === "approved" ? "Saving…" : "Approve"}
                      </button>
                      <button
                        type="button"
                        className="admin-fpo-action admin-fpo-action--reject"
                        disabled={Boolean(registrationAction)}
                        onClick={() => reviewRegistration("rejected")}
                      >
                        {registrationAction === "rejected" ? "Saving…" : "Reject"}
                      </button>
                    </div>
                  </section>
                )}
                {selectedRegistration.status !== "pending" &&
                  selectedRegistration.admin_review_remarks && (
                    <div className="admin-fpo-review-remarks">
                      <strong>Admin remarks</strong>
                      <p>{selectedRegistration.admin_review_remarks}</p>
                    </div>
                  )}
              </>
            )}
          </section>
        </div>
      )}

      {activeSection === "join-requests" && (
        <div className="admin-fpo-layout">
          <section className="admin-fpo-queue">
            <div className="admin-fpo-queue-heading">
              <div>
                <p className="admin-fpo-eyebrow">Oversight</p>
                <h2>FPO join requests</h2>
              </div>
            </div>
            <label className="admin-fpo-filter">
              <span>Show requests</span>
              <select
                value={joinRequestStatus}
                onChange={(event) => {
                  const statusFilter = event.target.value;
                  setJoinRequestStatus(statusFilter);
                  fetchJoinRequests(statusFilter);
                }}
              >
                <option value="pending">Pending</option>
                <option value="approved">Approved</option>
                <option value="rejected">Rejected</option>
                <option value="all">All statuses</option>
              </select>
            </label>
            {joinRequestsLoading && (
              <p className="admin-fpo-state" role="status">Loading join requests…</p>
            )}
            {joinRequestsError && (
              <p className="admin-fpo-error" role="alert">{joinRequestsError}</p>
            )}
            {!joinRequestsLoading && !joinRequestsError && joinRequests.length === 0 && (
              <p className="admin-fpo-state">No join requests match this status.</p>
            )}
            <div className="admin-fpo-list">
              {joinRequests.map((item) => (
                <button
                  type="button"
                  className={`admin-fpo-list-item${
                    selectedJoinRequest?.id === item.id ? " is-selected" : ""
                  }`}
                  key={item.id}
                  onClick={() => {
                    setSelectedJoinRequest(item);
                    setJoinRemarks("");
                    setJoinMessage("");
                  }}
                >
                  <strong>{item.farmer_name || item.farmer_username}</strong>
                  <span>{item.fpo_name}</span>
                  <span>{item.farmer_mobile}</span>
                  <StatusBadge status={item.status} />
                </button>
              ))}
            </div>
            {joinRequestsHasMore && (
              <button
                type="button"
                className="admin-fpo-secondary-button admin-fpo-load-more"
                disabled={joinRequestsMoreLoading}
                onClick={loadMoreJoinRequests}
              >
                {joinRequestsMoreLoading ? "Loading…" : "Load more"}
              </button>
            )}
          </section>

          <section className="admin-fpo-detail" aria-live="polite">
            {!selectedJoinRequest && !joinRequestsLoading && (
              <div className="admin-fpo-empty-detail">
                <span aria-hidden="true">🤝</span>
                <h2>Select a join request</h2>
                <p>Farmer details are shown only in this staff review view.</p>
              </div>
            )}
            {selectedJoinRequest && (
              <>
                <div className="admin-fpo-detail-heading">
                  <div>
                    <p className="admin-fpo-eyebrow">{selectedJoinRequest.fpo_name}</p>
                    <h2>{selectedJoinRequest.farmer_name || selectedJoinRequest.farmer_username}</h2>
                  </div>
                  <StatusBadge status={selectedJoinRequest.status} />
                </div>
                {joinMessage && <p className="admin-fpo-success" role="status">{joinMessage}</p>}
                <dl className="admin-fpo-details-grid">
                  <div><dt>Farmer username</dt><dd>{selectedJoinRequest.farmer_username}</dd></div>
                  <div><dt>Farmer mobile</dt><dd>{selectedJoinRequest.farmer_mobile}</dd></div>
                  <div><dt>Requested</dt><dd>{formatDate(selectedJoinRequest.created_at)}</dd></div>
                  <div className="admin-fpo-details-full"><dt>Farmer message</dt><dd>{selectedJoinRequest.message || "No message provided."}</dd></div>
                </dl>
                {selectedJoinRequest.status === "pending" && (
                  <section className="admin-fpo-review-panel">
                    <h3>Review join request</h3>
                    <label htmlFor="admin-fpo-join-remarks">Review remarks (optional)</label>
                    <textarea
                      id="admin-fpo-join-remarks"
                      rows={3}
                      maxLength={4000}
                      value={joinRemarks}
                      onChange={(event) => setJoinRemarks(event.target.value)}
                      placeholder="Add a note for the farmer."
                    />
                    <div className="admin-fpo-action-row">
                      <button
                        type="button"
                        className="admin-fpo-action admin-fpo-action--approve"
                        disabled={Boolean(joinAction)}
                        onClick={() => reviewJoinRequest("approved")}
                      >
                        {joinAction === "approved" ? "Saving…" : "Approve"}
                      </button>
                      <button
                        type="button"
                        className="admin-fpo-action admin-fpo-action--reject"
                        disabled={Boolean(joinAction)}
                        onClick={() => reviewJoinRequest("rejected")}
                      >
                        {joinAction === "rejected" ? "Saving…" : "Reject"}
                      </button>
                    </div>
                  </section>
                )}
                {selectedJoinRequest.status !== "pending" &&
                  selectedJoinRequest.review_remarks && (
                    <div className="admin-fpo-review-remarks">
                      <strong>Review remarks</strong>
                      <p>{selectedJoinRequest.review_remarks}</p>
                    </div>
                  )}
              </>
            )}
          </section>
        </div>
      )}
    </main>
  );
}

export default AdminFPOConnect;
