import FarmerProductManager from "../components/FarmerProductManager";
import FarmerProductQuality from "../components/FarmerProductQuality";
import FarmerReviewsPanel from "../components/FarmerReviewsPanel";
import FarmerVerificationPanel from "../components/FarmerVerificationPanel";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import API from "../api";
import { formatQuantity } from "../utils/quantity";
import "./FarmerDashboard.css";

const LANGUAGE_OPTIONS = [
  "Kannada",
  "English",
  "Hindi",
  "Tulu",
  "Konkani",
  "Marathi",
  "Telugu",
  "Tamil",
];

const PROFILE_FIELD_LABELS = {
  mobile: "Mobile Number",
  profile_picture: "Profile Picture",
  preferred_language: "Preferred Language",
  farm_name: "Farm Name",
  farming_type: "Farming Type",
  farm_size: "Farm Size",
  village: "Village",
  taluk: "Taluk",
  district: "District",
  crops_grown: "Crops Grown",
};

function formatProfileError(data) {
  if (!data) {
    return "Unable to update profile. Please try again.";
  }

  if (typeof data === "string") {
    return data;
  }

  if (typeof data === "object") {
    if (typeof data.detail === "string") {
      return data.detail;
    }

    const messages = Object.entries(data).flatMap(([field, value]) => {
      const list = Array.isArray(value) ? value : [value];
      const label = PROFILE_FIELD_LABELS[field] || field.replace(/_/g, " ");

      return list.filter(Boolean).map((item) => {
        const text = typeof item === "string" ? item : JSON.stringify(item);

        if (
          field === "mobile" &&
          text.toLowerCase().includes("already exists")
        ) {
          return "Mobile Number: This mobile number is already registered to another account.";
        }

        if (field === "non_field_errors") {
          return text;
        }

        return `${label}: ${text}`;
      });
    });

    if (messages.length > 0) {
      return messages.join("\n");
    }
  }

  return "Unable to update profile. Please try again.";
}

// NAV ITEMS
const NAV_ITEMS = [
  { key: "products", label: "My Products", icon: "🌾" },
  { key: "product-quality", label: "Product Quality", icon: "🔎" },
  { key: "orders", label: "My Orders", icon: "📦" },
  { key: "verification", label: "Verification Status", icon: "✓" },
  { key: "reviews", label: "My Reviews", icon: "⭐" },
  { key: "profile", label: "Profile", icon: "👨‍🌾" },
  { key: "farm-profile", label: "My Farm Profile", icon: "🏡" },
  { key: "price-advisor", label: "Fair Price Advisor", icon: "💰" },
];

