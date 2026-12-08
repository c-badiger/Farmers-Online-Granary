import { useState, useEffect } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import API from "../api";
import Navbar from "../components/Navbar";
import {
  formatQuantity,
  isQuantityValid,
  minimumQuantity,
  minimumQuantityMessage,
} from "../utils/quantity";
import "./Checkout.css";
import {
  initiatePayment,
  verifyPayment,
  getPaymentStatus,
} from "../paymentService";

function readInitialCart() {
  try {
    const parsed = JSON.parse(localStorage.getItem("cart") || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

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

function Checkout() {
  const navigate = useNavigate();
  const location = useLocation();

  const [cart, setCart] = useState(readInitialCart);

  const [address, setAddress] = useState({
    delivery_name: "",
    delivery_mobile: "",
    address_line: "",
    village: "",
    taluk: "",
    district: "",
    state: "Karnataka",
    pincode: "",
  });

  const [paymentMethod, setPaymentMethod] = useState("cod");
  const [loading, setLoading] = useState(false);
  const [profileLoading, setProfileLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState(null);

  const token = localStorage.getItem("token");

  // Auth guard: redirect unauthenticated users to login
  useEffect(() => {
    if (!token) {
      navigate("/login", { state: { from: location.pathname }, replace: true });
    }
  }, [token, navigate, location.pathname]);

  // Auto-fill delivery fields from saved profile (only for empty fields)
  useEffect(() => {
    if (!token) return;

    setProfileLoading(true);
    API.get("accounts/profile/", {
      headers: { Authorization: `Token ${token}` },
    })
      .then((res) => {
        const p = res.data;
        setAddress((prev) => ({
          delivery_name:
            prev.delivery_name || p.user?.first_name || prev.delivery_name,
          delivery_mobile:
            prev.delivery_mobile || p.mobile || prev.delivery_mobile,
          address_line: prev.address_line || prev.address_line,
          village: prev.village || p.village || prev.village,
          taluk: prev.taluk || p.taluk || prev.taluk,
          district: prev.district || p.district || prev.district,
          state: prev.state || "Karnataka",
          pincode: prev.pincode || prev.pincode,
        }));
      })
      .catch((err) => {
        // Profile fetch failure is non-critical — fields remain empty
        console.warn("Could not auto-fill profile:", err);
      })
      .finally(() => setProfileLoading(false));
  }, [token]);

  const quantitySummary = cart
    .map((item) => `${item.name}: ${formatQuantity(item.quantity, item.unit)}`)
    .join(", ");

  const total = cart.reduce(
    (sum, item) => sum + Number(item.price) * Number(item.quantity),
    0,
  );

  const handleAddressChange = (e) => {
    const { name, value } = e.target;

    setAddress((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  const handlePlaceOrder = async (e) => {
    e.preventDefault();

    if (!token) {
      navigate("/login");
      return;
    }

    if (cart.length === 0) {
      setError("Your cart is empty.");
      return;
    }

    const invalidItem = cart.find(
      (item) => !isQuantityValid(item.quantity, item.unit, item.stock),
    );
    if (invalidItem) {
      setError(
        `${invalidItem.name}: ${
          Number(invalidItem.quantity) < minimumQuantity(invalidItem.unit)
            ? minimumQuantityMessage(invalidItem.unit) ||
              "Enter a valid quantity."
            : "Quantity exceeds available stock."
        }`,
      );
      return;
    }

    setError("");

    const requiredFields = [
      ["delivery_name", "Full Name"],
      ["address_line", "House / Street / Address"],
      ["village", "Village / Town"],
      ["taluk", "Taluk"],
      ["district", "District"],
      ["state", "State"],
    ];

    for (const [field, label] of requiredFields) {
      if (!String(address[field] || "").trim()) {
        setError(`Please enter ${label}.`);
        return;
      }
    }

    if (!/^\d{10}$/.test(address.delivery_mobile)) {
      setError("Enter a valid 10-digit mobile number.");
      return;
    }

    if (!/^\d{6}$/.test(address.pincode)) {
      setError("Enter a valid 6-digit PIN code.");
      return;
    }

    setLoading(true);

    const payload = {
      ...address,
      payment_method: paymentMethod,
      items: cart.map((item) => ({
        product: item.product,
        quantity: item.quantity,
        unit: item.unit,
      })),
    };

    try {
      // Step 1: Create the order
      const checkoutKey = crypto.randomUUID();

      const response = await API.post("orders/create/", payload, {
        headers: {
          Authorization: `Token ${token}`,
          "Idempotency-Key": checkoutKey,
        },
      });

      const order = response.data;

      // Step 2: COD - finish normally
      if (paymentMethod === "cod") {
        localStorage.removeItem("cart");
        window.dispatchEvent(new Event("cartUpdated"));
        setCart([]);
        setSuccess(order);
        return;
      }

      // Step 3: Initiate Razorpay payment
      const paymentInit = await initiatePayment(
        order.id,
        crypto.randomUUID(),
        token,
      );

      const paymentInfo = paymentInit.data;

      // Step 4: Load Razorpay checkout script
      const scriptLoaded = await loadRazorpayScript();

      if (!scriptLoaded) {
        throw new Error("Unable to load Razorpay. Please try again.");
      }

      // Step 5: Open Razorpay checkout
      const razorpayOptions = {
        key: paymentInfo.key_id,
        amount: paymentInfo.amount,
        currency: paymentInfo.currency,
        order_id: paymentInfo.razorpay_order_id,
        name: "Farmer's Online Granary",
        description: "Farmer marketplace order",
        prefill: {
          name: address.delivery_name,
          contact: address.delivery_mobile,
        },

        handler: async function (paymentResponse) {
          try {
            // Step 6: Verify payment on our backend
            await verifyPayment(
              order.id,
              {
                razorpay_order_id: paymentResponse.razorpay_order_id,
                razorpay_payment_id: paymentResponse.razorpay_payment_id,
                razorpay_signature: paymentResponse.razorpay_signature,
              },
              token,
            );

            // Step 7: Check backend payment status
            const statusResponse = await getPaymentStatus(order.id, token);            const paymentStatus = statusResponse.data.payment_status;

            if (paymentStatus === "paid") {
              localStorage.removeItem("cart");
              window.dispatchEvent(new Event("cartUpdated"));
              setCart([]);
              setSuccess({
                ...order,
                payment_method: "upi",
                payment_status: "paid",
              });
            } else {
              setError(
                "Payment verification is still pending. Please check your order status before trying again.",
              );
            }
          } catch (verifyError) {
            console.error("Payment verification failed:", verifyError);
            setError(
              "Payment was submitted, but verification is pending. Please check your order status.",
            );
          }
        },

        modal: {
          ondismiss: function () {
            setError(
              "Payment window closed. Your order may still be pending payment.",
            );
          },
        },
      };

      const razorpay = new window.Razorpay(razorpayOptions);

      razorpay.on("payment.failed", function (failure) {
        console.error("Razorpay payment failed:", failure);
        setError(
          failure.error?.description || "Payment failed. Please try again.",
        );
      });

      razorpay.open();
    } catch (err) {
      console.error("Order placement failed:", err);

      const data = err.response?.data;

      if (data && typeof data === "object") {
        const messages = Object.entries(data)
          .map(([field, value]) => {
            const label =
              field === "detail" || field === "non_field_errors"
                ? ""
                : `${field.replaceAll("_", " ")}: `;

            const message = Array.isArray(value)
              ? value.join(", ")
              : typeof value === "object"
                ? JSON.stringify(value)
                : value;

            return `${label}${message}`;
          })
          .join("\n");

        setError(messages || "Unable to place your order.");
      } else {
        setError(
          err.message ||
            data ||
            "Unable to place your order. Please try again.",
        );
      }
    } finally {
      setLoading(false);
    }
  };

  if (success) {
    return (
      <div className="checkout-page">
        <Navbar />
        <main className="checkout-container">
          <div className="checkout-success">
            <div className="checkout-success-icon">✓</div>

            <span className="checkout-eyebrow">ORDER CONFIRMED</span>
            <h1>Order Placed Successfully!</h1>

            <p className="checkout-success-subtitle">
              Your order has been sent directly to the farmer for confirmation.
            </p>

            <div className="checkout-success-info">
              <div className="checkout-success-row">
                <span>Order ID</span>
                <strong>#{success.id}</strong>
              </div>

              <div className="checkout-success-row">
                <span>Total Amount</span>
                <strong>₹{success.total_amount}</strong>
              </div>

              <div className="checkout-success-row">
                <span>Payment Method</span>
                <strong>
                  {success.payment_method === "upi"
                    ? "UPI / Online Payment"
                    : "Cash on Delivery"}
                </strong>
              </div>

              <div className="checkout-success-row">
                <span>Payment Status</span>
                <strong>
                  {success.payment_status === "paid"
                    ? "Paid"
                    : success.payment_method === "cod"
                      ? "Pay on Delivery"
                      : success.payment_status || "Pending"}
                </strong>
              </div>

              <div className="checkout-success-row">
                <span>Order Status</span>
                <strong className="checkout-status-text">
                  {success.status}
                </strong>
              </div>

              <div className="checkout-success-address">
                <span>Delivery Address</span>
                <strong>
                  {success.address_line}, {success.village}, {success.taluk},{" "}
                  {success.district}, {success.state} - {success.pincode}
                </strong>
              </div>
            </div>

            <div className="checkout-success-actions">
              <button
                type="button"
                className="checkout-primary-btn"
                onClick={() => navigate("/customer/dashboard")}
              >
                View My Orders
              </button>

              <Link to="/" className="checkout-secondary-link">
                Continue Shopping
              </Link>
            </div>
          </div>
        </main>
      </div>
    );
  }

  return (
    <div className="checkout-page">
      <Navbar />

      <main className="checkout-container">
        <div className="checkout-header-row">
          <div>
            <span className="checkout-eyebrow">SECURE FARM-DIRECT ORDER</span>
            <h1 className="checkout-title">Checkout</h1>
            <p className="checkout-subtitle">
              {profileLoading
                ? "Loading your saved profile…"
                : "Complete your delivery details and confirm your order."}
            </p>
          </div>

          <Link to="/cart" className="checkout-back-link">
            ← Back to Cart
          </Link>
        </div>

        {cart.length === 0 ? (
          <div className="checkout-empty">
            <div className="checkout-empty-icon">🛒</div>
            <h2>Your cart is empty</h2>
            <p>Add fresh pulses, millets, or cereals before checking out.</p>
            <Link to="/" className="checkout-empty-btn">
              Browse Products
            </Link>
          </div>
        ) : (
          <form onSubmit={handlePlaceOrder}>
            <div className="checkout-layout">
              {/* LEFT COLUMN */}
              <section className="checkout-products">
                {/* Delivery Address */}
                <div className="checkout-section">
                  <div className="checkout-section-head">
                    <h2>Delivery Address</h2>
                    <p className="checkout-section-description">
                      Enter where you want your farm products delivered.
                    </p>
                  </div>

                  <div className="checkout-address-grid">
                    <div className="checkout-field">
                      <label htmlFor="delivery_name">
                        Full Name <span className="checkout-required">*</span>
                      </label>
                      <input
                        id="delivery_name"
                        name="delivery_name"
                        value={address.delivery_name}
                        onChange={handleAddressChange}
                        placeholder="Recipient full name"
                        required
                      />
                    </div>

                    <div className="checkout-field">
                      <label htmlFor="delivery_mobile">
                        Mobile Number{" "}
                        <span className="checkout-required">*</span>
                      </label>
                      <input
                        id="delivery_mobile"
                        name="delivery_mobile"
                        type="tel"
                        inputMode="numeric"
                        maxLength={10}
                        value={address.delivery_mobile}
                        onChange={handleAddressChange}
                        placeholder="10-digit mobile number"
                        required
                      />
                    </div>

                    <div className="checkout-field checkout-full-width">
                      <label htmlFor="address_line">
                        House / Street / Address{" "}
                        <span className="checkout-required">*</span>
                      </label>
                      <input
                        id="address_line"
                        name="address_line"
                        value={address.address_line}
                        onChange={handleAddressChange}
                        placeholder="House number, street, locality"
                        required
                      />
                    </div>

                    <div className="checkout-field">
                      <label htmlFor="village">
                        Village / Town{" "}
                        <span className="checkout-required">*</span>
                      </label>
                      <input
                        id="village"
                        name="village"
                        value={address.village}
                        onChange={handleAddressChange}
                        placeholder="Enter village or town"
                        required
                      />
                    </div>

                    <div className="checkout-field">
                      <label htmlFor="taluk">
                        Taluk <span className="checkout-required">*</span>
                      </label>
                      <input
                        id="taluk"
                        name="taluk"
                        value={address.taluk}
                        onChange={handleAddressChange}
                        placeholder="Enter taluk"
                        required
                      />
                    </div>

                    <div className="checkout-field">
                      <label htmlFor="district">
                        District <span className="checkout-required">*</span>
                      </label>
                      <input
                        id="district"
                        name="district"
                        value={address.district}
                        onChange={handleAddressChange}
                        placeholder="Enter district"
                        required
                      />
                    </div>

                    <div className="checkout-field">
                      <label htmlFor="state">
                        State <span className="checkout-required">*</span>
                      </label>
                      <input
                        id="state"
                        name="state"
                        value={address.state}
                        onChange={handleAddressChange}
                        placeholder="Enter state"
                        required
                      />
                    </div>

                    <div className="checkout-field">
                      <label htmlFor="pincode">
                        PIN Code <span className="checkout-required">*</span>
                      </label>
                      <input
                        id="pincode"
                        name="pincode"
                        inputMode="numeric"
                        maxLength={6}
                        value={address.pincode}
                        onChange={handleAddressChange}
                        placeholder="6-digit PIN code"
                        required
                      />
                    </div>
                  </div>
                </div>

                {/* Payment Method */}
                <div className="checkout-section">
                  <div className="checkout-section-head">
                    <h2>Payment Method</h2>
                    <p className="checkout-section-description">
                      Choose how you would like to pay for your order.
                    </p>
                  </div>

                  <label className="checkout-payment-option">
                    <input
                      type="radio"
                      name="paymentMethod"
                      value="cod"
                      checked={paymentMethod === "cod"}
                      onChange={() => setPaymentMethod("cod")}
                    />

                    <div>
                      <strong>Cash on Delivery (COD)</strong>
                      <p>Pay in cash when your farm produce is delivered.</p>
                    </div>
                  </label>

                  <label className="checkout-payment-option">
                    <input
                      type="radio"
                      name="paymentMethod"
                      value="upi"
                      checked={paymentMethod === "upi"}
                      onChange={(e) => setPaymentMethod(e.target.value)}
                    />

                    <div>
                      <strong>UPI / Online Payment</strong>
                      <p>Pay securely online using Razorpay.</p>
                    </div>
                  </label>
                </div>

                {/* Products */}
                <div className="checkout-section">
                  <div className="checkout-section-head">
                    <h2>Order Items ({cart.length})</h2>
                    <p className="checkout-section-description">
                      Review the items included in this order.
                    </p>
                  </div>

                  <div className="checkout-items-list">
                    {cart.map((item) => {
                      const imageUrl = item.image
                        ? item.image.startsWith("http")
                          ? item.image
                          : `http://127.0.0.1:8000${item.image}`
                        : null;

                      return (
                        <div className="checkout-item" key={item.product}>
                          {imageUrl ? (
                            <img
                              src={imageUrl}
                              alt={item.name}
                              className="checkout-item-image"
                            />
                          ) : (
                            <div className="checkout-item-placeholder">🌾</div>
                          )}

                          <div className="checkout-item-details">
                            <h3>{item.name}</h3>
                            <p>
                              ₹{Number(item.price).toFixed(2)} / {item.unit}
                            </p>
                            <p>
                              Quantity: {formatQuantity(item.quantity, item.unit)}
                            </p>
                          </div>

                          <div className="checkout-item-subtotal">
                            ₹
                            {(
                              Number(item.price) * Number(item.quantity)
                            ).toFixed(2)}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              </section>

              {/* RIGHT COLUMN — SUMMARY */}
              <aside className="checkout-summary">
                <h2>Order Summary</h2>

                <div className="checkout-summary-items">
                  {cart.map((item) => (
                    <div className="checkout-summary-item" key={item.product}>
                      <div className="checkout-summary-item-info">
                        <strong>{item.name}</strong>
                        <span>
                          {formatQuantity(item.quantity, item.unit)} at ₹
                          {Number(item.price).toFixed(2)} / {item.unit}
                        </span>
                      </div>
                      <span className="checkout-summary-item-total">
                        ₹
                        {(Number(item.price) * Number(item.quantity)).toFixed(
                          2,
                        )}
                      </span>
                    </div>
                  ))}
                </div>

                <div className="checkout-summary-row">
                  <span>Products</span>
                  <span>{cart.length}</span>
                </div>

                <div className="checkout-summary-row">
                  <span>Quantities by product</span>
                  <span>{quantitySummary}</span>
                </div>

                <div className="checkout-summary-row">
                  <span>Subtotal</span>
                  <span>₹{total.toFixed(2)}</span>
                </div>

                <div className="checkout-summary-row">
                  <span>Delivery</span>
                  <span>₹0.00</span>
                </div>

                <div className="checkout-summary-total">
                  <span>Total</span>
                  <strong>₹{total.toFixed(2)}</strong>
                </div>

                {error && <div className="checkout-error">{error}</div>}

                <button
                  type="submit"
                  className="checkout-primary-btn"
                  disabled={loading}
                >
                  {loading ? "Placing Order..." : "Place Order"}
                </button>

                <p className="checkout-note">
                  Your order will be sent directly to the farmer.
                </p>
              </aside>
            </div>
          </form>
        )}
      </main>
    </div>
  );
}

export default Checkout;
