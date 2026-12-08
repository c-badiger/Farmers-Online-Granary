import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import API from "../api";
import "./AdminSupermarketPrices.css";

const EMPTY_FILTERS = {
  supermarket: "",
  product_name: "",
  state: "",
  district: "",
  price_type: "",
  is_active: "",
};

const UNMATCHED_PRODUCT = "unmatched";

function getApiError(error, fallback) {
  if (error.response?.status === 401) {
    return "Your admin session has expired. Sign in again.";
  }
  if (error.response?.status === 403) {
    return "Your account is not permitted to manage supermarket prices.";
  }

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

function today() {
  const now = new Date();
  const localDate = new Date(now.getTime() - now.getTimezoneOffset() * 60000);
  return localDate.toISOString().slice(0, 10);
}

function normalizeLocationName(value) {
  return value
    .trim()
    .toLowerCase()
    .replace(/(^|[^\p{L}\p{N}])(\p{L})/gu, (_, boundary, letter) =>
      `${boundary}${letter.toUpperCase()}`
    );
}

function formatDateTimeLocal(value) {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const localDate = new Date(
    date.getTime() - date.getTimezoneOffset() * 60000
  );
  return localDate.toISOString().slice(0, 23);
}

function emptyPrice() {
  return {
    supermarket: "",
    matched_product: "",
    product_name: "",
    variety: "",
    brand: "",
    pack_size: "",
    pack_unit: "kg",
    pack_price: "",
    price_type: "online",
    state: "",
    district: "",
    pincode: "",
    source_url: "",
    source_url_approved: false,
    date_checked: today(),
    observed_at: "",
    expires_at: "",
    is_active: true,
  };
}

function priceParams(filters) {
  const params = {};
  Object.entries(filters).forEach(([key, value]) => {
    if (value !== "") params[key] = value;
  });
  if (filters.is_active !== "") {
    params.is_active = filters.is_active === "true";
  }
  return params;
}

function formatDate(value) {
  if (!value) return "Not set";
  const date = new Date(`${value}T00:00:00`);
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleDateString("en-IN");
}

function StatusBadge({ active }) {
  return (
    <span
      className={`admin-supermarket-status${active ? " is-active" : ""}`}
    >
      {active ? "Active" : "Inactive"}
    </span>
  );
}

function AdminSupermarketPrices() {
  const navigate = useNavigate();
  const token = localStorage.getItem("token");
  const [activeSection, setActiveSection] = useState("supermarkets");

  const [supermarkets, setSupermarkets] = useState([]);
  const [supermarketsLoading, setSupermarketsLoading] = useState(Boolean(token));
  const [supermarketsError, setSupermarketsError] = useState(
    token ? "" : "Sign in as an admin to manage supermarkets."
  );
  const [supermarketDraft, setSupermarketDraft] = useState({
    name: "",
    website: "",
    is_active: true,
  });
  const [editingSupermarketId, setEditingSupermarketId] = useState(null);
  const [supermarketSaving, setSupermarketSaving] = useState(false);
  const [supermarketFormError, setSupermarketFormError] = useState("");
  const [supermarketMessage, setSupermarketMessage] = useState("");

  const [prices, setPrices] = useState([]);
  const [pricesLoading, setPricesLoading] = useState(false);
  const [pricesError, setPricesError] = useState(
    token ? "" : "Sign in as an admin to manage supermarket prices."
  );
  const [marketplaceProducts, setMarketplaceProducts] = useState([]);
  const [marketplaceProductsLoading, setMarketplaceProductsLoading] =
    useState(false);
  const [marketplaceProductsLoaded, setMarketplaceProductsLoaded] =
    useState(false);
  const [marketplaceProductsError, setMarketplaceProductsError] = useState("");
  const [priceDraft, setPriceDraft] = useState(emptyPrice);
  const [editingPriceId, setEditingPriceId] = useState(null);
  const [originalObservedAt, setOriginalObservedAt] = useState(null);
  const [priceSaving, setPriceSaving] = useState(false);
  const [priceFormError, setPriceFormError] = useState("");
  const [priceMessage, setPriceMessage] = useState("");
  const [draftFilters, setDraftFilters] = useState(EMPTY_FILTERS);
  const [appliedFilters, setAppliedFilters] = useState(EMPTY_FILTERS);

  const requestSupermarkets = useCallback(async () => {
    const response = await API.get("supermarket-prices/supermarkets/", {
      headers: { Authorization: `Token ${token}` },
    });
    if (!Array.isArray(response.data)) {
      throw new Error("The supermarkets API returned an unexpected response.");
    }
    return response.data;
  }, [token]);

  const requestPrices = useCallback(
    async (filters) => {
      const response = await API.get("supermarket-prices/prices/", {
        params: priceParams(filters),
        headers: { Authorization: `Token ${token}` },
      });
      if (!Array.isArray(response.data)) {
        throw new Error("The prices API returned an unexpected response.");
      }
      return response.data;
    },
    [token]
  );

  const loadMarketplaceProducts = useCallback(async () => {
    try {
      const response = await API.get("products/");
      if (!Array.isArray(response.data)) {
        throw new Error("The marketplace products API returned an unexpected response.");
      }
      setMarketplaceProducts(response.data);
      setMarketplaceProductsLoaded(true);
      setMarketplaceProductsError("");
    } catch (error) {
      console.error("Loading marketplace products failed:", error);
      setMarketplaceProductsError(
        getApiError(error, "Unable to load marketplace products. Please try again.")
      );
    } finally {
      setMarketplaceProductsLoading(false);
    }
  }, []);

  const retryMarketplaceProducts = () => {
    setMarketplaceProductsLoading(true);
    setMarketplaceProductsError("");
    loadMarketplaceProducts();
  };

  const loadSupermarkets = useCallback(async () => {
    if (!token) return;
    try {
      setSupermarkets(await requestSupermarkets());
      setSupermarketsError("");
    } catch (error) {
      console.error("Loading supermarkets failed:", error);
      setSupermarketsError(
        getApiError(error, "Unable to load supermarkets. Please try again.")
      );
    } finally {
      setSupermarketsLoading(false);
    }
  }, [requestSupermarkets, token]);

  const loadPrices = useCallback(
    async (filters = appliedFilters) => {
      if (!token) return;
      try {
        setPrices(await requestPrices(filters));
        setPricesError("");
      } catch (error) {
        console.error("Loading supermarket prices failed:", error);
        setPricesError(
          getApiError(error, "Unable to load prices. Please try again.")
        );
      } finally {
        setPricesLoading(false);
      }
    },
    [appliedFilters, requestPrices, token]
  );

  useEffect(() => {
    if (!token) return undefined;
    let active = true;
    requestSupermarkets()
      .then((data) => {
        if (active) {
          setSupermarkets(data);
          setSupermarketsError("");
        }
      })
      .catch((error) => {
        if (!active) return;
        console.error("Loading supermarkets failed:", error);
        setSupermarketsError(
          getApiError(error, "Unable to load supermarkets. Please try again.")
        );
      })
      .finally(() => {
        if (active) setSupermarketsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [requestSupermarkets, token]);

  useEffect(() => {
    if (activeSection !== "prices" || !token) return undefined;
    let active = true;
    requestSupermarkets()
      .then((data) => {
        if (active) {
          setSupermarkets(data);
          setSupermarketsError("");
        }
      })
      .catch((error) => {
        if (!active) return;
        console.error("Loading supermarkets failed:", error);
        setSupermarketsError(
          getApiError(error, "Unable to load supermarkets. Please try again.")
        );
      })
      .finally(() => {
        if (active) setSupermarketsLoading(false);
      });
    requestPrices(appliedFilters)
      .then((data) => {
        if (active) {
          setPrices(data);
          setPricesError("");
        }
      })
      .catch((error) => {
        if (!active) return;
        console.error("Loading supermarket prices failed:", error);
        setPricesError(
          getApiError(error, "Unable to load prices. Please try again.")
        );
      })
      .finally(() => {
        if (active) setPricesLoading(false);
      });
    return () => {
      active = false;
    };
  }, [activeSection, appliedFilters, requestPrices, requestSupermarkets, token]);

  const refreshSupermarkets = () => {
    if (!token) return;
    setSupermarketsLoading(true);
    loadSupermarkets();
  };

  const refreshPrices = () => {
    if (!token) return;
    setPricesLoading(true);
    loadPrices(appliedFilters);
  };

  const selectSection = (section) => {
    if (section === activeSection) return;
    setActiveSection(section);
    if (
      section === "prices" &&
      !marketplaceProductsLoaded &&
      !marketplaceProductsLoading
    ) {
      setMarketplaceProductsLoading(true);
      setMarketplaceProductsError("");
      loadMarketplaceProducts();
    }
    if (section === "prices" && token) {
      setSupermarketsLoading(true);
      setPricesLoading(true);
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("role");
    localStorage.removeItem("username");
    navigate("/login", { replace: true });
  };

  const resetSupermarketForm = () => {
    setEditingSupermarketId(null);
    setSupermarketDraft({ name: "", website: "", is_active: true });
    setSupermarketFormError("");
    setSupermarketMessage("");
  };

  const editSupermarket = (supermarket) => {
    setEditingSupermarketId(supermarket.id);
    setSupermarketDraft({
      name: supermarket.name || "",
      website: supermarket.website || "",
      is_active: supermarket.is_active,
    });
    setSupermarketFormError("");
    setSupermarketMessage("");
  };

  const saveSupermarket = async (event) => {
    event.preventDefault();
    if (!token) return;

    setSupermarketSaving(true);
    setSupermarketFormError("");
    setSupermarketMessage("");
    const payload = {
      name: supermarketDraft.name.trim(),
      website: supermarketDraft.website.trim(),
      is_active: supermarketDraft.is_active,
    };

    try {
      if (editingSupermarketId) {
        await API.patch(
          `supermarket-prices/supermarkets/${editingSupermarketId}/`,
          payload,
          { headers: { Authorization: `Token ${token}` } }
        );
      } else {
        await API.post("supermarket-prices/supermarkets/", payload, {
          headers: { Authorization: `Token ${token}` },
        });
      }
      setSupermarketsLoading(true);
      await loadSupermarkets();
      setSupermarketMessage(
        editingSupermarketId
          ? "Supermarket changes saved."
          : "Supermarket added."
      );
      setEditingSupermarketId(null);
      setSupermarketDraft({ name: "", website: "", is_active: true });
    } catch (error) {
      console.error("Saving supermarket failed:", error);
      setSupermarketFormError(
        getApiError(error, "Unable to save this supermarket.")
      );
    } finally {
      setSupermarketSaving(false);
    }
  };

  const resetPriceForm = () => {
    setEditingPriceId(null);
    setOriginalObservedAt(null);
    setPriceDraft(emptyPrice());
    setPriceFormError("");
    setPriceMessage("");
  };

  const editPrice = (price) => {
    setEditingPriceId(price.id);
    setOriginalObservedAt(price.observed_at || null);
    setPriceDraft({
      supermarket: String(price.supermarket),
      matched_product:
        price.matched_product === null || price.matched_product === undefined
          ? UNMATCHED_PRODUCT
          : String(price.matched_product),
      product_name: price.product_name || "",
      variety: price.variety || "",
      brand: price.brand || "",
      pack_size: String(price.pack_size ?? ""),
      pack_unit: price.pack_unit || "kg",
      pack_price: String(price.pack_price ?? ""),
      price_type: price.price_type || "online",
      state: price.state || "",
      district: price.district || "",
      pincode: price.pincode || "",
      source_url: price.source_url || "",
      source_url_approved: Boolean(price.source_url_approved),
      date_checked: price.date_checked || today(),
      observed_at: formatDateTimeLocal(price.observed_at),
      expires_at: price.expires_at || "",
      is_active: price.is_active,
    });
    setPriceFormError("");
    setPriceMessage("");
  };

  const savePrice = async (event) => {
    event.preventDefault();
    if (!token) return;

    setPriceFormError("");
    setPriceMessage("");
    const pincode = priceDraft.pincode.trim();
    if (pincode && !/^\d{6}$/.test(pincode)) {
      setPriceFormError("Pincode must contain exactly six digits.");
      return;
    }

    let observedAt = null;
    if (priceDraft.observed_at) {
      const parsedObservedAt = new Date(priceDraft.observed_at);
      if (Number.isNaN(parsedObservedAt.getTime())) {
        setPriceFormError("Enter a valid observation date and time.");
        return;
      }
      observedAt =
        originalObservedAt &&
        priceDraft.observed_at === formatDateTimeLocal(originalObservedAt)
          ? originalObservedAt
          : parsedObservedAt.toISOString();
    }

    setPriceSaving(true);
    const sourceUrl = priceDraft.source_url.trim();
    const payload = {
      ...priceDraft,
      supermarket: Number(priceDraft.supermarket),
      matched_product:
        priceDraft.matched_product === UNMATCHED_PRODUCT
          ? null
          : Number(priceDraft.matched_product),
      product_name: priceDraft.product_name.trim(),
      variety: priceDraft.variety.trim(),
      brand: priceDraft.brand.trim(),
      pack_size: priceDraft.pack_size,
      pack_price: priceDraft.pack_price,
      state: normalizeLocationName(priceDraft.state),
      district: normalizeLocationName(priceDraft.district),
      pincode,
      source_url: sourceUrl,
      source_url_approved: Boolean(
        sourceUrl && priceDraft.source_url_approved
      ),
      source_type: "manual",
      observed_at: observedAt,
      expires_at: priceDraft.expires_at || null,
    };

    try {
      if (editingPriceId) {
        await API.patch(
          `supermarket-prices/prices/${editingPriceId}/`,
          payload,
          { headers: { Authorization: `Token ${token}` } }
        );
      } else {
        await API.post("supermarket-prices/prices/", payload, {
          headers: { Authorization: `Token ${token}` },
        });
      }
      setPricesLoading(true);
      await loadPrices(appliedFilters);
      resetPriceForm();
      setPriceMessage(editingPriceId ? "Price changes saved." : "Price added.");
    } catch (error) {
      console.error("Saving supermarket price failed:", error);
      setPriceFormError(getApiError(error, "Unable to save this price."));
    } finally {
      setPriceSaving(false);
    }
  };

  const applyFilters = (event) => {
    event.preventDefault();
    const filters = {
      ...draftFilters,
      product_name: draftFilters.product_name.trim(),
      state: draftFilters.state.trim(),
      district: draftFilters.district.trim(),
    };
    setPricesLoading(true);
    setAppliedFilters(filters);
    setPriceMessage("");
  };

  const clearFilters = () => {
    if (
      appliedFilters !== EMPTY_FILTERS ||
      Object.values(appliedFilters).some((value) => value !== "")
    ) {
      setPricesLoading(true);
    }
    setDraftFilters(EMPTY_FILTERS);
    setAppliedFilters(EMPTY_FILTERS);
    setPriceMessage("");
  };

  const supermarketNames = new Map(
    supermarkets.map((supermarket) => [
      Number(supermarket.id),
      supermarket.name,
    ])
  );
  const marketplaceProductsById = new Map(
    marketplaceProducts.map((product) => [
      Number(product.id),
      product,
    ])
  );

  return (
    <main className="admin-supermarket-page">
      <header className="admin-supermarket-header">
        <div>
          <p className="admin-supermarket-eyebrow">Staff workspace</p>
          <h1>Supermarket Price Management</h1>
          <p>Maintain supermarket listings and their checked product prices.</p>
        </div>
        <div className="admin-supermarket-header-actions">
          <span>
            Signed in as{" "}
            <strong>{localStorage.getItem("username") || "Admin"}</strong>
          </span>
          <Link to="/" className="admin-supermarket-secondary-button">
            Marketplace
          </Link>
          <button
            type="button"
            className="admin-supermarket-secondary-button"
            onClick={handleLogout}
          >
            Log out
          </button>
        </div>
      </header>

      <nav
        className="admin-supermarket-tabs"
        role="tablist"
        aria-label="Supermarket price sections"
      >
        <button
          type="button"
          role="tab"
          aria-selected={activeSection === "supermarkets"}
          aria-controls="admin-supermarkets-panel"
          className={activeSection === "supermarkets" ? "is-active" : ""}
          onClick={() => selectSection("supermarkets")}
        >
          Supermarkets
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeSection === "prices"}
          aria-controls="admin-prices-panel"
          className={activeSection === "prices" ? "is-active" : ""}
          onClick={() => selectSection("prices")}
        >
          Prices
        </button>
      </nav>

      {activeSection === "supermarkets" ? (
        <section
          id="admin-supermarkets-panel"
          className="admin-supermarket-layout"
          role="tabpanel"
          aria-label="Supermarkets"
        >
          <section className="admin-supermarket-card">
            <div className="admin-supermarket-card-heading">
              <div>
                <p className="admin-supermarket-eyebrow">
                  {editingSupermarketId ? "Update listing" : "New listing"}
                </p>
                <h2>
                  {editingSupermarketId ? "Edit supermarket" : "Add supermarket"}
                </h2>
              </div>
            </div>
            <form className="admin-supermarket-form" onSubmit={saveSupermarket}>
              <div className="admin-supermarket-field">
                <label htmlFor="admin-supermarket-name">Name</label>
                <input
                  id="admin-supermarket-name"
                  type="text"
                  maxLength="100"
                  required
                  value={supermarketDraft.name}
                  onChange={(event) =>
                    setSupermarketDraft((current) => ({
                      ...current,
                      name: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="admin-supermarket-field">
                <label htmlFor="admin-supermarket-website">
                  Website <span>(optional)</span>
                </label>
                <input
                  id="admin-supermarket-website"
                  type="url"
                  value={supermarketDraft.website}
                  onChange={(event) =>
                    setSupermarketDraft((current) => ({
                      ...current,
                      website: event.target.value,
                    }))
                  }
                  placeholder="https://example.com"
                />
              </div>
              {editingSupermarketId && (
                <label className="admin-supermarket-checkbox">
                  <input
                    type="checkbox"
                    checked={supermarketDraft.is_active}
                    onChange={(event) =>
                      setSupermarketDraft((current) => ({
                        ...current,
                        is_active: event.target.checked,
                      }))
                    }
                  />
                  Active supermarket
                </label>
              )}
              {supermarketFormError && (
                <p className="admin-supermarket-error" role="alert">
                  {supermarketFormError}
                </p>
              )}
              {supermarketMessage && (
                <p className="admin-supermarket-success" role="status">
                  {supermarketMessage}
                </p>
              )}
              <div className="admin-supermarket-form-actions">
                <button
                  type="submit"
                  className="admin-supermarket-primary-button"
                  disabled={supermarketSaving}
                >
                  {supermarketSaving
                    ? "Saving…"
                    : editingSupermarketId
                      ? "Save changes"
                      : "Add supermarket"}
                </button>
                {editingSupermarketId && (
                  <button
                    type="button"
                    className="admin-supermarket-secondary-button"
                    onClick={resetSupermarketForm}
                  >
                    Cancel
                  </button>
                )}
              </div>
            </form>
          </section>

          <section className="admin-supermarket-card">
            <div className="admin-supermarket-card-heading">
              <div>
                <p className="admin-supermarket-eyebrow">Registered listings</p>
                <h2>Supermarkets</h2>
              </div>
              <button
                type="button"
                className="admin-supermarket-secondary-button"
                onClick={refreshSupermarkets}
                disabled={supermarketsLoading}
              >
                {supermarketsLoading ? "Refreshing…" : "Refresh"}
              </button>
            </div>
            {supermarketsLoading && (
              <p className="admin-supermarket-state" role="status">
                Loading supermarkets…
              </p>
            )}
            {supermarketsError && (
              <div className="admin-supermarket-inline-error">
                <p className="admin-supermarket-error" role="alert">
                  {supermarketsError}
                </p>
                <button
                  type="button"
                  className="admin-supermarket-secondary-button"
                  onClick={refreshSupermarkets}
                >
                  Try again
                </button>
              </div>
            )}
            {!supermarketsLoading &&
              !supermarketsError &&
              supermarkets.length === 0 && (
                <p className="admin-supermarket-state">
                  No supermarkets have been registered yet.
                </p>
              )}
            {!supermarketsLoading && !supermarketsError && supermarkets.length > 0 && (
              <ul className="admin-supermarket-list">
                {supermarkets.map((supermarket) => (
                  <li className="admin-supermarket-list-item" key={supermarket.id}>
                    <div className="admin-supermarket-list-copy">
                      <div className="admin-supermarket-name-row">
                        <h3>{supermarket.name}</h3>
                        <StatusBadge active={supermarket.is_active} />
                      </div>
                      {supermarket.website ? (
                        <a
                          href={supermarket.website}
                          target="_blank"
                          rel="noreferrer"
                          className="admin-supermarket-link"
                        >
                          {supermarket.website}
                        </a>
                      ) : (
                        <span className="admin-supermarket-muted">
                          No website provided
                        </span>
                      )}
                    </div>
                    <button
                      type="button"
                      className="admin-supermarket-secondary-button"
                      onClick={() => editSupermarket(supermarket)}
                    >
                      Edit
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </section>
      ) : (
        <section
          id="admin-prices-panel"
          className="admin-prices-panel"
          role="tabpanel"
          aria-label="Prices"
        >
          <section className="admin-supermarket-card">
            <div className="admin-supermarket-card-heading">
              <div>
                <p className="admin-supermarket-eyebrow">
                  {editingPriceId ? "Update record" : "New record"}
                </p>
                <h2>{editingPriceId ? "Edit price" : "Add price"}</h2>
              </div>
            </div>
            {supermarketsLoading && (
              <p className="admin-supermarket-state" role="status">
                Loading supermarkets…
              </p>
            )}
            {supermarketsError && (
              <p className="admin-supermarket-error" role="alert">
                {supermarketsError}
              </p>
            )}
            <form className="admin-supermarket-form" onSubmit={savePrice}>
              <div className="admin-supermarket-form-grid">
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-supermarket">Supermarket</label>
                  <select
                    id="admin-price-supermarket"
                    required
                    value={priceDraft.supermarket}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        supermarket: event.target.value,
                      }))
                    }
                  >
                    <option value="">Select a supermarket</option>
                    {supermarkets.map((supermarket) => (
                      <option key={supermarket.id} value={supermarket.id}>
                        {supermarket.name}
                        {supermarket.is_active ? "" : " (inactive)"}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-matched-product">
                    Matched marketplace product
                  </label>
                  {marketplaceProductsLoading && (
                    <span className="admin-supermarket-field-note" role="status">
                      Loading marketplace products…
                    </span>
                  )}
                  {marketplaceProductsError && (
                    <div className="admin-supermarket-inline-error">
                      <p className="admin-supermarket-error" role="alert">
                        {marketplaceProductsError}
                      </p>
                      <button
                        type="button"
                        className="admin-supermarket-secondary-button"
                        onClick={retryMarketplaceProducts}
                        disabled={marketplaceProductsLoading}
                      >
                        Retry products
                      </button>
                    </div>
                  )}
                  {!marketplaceProductsLoading &&
                    !marketplaceProductsError &&
                    marketplaceProducts.length === 0 && (
                      <span className="admin-supermarket-field-note">
                        No marketplace products are currently available. You
                        can still save this record as unmatched.
                      </span>
                    )}
                  <select
                    id="admin-price-matched-product"
                    required
                    value={priceDraft.matched_product}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        matched_product: event.target.value,
                      }))
                    }
                  >
                    <option value="">Select a product or choose unmatched</option>
                    <option value={UNMATCHED_PRODUCT}>
                      Unmatched — do not link yet
                    </option>
                    {editingPriceId &&
                      priceDraft.matched_product &&
                      priceDraft.matched_product !== UNMATCHED_PRODUCT &&
                      !marketplaceProductsById.has(
                        Number(priceDraft.matched_product)
                      ) && (
                        <option value={priceDraft.matched_product}>
                          Matched marketplace product #
                          {priceDraft.matched_product} (not currently available)
                        </option>
                      )}
                    {marketplaceProducts.map((product) => (
                      <option key={product.id} value={product.id}>
                        {product.name} ({product.unit || "unit unspecified"}) —
                        #{product.id}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-product">Product name</label>
                  <input
                    id="admin-price-product"
                    type="text"
                    maxLength="150"
                    required
                    value={priceDraft.product_name}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        product_name: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-variety">Variety</label>
                  <input
                    id="admin-price-variety"
                    type="text"
                    maxLength="150"
                    value={priceDraft.variety}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        variety: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-brand">Brand</label>
                  <input
                    id="admin-price-brand"
                    type="text"
                    maxLength="150"
                    value={priceDraft.brand}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        brand: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-pack-size">Pack size</label>
                  <input
                    id="admin-price-pack-size"
                    type="number"
                    min="0.001"
                    step="0.001"
                    required
                    value={priceDraft.pack_size}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        pack_size: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-pack-unit">Pack unit</label>
                  <select
                    id="admin-price-pack-unit"
                    value={priceDraft.pack_unit}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        pack_unit: event.target.value,
                      }))
                    }
                  >
                    <option value="kg">Kilogram (kg)</option>
                    <option value="g">Gram (g)</option>
                    <option value="quintal">Quintal</option>
                    <option value="piece">Piece</option>
                  </select>
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-pack-price">Pack price (₹)</label>
                  <input
                    id="admin-price-pack-price"
                    type="number"
                    min="0.01"
                    step="0.01"
                    required
                    value={priceDraft.pack_price}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        pack_price: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-type">Price type</label>
                  <select
                    id="admin-price-type"
                    value={priceDraft.price_type}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        price_type: event.target.value,
                      }))
                    }
                  >
                    <option value="online">Online</option>
                    <option value="physical_store">Physical store</option>
                  </select>
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-state">State</label>
                  <input
                    id="admin-price-state"
                    type="text"
                    maxLength="100"
                    value={priceDraft.state}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        state: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-district">District</label>
                  <input
                    id="admin-price-district"
                    type="text"
                    maxLength="100"
                    value={priceDraft.district}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        district: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-pincode">
                    Pincode <span>(optional)</span>
                  </label>
                  <input
                    id="admin-price-pincode"
                    type="text"
                    inputMode="numeric"
                    maxLength="6"
                    pattern="[0-9]{6}"
                    value={priceDraft.pincode}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        pincode: event.target.value,
                      }))
                    }
                    title="Enter exactly six digits."
                  />
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-source-url">Source URL</label>
                  <input
                    id="admin-price-source-url"
                    type="url"
                    value={priceDraft.source_url}
                    onChange={(event) =>
                      setPriceDraft((current) => {
                        const sourceUrl = event.target.value;
                        return {
                          ...current,
                          source_url: sourceUrl,
                          source_url_approved:
                            sourceUrl.trim() &&
                            sourceUrl === current.source_url
                              ? current.source_url_approved
                              : false,
                        };
                      })
                    }
                    placeholder="https://example.com/product"
                  />
                </div>
                <label className="admin-supermarket-checkbox">
                  <input
                    type="checkbox"
                    checked={priceDraft.source_url_approved}
                    disabled={!priceDraft.source_url.trim()}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        source_url_approved: event.target.checked,
                      }))
                    }
                  />
                  Approve this source URL for public display
                </label>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-date-checked">Date checked</label>
                  <input
                    id="admin-price-date-checked"
                    type="date"
                    required
                    value={priceDraft.date_checked}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        date_checked: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-observed-at">
                    Observed at <span>(optional)</span>
                  </label>
                  <input
                    id="admin-price-observed-at"
                    type="datetime-local"
                    step="0.001"
                    value={priceDraft.observed_at}
                    onChange={(event) => {
                      const observedAt = event.target.value;
                      setPriceDraft((current) => ({
                        ...current,
                        observed_at: observedAt,
                      }));
                      setOriginalObservedAt((current) =>
                        current &&
                        observedAt === formatDateTimeLocal(current)
                          ? current
                          : null
                      );
                    }}
                  />
                </div>
                <div className="admin-supermarket-field">
                  <label htmlFor="admin-price-expires-at">
                    Expiry date <span>(optional)</span>
                  </label>
                  <input
                    id="admin-price-expires-at"
                    type="date"
                    value={priceDraft.expires_at}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        expires_at: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className="admin-supermarket-field">
                  <span className="admin-supermarket-field-label">
                    Source type
                  </span>
                  <span className="admin-supermarket-readonly-value">
                    Admin-entered / manually observed
                  </span>
                </div>
                <label className="admin-supermarket-checkbox admin-price-active-field">
                  <input
                    type="checkbox"
                    checked={priceDraft.is_active}
                    onChange={(event) =>
                      setPriceDraft((current) => ({
                        ...current,
                        is_active: event.target.checked,
                      }))
                    }
                  />
                  Active price
                </label>
              </div>
              {priceFormError && (
                <p className="admin-supermarket-error" role="alert">
                  {priceFormError}
                </p>
              )}
              {priceMessage && (
                <p className="admin-supermarket-success" role="status">
                  {priceMessage}
                </p>
              )}
              <div className="admin-supermarket-form-actions">
                <button
                  type="submit"
                  className="admin-supermarket-primary-button"
                  disabled={priceSaving || supermarkets.length === 0}
                >
                  {priceSaving
                    ? "Saving…"
                    : editingPriceId
                      ? "Save changes"
                      : "Add price"}
                </button>
                {editingPriceId && (
                  <button
                    type="button"
                    className="admin-supermarket-secondary-button"
                    onClick={resetPriceForm}
                  >
                    Cancel
                  </button>
                )}
              </div>
            </form>
          </section>

          <section className="admin-supermarket-card">
            <div className="admin-supermarket-card-heading">
              <div>
                <p className="admin-supermarket-eyebrow">Price records</p>
                <h2>Browse and filter</h2>
              </div>
              <button
                type="button"
                className="admin-supermarket-secondary-button"
                onClick={refreshPrices}
                disabled={pricesLoading}
              >
                {pricesLoading ? "Refreshing…" : "Refresh"}
              </button>
            </div>
            <form className="admin-price-filters" onSubmit={applyFilters}>
              <div className="admin-supermarket-field">
                <label htmlFor="admin-filter-supermarket">Supermarket</label>
                <select
                  id="admin-filter-supermarket"
                  value={draftFilters.supermarket}
                  onChange={(event) =>
                    setDraftFilters((current) => ({
                      ...current,
                      supermarket: event.target.value,
                    }))
                  }
                >
                  <option value="">All supermarkets</option>
                  {supermarkets.map((supermarket) => (
                    <option key={supermarket.id} value={supermarket.id}>
                      {supermarket.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="admin-supermarket-field">
                <label htmlFor="admin-filter-product">Product</label>
                <input
                  id="admin-filter-product"
                  type="search"
                  value={draftFilters.product_name}
                  onChange={(event) =>
                    setDraftFilters((current) => ({
                      ...current,
                      product_name: event.target.value,
                    }))
                  }
                  placeholder="Search product"
                />
              </div>
              <div className="admin-supermarket-field">
                <label htmlFor="admin-filter-state">State</label>
                <input
                  id="admin-filter-state"
                  type="search"
                  value={draftFilters.state}
                  onChange={(event) =>
                    setDraftFilters((current) => ({
                      ...current,
                      state: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="admin-supermarket-field">
                <label htmlFor="admin-filter-district">District</label>
                <input
                  id="admin-filter-district"
                  type="search"
                  value={draftFilters.district}
                  onChange={(event) =>
                    setDraftFilters((current) => ({
                      ...current,
                      district: event.target.value,
                    }))
                  }
                />
              </div>
              <div className="admin-supermarket-field">
                <label htmlFor="admin-filter-price-type">Price type</label>
                <select
                  id="admin-filter-price-type"
                  value={draftFilters.price_type}
                  onChange={(event) =>
                    setDraftFilters((current) => ({
                      ...current,
                      price_type: event.target.value,
                    }))
                  }
                >
                  <option value="">All types</option>
                  <option value="online">Online</option>
                  <option value="physical_store">Physical store</option>
                </select>
              </div>
              <div className="admin-supermarket-field">
                <label htmlFor="admin-filter-active">Status</label>
                <select
                  id="admin-filter-active"
                  value={draftFilters.is_active}
                  onChange={(event) =>
                    setDraftFilters((current) => ({
                      ...current,
                      is_active: event.target.value,
                    }))
                  }
                >
                  <option value="">All statuses</option>
                  <option value="true">Active</option>
                  <option value="false">Inactive</option>
                </select>
              </div>
              <div className="admin-price-filter-actions">
                <button
                  type="submit"
                  className="admin-supermarket-primary-button"
                  disabled={pricesLoading}
                >
                  Apply filters
                </button>
                <button
                  type="button"
                  className="admin-supermarket-secondary-button"
                  onClick={clearFilters}
                  disabled={pricesLoading}
                >
                  Clear
                </button>
              </div>
            </form>

            {pricesLoading && (
              <p className="admin-supermarket-state" role="status">
                Loading prices…
              </p>
            )}
            {pricesError && (
              <div className="admin-supermarket-inline-error">
                <p className="admin-supermarket-error" role="alert">
                  {pricesError}
                </p>
                <button
                  type="button"
                  className="admin-supermarket-secondary-button"
                  onClick={refreshPrices}
                >
                  Try again
                </button>
              </div>
            )}
            {!pricesLoading && !pricesError && prices.length === 0 && (
              <p className="admin-supermarket-state">
                No price records match these filters.
              </p>
            )}
            {!pricesLoading && !pricesError && prices.length > 0 && (
              <div className="admin-price-table-wrap">
                <table className="admin-price-table">
                  <thead>
                    <tr>
                      <th scope="col">Retailer product</th>
                      <th scope="col">Matched marketplace product</th>
                      <th scope="col">Retailer</th>
                      <th scope="col">Pack</th>
                      <th scope="col">Pack price</th>
                      <th scope="col">Normalized / kg</th>
                      <th scope="col">Price type</th>
                      <th scope="col">Source type</th>
                      <th scope="col">Location</th>
                      <th scope="col">Checked</th>
                      <th scope="col">URL approval</th>
                      <th scope="col">Freshness</th>
                      <th scope="col">Status</th>
                      <th scope="col">
                        <span className="admin-supermarket-visually-hidden">
                          Actions
                        </span>
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {prices.map((price) => {
                      const matchedProduct =
                        price.matched_product === null ||
                        price.matched_product === undefined
                          ? null
                          : marketplaceProductsById.get(
                              Number(price.matched_product)
                            );
                      const location = [
                        price.state,
                        price.district,
                        price.pincode ? `PIN ${price.pincode}` : "",
                      ]
                        .filter(Boolean)
                        .join(", ");
                      const sourceType =
                        price.source_type === "manual"
                          ? "Admin-entered / manually observed"
                          : price.source_type === "automatic"
                            ? "Automatically collected"
                            : "Source type unavailable";
                      const freshness =
                        price.freshness_status === "current"
                          ? "Current"
                          : price.freshness_status === "stale"
                            ? "Stale"
                            : price.freshness_status === "expired"
                              ? "Expired"
                              : "Not available";

                      return (
                        <tr key={price.id}>
                          <td>
                            <strong>{price.product_name}</strong>
                            {(price.variety || price.brand) && (
                              <span className="admin-price-subtext">
                                {[price.variety, price.brand]
                                  .filter(Boolean)
                                  .join(" · ")}
                              </span>
                            )}
                          </td>
                          <td>
                            {price.matched_product === null ||
                            price.matched_product === undefined
                              ? "Unmatched"
                              : `Matched: ${
                                  matchedProduct
                                    ? `${matchedProduct.name} (${matchedProduct.unit})`
                                    : `Product #${price.matched_product}`
                                }`}
                          </td>
                          <td>
                            {supermarketNames.get(Number(price.supermarket)) ||
                              `Supermarket #${price.supermarket}`}
                          </td>
                          <td>
                            {price.pack_size} {price.pack_unit}
                          </td>
                          <td>₹{price.pack_price}</td>
                          <td>
                            {price.normalized_price_per_kg === null ||
                            price.normalized_price_per_kg === undefined
                              ? "Not applicable"
                              : `₹${price.normalized_price_per_kg}`}
                          </td>
                          <td>
                            {price.price_type === "physical_store"
                              ? "Physical store"
                              : "Online"}
                          </td>
                          <td>{sourceType}</td>
                          <td>{location || "Not specified"}</td>
                          <td>{formatDate(price.date_checked)}</td>
                          <td>
                            {price.source_url_approved
                              ? price.source_url
                                ? "Approved"
                                : "Approved (URL missing)"
                              : "Not approved"}
                          </td>
                          <td>{freshness}</td>
                          <td>
                            <StatusBadge active={price.is_active} />
                          </td>
                          <td>
                            <button
                              type="button"
                              className="admin-supermarket-secondary-button"
                              onClick={() => editPrice(price)}
                            >
                              Edit
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </section>
      )}
    </main>
  );
}

export default AdminSupermarketPrices;
