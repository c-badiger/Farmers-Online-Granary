import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import API from "../api";
import {
  initiatePayment,
  verifyPayment,
  getPaymentStatus,
} from "../paymentService";
import Navbar from "../components/Navbar";
import FarmerReviewForm from "../components/FarmerReviewForm";
import { formatQuantity } from "../utils/quantity";
import "./CustomerDashboard.css";

function loadRazorpayScript() {
  return new Promise((resolve) => {
    if (window.Razorpay) {
      resolve(true);
      return;
    }

    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

function CustomerDashboard() {
  const navigate = useNavigate();

  // ── Orders ─────────────────────────────────────────────
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [cancelLoading, setCancelLoading] = useState(null);
  const [cancelError, setCancelError] = useState("");
  const [paymentLoading, setPaymentLoading] = useState(null);
  const [paymentError, setPaymentError] = useState("");
  const [paymentSuccess, setPaymentSuccess] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [submittedReviews, setSubmittedReviews] = useState([]);
  const [reviewsLoading, setReviewsLoading] = useState(true);
  const [reviewsError, setReviewsError] = useState("");

  // ── Profile / Edit ──────────────────────────────────────
  const [activeTab, setActiveTab] = useState("orders"); // "orders" | "profile"
  const [profile, setProfile] = useState(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [profileError, setProfileError] = useState("");
  const [profileSuccess, setProfileSuccess] = useState("");
  const [editForm, setEditForm] = useState({
    mobile: "",
    village: "",
    taluk: "",
    district: "",
    preferred_language: "",
  });
  const [saving, setSaving] = useState(false);

  const token = localStorage.getItem("token");

  const fetchProfile = async () => {
    if (!token) return;
    setProfileLoading(true);
    setProfileError("");
    try {
      const res = await API.get("accounts/profile/", {
        headers: { Authorization: `Token ${token}` },
      });
      setProfile(res.data);
      setEditForm({
        mobile: res.data.mobile || "",
        village: res.data.village || "",
        taluk: res.data.taluk || "",
        district: res.data.district || "",
        preferred_language: res.data.preferred_language || "",
      });
    } catch (err) {
      console.error("Failed to fetch profile:", err);
      setProfileError("Unable to load your profile.");
    } finally {
      setProfileLoading(false);
    }
  };

  const handleProfileSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setProfileError("");
    setProfileSuccess("");
    try {
      await API.patch("accounts/profile/", editForm, {
        headers: { Authorization: `Token ${token}` },
      });
      setProfileSuccess("Profile updated successfully.");
      fetchProfile();
      setTimeout(() => setProfileSuccess(""), 3000);
    } catch (err) {
      console.error("Profile save failed:", err);
      const data = err.response?.data;
      setProfileError(
        data
          ? Object.values(data).flat().join(" ")
          : "Unable to save profile. Please try again.",
      );
    } finally {
      setSaving(false);
    }
  };

  const fetchOrders = async () => {
    if (!token) {
      navigate("/login");
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await API.get("orders/customer/", {
        headers: {
          Authorization: `Token ${token}`,
        },
      });

      setOrders(response.data);
    } catch (err) {
      console.error("Fetching orders failed:", err);

      if (err.response?.status === 401) {
        localStorage.removeItem("token");
        localStorage.removeItem("role");
        localStorage.removeItem("username");
        navigate("/login");
      } else {
        setError("Unable to load your orders. Please try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  const fetchSubmittedReviews = async () => {
    if (!token) return;
    setReviewsLoading(true);
    setReviewsError("");
    try {
      const response = await API.get("reviews/my/", {
        headers: { Authorization: `Token ${token}` },
      });
      setSubmittedReviews(Array.isArray(response.data) ? response.data : []);
    } catch (requestError) {
      console.error("Fetching submitted farmer reviews failed:", requestError);
      setReviewsError("Unable to load your submitted reviews.");
    } finally {
      setReviewsLoading(false);
    }
  };

  useEffect(() => {
    fetchOrders();
    fetchProfile();
    fetchSubmittedReviews();
  }, []);

  const handleCancelOrder = async (orderId) => {
    const confirmed = window.confirm(
      `Are you sure you want to cancel Order #${orderId}?`,
    );

    if (!confirmed) return;

    const token = localStorage.getItem("token");

    setCancelLoading(orderId);
    setCancelError("");

    try {
      await API.patch(
        `orders/${orderId}/cancel/`,
        {},
        {
          headers: {
            Authorization: `Token ${token}`,
          },
        },
      );

      await fetchOrders();
    } catch (err) {
      console.error("Order cancellation failed:", err);

      setCancelError(
        err.response?.data?.detail ||
          "Unable to cancel this order. It may already have been processed.",
      );
    } finally {
      setCancelLoading(null);
    }
  };
  const handleRetryPayment = async (order) => {
    setPaymentError("");
    setPaymentSuccess("");
    setPaymentLoading(order.id);

    const token = localStorage.getItem("token");

    try {
      const paymentInit = await initiatePayment(
        order.id,
        crypto.randomUUID(),
        token,
      );

      const scriptLoaded = await loadRazorpayScript();

      if (!scriptLoaded) {
        throw new Error("Unable to load Razorpay checkout.");
      }

      const paymentInfo = paymentInit.data;
      if (!paymentInfo.key_id || !paymentInfo.razorpay_order_id) {
        throw new Error("Invalid payment details received from the server.");
      }

      const options = {
        key: paymentInfo.key,
        amount: paymentInfo.amount,
        currency: paymentInfo.currency,
        name: "Farmer's Online Granary",
        description: `Payment for Order #${order.id}`,
        order_id: paymentInfo.razorpay_order_id,

        prefill: {
          name: order.delivery_name || "",
          contact: order.delivery_mobile || "",
        },

        handler: async (paymentResponse) => {
          try {
            await verifyPayment(
              order.id,
              {
                razorpay_order_id: paymentResponse.razorpay_order_id,
                razorpay_payment_id: paymentResponse.razorpay_payment_id,
                razorpay_signature: paymentResponse.razorpay_signature,
              },
              token,
            );

            const statusResponse = await getPaymentStatus(order.id, token);

            if (statusResponse.data.payment_status === "paid") {
              setPaymentSuccess(
                `Payment for Order #${order.id} completed successfully.`,
              );
              await fetchOrders();
            } else {
              setPaymentError(
                "Payment verification is still pending. Please check your order status.",
              );
            }
          } catch (err) {
            console.error("Payment verification failed:", err);
            setPaymentError(
              err.response?.data?.detail ||
                "Payment verification failed. Please check your order status.",
            );
          } finally {
            setPaymentLoading(null);
          }
        },

        modal: {
          ondismiss: () => {
            setPaymentLoading(null);
            setPaymentError(
              "Payment window closed. Check your payment status before trying again.",
            );
          },
        },
      };

      const razorpay = new window.Razorpay(options);

      razorpay.on("payment.failed", (response) => {
        setPaymentLoading(null);
        setPaymentError(
          response.error?.description || "Payment failed. Please try again.",
        );
      });

      razorpay.open();
    } catch (err) {
      console.error("Retry payment failed:", err);
      setPaymentError(
        err.response?.data?.detail ||
          err.message ||
          "Unable to initiate payment. Please try again later.",
      );
      setPaymentLoading(null);
    }
  };

  const getStatusClass = (status) => {
    return status?.toLowerCase().replace(/_/g, "-") || "pending";
  };

  // ORDER PROGRESS TRACKER
  const renderOrderTracker = (status) => {
    const steps = ["pending", "accepted", "completed"];

    if (status === "rejected" || status === "cancelled") {
      return (
        <div className={`customer-tracker is-terminal is-${status}`}>
          <div className="customer-tracker-step is-failed">
            <span className="customer-tracker-icon">
              {status === "rejected" ? "✕" : "⊘"}
            </span>
            <span className="customer-tracker-label">
              {status === "rejected" ? "Rejected" : "Cancelled"}
            </span>
          </div>
        </div>
      );
    }

    const currentIndex = steps.indexOf(status);

    return (
      <div className="customer-tracker">
        {steps.map((step, index) => {
          const isCompleted = index <= currentIndex;
          const isCurrent = index === currentIndex;

          return (
            <div
              className={`customer-tracker-step${
                isCompleted ? " is-completed" : ""
              }${isCurrent ? " is-current" : ""}`}
              key={step}
            >
              <span className="customer-tracker-icon">
                {isCompleted ? "✓" : index + 1}
              </span>

              <span className="customer-tracker-label">
                {step.charAt(0).toUpperCase() + step.slice(1)}
              </span>
            </div>
          );
        })}
      </div>
    );
  };

  const totalOrders = orders.length;

  const pendingOrders = orders.filter(
    (order) => order.status === "pending",
  ).length;

  const acceptedOrders = orders.filter(
    (order) =>
      order.status === "accepted" || order.status === "partially_processed",
  ).length;

  const completedOrders = orders.filter(
    (order) => order.status === "completed",
  ).length;

  const cancelledOrRejectedOrders = orders.filter(
    (order) => order.status === "cancelled" || order.status === "rejected",
  ).length;

  const filteredOrders = orders.filter((order) => {
    if (statusFilter === "all") return true;
    if (statusFilter === "pending") return order.status === "pending";
    if (statusFilter === "accepted") {
      return (
        order.status === "accepted" || order.status === "partially_processed"
      );
    }
    if (statusFilter === "completed") return order.status === "completed";
    if (statusFilter === "cancelled") {
      return order.status === "cancelled" || order.status === "rejected";
    }
    return true;
  });

  const summaryCards = [
    {
      key: "all",
      label: "Total Orders",
      count: totalOrders,
      icon: "📦",
      sub: "All placed orders",
    },
    {
      key: "pending",
      label: "Pending Orders",
      count: pendingOrders,
      icon: "⏳",
      sub: "Awaiting farmer confirmation",
    },
    {
      key: "accepted",
      label: "Accepted / Processing",
      count: acceptedOrders,
      icon: "✓",
      sub: "Being prepared",
    },
    {
      key: "completed",
      label: "Completed Orders",
      count: completedOrders,
      icon: "🌱",
      sub: "Delivered & fulfilled",
    },
    {
      key: "cancelled",
      label: "Cancelled / Rejected",
      count: cancelledOrRejectedOrders,
      icon: "⊘",
      sub: "Closed orders",
    },
  ];

  return (
    <div className="customer-dashboard">
      <Navbar />

      <main className="customer-main">
        {/* DASHBOARD HEADER */}
        <section className="customer-page-header">
          <div>
            <span className="customer-eyebrow">YOUR FARM-TO-HOME JOURNEY</span>
            <h1>Customer Dashboard</h1>
            <p>
              Track your fresh produce orders, check delivery status, and stay
              connected with Karnataka farmers.
            </p>
          </div>

          <div className="customer-header-actions">
            {/* Tab switcher */}
            <div className="customer-tab-switcher">
              <button
                type="button"
                className={`customer-tab-btn${activeTab === "orders" ? " is-active" : ""}`}
                onClick={() => setActiveTab("orders")}
              >
                📦 My Orders
              </button>
              <button
                type="button"
                className={`customer-tab-btn${activeTab === "profile" ? " is-active" : ""}`}
                onClick={() => {
                  setActiveTab("profile");
                  fetchProfile();
                }}
              >
                👤 Edit Profile
              </button>
            </div>
            <Link to="/" className="customer-browse-link">
              ← Browse Marketplace
            </Link>
          </div>
        </section>

        {/* ── PROFILE EDIT PANEL ─────────────────────────── */}
        {activeTab === "profile" && (
          <section className="customer-profile-section">
            <div className="customer-orders-heading">
              <div>
                <h2>Edit My Profile</h2>
                <p className="customer-orders-subtitle">
                  Update your contact and address information. These details
                  will be used to auto-fill checkout.
                </p>
              </div>
            </div>

            {profileLoading && (
              <div className="customer-state-box">
                <span className="customer-state-icon">🌱</span>
                <p className="customer-orders-message">Loading profile...</p>
              </div>
            )}

            {profileError && (
              <p className="customer-orders-error">{profileError}</p>
            )}
            {profileSuccess && (
              <p className="customer-profile-success">{profileSuccess}</p>
            )}

            {!profileLoading && profile && (
              <div className="customer-profile-card">
                {/* Read-only info */}
                <div className="customer-profile-readonly">
                  <div className="customer-profile-row">
                    <span>Username</span>
                    <strong>{profile.username}</strong>
                  </div>
                  <div className="customer-profile-row">
                    <span>Email</span>
                    <strong>{profile.email || "—"}</strong>
                  </div>
                  <div className="customer-profile-row">
                    <span>Role</span>
                    <strong style={{ textTransform: "capitalize" }}>
                      {profile.role}
                    </strong>
                  </div>
                </div>

                {/* Editable fields */}
                <form
                  className="customer-profile-form"
                  onSubmit={handleProfileSave}
                >
                  <div className="customer-profile-grid">
                    <div className="customer-profile-field">
                      <label htmlFor="profile-mobile">Mobile Number</label>
                      <input
                        id="profile-mobile"
                        type="tel"
                        inputMode="numeric"
                        maxLength={15}
                        value={editForm.mobile}
                        onChange={(e) =>
                          setEditForm((p) => ({ ...p, mobile: e.target.value }))
                        }
                        placeholder="10-digit mobile number"
                      />
                    </div>

                    <div className="customer-profile-field">
                      <label htmlFor="profile-village">Village / Town</label>
                      <input
                        id="profile-village"
                        type="text"
                        value={editForm.village}
                        onChange={(e) =>
                          setEditForm((p) => ({
                            ...p,
                            village: e.target.value,
                          }))
                        }
                        placeholder="Your village or town"
                      />
                    </div>

                    <div className="customer-profile-field">
                      <label htmlFor="profile-taluk">Taluk</label>
                      <input
                        id="profile-taluk"
                        type="text"
                        value={editForm.taluk}
                        onChange={(e) =>
                          setEditForm((p) => ({ ...p, taluk: e.target.value }))
                        }
                        placeholder="Your taluk"
                      />
                    </div>

                    <div className="customer-profile-field">
                      <label htmlFor="profile-district">District</label>
                      <input
                        id="profile-district"
                        type="text"
                        value={editForm.district}
                        onChange={(e) =>
                          setEditForm((p) => ({
                            ...p,
                            district: e.target.value,
                          }))
                        }
                        placeholder="Your district"
                      />
                    </div>

                    <div className="customer-profile-field">
                      <label htmlFor="profile-language">
                        Preferred Language
                      </label>
                      <input
                        id="profile-language"
                        type="text"
                        value={editForm.preferred_language}
                        onChange={(e) =>
                          setEditForm((p) => ({
                            ...p,
                            preferred_language: e.target.value,
                          }))
                        }
                        placeholder="e.g. Kannada, English"
                      />
                    </div>
                  </div>

                  <button
                    type="submit"
                    className="customer-save-profile-btn"
                    disabled={saving}
                  >
                    {saving ? "Saving..." : "💾 Save Profile"}
                  </button>
                </form>
              </div>
            )}
          </section>
        )}

        {/* SUMMARY CARDS — orders tab only */}
        {activeTab === "orders" && (
          <section
            className="customer-summary"
            aria-label="Order summary statistics"
          >
            {summaryCards.map((card) => (
              <button
                key={card.key}
                type="button"
                className={`customer-summary-card customer-summary-${card.key}${
                  statusFilter === card.key ? " is-active" : ""
                }`}
                onClick={() =>
                  setStatusFilter((prev) =>
                    prev === card.key && card.key !== "all" ? "all" : card.key,
                  )
                }
              >
                <div className="customer-summary-top">
                  <span className="customer-summary-icon">{card.icon}</span>
                  <span className="customer-summary-label">{card.label}</span>
                </div>
                <strong className="customer-summary-count">{card.count}</strong>
                <span className="customer-summary-sub">{card.sub}</span>
              </button>
            ))}
          </section>
        )}

        {/* MY ORDERS SECTION — orders tab only */}
        {activeTab === "orders" && (
          <section className="customer-orders-section">
            <div className="customer-orders-heading">
              <div>
                <h2>
                  My Orders
                  {statusFilter !== "all" && (
                    <span className="customer-filter-tag">
                      {" — "}
                      {summaryCards.find((c) => c.key === statusFilter)?.label}
                    </span>
                  )}
                </h2>
                <p className="customer-orders-subtitle">
                  Review item progress, delivery details, and payment status.
                </p>
              </div>

              <button
                type="button"
                className="customer-refresh-btn"
                onClick={fetchOrders}
                disabled={loading}
              >
                {loading ? "Loading..." : "↻ Refresh"}
              </button>
            </div>

            {loading && (
              <div className="customer-state-box">
                <span className="customer-state-icon">🌱</span>
                <p className="customer-orders-message">
                  Loading your orders...
                </p>
              </div>
            )}

            {error && <p className="customer-orders-error">{error}</p>}

            {cancelError && (
              <p className="customer-orders-error">{cancelError}</p>
            )}
            {paymentError && (
              <p className="customer-orders-error">{paymentError}</p>
            )}

            {paymentSuccess && (
              <p className="customer-orders-success">{paymentSuccess}</p>
            )}

            {!loading && !error && orders.length === 0 && (
              <div className="customer-empty-orders">
                <div className="customer-empty-icon">🧺</div>
                <h3>No orders yet</h3>
                <p>
                  Explore fresh pulses, millets, and cereals directly from local
                  farmers and place your first order.
                </p>
                <Link to="/" className="customer-browse-btn">
                  Browse Marketplace
                </Link>
              </div>
            )}

            {!loading &&
              !error &&
              orders.length > 0 &&
              filteredOrders.length === 0 && (
                <div className="customer-empty-orders">
                  <div className="customer-empty-icon">📦</div>
                  <h3>No matching orders</h3>
                  <p>There are currently no orders in this category.</p>
                  <button
                    type="button"
                    className="customer-browse-btn"
                    onClick={() => setStatusFilter("all")}
                  >
                    Show All Orders
                  </button>
                </div>
              )}

            {!loading && !error && filteredOrders.length > 0 && (
              <div className="customer-orders-list">
                {filteredOrders.map((order) => {
                  const eligibleFarmers = new Map();
                  const orderItems = Array.isArray(order.items) ? order.items : [];
                  const orderIsCompleted =
                    String(order.status).trim().toLowerCase() === "completed";
                  if (orderIsCompleted) {
                    orderItems.forEach((item) => {
                      if (item.seller_profile_id == null) return;
                      const farmerId = item.seller_profile_id;
                      const farmerKey = String(farmerId);
                      if (!eligibleFarmers.has(farmerKey)) {
                        eligibleFarmers.set(farmerKey, {
                          id: farmerId,
                          name: item.farmer_name,
                        });
                      }
                    });
                  }

                  return (
                  <article className="customer-order-card" key={order.id}>
                    {/* ORDER HEADER */}
                    <div className="customer-order-top">
                      <div>
                        <h3>Order #{order.id}</h3>
                        <p className="customer-order-date">
                          Placed on{" "}
                          {new Date(order.created_at).toLocaleString()}
                        </p>
                      </div>

                      <span
                        className={`customer-order-status ${getStatusClass(
                          order.status,
                        )}`}
                      >
                        {order.status.replace(/_/g, " ")}
                      </span>
                    </div>

                    {/* ITEMS */}
                    <div className="customer-order-items">
                      {order.items.map((item) => (
                        <div className="customer-order-item" key={item.id}>
                          <div className="customer-order-item-info">
                            <div className="customer-order-item-head">
                              <h4>{item.product_name}</h4>
                              <span
                                className={`customer-item-status ${getStatusClass(
                                  item.status,
                                )}`}
                              >
                                {item.status.replace(/_/g, " ")}
                              </span>
                            </div>

                            <div className="customer-order-item-meta">
                              <span>Farmer: {item.farmer_name}</span>
                              <span>
                                Quantity: {item.quantity_unit
                                  ? formatQuantity(item.quantity, item.quantity_unit)
                                  : `${item.quantity} (legacy unit not recorded)`}
                              </span>
                              <span>
                                Price: ₹{item.unit_price}
                                {item.quantity_unit
                                  ? ` / ${item.quantity_unit}`
                                  : ""}
                              </span>
                            </div>

                            {/* TRACKING */}
                            <div className="customer-item-tracking">
                              <p className="customer-tracking-heading">
                                Order Progress
                              </p>
                              {renderOrderTracker(item.status)}
                            </div>
                          </div>

                          <div className="customer-order-item-price">
                            ₹{item.subtotal}
                          </div>
                        </div>
                      ))}
                    </div>

                    {/* DELIVERY & PAYMENT DETAILS */}
                    <div className="customer-order-meta-grid">
                      <div className="customer-delivery-details">
                        <h4>📦 Delivery Details</h4>

                        <div className="customer-info-grid">
                          <div>
                            <span>Recipient</span>
                            <strong>
                              {order.delivery_name || "Not provided"}
                            </strong>
                          </div>

                          <div>
                            <span>Mobile Number</span>
                            <strong>
                              {order.delivery_mobile || "Not provided"}
                            </strong>
                          </div>

                          <div className="customer-delivery-address">
                            <span>Delivery Address</span>
                            <strong>
                              {[
                                order.address_line,
                                order.village,
                                order.taluk,
                                order.district,
                                order.state,
                                order.pincode,
                              ]
                                .filter(Boolean)
                                .join(", ") || "Address not provided"}
                            </strong>
                          </div>
                        </div>
                      </div>

                      <div className="customer-payment-details">
                        <h4>💳 Payment Details</h4>

                        <div className="customer-info-grid">
                          <div>
                            <span>Payment Method</span>
                            <strong>
                              {order.payment_method
                                ? order.payment_method
                                    .replace(/_/g, " ")
                                    .toUpperCase()
                                : "Not specified"}
                            </strong>
                          </div>

                          <div>
                            <span>Payment Status</span>
                            <strong
                              className={`customer-payment-status ${getStatusClass(
                                order.payment_status,
                              )}`}
                            >
                              {order.payment_status
                                ? order.payment_status.replace(/_/g, " ")
                                : "Not specified"}
                            </strong>
                          </div>

                          <div>
                            <span>Delivery Charge</span>
                            <strong>₹{order.delivery_charge ?? 0}</strong>
                          </div>
                        </div>
                      </div>
                    </div>

                    {/* FOOTER: TOTAL + CANCEL */}
                    <div className="customer-order-footer">
                      <div className="customer-order-total">
                        <span>Total Amount</span>
                        <strong>₹{order.total_amount}</strong>
                      </div>

                      {order.status === "pending" && (
                        <button
                          type="button"
                          className="customer-cancel-order-btn"
                          onClick={() => handleCancelOrder(order.id)}
                          disabled={cancelLoading === order.id}
                        >
                          {cancelLoading === order.id
                            ? "Cancelling..."
                            : "Cancel Order"}
                        </button>
                      )}
                      {order.payment_method === "upi" &&
                        ["pending", "failed"].includes(order.payment_status) &&
                        ["pending", "accepted"].includes(order.status) && (
                          <button
                            type="button"
                            className="customer-cancel-order-btn"
                            onClick={() => handleRetryPayment(order)}
                            disabled={paymentLoading === order.id}
                          >
                            {paymentLoading === order.id
                              ? "Processing..."
                              : "Retry Payment"}
                          </button>
                        )}
                    </div>
                    {orderIsCompleted && (
                        <section className="customer-farmer-review-section">
                          <div>
                            <h4>Rate Your Farmer</h4>
                            <p>
                              Review the farmers who supplied completed items in
                              this order.
                            </p>
                          </div>
                          {reviewsLoading && (
                            <p className="customer-review-state" role="status">
                              Checking submitted reviews…
                            </p>
                          )}
                          {!reviewsLoading && reviewsError && (
                            <div className="customer-review-error" role="alert">
                              <p>{reviewsError}</p>
                              <button
                                type="button"
                                onClick={fetchSubmittedReviews}
                              >
                                Retry
                              </button>
                            </div>
                          )}
                          {!reviewsLoading &&
                            !reviewsError &&
                            Array.from(eligibleFarmers.values()).map((farmer) => {
                              const submittedReview = submittedReviews.find(
                                (review) =>
                                  String(review.order_id) === String(order.id) &&
                                  String(review.farmer_id) === farmer.id,
                              );
                              return submittedReview ? (
                                <p
                                  className="customer-review-submitted"
                                  key={farmer.id}
                                  role="status"
                                >
                                  ✓ Review submitted for {farmer.name}
                                </p>
                              ) : (
                                <FarmerReviewForm
                                  key={farmer.id}
                                  orderId={order.id}
                                  farmerId={farmer.id}
                                  farmerName={farmer.name}
                                  onSubmitted={(review) =>
                                    setSubmittedReviews((current) => [
                                      review,
                                      ...current,
                                    ])
                                  }
                                />
                              );
                            })}
                          {!reviewsLoading &&
                            !reviewsError &&
                            eligibleFarmers.size === 0 && (
                              <p className="customer-review-state" role="status">
                                {orderItems.length === 0
                                  ? "This completed order has no recorded items, so a farmer cannot be identified for a review."
                                  : "The order items do not include a farmer profile ID, so a review cannot be created."}
                                {" "}Contact support if this seems incorrect.
                              </p>
                            )}
                        </section>
                    )}
                  </article>
                  );
                })}
              </div>
            )}
          </section>
        )}
      </main>
    </div>
  );
}

export default CustomerDashboard;