function FarmerDashboard() {
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState("products");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const [orders, setOrders] = useState([]);
  const [profile, setProfile] = useState(null);
  const [profileError, setProfileError] = useState("");
  const [editingProfile, setEditingProfile] = useState(false);
  const [profileForm, setProfileForm] = useState({});
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileSuccess, setProfileSuccess] = useState("");
  const [farmVisibilityChoice, setFarmVisibilityChoice] = useState(null);
  const [farmVisibilitySaving, setFarmVisibilitySaving] = useState(false);
  const [farmVisibilityError, setFarmVisibilityError] = useState("");
  const [farmVisibilitySuccess, setFarmVisibilitySuccess] = useState("");
  const [profilePictureFile, setProfilePictureFile] = useState(null);
  const [profilePicturePreview, setProfilePicturePreview] = useState("");
  const [profilePictureSaving, setProfilePictureSaving] = useState(false);
  const [profilePictureError, setProfilePictureError] = useState("");
  const [profilePictureSuccess, setProfilePictureSuccess] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [processingItems, setProcessingItems] = useState([]);
  const [advisorProducts, setAdvisorProducts] = useState([]);
  const [selectedProductId, setSelectedProductId] = useState("");
  const [advisorInputs, setAdvisorInputs] = useState({
    production_cost: "",
    harvesting_cost: "",
    packaging_cost: "",
    transport_cost: "",
    desired_profit: "",
  });
  const [advisorResult, setAdvisorResult] = useState(null);
  const [advisorError, setAdvisorError] = useState("");
  const [advisorLoading, setAdvisorLoading] = useState(false);

  useEffect(() => {
    return () => {
      if (profilePicturePreview) URL.revokeObjectURL(profilePicturePreview);
    };
  }, [profilePicturePreview]);

  // ORDER FILTER
  const [orderFilter, setOrderFilter] = useState("all");

  // FETCH PROFILE
  const fetchProfile = async () => {
    const token = localStorage.getItem("token");

    try {
      const response = await API.get("accounts/profile/", {
        headers: {
          Authorization: `Token ${token}`,
        },
      });

      setProfile(response.data);
      setProfileError("");
      setFarmVisibilityChoice(null);
    } catch (err) {
      console.error("Fetching farmer profile failed:", err);
      setProfileError("Unable to load farmer profile.");
    }
  };

  const handleFarmVisibilityChange = (e) => {
    setFarmVisibilityChoice(e.target.value === "public");
    setFarmVisibilityError("");
    setFarmVisibilitySuccess("");
  };

  const handleFarmVisibilitySave = async (e) => {
    e.preventDefault();
    if (farmVisibilitySaving) return;

    if (
      !profile ||
      typeof profile.is_public_profile !== "boolean" ||
      typeof farmVisibilityChoice !== "boolean"
    ) {
      setFarmVisibilityError(
        "Your current visibility setting could not be loaded. Refresh your profile and try again."
      );
      return;
    }

    if (farmVisibilityChoice === profile.is_public_profile) return;

    const token = localStorage.getItem("token");
    setFarmVisibilitySaving(true);
    setFarmVisibilityError("");
    setFarmVisibilitySuccess("");

    try {
      const response = await API.patch(
        "accounts/profile/",
        { is_public_profile: farmVisibilityChoice },
        {
          headers: {
            Authorization: `Token ${token}`,
          },
        },
      );
      const savedVisibility =
        typeof response.data?.is_public_profile === "boolean"
          ? response.data.is_public_profile
          : farmVisibilityChoice;

      setProfile((currentProfile) =>
        currentProfile
          ? { ...currentProfile, is_public_profile: savedVisibility }
          : currentProfile,
      );
      setFarmVisibilityChoice(null);
      setFarmVisibilitySuccess(
        `Your farm profile is now ${savedVisibility ? "public" : "private"}.`
      );
    } catch (err) {
      console.error("Farm profile visibility update failed:", err);
      setFarmVisibilityError(
        err.response?.data
          ? formatProfileError(err.response.data)
          : "Unable to update farm profile visibility. Please try again."
      );
    } finally {
      setFarmVisibilitySaving(false);
    }
  };

  const handleProfilePictureSelect = (event) => {
    const file = event.target.files?.[0];
    if (!file) return;

    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      setProfilePictureError("Choose a JPG, PNG, or WEBP image.");
      event.target.value = "";
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setProfilePictureError("The profile picture must be 5 MB or smaller.");
      event.target.value = "";
      return;
    }

    setProfilePictureFile(file);
    setProfilePicturePreview(URL.createObjectURL(file));
    setProfilePictureError("");
    setProfilePictureSuccess("");
  };

  const handleProfilePictureUpload = async () => {
    if (!profilePictureFile || profilePictureSaving) return;

    const token = localStorage.getItem("token");
    const payload = new FormData();
    payload.append("profile_picture", profilePictureFile);
    setProfilePictureSaving(true);
    setProfilePictureError("");
    setProfilePictureSuccess("");

    try {
      const response = await API.patch("accounts/profile/", payload, {
        headers: { Authorization: `Token ${token}` },
      });
      setProfile(response.data);
      setProfilePictureFile(null);
      setProfilePicturePreview("");
      setProfilePictureSuccess("Profile picture updated successfully.");
    } catch (err) {
      console.error("Profile picture upload failed:", err);
      setProfilePictureError(
        formatProfileError(err.response?.data) ||
          "Unable to upload profile picture. Please try again.",
      );
    } finally {
      setProfilePictureSaving(false);
    }
  };

  const handleProfilePictureRemove = async () => {
    if (!profile?.profile_picture || profilePictureSaving) return;

    const token = localStorage.getItem("token");
    setProfilePictureSaving(true);
    setProfilePictureError("");
    setProfilePictureSuccess("");

    try {
      const response = await API.patch(
        "accounts/profile/",
        { profile_picture: null },
        { headers: { Authorization: `Token ${token}` } },
      );
      setProfile(response.data);
      setProfilePictureFile(null);
      setProfilePicturePreview("");
      setProfilePictureSuccess("Profile picture removed.");
    } catch (err) {
      console.error("Profile picture removal failed:", err);
      setProfilePictureError(
        formatProfileError(err.response?.data) ||
          "Unable to remove profile picture. Please try again.",
      );
    } finally {
      setProfilePictureSaving(false);
    }
  };

  // EDIT PROFILE
  const handleProfileEdit = () => {
    setProfileForm({
      mobile: profile.mobile || "",
      preferred_language: profile.preferred_language || "Kannada",
      farm_name: profile.farm_name || "",
      farming_type: profile.farming_type || "",
      crops_grown: profile.crops_grown || "",
      farm_size: profile.farm_size ?? "",
      village: profile.village || "",
      taluk: profile.taluk || "",
      district: profile.district || "",
    });

    setProfileSuccess("");
    setProfileError("");
    setEditingProfile(true);
  };

  // HANDLE PROFILE INPUTS
  const handleProfileChange = (e) => {
    setProfileForm({
      ...profileForm,
      [e.target.name]: e.target.value,
    });
  };

  // SAVE PROFILE
  const handleProfileSave = async (e) => {
    e.preventDefault();

    const token = localStorage.getItem("token");
    const trimmedMobile = (profileForm.mobile || "").trim();

    if (!trimmedMobile) {
      setProfileError("Mobile Number: Please enter your mobile number.");
      return;
    }

    if (!/^\d{10,15}$/.test(trimmedMobile)) {
      setProfileError(
        "Mobile Number: Enter a valid 10 to 15-digit mobile number.",
      );
      return;
    }

    const payload = {
      mobile: trimmedMobile,
      preferred_language: profileForm.preferred_language || "Kannada",
      farm_name: (profileForm.farm_name || "").trim(),
      farming_type: profileForm.farming_type || "",
      crops_grown: (profileForm.crops_grown || "").trim(),
      farm_size:
        profileForm.farm_size === "" ||
        profileForm.farm_size === null ||
        profileForm.farm_size === undefined
          ? null
          : profileForm.farm_size,
      village: (profileForm.village || "").trim(),
      taluk: (profileForm.taluk || "").trim(),
      district: (profileForm.district || "").trim(),
    };

    setProfileSaving(true);
    setProfileError("");
    setProfileSuccess("");

    try {
      const response = await API.patch("accounts/profile/", payload, {
        headers: {
          Authorization: `Token ${token}`,
        },
      });

      setProfile(response.data);
      setFarmVisibilityChoice(null);
      setEditingProfile(false);
      setProfileSuccess("Profile updated successfully!");
    } catch (err) {
      console.error("Profile update failed:", err);
      setProfileError(formatProfileError(err.response?.data));
    } finally {
      setProfileSaving(false);
    }
  };

  // FETCH ORDERS
  const fetchOrders = async () => {
    const token = localStorage.getItem("token");

    if (!token) {
      navigate("/login");
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await API.get("orders/farmer/", {
        headers: {
          Authorization: `Token ${token}`,
        },
      });

      setOrders(response.data);
    } catch (err) {
      console.error("Fetching farmer orders failed:", err);

      if (err.response?.status === 401) {
        localStorage.removeItem("token");
        localStorage.removeItem("role");
        localStorage.removeItem("username");

        navigate("/login");
      } else {
        setError("Unable to load incoming orders. Please try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchOrders();
    fetchProfile();
  }, []);

  // ACCEPT, REJECT OR COMPLETE ORDER ITEM
  const handleOrderAction = async (itemId, status) => {
    const token = localStorage.getItem("token");

    setProcessingItems((prev) => [...prev, itemId]);
    setError("");

    try {
      await API.patch(
        `orders/item/${itemId}/status/`,
        { status },
        {
          headers: {
            Authorization: `Token ${token}`,
          },
        },
      );

      await fetchOrders();
    } catch (err) {
      console.error("Updating order failed:", err);

      const message = err.response?.data;

      setError(
        typeof message === "string"
          ? message
          : message?.detail ||
              message?.status?.[0] ||
              "Unable to update order. Please try again.",
      );
    } finally {
      setProcessingItems((prev) => prev.filter((id) => id !== itemId));
    }
  };
  const fetchAdvisorProducts = async () => {
    const token = localStorage.getItem("token");

    try {
      const response = await API.get("products/?mine=true", {
        headers: {
          Authorization: `Token ${token}`,
        },
      });

      const products = Array.isArray(response.data)
        ? response.data
        : response.data.results || [];

      setAdvisorProducts(products);
    } catch (err) {
      console.error("Fetching advisor products failed:", err);
      setAdvisorError("Unable to load your products.");
    }
  };

  const handleAdvisorInputChange = (e) => {
    setAdvisorInputs({
      ...advisorInputs,
      [e.target.name]: e.target.value,
    });
  };

  const handleAdvisorSubmit = async (e) => {
    e.preventDefault();

    if (!selectedProductId) {
      setAdvisorError("Please select a product.");
      return;
    }

    setAdvisorLoading(true);
    setAdvisorError("");
    setAdvisorResult(null);

    try {
      const token = localStorage.getItem("token");

      const response = await API.post(
        "products/price-advisor/",
        {
          product_id: selectedProductId,
          ...advisorInputs,
        },
        {
          headers: {
            Authorization: `Token ${token}`,
          },
        },
      );

      setAdvisorResult(response.data);
    } catch (err) {
      console.error("Price advisor failed:", err);
      setAdvisorError(
        err.response?.data?.error ||
          err.response?.data?.detail ||
          "Unable to calculate a fair price. Please try again.",
      );
    } finally {
      setAdvisorLoading(false);
    }
  };

  // LOGOUT
  const handleLogout = () => {
    localStorage.removeItem("token");
    localStorage.removeItem("role");
    localStorage.removeItem("username");

    navigate("/login");
  };

  // STATUS CSS
  const getStatusClass = (status) => {
    return status?.toLowerCase().replace(/_/g, "-") || "pending";
  };

  // ALL ORDER ITEMS
  const allItems = orders.flatMap((order) => order.items || []);

  const pendingItems = allItems.filter(
    (item) => item.status === "pending",
  ).length;

  const acceptedItems = allItems.filter(
    (item) => item.status === "accepted",
  ).length;

  const rejectedItems = allItems.filter(
    (item) => item.status === "rejected",
  ).length;

  const completedItems = allItems.filter(
    (item) => item.status === "completed",
  ).length;

  // FILTER ORDERS BASED ON SUMMARY CARD
  const filteredOrders = orders
    .map((order) => ({
      ...order,
      items: (order.items || []).filter((item) =>
        orderFilter === "all" ? true : item.status === orderFilter,
      ),
    }))
    .filter((order) => order.items.length > 0);

  const username = localStorage.getItem("username") || "Farmer";
  const verificationStatus = profile?.verification_status || "pending";
  const verificationLabels = {
    pending: "⏳ Verification pending",
    approved: "✓ Verified farmer",
    rejected: "Not verified",
    more_info_required: "ℹ More information required",
    suspended: "Verification suspended",
  };

  return (
    <div className="fd-shell">
      {/* MOBILE OVERLAY */}
      {sidebarOpen && (
        <div
          className="fd-sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* SIDEBAR */}
      <aside className={`fd-sidebar${sidebarOpen ? " is-open" : ""}`}>
        {/* BRAND */}
        <div className="fd-sidebar-brand">
          <div className="fd-sidebar-brand-icon">🌾</div>
          <div className="fd-sidebar-brand-text">
            <strong>Farmer's Granary</strong>
            <span>Farmer Portal</span>
          </div>
        </div>

        {/* FARMER IDENTITY */}
        <div className="fd-sidebar-identity">
          <div className="fd-sidebar-avatar">
            {username.slice(0, 1).toUpperCase()}
          </div>
          <div className="fd-sidebar-id-info">
            <strong>{username}</strong>
            {profile && (
              <span
                className={
                  verificationStatus === "approved"
                    ? "fd-verified-badge"
                    : "fd-unverified-badge"
                }
              >
                {verificationLabels[verificationStatus] || "Not verified"}
              </span>
            )}
          </div>
        </div>

        {/* NAV */}
        <nav className="fd-sidebar-nav" aria-label="Dashboard navigation">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              type="button"
              className={`fd-nav-item${activeTab === item.key ? " is-active" : ""}`}
              onClick={() => {
                setActiveTab(item.key);
                setSidebarOpen(false);
              }}
            >
              <span className="fd-nav-icon">{item.icon}</span>
              <span>{item.label}</span>
              {item.key === "orders" && pendingItems > 0 && (
                <span className="fd-nav-badge">{pendingItems}</span>
              )}
            </button>
          ))}
        </nav>

        {/* SIDEBAR FOOTER */}
        <div className="fd-sidebar-footer">
          <Link to="/" className="fd-sidebar-market-link">
            <span>🛒</span>
            <span>View Marketplace</span>
          </Link>
          <button
            type="button"
            className="fd-sidebar-logout"
            onClick={handleLogout}
          >
            <span>⟵</span>
            <span>Logout</span>
          </button>
        </div>
      </aside>

      {/* MAIN COLUMN */}
      <div className="fd-main-col">
        {/* TOP BAR (mobile) */}
        <header className="fd-topbar">
          <button
            type="button"
            className="fd-menu-toggle"
            aria-label="Open navigation"
            onClick={() => setSidebarOpen(true)}
          >
            ☰
          </button>
          <span className="fd-topbar-title">
            {NAV_ITEMS.find((n) => n.key === activeTab)?.icon}{" "}
            {NAV_ITEMS.find((n) => n.key === activeTab)?.label}
          </span>
          <button
            type="button"
            className="fd-topbar-logout"
            onClick={handleLogout}
            aria-label="Logout"
          >
            ⟵
          </button>
        </header>

        {/* PAGE CONTENT */}
        <main className="fd-content">
          {/* ========== MY PRODUCTS TAB ========== */}
          {activeTab === "products" && (
            <div className="fd-tab-panel">
              <div className="fd-page-header">
                <div>
                  <span className="fd-page-eyebrow">
                    YOUR FARM · YOUR PRODUCE
                  </span>
                  <h1 className="fd-page-title">My Products</h1>
                  <p className="fd-page-subtitle">
                    Manage your harvest, prices and available stock.
                  </p>
                </div>
              </div>
              <FarmerProductManager />
            </div>
          )}
          {activeTab === "product-quality" && (
            <div className="fd-tab-panel">
              <div className="fd-page-header">
                <div>
                  <span className="fd-page-eyebrow">PRODUCT VERIFICATION</span>
                  <h1 className="fd-page-title">Product Quality</h1>
                  <p className="fd-page-subtitle">
                    Submit product details and photographs for manual review.
                  </p>
                </div>
              </div>
              <FarmerProductQuality />
            </div>
          )}
          {/* SMART FAIR PRICE ADVISOR */}
          {activeTab === "price-advisor" && (
            <div className="fd-tab-panel">
              <div className="fd-page-header">
                <div>
                  <span className="fd-page-eyebrow">SMART FARMER TOOL</span>
                  <h1 className="fd-page-title">Smart Fair Price Advisor</h1>
                  <p className="fd-page-subtitle">
                    Calculate a selling price using your costs and available
                    APMC data.
                  </p>
                </div>
              </div>

              <button
                type="button"
                className="fd-refresh-btn"
                onClick={fetchAdvisorProducts}
              >
                ↻ Load My Products
              </button>

              <form onSubmit={handleAdvisorSubmit} className="fd-profile-card">
                <h2>Enter Your Production Costs</h2>
                <p>All amounts below must be entered in rupees per kg.</p>

                <div className="fd-form-field">
                  <label>Select Product</label>
                  <select
                    value={selectedProductId}
                    onChange={(e) => setSelectedProductId(e.target.value)}
                    required
                  >
                    <option value="">Choose your product</option>
                    {advisorProducts.map((product) => (
                      <option key={product.id} value={product.id}>
                        {product.name}
                      </option>
                    ))}
                  </select>
                </div>

                {[
                  ["production_cost", "Production / Cultivation Cost"],
                  ["harvesting_cost", "Harvesting & Handling Cost"],
                  ["packaging_cost", "Packaging Cost"],
                  ["transport_cost", "Transport Cost"],
                  ["desired_profit", "Desired Profit"],
                ].map(([name, label]) => (
                  <div className="fd-form-field" key={name}>
                    <label>{label} (₹ per kg)</label>
                    <input
                      type="number"
                      name={name}
                      min="0"
                      step="0.01"
                      value={advisorInputs[name]}
                      onChange={handleAdvisorInputChange}
                      placeholder="Enter amount"
                      required
                    />
                  </div>
                ))}

                {advisorError && <p className="fd-error">{advisorError}</p>}

                <button
                  type="submit"
                  className="fd-save-btn"
                  disabled={advisorLoading}
                >
                  {advisorLoading ? "Calculating..." : "Calculate Fair Price"}
                </button>
              </form>

              {advisorResult && (
                <div className="fd-profile-card" style={{ marginTop: "20px" }}>
                  <h2>Recommended Selling Price</h2>

                  <h1>
                    ₹{advisorResult.suggested_min_price} – ₹
                    {advisorResult.suggested_max_price} / kg
                  </h1>

                  <p>
                    Minimum acceptable price: ₹
                    {advisorResult.minimum_acceptable_price} / kg
                  </p>

                  {advisorResult.market_benchmark && (
                    <>
                      <h3>APMC Market Benchmark</h3>
                      <p>Market: {advisorResult.market_benchmark.market}</p>

                      <p>
                        Minimum Market Price: ₹
                        {advisorResult.market_benchmark.min_price_per_kg} / kg
                      </p>

                      <p>
                        Modal Market Price: ₹
                        {advisorResult.market_benchmark.modal_price_per_kg} / kg
                      </p>

                      <p>
                        Maximum Market Price: ₹
                        {advisorResult.market_benchmark.max_price_per_kg} / kg
                      </p>

                      <p>
                        Market date:{" "}
                        {advisorResult.market_date
                          ? new Date(
                              advisorResult.market_date,
                            ).toLocaleDateString("en-IN", {
                              day: "2-digit",
                              month: "long",
                              year: "numeric",
                              timeZone: "UTC",
                            })
                          : "Not available"}
                      </p>
                    </>
                  )}

                  <p>{advisorResult.explanation}</p>

                  {advisorResult.market_benchmark ? (
                    advisorResult.market_data_warning && (
                      <div className="fd-advisor-warning">
                        ⚠️ {advisorResult.market_data_warning}
                      </div>
                    )
                  ) : (
                    <p className="fd-page-subtitle">
                      ℹ️ APMC benchmark unavailable for{" "}
                      {advisorProducts.find(
                        (product) =>
                          String(product.id) === String(selectedProductId),
                      )?.name || "this product"}
                      . Your suggested price is based only on your entered
                      costs.
                    </p>
                  )}
                </div>
              )}
            </div>
          )}

          {activeTab === "verification" && (
            <div className="fd-tab-panel">
              <FarmerVerificationPanel
                onEditProfile={() => setActiveTab("profile")}
              />
            </div>
          )}

          {activeTab === "reviews" && (
            <div className="fd-tab-panel">
              <FarmerReviewsPanel />
            </div>
          )}

          {/* ========== MY ORDERS TAB ========== */}
          {activeTab === "orders" && (
            <div className="fd-tab-panel">
              <div className="fd-page-header">
                <div>
                  <span className="fd-page-eyebrow">CUSTOMER REQUESTS</span>
                  <h1 className="fd-page-title">My Orders</h1>
                  <p className="fd-page-subtitle">
                    Manage and respond to customer orders for your products.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={fetchOrders}
                  className="fd-refresh-btn"
                  disabled={loading}
                >
                  {loading ? "Loading..." : "↻ Refresh"}
                </button>
              </div>

              {/* ORDER SUMMARY CARDS */}
              <div className="fd-order-summary">
                {[
                  {
                    key: "all",
                    label: "All Orders",
                    icon: "📦",
                    count: allItems.length,
                    sub: "Total items",
                  },
                  {
                    key: "pending",
                    label: "Pending",
                    icon: "⏳",
                    count: pendingItems,
                    sub: "Awaiting response",
                  },
                  {
                    key: "accepted",
                    label: "Accepted",
                    icon: "✓",
                    count: acceptedItems,
                    sub: "Orders accepted",
                  },
                  {
                    key: "rejected",
                    label: "Rejected",
                    icon: "✕",
                    count: rejectedItems,
                    sub: "Declined items",
                  },
                  {
                    key: "completed",
                    label: "Completed",
                    icon: "🌱",
                    count: completedItems,
                    sub: "Fulfilled",
                  },
                ].map((card) => (
                  <button
                    key={card.key}
                    type="button"
                    className={`fd-summary-card fd-summary-${card.key}${orderFilter === card.key ? " is-active" : ""}`}
                    onClick={() => setOrderFilter(card.key)}
                  >
                    <div className="fd-summary-top">
                      <span className="fd-summary-icon">{card.icon}</span>
                      <span className="fd-summary-label">{card.label}</span>
                    </div>
                    <div className="fd-summary-count">{card.count}</div>
                    <p className="fd-summary-sub">{card.sub}</p>
                  </button>
                ))}
              </div>

              {/* ORDERS LIST */}
              <div className="fd-orders-section">
                <div className="fd-orders-heading-row">
                  <h2>
                    Customer Orders
                    {orderFilter !== "all" && (
                      <span className="fd-filter-label">
                        {" — "}
                        {orderFilter.charAt(0).toUpperCase() +
                          orderFilter.slice(1)}
                      </span>
                    )}
                  </h2>
                </div>

                {loading && (
                  <p className="fd-message">Loading incoming orders...</p>
                )}

                {error && <p className="fd-error">{error}</p>}

                {!loading && !error && filteredOrders.length === 0 && (
                  <div className="fd-empty-state">
                    <div className="fd-empty-icon">📦</div>
                    <h3>No orders found</h3>
                    <p>
                      {orderFilter === "all"
                        ? "Customer orders will appear here when someone purchases your products."
                        : `There are currently no ${orderFilter} orders.`}
                    </p>
                  </div>
                )}

                {!loading && filteredOrders.length > 0 && (
                  <div className="fd-orders-list">
                    {filteredOrders.map((order) => {
                      const farmerItems = order.items || [];
                      const farmerTotal = farmerItems.reduce(
                        (total, item) => total + Number(item.subtotal || 0),
                        0,
                      );

                      return (
                        <article className="fd-order-card" key={order.id}>
                          {/* ORDER HEADER */}
                          <div className="fd-order-top">
                            <div className="fd-order-title-block">
                              <h3>Order #{order.id}</h3>
                              <p className="fd-order-date">
                                {new Date(order.created_at).toLocaleString()}
                              </p>
                              <p className="fd-buyer">
                                <span>Customer</span> {order.buyer_name}
                              </p>
                            </div>

                            <span
                              className={`fd-order-status ${getStatusClass(order.status)}`}
                            >
                              {order.status.replace(/_/g, " ")}
                            </span>
                          </div>

                          {/* DELIVERY DETAILS */}
                          <div className="fd-delivery-details">
                            <h4>📦 Customer Delivery Details</h4>

                            <div className="fd-delivery-grid">
                              <div className="fd-delivery-item">
                                <span className="fd-delivery-label">
                                  Recipient
                                </span>
                                <strong>
                                  {order.delivery_name || order.buyer_name}
                                </strong>
                              </div>

                              <div className="fd-delivery-item">
                                <span className="fd-delivery-label">
                                  Mobile
                                </span>
                                <strong>
                                  {order.delivery_mobile || "Not provided"}
                                </strong>
                              </div>

                              <div className="fd-delivery-item fd-delivery-address">
                                <span className="fd-delivery-label">
                                  Delivery Address
                                </span>
                                <strong>
                                  {order.address_line &&
                                    `${order.address_line}, `}
                                  {order.village && `${order.village}, `}
                                  {order.taluk && `${order.taluk}, `}
                                  {order.district && `${order.district}, `}
                                  {order.state && `${order.state}, `}
                                  {order.pincode && order.pincode}
                                </strong>
                              </div>

                              <div className="fd-delivery-item">
                                <span className="fd-delivery-label">
                                  Payment Method
                                </span>
                                <strong>
                                  {order.payment_method
                                    ? order.payment_method.replace(/_/g, " ")
                                    : "Not specified"}
                                </strong>
                              </div>

                              <div className="fd-delivery-item">
                                <span className="fd-delivery-label">
                                  Payment Status
                                </span>
                                <strong className="fd-payment-status">
                                  {order.payment_status
                                    ? order.payment_status.replace(/_/g, " ")
                                    : "Not specified"}
                                </strong>
                              </div>
                            </div>
                          </div>

                          {/* ORDER ITEMS */}
                          <div className="fd-order-items">
                            <h4 className="fd-order-items-heading">
                              Order Items
                            </h4>

                            {farmerItems.map((item) => (
                              <div className="fd-order-item" key={item.id}>
                                <div className="fd-item-info">
                                  <h4>{item.product_name}</h4>

                                  <div className="fd-item-meta">
                                    <p>
                                      <span>Quantity:</span>{" "}
                                      {item.quantity_unit
                                        ? formatQuantity(
                                            item.quantity,
                                            item.quantity_unit,
                                          )
                                        : `${item.quantity} (legacy unit not recorded)`}
                                    </p>
                                    <p>
                                      <span>Price per unit:</span> ₹
                                      {item.unit_price}
                                      {item.quantity_unit
                                        ? ` / ${item.quantity_unit}`
                                        : ""}
                                    </p>
                                  </div>

                                  <p className="fd-item-subtotal">
                                    Subtotal: <strong>₹{item.subtotal}</strong>
                                  </p>

                                  <span
                                    className={`fd-item-status ${getStatusClass(item.status)}`}
                                  >
                                    {item.status.replace(/_/g, " ")}
                                  </span>
                                </div>

                                <div className="fd-item-actions">
                                  {item.status === "pending" && (
                                    <>
                                      <button
                                        className="fd-accept-btn"
                                        disabled={processingItems.includes(
                                          item.id,
                                        )}
                                        onClick={() =>
                                          handleOrderAction(item.id, "accepted")
                                        }
                                      >
                                        {processingItems.includes(item.id)
                                          ? "Processing..."
                                          : "✓ Accept Order"}
                                      </button>

                                      <button
                                        className="fd-reject-btn"
                                        disabled={processingItems.includes(
                                          item.id,
                                        )}
                                        onClick={() =>
                                          handleOrderAction(item.id, "rejected")
                                        }
                                      >
                                        {processingItems.includes(item.id)
                                          ? "Processing..."
                                          : "✕ Reject Order"}
                                      </button>
                                    </>
                                  )}

                                  {item.status === "accepted" && (
                                    <button
                                      className="fd-complete-btn"
                                      disabled={processingItems.includes(
                                        item.id,
                                      )}
                                      onClick={() =>
                                        handleOrderAction(item.id, "completed")
                                      }
                                    >
                                      {processingItems.includes(item.id)
                                        ? "Processing..."
                                        : "✓ Mark Completed"}
                                    </button>
                                  )}

                                  {item.status === "completed" && (
                                    <div className="fd-status-label fd-completed-label">
                                      ✓ Order Completed
                                    </div>
                                  )}

                                  {item.status === "rejected" && (
                                    <div className="fd-status-label fd-rejected-label">
                                      ✕ Order Rejected
                                    </div>
                                  )}

                                  {item.status === "cancelled" && (
                                    <div className="fd-status-label fd-cancelled-label">
                                      Order Cancelled
                                    </div>
                                  )}
                                </div>
                              </div>
                            ))}
                          </div>

                          {/* ORDER TOTAL */}
                          <div className="fd-order-total">
                            <span>Your Order Value</span>
                            <strong>₹{farmerTotal.toFixed(2)}</strong>
                          </div>
                        </article>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* ========== PROFILE TAB ========== */}
          {activeTab === "profile" && (
            <div className="fd-tab-panel">
              <div className="fd-page-header">
                <div>
                  <span className="fd-page-eyebrow">ACCOUNT SETTINGS</span>
                  <h1 className="fd-page-title">Farmer Profile</h1>
                  <p className="fd-page-subtitle">
                    Manage your personal and farm information.
                  </p>
                </div>
                {profile && (
                  <span
                    className={
                      verificationStatus === "approved"
                        ? "fd-verification-badge verified"
                        : "fd-verification-badge unverified"
                    }
                  >
                    {verificationStatus === "approved"
                      ? "✓ Verified Farmer"
                      : verificationLabels[verificationStatus] || "Not verified"}
                  </span>
                )}
              </div>

              <div className="fd-profile-card">
                {profileError && <p className="fd-error">{profileError}</p>}

                {profileSuccess && (
                  <p className="fd-success">{profileSuccess}</p>
                )}

                {!profile && !profileError && (
                  <p className="fd-message">Loading profile...</p>
                )}

                {/* PROFILE DISPLAY */}
                {profile && !editingProfile && (
                  <>
                    <div className="fd-profile-grid">
                      <div className="fd-profile-item">
                        <span>Username</span>
                        <strong>{profile.username || "-"}</strong>
                      </div>

                      <div className="fd-profile-item">
                        <span>Farm Name</span>
                        <strong>{profile.farm_name || "Not added"}</strong>
                      </div>

                      <div className="fd-profile-item">
                        <span>Mobile</span>
                        <strong>{profile.mobile || "-"}</strong>
                      </div>

                      <div className="fd-profile-item">
                        <span>Email</span>
                        <strong>{profile.email || "Not added"}</strong>
                      </div>

                      <div className="fd-profile-item">
                        <span>Village</span>
                        <strong>{profile.village || "-"}</strong>
                      </div>

                      <div className="fd-profile-item">
                        <span>Taluk</span>
                        <strong>{profile.taluk || "-"}</strong>
                      </div>

                      <div className="fd-profile-item">
                        <span>District</span>
                        <strong>{profile.district || "-"}</strong>
                      </div>

                      <div className="fd-profile-item">
                        <span>Farming Type</span>
                        <strong>
                          {profile.farming_type || "Not specified"}
                        </strong>
                      </div>

                      <div className="fd-profile-item">
                        <span>Farm Size</span>
                        <strong>
                          {profile.farm_size
                            ? `${profile.farm_size} acres`
                            : "Not specified"}
                        </strong>
                      </div>

                      <div className="fd-profile-item">
                        <span>Crops Grown</span>
                        <strong>{profile.crops_grown || "Not added"}</strong>
                      </div>

                      <div className="fd-profile-item">
                        <span>Preferred Language</span>
                        <strong>{profile.preferred_language || "-"}</strong>
                      </div>
                    </div>

                    <button
                      type="button"
                      className="fd-edit-profile-btn"
                      onClick={handleProfileEdit}
                    >
                      ✏️ Edit Profile
                    </button>
                  </>
                )}

                {/* PROFILE EDIT FORM */}
                {profile && editingProfile && (
                  <form
                    className="fd-profile-edit-form"
                    onSubmit={handleProfileSave}
                  >
                    <div className="fd-profile-form-grid">
                      <div className="fd-form-field">
                        <label htmlFor="profile-mobile">Mobile Number</label>
                        <input
                          id="profile-mobile"
                          type="tel"
                          name="mobile"
                          maxLength={15}
                          placeholder="Enter mobile number"
                          value={profileForm.mobile}
                          onChange={handleProfileChange}
                          required
                        />
                      </div>

                      <div className="fd-form-field">
                        <label htmlFor="profile-language">
                          Preferred Language
                        </label>
                        <select
                          id="profile-language"
                          name="preferred_language"
                          value={profileForm.preferred_language}
                          onChange={handleProfileChange}
                        >
                          {!LANGUAGE_OPTIONS.includes(
                            profileForm.preferred_language,
                          ) &&
                            profileForm.preferred_language && (
                              <option value={profileForm.preferred_language}>
                                {profileForm.preferred_language}
                              </option>
                            )}
                          {LANGUAGE_OPTIONS.map((language) => (
                            <option key={language} value={language}>
                              {language}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="fd-form-field">
                        <label>Farm Name</label>
                        <input
                          type="text"
                          name="farm_name"
                          value={profileForm.farm_name}
                          onChange={handleProfileChange}
                        />
                      </div>

                      <div className="fd-form-field">
                        <label>Farming Type</label>
                        <select
                          name="farming_type"
                          value={profileForm.farming_type}
                          onChange={handleProfileChange}
                        >
                          <option value="">Select farming type</option>
                          <option value="organic">Organic</option>
                          <option value="conventional">Conventional</option>
                          <option value="mixed">Mixed</option>
                          <option value="other">Other</option>
                        </select>
                      </div>

                      <div className="fd-form-field">
                        <label>Farm Size (acres)</label>
                        <input
                          type="number"
                          name="farm_size"
                          min="0"
                          step="0.01"
                          value={profileForm.farm_size}
                          onChange={handleProfileChange}
                        />
                      </div>

                      <div className="fd-form-field">
                        <label>Village</label>
                        <input
                          type="text"
                          name="village"
                          value={profileForm.village}
                          onChange={handleProfileChange}
                        />
                      </div>

                      <div className="fd-form-field">
                        <label>Taluk</label>
                        <input
                          type="text"
                          name="taluk"
                          value={profileForm.taluk}
                          onChange={handleProfileChange}
                        />
                      </div>

                      <div className="fd-form-field">
                        <label>District</label>
                        <input
                          type="text"
                          name="district"
                          value={profileForm.district}
                          onChange={handleProfileChange}
                        />
                      </div>

                      <div className="fd-form-field fd-form-field-full">
                        <label>Crops Grown</label>
                        <textarea
                          name="crops_grown"
                          rows="3"
                          placeholder="Example: Ragi, Tomato, Maize"
                          value={profileForm.crops_grown}
                          onChange={handleProfileChange}
                        />
                      </div>
                    </div>

                    <div className="fd-form-actions">
                      <button
                        type="submit"
                        className="fd-save-btn"
                        disabled={profileSaving}
                      >
                        {profileSaving ? "Saving..." : "💾 Save Changes"}
                      </button>

                      <button
                        type="button"
                        className="fd-cancel-btn"
                        onClick={() => {
                          setEditingProfile(false);
                          setProfileError("");
                        }}
                        disabled={profileSaving}
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                )}
              </div>
            </div>
          )}

          {activeTab === "farm-profile" && (
            <div className="fd-tab-panel">
              <div className="fd-page-header">
                <div>
                  <span className="fd-page-eyebrow">YOUR FARM · YOUR CHOICE</span>
                  <h1 className="fd-page-title">My Farm Profile</h1>
                  <p className="fd-page-subtitle">
                    Review your farm details and choose whether customers can
                    discover your profile.
                  </p>
                </div>
              </div>

              {!profile && profileError && (
                <div className="fd-profile-card">
                  <p className="fd-error" role="alert">{profileError}</p>
                </div>
              )}

              {!profile && !profileError && (
                <div className="fd-profile-card">
                  <p className="fd-message" role="status">
                    Loading your farm profile...
                  </p>
                </div>
              )}

              {profile && (
                <>
                  <section className="fd-profile-card fd-farm-photo-card">
                    <h2 className="fd-farm-section-title">Profile Picture</h2>
                    <div className="fd-farm-photo-content">
                      {profilePicturePreview || profile.profile_picture ? (
                        <img
                          className="fd-farm-photo-preview"
                          src={
                            profilePicturePreview || profile.profile_picture
                          }
                          alt="Farmer profile"
                        />
                      ) : (
                        <div
                          className="fd-farm-photo-preview fd-farm-photo-default"
                          aria-label="Default farmer avatar"
                        >
                          🌱
                        </div>
                      )}
                      <div className="fd-farm-photo-controls">
                        <label htmlFor="farm-profile-picture">
                          Upload a profile picture
                        </label>
                        <input
                          id="farm-profile-picture"
                          type="file"
                          accept="image/jpeg,image/png,image/webp"
                          onChange={handleProfilePictureSelect}
                          disabled={profilePictureSaving}
                        />
                        <p>
                          JPG, PNG, or WEBP. Maximum file size: 5 MB. This
                          picture appears publicly only when your farm profile
                          is public.
                        </p>
                        {profilePictureError && (
                          <p className="fd-error" role="alert">
                            {profilePictureError}
                          </p>
                        )}
                        {profilePictureSuccess && (
                          <p className="fd-success" role="status">
                            {profilePictureSuccess}
                          </p>
                        )}
                        <div className="fd-form-actions">
                          {profilePictureFile && (
                            <>
                              <button
                                type="button"
                                className="fd-save-btn"
                                onClick={handleProfilePictureUpload}
                                disabled={profilePictureSaving}
                              >
                                {profilePictureSaving
                                  ? "Uploading..."
                                  : "Upload picture"}
                              </button>
                              <button
                                type="button"
                                className="fd-cancel-btn"
                                onClick={() => {
                                  setProfilePictureFile(null);
                                  setProfilePicturePreview("");
                                }}
                                disabled={profilePictureSaving}
                              >
                                Cancel selection
                              </button>
                            </>
                          )}
                          {profile.profile_picture && !profilePictureFile && (
                            <button
                              type="button"
                              className="fd-cancel-btn"
                              onClick={handleProfilePictureRemove}
                              disabled={profilePictureSaving}
                            >
                              {profilePictureSaving
                                ? "Removing..."
                                : "Remove picture"}
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  </section>

                  <section className="fd-profile-card fd-farm-details-card">
                    <h2 className="fd-farm-section-title">Farm Details</h2>
                    <div className="fd-profile-grid">
                      <div className="fd-profile-item">
                        <span>Farm Name</span>
                        <strong>{profile.farm_name || "Not added"}</strong>
                      </div>
                      <div className="fd-profile-item">
                        <span>Village</span>
                        <strong>{profile.village || "Not added"}</strong>
                      </div>
                      <div className="fd-profile-item">
                        <span>Taluk</span>
                        <strong>{profile.taluk || "Not added"}</strong>
                      </div>
                      <div className="fd-profile-item">
                        <span>District</span>
                        <strong>{profile.district || "Not added"}</strong>
                      </div>
                      <div className="fd-profile-item">
                        <span>Farming Type</span>
                        <strong>
                          {profile.farming_type
                            ? profile.farming_type.charAt(0).toUpperCase() +
                              profile.farming_type.slice(1)
                            : "Not specified"}
                        </strong>
                      </div>
                      <div className="fd-profile-item">
                        <span>Farm Size</span>
                        <strong>
                          {profile.farm_size === null ||
                          profile.farm_size === undefined ||
                          profile.farm_size === ""
                            ? "Not specified"
                            : `${profile.farm_size} acres`}
                        </strong>
                      </div>
                      <div className="fd-profile-item fd-farm-crops-item">
                        <span>Crops Grown</span>
                        <strong>{profile.crops_grown || "Not added"}</strong>
                      </div>
                    </div>
                  </section>

                  <form
                    className="fd-profile-card fd-farm-visibility-card"
                    onSubmit={handleFarmVisibilitySave}
                    aria-busy={farmVisibilitySaving}
                  >
                    <div className="fd-farm-visibility-heading">
                      <h2 className="fd-farm-section-title">
                        Profile Visibility
                      </h2>
                      <p>
                        Choose whether your farm appears in the Farmer Profile
                        Hub.
                      </p>
                    </div>

                    {typeof profile.is_public_profile !== "boolean" ? (
                      <p className="fd-error" role="alert">
                        Your current visibility setting could not be loaded.
                        Refresh your profile before changing it.
                      </p>
                    ) : (
                      <>
                        <fieldset
                          className="fd-visibility-options"
                          disabled={farmVisibilitySaving}
                          aria-label="Farm profile visibility"
                        >
                          {[
                            {
                              value: "public",
                              label: "Public",
                              description:
                                "Your farm profile appears in Farmer Profile Hub.",
                            },
                            {
                              value: "private",
                              label: "Private",
                              description:
                                "Your farm profile is hidden from public listings.",
                            },
                          ].map((option) => {
                            const isSelected =
                              (farmVisibilityChoice ??
                                profile.is_public_profile) ===
                              (option.value === "public");

                            return (
                              <label
                                className={`fd-visibility-option${
                                  isSelected ? " is-selected" : ""
                                }`}
                                key={option.value}
                              >
                                <input
                                  type="radio"
                                  name="farm-profile-visibility"
                                  value={option.value}
                                  checked={isSelected}
                                  onChange={handleFarmVisibilityChange}
                                />
                                <span className="fd-visibility-option-copy">
                                  <strong>{option.label}</strong>
                                  <span>{option.description}</span>
                                </span>
                              </label>
                            );
                          })}
                        </fieldset>

                        <p className="fd-visibility-note">
                          Visibility is separate from farmer verification and
                          does not change your verification status.
                        </p>

                        {farmVisibilityError && (
                          <p className="fd-error" role="alert">
                            {farmVisibilityError}
                          </p>
                        )}
                        {farmVisibilitySuccess && (
                          <p className="fd-success" role="status">
                            {farmVisibilitySuccess}
                          </p>
                        )}

                        <div className="fd-form-actions">
                          <button
                            type="submit"
                            className="fd-save-btn"
                            disabled={
                              farmVisibilitySaving ||
                              farmVisibilityChoice === null ||
                              farmVisibilityChoice ===
                                profile.is_public_profile
                            }
                          >
                            {farmVisibilitySaving
                              ? "Saving visibility..."
                              : "Save visibility"}
                          </button>
                        </div>
                      </>
                    )}
                  </form>
                </>
              )}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}

export default FarmerDashboard;
