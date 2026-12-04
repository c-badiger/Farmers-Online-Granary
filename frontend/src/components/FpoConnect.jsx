import { useEffect, useRef, useState } from "react";
import API from "../api";
import "./FpoConnect.css";

const LEGAL_TYPES = [
  ["producer_company", "Producer company"],
  ["cooperative_society", "Cooperative society"],
  ["society", "Society"],
  ["trust", "Trust"],
  ["section_8_company", "Section 8 company"],
  ["other", "Other"],
];

const EMPTY_REGISTRATION = {
  name: "",
  description: "",
  legal_organisation_type: "",
  registration_number: "",
  district: "",
  taluk: "",
  village: "",
  main_crops: "",
  contact_mobile: "",
  contact_email: "",
  authorised_person_name: "",
  authorised_person_mobile: "",
  registration_document: null,
};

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

function statusLabel(status) {
  return {
    pending: "Pending",
    approved: "Approved",
    rejected: "Rejected",
  }[status] || formatLabel(status);
}

function StatusBadge({ status }) {
  return (
    <span className={`fpo-status fpo-status--${status || "unknown"}`}>
      {statusLabel(status)}
    </span>
  );
}

function FpoConnect() {
  const token = localStorage.getItem("token");
  const role = localStorage.getItem("role");
  const isFarmer = Boolean(token && role === "farmer");
  const [activeSection, setActiveSection] = useState("directory");

  const [directory, setDirectory] = useState([]);
  const [directoryPage, setDirectoryPage] = useState(1);
  const [directoryHasMore, setDirectoryHasMore] = useState(false);
  const [directoryLoading, setDirectoryLoading] = useState(true);
  const [directoryMoreLoading, setDirectoryMoreLoading] = useState(false);
  const [directoryError, setDirectoryError] = useState("");
  const [filterValues, setFilterValues] = useState({
    district: "",
    taluk: "",
    crop: "",
  });
  const [appliedFilters, setAppliedFilters] = useState({});
  const [selectedFpo, setSelectedFpo] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [joinMessage, setJoinMessage] = useState("");
  const [joinError, setJoinError] = useState("");
  const [joinSubmitting, setJoinSubmitting] = useState(false);
  const [joinSuccess, setJoinSuccess] = useState("");

  const [registration, setRegistration] = useState(EMPTY_REGISTRATION);
  const [registrationSubmitting, setRegistrationSubmitting] = useState(false);
  const [registrationError, setRegistrationError] = useState("");
  const [registrationSuccess, setRegistrationSuccess] = useState("");
  const registrationFileRef = useRef(null);

  const [myRegistrations, setMyRegistrations] = useState([]);
  const [registrationsPage, setRegistrationsPage] = useState(1);
  const [registrationsHasMore, setRegistrationsHasMore] = useState(false);
  const [registrationsLoading, setRegistrationsLoading] = useState(isFarmer);
  const [registrationsMoreLoading, setRegistrationsMoreLoading] =
    useState(false);
  const [registrationsError, setRegistrationsError] = useState("");

  const [myJoinRequests, setMyJoinRequests] = useState([]);
  const [joinRequestsPage, setJoinRequestsPage] = useState(1);
  const [joinRequestsHasMore, setJoinRequestsHasMore] = useState(false);
  const [joinRequestsLoading, setJoinRequestsLoading] = useState(isFarmer);
  const [joinRequestsMoreLoading, setJoinRequestsMoreLoading] =
    useState(false);
  const [joinRequestsError, setJoinRequestsError] = useState("");

  const [managedFpo, setManagedFpo] = useState(null);
  const [managedRequests, setManagedRequests] = useState([]);
  const [managedPage, setManagedPage] = useState(1);
  const [managedHasMore, setManagedHasMore] = useState(false);
  const [managedLoading, setManagedLoading] = useState(false);
  const [managedMoreLoading, setManagedMoreLoading] = useState(false);
  const [managedError, setManagedError] = useState("");
  const [managedRemarks, setManagedRemarks] = useState({});
  const [reviewingRequestId, setReviewingRequestId] = useState(null);
  const [managedSuccess, setManagedSuccess] = useState("");

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    API.get("fpos/", { params: { page: 1 }, signal: controller.signal })
      .then((response) => {
        const page = getPage(response.data);
        if (!active) return;
        setDirectory(page.results);
        setDirectoryHasMore(Boolean(page.next));
        setDirectoryPage(1);
        setDirectoryError("");
      })
      .catch((error) => {
        if (!active || controller.signal.aborted) return;
        console.error("Loading the FPO directory failed:", error);
        setDirectoryError(
          getApiError(error, "Unable to load approved FPOs. Please try again.")
        );
      })
      .finally(() => {
        if (active) setDirectoryLoading(false);
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  useEffect(() => {
    if (!isFarmer) return undefined;

    let active = true;
    const controller = new AbortController();
    const headers = { Authorization: `Token ${token}` };

    API.get("fpos/registrations/", {
      params: { page: 1 },
      headers,
      signal: controller.signal,
    })
      .then((response) => {
        const page = getPage(response.data);
        if (!active) return;
        setMyRegistrations(page.results);
        setRegistrationsPage(1);
        setRegistrationsHasMore(Boolean(page.next));
        setRegistrationsError("");
      })
      .catch((error) => {
        if (!active || controller.signal.aborted) return;
        console.error("Loading FPO registrations failed:", error);
        setRegistrationsError(
          getApiError(error, "Unable to load your FPO registrations.")
        );
      })
      .finally(() => {
        if (active) setRegistrationsLoading(false);
      });

    API.get("fpos/join-requests/mine/", {
      params: { page: 1 },
      headers,
      signal: controller.signal,
    })
      .then((response) => {
        const page = getPage(response.data);
        if (!active) return;
        setMyJoinRequests(page.results);
        setJoinRequestsPage(1);
        setJoinRequestsHasMore(Boolean(page.next));
        setJoinRequestsError("");
      })
      .catch((error) => {
        if (!active || controller.signal.aborted) return;
        console.error("Loading FPO join requests failed:", error);
        setJoinRequestsError(
          getApiError(error, "Unable to load your join-request statuses.")
        );
      })
      .finally(() => {
        if (active) setJoinRequestsLoading(false);
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [isFarmer, role, token]);

  const reloadRegistrations = async () => {
    const response = await API.get("fpos/registrations/", {
      params: { page: 1 },
      headers: { Authorization: `Token ${token}` },
    });
    const page = getPage(response.data);
    setMyRegistrations(page.results);
    setRegistrationsPage(1);
    setRegistrationsHasMore(Boolean(page.next));
  };

  const searchDirectory = async (event) => {
    event.preventDefault();
    const filters = Object.fromEntries(
      Object.entries(filterValues)
        .map(([key, value]) => [key, value.trim()])
        .filter(([, value]) => value)
    );
    setAppliedFilters(filters);
    setDirectoryLoading(true);
    setDirectoryError("");
    try {
      const response = await API.get("fpos/", {
        params: { ...filters, page: 1 },
      });
      const page = getPage(response.data);
      setDirectory(page.results);
      setDirectoryPage(1);
      setDirectoryHasMore(Boolean(page.next));
    } catch (error) {
      console.error("Filtering the FPO directory failed:", error);
      setDirectoryError(
        getApiError(error, "Unable to filter FPOs. Please try again.")
      );
    } finally {
      setDirectoryLoading(false);
    }
  };

  const loadMoreDirectory = async () => {
    const pageNumber = directoryPage + 1;
    setDirectoryMoreLoading(true);
    setDirectoryError("");
    try {
      const response = await API.get("fpos/", {
        params: { ...appliedFilters, page: pageNumber },
      });
      const page = getPage(response.data);
      setDirectory((current) => [...current, ...page.results]);
      setDirectoryPage(pageNumber);
      setDirectoryHasMore(Boolean(page.next));
    } catch (error) {
      console.error("Loading more FPOs failed:", error);
      setDirectoryError(
        getApiError(error, "Unable to load more FPOs. Please try again.")
      );
    } finally {
      setDirectoryMoreLoading(false);
    }
  };

  const openFpoDetails = async (fpoId) => {
    setSelectedFpo(null);
    setDetailLoading(true);
    setDetailError("");
    setJoinError("");
    setJoinSuccess("");
    setJoinMessage("");
    try {
      const response = await API.get(`fpos/${fpoId}/`);
      setSelectedFpo(response.data);
    } catch (error) {
      console.error("Loading FPO details failed:", error);
      setDetailError(
        getApiError(error, "Unable to load FPO details. Please try again.")
      );
    } finally {
      setDetailLoading(false);
    }
  };

  const submitJoinRequest = async (event) => {
    event.preventDefault();
    if (!selectedFpo || !token || role !== "farmer") return;
    setJoinSubmitting(true);
    setJoinError("");
    setJoinSuccess("");
    try {
      const response = await API.post(
        `fpos/${selectedFpo.id}/join-requests/`,
        { message: joinMessage.trim() },
        { headers: { Authorization: `Token ${token}` } }
      );
      setMyJoinRequests((current) => [
        response.data,
        ...current.filter(
          (request) => Number(request.fpo) !== Number(selectedFpo.id)
        ),
      ]);
      setJoinSuccess("Your request has been sent to the FPO.");
      setJoinMessage("");
    } catch (error) {
      console.error("Submitting an FPO join request failed:", error);
      setJoinError(
        getApiError(error, "Unable to submit your request. Please try again.")
      );
    } finally {
      setJoinSubmitting(false);
    }
  };

  const submitRegistration = async (event) => {
    event.preventDefault();
    if (!token || role !== "farmer") return;

    const crops = registration.main_crops
      .split(",")
      .map((crop) => crop.trim())
      .filter(Boolean);
    if (!crops.length) {
      setRegistrationError("Enter at least one main crop.");
      return;
    }
    if (!registration.registration_document) {
      setRegistrationError("Choose a supporting registration document.");
      return;
    }

    const formData = new FormData();
    [
      "name",
      "description",
      "legal_organisation_type",
      "registration_number",
      "district",
      "taluk",
      "village",
      "contact_mobile",
      "contact_email",
      "authorised_person_name",
      "authorised_person_mobile",
    ].forEach((field) => formData.append(field, registration[field]));
    crops.forEach((crop) => formData.append("main_crops", crop));
    formData.append("registration_document", registration.registration_document);

    setRegistrationSubmitting(true);
    setRegistrationError("");
    setRegistrationSuccess("");
    try {
      await API.post("fpos/registrations/", formData, {
        headers: { Authorization: `Token ${token}` },
      });
      setRegistration(EMPTY_REGISTRATION);
      if (registrationFileRef.current) registrationFileRef.current.value = "";
      setRegistrationSuccess(
        "Your FPO registration was submitted and is waiting for admin review."
      );
      try {
        await reloadRegistrations();
      } catch (error) {
        console.error("Refreshing FPO registration status failed:", error);
        setRegistrationsError(
          getApiError(
            error,
            "Registration was submitted, but its status could not be refreshed."
          )
        );
      }
    } catch (error) {
      console.error("Submitting an FPO registration failed:", error);
      setRegistrationError(
        getApiError(error, "Unable to submit the FPO registration.")
      );
    } finally {
      setRegistrationSubmitting(false);
    }
  };

  const loadMoreRegistrations = async () => {
    const pageNumber = registrationsPage + 1;
    setRegistrationsMoreLoading(true);
    setRegistrationsError("");
    try {
      const response = await API.get("fpos/registrations/", {
        params: { page: pageNumber },
        headers: { Authorization: `Token ${token}` },
      });
      const page = getPage(response.data);
      setMyRegistrations((current) => [...current, ...page.results]);
      setRegistrationsPage(pageNumber);
      setRegistrationsHasMore(Boolean(page.next));
    } catch (error) {
      console.error("Loading more FPO registrations failed:", error);
      setRegistrationsError(
        getApiError(error, "Unable to load more registrations.")
      );
    } finally {
      setRegistrationsMoreLoading(false);
    }
  };

  const loadMoreJoinRequests = async () => {
    const pageNumber = joinRequestsPage + 1;
    setJoinRequestsMoreLoading(true);
    setJoinRequestsError("");
    try {
      const response = await API.get("fpos/join-requests/mine/", {
        params: { page: pageNumber },
        headers: { Authorization: `Token ${token}` },
      });
      const page = getPage(response.data);
      setMyJoinRequests((current) => [...current, ...page.results]);
      setJoinRequestsPage(pageNumber);
      setJoinRequestsHasMore(Boolean(page.next));
    } catch (error) {
      console.error("Loading more join requests failed:", error);
      setJoinRequestsError(
        getApiError(error, "Unable to load more join requests.")
      );
    } finally {
      setJoinRequestsMoreLoading(false);
    }
  };

  const loadManagedRequests = async (fpo, pageNumber = 1, append = false) => {
    setManagedFpo(fpo);
    setManagedLoading(!append);
    setManagedMoreLoading(append);
    setManagedError("");
    setManagedSuccess("");
    try {
      const response = await API.get(`fpos/${fpo.id}/join-requests/`, {
        params: { page: pageNumber },
        headers: { Authorization: `Token ${token}` },
      });
      const page = getPage(response.data);
      setManagedRequests((current) =>
        append ? [...current, ...page.results] : page.results
      );
      setManagedPage(pageNumber);
      setManagedHasMore(Boolean(page.next));
    } catch (error) {
      console.error("Loading FPO join requests for review failed:", error);
      setManagedError(
        getApiError(
          error,
          "Unable to load join requests for this FPO. Your account may not be authorised."
        )
      );
    } finally {
      setManagedLoading(false);
      setManagedMoreLoading(false);
    }
  };

  const reviewJoinRequest = async (request, action) => {
    setReviewingRequestId(request.id);
    setManagedError("");
    setManagedSuccess("");
    try {
      const response = await API.post(
        `fpos/join-requests/${request.id}/review/`,
        {
          action,
          remarks: managedRemarks[request.id]?.trim() || "",
        },
        { headers: { Authorization: `Token ${token}` } }
      );
      setManagedRequests((current) =>
        current.map((item) => (item.id === request.id ? response.data : item))
      );
      setManagedRemarks((current) => ({ ...current, [request.id]: "" }));
      setManagedSuccess(`Request ${action}.`);
    } catch (error) {
      console.error("Reviewing an FPO join request failed:", error);
      setManagedError(
        getApiError(error, "Unable to review this request. Please try again.")
      );
    } finally {
      setReviewingRequestId(null);
    }
  };

  const updateRegistration = (event) => {
    const { name, value, files } = event.target;
    setRegistration((current) => ({
      ...current,
      [name]: files ? files[0] || null : value,
    }));
  };

  const isOwnFpo = selectedFpo
    ? myRegistrations.some(
        (item) => Number(item.id) === Number(selectedFpo.id)
      )
    : false;
  const currentJoinRequest = selectedFpo
    ? myJoinRequests.find(
        (item) =>
          Number(item.fpo) === Number(selectedFpo.id) &&
          item.status !== "rejected"
      )
    : null;

  if (!isFarmer) {
    return (
      <section className="fpo-connect">
        <div className="fpo-state fpo-state--error" role="alert">
          Sign in with a farmer account to use FPO Connect.
        </div>
      </section>
    );
  }

  return (
    <section className="fpo-connect">
      <div className="fpo-intro">
        <div>
          <p className="fpo-eyebrow">FARMER PRODUCER ORGANISATIONS</p>
          <h2>FPO Connect</h2>
          <p>
            Register your organisation, find approved FPOs, and keep track of
            membership requests.
          </p>
        </div>
        <span className="fpo-intro-mark" aria-hidden="true">🌱</span>
      </div>

      <div className="fpo-tabs" role="tablist" aria-label="FPO Connect sections">
        {[
          ["directory", "Browse FPOs"],
          ["register", "Register an FPO"],
          ["activity", "My FPO activity"],
        ].map(([key, label]) => (
          <button
            type="button"
            role="tab"
            aria-selected={activeSection === key}
            className={activeSection === key ? "is-active" : ""}
            key={key}
            onClick={() => setActiveSection(key)}
          >
            {label}
          </button>
        ))}
      </div>

      {activeSection === "directory" && (
        <div className="fpo-directory-section">
          <form
            id="fpo-directory-filter-form"
            className="fpo-filter-card"
            onSubmit={searchDirectory}
          >
            <div className="fpo-section-heading">
              <div>
                <h3>Approved FPO directory</h3>
                <p>Only organisations approved by a Granary admin are shown.</p>
              </div>
              <button type="submit" className="fpo-button fpo-button--secondary">
                Search
              </button>
            </div>
            <div className="fpo-filter-grid">
              {[
                ["district", "District"],
                ["taluk", "Taluk"],
                ["crop", "Main crop"],
              ].map(([name, label]) => (
                <label className="fpo-field" key={name}>
                  <span>{label}</span>
                  <input
                    name={name}
                    value={filterValues[name]}
                    onChange={(event) =>
                      setFilterValues((current) => ({
                        ...current,
                        [name]: event.target.value,
                      }))
                    }
                    placeholder={`Filter by ${label.toLowerCase()}`}
                  />
                </label>
              ))}
            </div>
          </form>

          {directoryLoading && (
            <div className="fpo-state" role="status">Loading approved FPOs…</div>
          )}
          {directoryError && (
            <div className="fpo-state fpo-state--error" role="alert">
              {directoryError}
              <button
                type="submit"
                form="fpo-directory-filter-form"
                className="fpo-text-button"
              >
                Try again
              </button>
            </div>
          )}
          {!directoryLoading && !directoryError && directory.length === 0 && (
            <div className="fpo-state fpo-empty">
              <span aria-hidden="true">🌾</span>
              <h3>No approved FPOs found</h3>
              <p>Try different district, taluk or crop filters.</p>
            </div>
          )}
          {!directoryLoading && directory.length > 0 && (
            <div className="fpo-directory-grid">
              {directory.map((fpo) => (
                <article className="fpo-directory-card" key={fpo.id}>
                  <div className="fpo-card-top">
                    <span className="fpo-card-icon" aria-hidden="true">🌿</span>
                    <span className="fpo-approved-label">Approved</span>
                  </div>
                  <h3>{fpo.name}</h3>
                  <p className="fpo-card-location">
                    {[fpo.village, fpo.taluk, fpo.district]
                      .filter(Boolean)
                      .join(", ")}
                  </p>
                  <p className="fpo-card-description">
                    {fpo.description || "No description provided."}
                  </p>
                  <div className="fpo-crop-list">
                    {(Array.isArray(fpo.main_crops) ? fpo.main_crops : []).map(
                      (crop) => (
                        <span key={crop}>{crop}</span>
                      )
                    )}
                  </div>
                  <button
                    type="button"
                    className="fpo-button fpo-button--primary"
                    onClick={() => openFpoDetails(fpo.id)}
                  >
                    View details
                  </button>
                </article>
              ))}
            </div>
          )}
          {directoryHasMore && !directoryLoading && (
            <div className="fpo-load-row">
              <button
                type="button"
                className="fpo-button fpo-button--secondary"
                disabled={directoryMoreLoading}
                onClick={loadMoreDirectory}
              >
                {directoryMoreLoading ? "Loading…" : "Load more FPOs"}
              </button>
            </div>
          )}
        </div>
      )}

      {activeSection === "register" && (
        <div className="fpo-register-section">
          <form className="fpo-panel" onSubmit={submitRegistration}>
            <div className="fpo-section-heading">
              <div>
                <h3>Register your FPO</h3>
                <p>
                  Your registration starts as pending and is reviewed by a
                  Granary admin.
                </p>
              </div>
            </div>

            <div className="fpo-form-grid">
              <label className="fpo-field">
                <span>FPO name *</span>
                <input name="name" value={registration.name} onChange={updateRegistration} required maxLength={200} />
              </label>
              <label className="fpo-field">
                <span>Legal organisation type *</span>
                <select
                  name="legal_organisation_type"
                  value={registration.legal_organisation_type}
                  onChange={updateRegistration}
                  required
                >
                  <option value="">Choose a type</option>
                  {LEGAL_TYPES.map(([value, label]) => (
                    <option value={value} key={value}>{label}</option>
                  ))}
                </select>
              </label>
              <label className="fpo-field fpo-field--wide">
                <span>Description *</span>
                <textarea name="description" value={registration.description} onChange={updateRegistration} required rows={3} />
              </label>
              <label className="fpo-field">
                <span>Registration number</span>
                <input name="registration_number" value={registration.registration_number} onChange={updateRegistration} maxLength={100} />
              </label>
              <label className="fpo-field">
                <span>Main crops *</span>
                <input
                  name="main_crops"
                  value={registration.main_crops}
                  onChange={updateRegistration}
                  placeholder="Ragi, Tur, Jowar"
                  required
                />
                <small>Separate crop names with commas.</small>
              </label>
              {[
                ["district", "District"],
                ["taluk", "Taluk"],
                ["village", "Village"],
                ["contact_mobile", "FPO contact mobile"],
                ["contact_email", "FPO contact email"],
                ["authorised_person_name", "Authorised person's name"],
                ["authorised_person_mobile", "Authorised person's mobile"],
              ].map(([name, label]) => (
                <label className="fpo-field" key={name}>
                  <span>{label}{name !== "contact_email" ? " *" : ""}</span>
                  <input
                    name={name}
                    type={name === "contact_email" ? "email" : "text"}
                    value={registration[name]}
                    onChange={updateRegistration}
                    required={name !== "contact_email"}
                    maxLength={
                      name.includes("mobile")
                        ? 20
                        : name === "contact_email"
                          ? 254
                          : name === "authorised_person_name"
                            ? 150
                            : 100
                    }
                  />
                </label>
              ))}
              <label className="fpo-field fpo-field--wide">
                <span>Supporting registration document *</span>
                <input
                  ref={registrationFileRef}
                  type="file"
                  name="registration_document"
                  accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                  onChange={updateRegistration}
                  required
                />
                <small>PDF, JPG or PNG; maximum 10 MB.</small>
              </label>
            </div>

            {registrationError && (
              <p className="fpo-state fpo-state--error" role="alert">{registrationError}</p>
            )}
            {registrationSuccess && (
              <p className="fpo-state fpo-state--success" role="status">{registrationSuccess}</p>
            )}
            <button
              type="submit"
              className="fpo-button fpo-button--primary"
              disabled={registrationSubmitting}
            >
              {registrationSubmitting ? "Submitting…" : "Submit for approval"}
            </button>
          </form>

          <section className="fpo-panel">
            <div className="fpo-section-heading">
              <div>
                <h3>Your registrations</h3>
                <p>Check the current review status and any admin remarks.</p>
              </div>
            </div>
            {registrationsLoading && (
              <p className="fpo-state" role="status">Loading your registrations…</p>
            )}
            {registrationsError && (
              <p className="fpo-state fpo-state--error" role="alert">{registrationsError}</p>
            )}
            {!registrationsLoading && !registrationsError && myRegistrations.length === 0 && (
              <div className="fpo-state fpo-empty">
                You have not submitted an FPO registration yet.
              </div>
            )}
            <div className="fpo-status-list">
              {myRegistrations.map((item) => (
                <article className="fpo-status-card" key={item.id}>
                  <div className="fpo-card-top">
                    <div>
                      <h4>{item.name}</h4>
                      <p>{[item.taluk, item.district].filter(Boolean).join(", ")}</p>
                    </div>
                    <StatusBadge status={item.status} />
                  </div>
                  <p className="fpo-status-date">
                    Submitted {formatDate(item.created_at)}
                  </p>
                  {item.main_crops?.length > 0 && (
                    <p className="fpo-status-detail">
                      Main crops: {item.main_crops.join(", ")}
                    </p>
                  )}
                  {item.admin_review_remarks && (
                    <div className="fpo-review-remarks">
                      <strong>Admin remarks</strong>
                      <p>{item.admin_review_remarks}</p>
                    </div>
                  )}
                  {item.reviewed_at && (
                    <p className="fpo-status-date">
                      Reviewed {formatDate(item.reviewed_at)}
                    </p>
                  )}
                  {item.status === "approved" && (
                    <p className="fpo-status-detail">
                      This FPO is now visible in the approved directory.
                    </p>
                  )}
                </article>
              ))}
            </div>
            {registrationsHasMore && (
              <button
                type="button"
                className="fpo-button fpo-button--secondary"
                disabled={registrationsMoreLoading}
                onClick={loadMoreRegistrations}
              >
                {registrationsMoreLoading ? "Loading…" : "Load older registrations"}
              </button>
            )}
          </section>
        </div>
      )}

      {activeSection === "activity" && (
        <div className="fpo-activity-grid">
          <section className="fpo-panel">
            <div className="fpo-section-heading">
              <div>
                <h3>My join requests</h3>
                <p>See decisions and any remarks from the FPO or admin.</p>
              </div>
            </div>
            {joinRequestsLoading && (
              <p className="fpo-state" role="status">Loading your requests…</p>
            )}
            {joinRequestsError && (
              <p className="fpo-state fpo-state--error" role="alert">{joinRequestsError}</p>
            )}
            {!joinRequestsLoading && !joinRequestsError && myJoinRequests.length === 0 && (
              <div className="fpo-state fpo-empty">You have not requested to join an FPO.</div>
            )}
            <div className="fpo-status-list">
              {myJoinRequests.map((request) => (
                <article className="fpo-status-card" key={request.id}>
                  <div className="fpo-card-top">
                    <h4>{request.fpo_name || `FPO #${request.fpo}`}</h4>
                    <StatusBadge status={request.status} />
                  </div>
                  <p className="fpo-status-date">
                    Sent {formatDate(request.created_at)}
                  </p>
                  {request.message && (
                    <p className="fpo-status-detail">Your message: {request.message}</p>
                  )}
                  {request.review_remarks && (
                    <div className="fpo-review-remarks">
                      <strong>Review remarks</strong>
                      <p>{request.review_remarks}</p>
                    </div>
                  )}
                </article>
              ))}
            </div>
            {joinRequestsHasMore && (
              <button
                type="button"
                className="fpo-button fpo-button--secondary"
                disabled={joinRequestsMoreLoading}
                onClick={loadMoreJoinRequests}
              >
                {joinRequestsMoreLoading ? "Loading…" : "Load older requests"}
              </button>
            )}
          </section>

          <section className="fpo-panel">
            <div className="fpo-section-heading">
              <div>
                <h3>Manage requests for your approved FPO</h3>
                <p>
                  Only the authorised farmer account for an approved FPO can
                  review its requests.
                </p>
              </div>
            </div>
            {registrationsLoading && (
              <p className="fpo-state" role="status">Loading your approved FPOs…</p>
            )}
            {!registrationsLoading &&
              myRegistrations.filter((item) => item.status === "approved").length === 0 && (
                <div className="fpo-state fpo-empty">
                  No approved FPO is linked to your account yet.
                </div>
              )}
            <div className="fpo-managed-fpo-list">
              {myRegistrations
                .filter((item) => item.status === "approved")
                .map((item) => (
                  <button
                    type="button"
                    className={`fpo-managed-fpo${
                      managedFpo?.id === item.id ? " is-active" : ""
                    }`}
                    key={item.id}
                    onClick={() => loadManagedRequests(item)}
                  >
                    <span>{item.name}</span>
                    <span>View join requests →</span>
                  </button>
                ))}
            </div>

            {managedFpo && (
              <div className="fpo-managed-requests">
                <h4>{managedFpo.name}: join requests</h4>
                {managedLoading && (
                  <p className="fpo-state" role="status">Loading join requests…</p>
                )}
                {managedError && (
                  <p className="fpo-state fpo-state--error" role="alert">{managedError}</p>
                )}
                {managedSuccess && (
                  <p className="fpo-state fpo-state--success" role="status">{managedSuccess}</p>
                )}
                {!managedLoading && !managedError && managedRequests.length === 0 && (
                  <div className="fpo-state fpo-empty">There are no join requests for this FPO.</div>
                )}
                <div className="fpo-status-list">
                  {managedRequests.map((request) => (
                    <article className="fpo-status-card" key={request.id}>
                      <div className="fpo-card-top">
                        <div>
                          <h4>{request.farmer_name || request.farmer_username}</h4>
                          <p>@{request.farmer_username} · {request.farmer_mobile}</p>
                        </div>
                        <StatusBadge status={request.status} />
                      </div>
                      <p className="fpo-status-date">
                        Requested {formatDate(request.created_at)}
                      </p>
                      {request.message && (
                        <p className="fpo-status-detail">{request.message}</p>
                      )}
                      {request.review_remarks && (
                        <div className="fpo-review-remarks">
                          <strong>Review remarks</strong>
                          <p>{request.review_remarks}</p>
                        </div>
                      )}
                      {request.status === "pending" && (
                        <div className="fpo-request-review">
                          <label className="fpo-field">
                            <span>Optional review remarks</span>
                            <textarea
                              rows={2}
                              maxLength={4000}
                              value={managedRemarks[request.id] || ""}
                              onChange={(event) =>
                                setManagedRemarks((current) => ({
                                  ...current,
                                  [request.id]: event.target.value,
                                }))
                              }
                            />
                          </label>
                          <div className="fpo-action-row">
                            <button
                              type="button"
                              className="fpo-button fpo-button--primary"
                              disabled={reviewingRequestId === request.id}
                              onClick={() => reviewJoinRequest(request, "approved")}
                            >
                              {reviewingRequestId === request.id ? "Saving…" : "Approve"}
                            </button>
                            <button
                              type="button"
                              className="fpo-button fpo-button--danger"
                              disabled={reviewingRequestId === request.id}
                              onClick={() => reviewJoinRequest(request, "rejected")}
                            >
                              Reject
                            </button>
                          </div>
                        </div>
                      )}
                    </article>
                  ))}
                </div>
                {managedHasMore && (
                  <button
                    type="button"
                    className="fpo-button fpo-button--secondary"
                    disabled={managedMoreLoading}
                    onClick={() =>
                      loadManagedRequests(managedFpo, managedPage + 1, true)
                    }
                  >
                    {managedMoreLoading ? "Loading…" : "Load more requests"}
                  </button>
                )}
              </div>
            )}
          </section>
        </div>
      )}

      {(detailLoading || selectedFpo || detailError) && (
        <div
          className="fpo-modal-backdrop"
          role="presentation"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setSelectedFpo(null);
          }}
        >
          <section
            className="fpo-detail-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="fpo-detail-title"
          >
            <button
              type="button"
              className="fpo-modal-close"
              aria-label="Close FPO details"
              onClick={() => {
                setSelectedFpo(null);
                setDetailError("");
              }}
            >
              ×
            </button>
            {detailLoading && <p className="fpo-state" role="status">Loading FPO details…</p>}
            {detailError && <p className="fpo-state fpo-state--error" role="alert">{detailError}</p>}
            {selectedFpo && (
              <>
                <p className="fpo-eyebrow">APPROVED FPO</p>
                <h2 id="fpo-detail-title">{selectedFpo.name}</h2>
                <p>{selectedFpo.description || "No description provided."}</p>
                <dl className="fpo-detail-grid">
                  <div><dt>Organisation type</dt><dd>{formatLabel(selectedFpo.legal_organisation_type)}</dd></div>
                  <div><dt>Location</dt><dd>{[selectedFpo.village, selectedFpo.taluk, selectedFpo.district].filter(Boolean).join(", ")}</dd></div>
                  <div><dt>Main crops</dt><dd>{selectedFpo.main_crops?.join(", ") || "Not provided"}</dd></div>
                  <div><dt>Contact mobile</dt><dd>{selectedFpo.contact_mobile || "Not provided"}</dd></div>
                  <div><dt>Contact email</dt><dd>{selectedFpo.contact_email || "Not provided"}</dd></div>
                  <div><dt>Authorised person</dt><dd>{selectedFpo.authorised_person_name || "Not provided"}</dd></div>
                </dl>

                <div className="fpo-join-box">
                  <h3>Request to join</h3>
                  {registrationsLoading ? (
                    <p role="status">Checking your FPO access…</p>
                  ) : isOwnFpo ? (
                    <p>This is your registered FPO. You cannot request to join your own organisation.</p>
                  ) : currentJoinRequest ? (
                    <div>
                      <p>
                        Your request is <StatusBadge status={currentJoinRequest.status} />.
                      </p>
                      {currentJoinRequest.review_remarks && (
                        <p className="fpo-review-remarks">
                          {currentJoinRequest.review_remarks}
                        </p>
                      )}
                    </div>
                  ) : (
                    <form onSubmit={submitJoinRequest}>
                      <label className="fpo-field">
                        <span>Message (optional)</span>
                        <textarea
                          rows={3}
                          maxLength={4000}
                          value={joinMessage}
                          onChange={(event) => setJoinMessage(event.target.value)}
                          placeholder="Tell the FPO a little about your farm or crops."
                        />
                      </label>
                      {joinError && <p className="fpo-state fpo-state--error" role="alert">{joinError}</p>}
                      {joinSuccess && <p className="fpo-state fpo-state--success" role="status">{joinSuccess}</p>}
                      <button
                        type="submit"
                        className="fpo-button fpo-button--primary"
                        disabled={joinSubmitting}
                      >
                        {joinSubmitting ? "Sending…" : "Send join request"}
                      </button>
                    </form>
                  )}
                  {!currentJoinRequest && joinSuccess && !joinError && (
                    <p className="fpo-state fpo-state--success" role="status">{joinSuccess}</p>
                  )}
                </div>
              </>
            )}
          </section>
        </div>
      )}
    </section>
  );
}

export default FpoConnect;
