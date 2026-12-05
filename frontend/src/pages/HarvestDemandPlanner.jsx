
import { useEffect, useState } from "react";
import Navbar from "../components/Navbar";
import API from "../api";
import {
  initiateHarvestBookingPayment,
  verifyHarvestBookingPayment,
  getHarvestBookingPaymentStatus,
} from "../paymentService";
import "./HarvestDemandPlanner.css";

const initialForm = {
  crop_name: "",
  expected_harvest_date: "",
  expected_quantity: "",
  price_per_unit: "",
  unit: "kg",
  status: "planned",
  notes: "",
};

const DELIVERY_STEPS = [
  { value: "order_placed", label: "Order Placed" },
  { value: "processing", label: "Processing" },
  { value: "ready_for_dispatch", label: "Ready for Dispatch" },
  { value: "shipped", label: "Shipped" },
  { value: "out_for_delivery", label: "Out for Delivery" },
  { value: "delivered", label: "Delivered" },
];

const formatStatus = (status) => {
  if (!status) return "Not available";

  return status
    .replaceAll("_", " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
};

const getNextDeliveryStatus = (currentStatus) => {
  const currentIndex = DELIVERY_STEPS.findIndex(
    (step) => step.value === currentStatus
  );

  if (
    currentIndex < 0 ||
    currentIndex >= DELIVERY_STEPS.length - 1
  ) {
    return null;
  }

  return DELIVERY_STEPS[currentIndex + 1];
};

const getErrorMessage = (err, fallback) => {
  const data = err.response?.data;

  if (data?.detail) return data.detail;

  if (typeof data === "object" && data !== null) {
    return Object.entries(data)
      .map(([field, errors]) => {
        const message = Array.isArray(errors)
          ? errors.join(", ")
          : String(errors);

        return `${field}: ${message}`;
      })
      .join(" | ");
  }

  return fallback;
};

// Load Razorpay checkout script
const loadRazorpayScript = () => {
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
};

function HarvestDemandPlanner() {
  const [plans, setPlans] = useState([]);

  const [customerPlans, setCustomerPlans] = useState([]);
  const [customerLoading, setCustomerLoading] = useState(true);
  const [customerError, setCustomerError] = useState("");

  // Customer booking states
  const [customerBookings, setCustomerBookings] = useState([]);
  const [bookingQuantities, setBookingQuantities] = useState({});
  const [deliveryAddresses, setDeliveryAddresses] = useState({});
  const [bookingLoading, setBookingLoading] = useState(false);
  const [bookingError, setBookingError] = useState("");
  const [bookingMessage, setBookingMessage] = useState("");

  // Harvest booking payment states
  const [bookingPaymentStatuses, setBookingPaymentStatuses] = useState({});
  const [paymentLoadingId, setPaymentLoadingId] = useState(null);
  const [paymentError, setPaymentError] = useState("");
  const [paymentMessage, setPaymentMessage] = useState("");

  // Farmer booking states
  const [farmerBookings, setFarmerBookings] = useState([]);
  const [farmerBookingLoading, setFarmerBookingLoading] = useState(true);
  const [farmerBookingError, setFarmerBookingError] = useState("");
  const [farmerBookingMessage, setFarmerBookingMessage] = useState("");
  const [deliveryUpdatingId, setDeliveryUpdatingId] = useState(null);

  const [predictions, setPredictions] = useState([]);
  const [demandLoading, setDemandLoading] = useState(true);
  const [demandError, setDemandError] = useState("");

  const [form, setForm] = useState(initialForm);
  const [editingId, setEditingId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const token = localStorage.getItem("token");
  const role = localStorage.getItem("role");
  const isCustomer = role === "customer";

  const authHeaders = {
    Authorization: `Token ${token}`,
  };

  // Fetch payment status for an accepted booking
  const refreshBookingPaymentStatus = async (bookingId) => {
    try {
      const response = await getHarvestBookingPaymentStatus(
        bookingId,
        token
      );

      setBookingPaymentStatuses((previous) => ({
        ...previous,
        [bookingId]: response.data,
      }));

      return response.data;
    } catch (err) {
      console.error(
        `Fetching payment status for booking ${bookingId} failed:`,
        err
      );

      return null;
    }
  };

  // Fetch farmer's own harvest plans
  const fetchPlans = async () => {
    if (!token) {
      setError("Please log in to access your harvest plans.");
      setLoading(false);
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await API.get("harvest-planner/", {
        headers: authHeaders,
      });

      const data = response.data;

      setPlans(Array.isArray(data) ? data : data.results || []);
    } catch (err) {
      console.error("Fetching harvest plans failed:", err);

      setError(
        err.response?.status === 403
          ? "Only farmer accounts can manage harvest plans."
          : "Unable to load harvest plans. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  // Fetch all farmers' harvest plans for customers
  const fetchCustomerPlans = async () => {
    if (!token) {
      setCustomerError("Please log in to view harvest plans.");
      setCustomerLoading(false);
      return;
    }

    setCustomerLoading(true);
    setCustomerError("");

    try {
      const response = await API.get(
        "harvest-planner/customer/",
        { headers: authHeaders }
      );

      const data = response.data;

      setCustomerPlans(Array.isArray(data) ? data : data.results || []);
    } catch (err) {
      console.error("Fetching customer harvest plans failed:", err);

      setCustomerError(
        "Unable to load farmers' harvest plans. Please try again."
      );
    } finally {
      setCustomerLoading(false);
    }
  };

  // Fetch customer's advance bookings and payment statuses
  const fetchCustomerBookings = async () => {
    try {
      const response = await API.get(
        "harvest-planner/bookings/",
        { headers: authHeaders }
      );

      const data = response.data;
      const bookings = Array.isArray(data) ? data : data.results || [];

      setCustomerBookings(bookings);

      const acceptedBookings = bookings.filter(
        (booking) => booking.status === "accepted"
      );

      await Promise.all(
        acceptedBookings.map((booking) =>
          refreshBookingPaymentStatus(booking.id)
        )
      );
    } catch (err) {
      console.error("Fetching customer bookings failed:", err);
      setBookingError("Unable to load your advance bookings.");
    }
  };

  // Customer submits an advance booking
  const handleBooking = async (planId) => {
    const quantity = bookingQuantities[planId];
    const deliveryAddress = (
      deliveryAddresses[planId] || ""
    ).trim();

    if (!quantity || Number(quantity) <= 0) {
      setBookingError("Please enter a valid booking quantity.");
      setBookingMessage("");
      return;
    }

    if (!deliveryAddress) {
      setBookingError("Please enter your complete delivery address.");
      setBookingMessage("");
      return;
    }

    setBookingLoading(true);
    setBookingError("");
    setBookingMessage("");

    try {
      await API.post(
        "harvest-planner/bookings/",
        {
          harvest_plan: planId,
          quantity,
          delivery_address: deliveryAddress,
        },
        { headers: authHeaders }
      );

      setBookingMessage(
        "Advance booking request submitted successfully."
      );

      setBookingQuantities((previous) => ({
        ...previous,
        [planId]: "",
      }));

      setDeliveryAddresses((previous) => ({
        ...previous,
        [planId]: "",
      }));

      await fetchCustomerBookings();
    } catch (err) {
      console.error("Creating advance booking failed:", err);

      setBookingError(
        getErrorMessage(err, "Unable to submit your booking.")
      );
    } finally {
      setBookingLoading(false);
    }
  };

  // Customer cancels a pending booking
  const handleCancelBooking = async (bookingId) => {
    const confirmed = window.confirm(
      "Are you sure you want to cancel this booking?"
    );

    if (!confirmed) return;

    setBookingError("");
    setBookingMessage("");

    try {
      await API.patch(
        `harvest-planner/bookings/${bookingId}/cancel/`,
        {},
        { headers: authHeaders }
      );

      setBookingMessage("Booking cancelled successfully.");
      await fetchCustomerBookings();
    } catch (err) {
      console.error("Cancelling booking failed:", err);

      setBookingError(
        err.response?.data?.detail ||
        "Unable to cancel this booking."
      );
    }
  };

  // Customer pays for an accepted harvest booking
  const handleHarvestBookingPayment = async (booking) => {
    if (booking.status !== "accepted") {
      setPaymentError("Only accepted bookings can be paid.");
      return;
    }

    setPaymentLoadingId(booking.id);
    setPaymentError("");
    setPaymentMessage("");

    try {
      const currentStatus = await refreshBookingPaymentStatus(
        booking.id
      );

      if (!currentStatus) {
        setPaymentError(
          "Unable to check payment status. Please try again."
        );
        return;
      }

      if (currentStatus.paid) {
        setPaymentMessage("This booking has already been paid.");
        await fetchCustomerBookings();
        return;
      }

      if (currentStatus.payment_status === "refunded") {
        setPaymentMessage(
          "This booking has already been refunded. Contact support if you need assistance."
        );
        return;
      }

      const scriptLoaded = await loadRazorpayScript();

      if (!scriptLoaded) {
        setPaymentError(
          "Unable to load Razorpay. Please check your internet connection."
        );
        return;
      }

      const idempotencyKey =
        window.crypto?.randomUUID?.() ||
        `harvest-${booking.id}-${Date.now()}-${Math.random()
          .toString(36)
          .slice(2)}`;

      const initiateResponse = await initiateHarvestBookingPayment(
        booking.id,
        idempotencyKey,
        token
      );

      const paymentData = initiateResponse.data;

      const options = {
        key: paymentData.key_id,
        amount: paymentData.amount,
        currency: paymentData.currency,
        name: "Farmers Online Granary",
        description: `Advance harvest booking - ${booking.crop_name}`,
        order_id: paymentData.razorpay_order_id,

        handler: async (razorpayResponse) => {
          setPaymentError("");
          setPaymentMessage("Verifying your payment...");

          try {
            await verifyHarvestBookingPayment(
              booking.id,
              {
                razorpay_order_id:
                  razorpayResponse.razorpay_order_id,
                razorpay_payment_id:
                  razorpayResponse.razorpay_payment_id,
                razorpay_signature:
                  razorpayResponse.razorpay_signature,
              },
              token
            );

            const statusResponse =
              await getHarvestBookingPaymentStatus(
                booking.id,
                token
              );

            setBookingPaymentStatuses((previous) => ({
              ...previous,
              [booking.id]: statusResponse.data,
            }));

            if (statusResponse.data.paid) {
              setPaymentMessage(
                "Payment successful! Your advance booking is paid."
              );
            } else {
              setPaymentMessage(
                "Payment verification is pending. Please check the payment status again."
              );
            }

            await fetchCustomerBookings();
          } catch (err) {
            console.error(
              "Harvest booking payment verification failed:",
              err
            );

            setPaymentError(
              err.response?.data?.detail ||
              "Payment verification could not be completed. Please check the payment status before trying again."
            );

            await refreshBookingPaymentStatus(booking.id);
          }
        },

        modal: {
          ondismiss: async () => {
            setPaymentMessage(
              "Checkout closed. Checking your payment status..."
            );

            await refreshBookingPaymentStatus(booking.id);
            await fetchCustomerBookings();
          },
        },

        theme: {
          color: "#228B22",
        },
      };

      const razorpay = new window.Razorpay(options);

      razorpay.on("payment.failed", async (response) => {
        console.error(
          "Razorpay harvest booking payment failed:",
          response.error
        );

        setPaymentError(
          response.error?.description ||
          "Payment failed. Please try again."
        );

        await refreshBookingPaymentStatus(booking.id);
      });

      razorpay.open();
    } catch (err) {
      console.error(
        "Initiating harvest booking payment failed:",
        err
      );

      setPaymentError(
        err.response?.data?.detail ||
        "Unable to start payment. Please try again."
      );
    } finally {
      setPaymentLoadingId(null);
    }
  };

  // Fetch farmer's booking requests
  const fetchFarmerBookings = async () => {
    setFarmerBookingLoading(true);
    setFarmerBookingError("");

    try {
      const response = await API.get(
        "harvest-planner/farmer-bookings/",
        { headers: authHeaders }
      );

      const data = response.data;

      setFarmerBookings(
        Array.isArray(data) ? data : data.results || []
      );
    } catch (err) {
      console.error("Fetching farmer bookings failed:", err);

      setFarmerBookingError(
        "Unable to load advance booking requests."
      );
    } finally {
      setFarmerBookingLoading(false);
    }
  };

  // Farmer accepts or rejects a booking
  const handleBookingDecision = async (bookingId, status) => {
    setFarmerBookingError("");
    setFarmerBookingMessage("");

    try {
      await API.patch(
        `harvest-planner/farmer-bookings/${bookingId}/`,
        { status },
        { headers: authHeaders }
      );

      setFarmerBookingMessage(
        status === "accepted"
          ? "Booking accepted successfully."
          : "Booking rejected successfully."
      );

      await fetchFarmerBookings();
    } catch (err) {
      console.error("Updating booking status failed:", err);

      setFarmerBookingError(
        getErrorMessage(err, "Unable to update booking status.")
      );
    }
  };

  // Farmer updates the delivery status of a paid booking
  const handleDeliveryStatusUpdate = async (
    bookingId,
    deliveryStatus
  ) => {
    const confirmed = window.confirm(
      `Update delivery status to "${formatStatus(deliveryStatus)}"?`
    );

    if (!confirmed) return;

    setDeliveryUpdatingId(bookingId);
    setFarmerBookingError("");
    setFarmerBookingMessage("");

    try {
      await API.patch(
        `harvest-planner/farmer-bookings/${bookingId}/delivery-status/`,
        { delivery_status: deliveryStatus },
        { headers: authHeaders }
      );

      setFarmerBookingMessage(
        `Delivery status updated to ${formatStatus(deliveryStatus)}.`
      );

      await fetchFarmerBookings();
    } catch (err) {
      console.error("Updating delivery status failed:", err);

      setFarmerBookingError(
        getErrorMessage(err, "Unable to update delivery status.")
      );
    } finally {
      setDeliveryUpdatingId(null);
    }
  };

  // Fetch farmer demand predictions
  const fetchDemandPredictions = async () => {
    if (!token) {
      setDemandError("Please log in to view demand predictions.");
      setDemandLoading(false);
      return;
    }

    setDemandLoading(true);
    setDemandError("");

    try {
      const response = await API.get(
        "harvest-planner/demand-predictions/",
        { headers: authHeaders }
      );

      setPredictions(response.data.predictions || []);
    } catch (err) {
      console.error("Fetching demand predictions failed:", err);

      setDemandError(
        "Unable to load demand predictions. Please try again."
      );
    } finally {
      setDemandLoading(false);
    }
  };

  // Load data according to logged-in user's role
  useEffect(() => {
    if (isCustomer) {
      fetchCustomerPlans();
      fetchCustomerBookings();
    } else {
      fetchPlans();
      fetchDemandPredictions();
      fetchFarmerBookings();
    }
  }, []);

  const handleChange = (e) => {
    const { name, value } = e.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  };

  const resetForm = () => {
    setForm(initialForm);
    setEditingId(null);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    setSaving(true);
    setError("");
    setMessage("");

    try {
      if (editingId) {
        await API.patch(
          `harvest-planner/${editingId}/`,
          form,
          { headers: authHeaders }
        );

        setMessage("Harvest plan updated successfully.");
      } else {
        await API.post(
          "harvest-planner/",
          form,
          { headers: authHeaders }
        );

        setMessage("Harvest plan added successfully.");
      }

      resetForm();
      await fetchPlans();
    } catch (err) {
      console.error("Saving harvest plan failed:", err);

      setError(
        getErrorMessage(err, "Unable to save the harvest plan.")
      );
    } finally {
      setSaving(false);
    }
  };

  const handleEdit = (plan) => {
    setEditingId(plan.id);

    setForm({
      crop_name: plan.crop_name || "",
      expected_harvest_date: plan.expected_harvest_date || "",
      expected_quantity: plan.expected_quantity || "",
      price_per_unit: plan.price_per_unit || "",
      unit: plan.unit || "kg",
      status: plan.status || "planned",
      notes: plan.notes || "",
    });

    setMessage("");
    setError("");
  };

  const handleDelete = async (id) => {
    const confirmed = window.confirm(
      "Are you sure you want to delete this harvest plan?"
    );

    if (!confirmed) return;

    setError("");
    setMessage("");

    try {
      await API.delete(`harvest-planner/${id}/`, {
        headers: authHeaders,
      });

      setPlans((previous) =>
        previous.filter((plan) => plan.id !== id)
      );

      if (editingId === id) resetForm();

      setMessage("Harvest plan deleted successfully.");
    } catch (err) {
      console.error("Deleting harvest plan failed:", err);
      setError("Unable to delete this harvest plan.");
    }
  };

  // CUSTOMER VIEW
  if (isCustomer) {
    return (
      <div className="harvest-planner-page">
        <Navbar />

        <main className="harvest-planner-container">
          <header className="harvest-planner-header">
            <span>FRESH HARVEST FROM FARMERS</span>
            <h1>Upcoming Harvests</h1>
            <p>
              Explore planned and available harvests from farmers.
              Find crops, expected quantities and farmer details.
              Book your required quantity before harvest.
            </p>
          </header>

          <section className="harvest-planner-card harvest-plan-list">
            <h2>Farmers' Harvest Plans</h2>

            {customerLoading ? (
              <p>Loading farmers' harvest plans...</p>
            ) : customerError ? (
              <p className="harvest-error">{customerError}</p>
            ) : customerPlans.length === 0 ? (
              <p>
                No planned or available harvests at the moment.
              </p>
            ) : (
              <div className="harvest-plan-items">
                {customerPlans.map((plan) => (
                  <article
                    key={plan.id}
                    className="harvest-plan-item"
                  >
                    <div>
                      <h3>{plan.crop_name}</h3>

                      <p>
                        Farmer: {plan.farmer_name || "Not provided"}
                      </p>

                      {plan.farm_name && (
                        <p>Farm: {plan.farm_name}</p>
                      )}

                      <p>
                        Location:{" "}
                        {[
                          plan.village,
                          plan.taluk,
                          plan.district,
                        ]
                          .filter(Boolean)
                          .join(", ") || "Location not provided"}
                      </p>

                      {plan.farming_type && (
                        <p>
                          Farming type: {plan.farming_type}
                        </p>
                      )}

                      <p>
                        Expected harvest: {plan.expected_harvest_date}
                      </p>

                      <p>
                        Expected quantity: {plan.expected_quantity}{" "}
                        {plan.unit}
                      </p>

                      <p>
                        Price per unit:{" "}
                        {plan.price_per_unit
                          ? `₹${plan.price_per_unit} per ${plan.unit}`
                          : "Price not provided"}
                      </p>

                      <p>
                        Status: {formatStatus(plan.status)}
                      </p>
                    </div>

                    <div className="harvest-plan-booking">
                      <label>
                        Quantity to book ({plan.unit})
                        <input
                          type="number"
                          min="0.01"
                          step="0.01"
                          placeholder="Enter quantity"
                          value={bookingQuantities[plan.id] || ""}
                          onChange={(e) =>
                            setBookingQuantities((previous) => ({
                              ...previous,
                              [plan.id]: e.target.value,
                            }))
                          }
                        />
                      </label>

                      <label className="harvest-address-label">
                        Complete Delivery Address
                        <textarea
                          rows="3"
                          placeholder="House number, street, village/city, taluk, district, PIN code"
                          value={deliveryAddresses[plan.id] || ""}
                          onChange={(e) =>
                            setDeliveryAddresses((previous) => ({
                              ...previous,
                              [plan.id]: e.target.value,
                            }))
                          }
                        />
                      </label>

                      <button
                        type="button"
                        onClick={() => handleBooking(plan.id)}
                        disabled={bookingLoading}
                      >
                        {bookingLoading
                          ? "Submitting..."
                          : "Book Harvest"}
                      </button>
                    </div>
                  </article>
                ))}
              </div>
            )}

            {bookingError && (
              <p className="harvest-error">{bookingError}</p>
            )}

            {bookingMessage && (
              <p className="harvest-success">{bookingMessage}</p>
            )}
          </section>

          {/* CUSTOMER ADVANCE BOOKINGS */}
          <section className="harvest-planner-card harvest-plan-list">
            <div className="harvest-section-heading">
              <h2>My Advance Bookings</h2>

              <button
                type="button"
                className="harvest-refresh-button"
                onClick={fetchCustomerBookings}
              >
                Refresh Bookings
              </button>
            </div>

            {customerBookings.length === 0 ? (
              <p>You have not made any advance bookings yet.</p>
            ) : (
              <div className="harvest-plan-items">
                {customerBookings.map((booking) => {
                  const paymentStatus =
                    bookingPaymentStatuses[booking.id];

                  const isPaid = paymentStatus?.paid === true;

                  const isRefunded =
                    paymentStatus?.payment_status === "refunded";

                  const currentDeliveryIndex =
                    DELIVERY_STEPS.findIndex(
                      (step) =>
                        step.value === booking.delivery_status
                    );

                  return (
                    <article
                      key={booking.id}
                      className="harvest-plan-item harvest-booking-card"
                    >
                      <div className="harvest-booking-details">
                        <h3>{booking.crop_name}</h3>

                        <p>
                          Farmer: {booking.farmer_name}
                        </p>

                        <p>
                          Expected harvest: {booking.expected_harvest_date}
                        </p>

                        <p>
                          Booked quantity: {booking.quantity}
                        </p>

                        {booking.unit_price && (
                          <p>
                            Price per unit: ₹{booking.unit_price}
                          </p>
                        )}

                        {booking.total_amount && (
                          <p>
                            Total amount: ₹{booking.total_amount}
                          </p>
                        )}

                        <p>
                          Booking status:{" "}
                          <strong>{formatStatus(booking.status)}</strong>
                        </p>

                        <p>
                          Delivery address:{" "}
                          {booking.delivery_address || "Not provided"}
                        </p>

                        {booking.status === "accepted" && (
                          <p>
                            Payment status:{" "}
                            <strong>
                              {paymentStatus
                                ? formatStatus(paymentStatus.payment_status)
                                : "Checking..."}
                            </strong>
                          </p>
                        )}

                        {isPaid && (
                          <p className="harvest-success">
                            Payment completed successfully.
                          </p>
                        )}

                        {isRefunded && (
                          <p>This payment has been refunded.</p>
                        )}
                      </div>

                      <div className="harvest-plan-item-actions">
                        {booking.status === "pending" && (
                          <button
                            type="button"
                            className="harvest-delete-button"
                            onClick={() =>
                              handleCancelBooking(booking.id)
                            }
                          >
                            Cancel Booking
                          </button>
                        )}

                        {booking.status === "accepted" &&
                          paymentStatus &&
                          !isPaid &&
                          !isRefunded && (
                            <button
                              type="button"
                              onClick={() =>
                                handleHarvestBookingPayment(booking)
                              }
                              disabled={
                                paymentLoadingId === booking.id
                              }
                            >
                              {paymentLoadingId === booking.id
                                ? "Processing..."
                                : "Pay Now"}
                            </button>
                          )}
                      </div>

                      {/* CUSTOMER DELIVERY TRACKING */}
                      {isPaid && (
                        <div className="harvest-delivery-tracker">
                          <div className="harvest-tracker-heading">
                            <h3>Delivery Tracking</h3>

                            <span className="harvest-status-pill">
                              {formatStatus(booking.delivery_status)}
                            </span>
                          </div>

                          {currentDeliveryIndex < 0 ? (
                            <p>
                              Your order delivery status will appear here
                              after payment is confirmed.
                            </p>
                          ) : (
                            <div className="harvest-tracking-steps">
                              {DELIVERY_STEPS.map((step, index) => {
                                const completed =
                                  index <= currentDeliveryIndex;

                                const current =
                                  index === currentDeliveryIndex;

                                return (
                                  <div
                                    key={step.value}
                                    className={`harvest-tracking-step ${
                                      completed ? "completed" : ""
                                    } ${current ? "current" : ""}`}
                                  >
                                    <span className="harvest-step-marker">
                                      {completed ? "✓" : index + 1}
                                    </span>

                                    <span className="harvest-step-label">
                                      {step.label}
                                    </span>
                                  </div>
                                );
                              })}
                            </div>
                          )}

                          <button
                            type="button"
                            className="harvest-refresh-button"
                            onClick={fetchCustomerBookings}
                          >
                            Refresh Delivery Status
                          </button>
                        </div>
                      )}
                    </article>
                  );
                })}
              </div>
            )}

            {bookingError && (
              <p className="harvest-error">{bookingError}</p>
            )}

            {paymentError && (
              <p className="harvest-error">{paymentError}</p>
            )}

            {paymentMessage && (
              <p className="harvest-success">{paymentMessage}</p>
            )}
          </section>
        </main>
      </div>
    );
  }

  // FARMER VIEW
  return (
    <div className="harvest-planner-page">
      <Navbar />

      <main className="harvest-planner-container">
        <header className="harvest-planner-header">
          <span>SMART FARM MANAGEMENT</span>
          <h1>Farmer Harvest & Demand Planner</h1>
          <p>
            Plan your harvest, understand product demand,
            and manage advance bookings in one place.
          </p>
        </header>

        <section className="harvest-planner-sections">
          <div className="harvest-planner-card">
            <h2>Harvest Calendar</h2>
            <p>Manage crops and upcoming harvest dates.</p>
          </div>

          <div className="harvest-planner-card">
            <h2>Product Demand Prediction</h2>
            <p>Understand expected demand for your crops.</p>
          </div>

          <div className="harvest-planner-card">
            <h2>Advance Product Booking</h2>
            <p>Manage reservations for upcoming harvests.</p>
          </div>
        </section>

        {/* EXISTING HARVEST PLAN FORM */}
        <section className="harvest-planner-card harvest-planner-manager">
          <h2>
            {editingId ? "Update Harvest Plan" : "Add Harvest Plan"}
          </h2>

          <form onSubmit={handleSubmit} className="harvest-plan-form">
            <label>
              Crop Name
              <input
                type="text"
                name="crop_name"
                value={form.crop_name}
                onChange={handleChange}
                placeholder="Example: Wheat"
                maxLength={150}
                required
              />
            </label>

            <label>
              Expected Harvest Date
              <input
                type="date"
                name="expected_harvest_date"
                value={form.expected_harvest_date}
                onChange={handleChange}
                required
              />
            </label>

            <label>
              Expected Quantity
              <input
                type="number"
                name="expected_quantity"
                value={form.expected_quantity}
                onChange={handleChange}
                min="0.01"
                step="0.01"
                placeholder="Example: 500"
                required
              />
            </label>

            <label>
              Price per unit (₹)
              <input
                type="number"
                name="price_per_unit"
                value={form.price_per_unit}
                onChange={handleChange}
                min="0.01"
                step="0.01"
                placeholder="Example: 25.00"
                required
              />
            </label>

            <label>
              Unit
              <select
                name="unit"
                value={form.unit}
                onChange={handleChange}
              >
                <option value="kg">Kilogram (kg)</option>
                <option value="quintal">Quintal</option>
                <option value="ton">Tonne</option>
              </select>
            </label>

            <label>
              Harvest Status
              <select
                name="status"
                value={form.status}
                onChange={handleChange}
              >
                <option value="planned">Planned</option>
                <option value="available">Available</option>
                <option value="harvested">Harvested</option>
                <option value="cancelled">Cancelled</option>
              </select>
            </label>

            <label className="harvest-plan-notes">
              Notes
              <textarea
                name="notes"
                value={form.notes}
                onChange={handleChange}
                placeholder="Additional harvest information (optional)"
              />
            </label>

            <div className="harvest-plan-actions">
              <button type="submit" disabled={saving}>
                {saving
                  ? "Saving..."
                  : editingId
                    ? "Update Harvest Plan"
                    : "Add Harvest Plan"}
              </button>

              {editingId && (
                <button
                  type="button"
                  onClick={resetForm}
                  className="harvest-cancel-button"
                >
                  Cancel Edit
                </button>
              )}
            </div>
          </form>

          {error && <p className="harvest-error">{error}</p>}
          {message && <p className="harvest-success">{message}</p>}
        </section>

        {/* EXISTING FARMER HARVEST PLANS */}
        <section className="harvest-planner-card harvest-plan-list">
          <h2>Your Harvest Plans</h2>

          {loading ? (
            <p>Loading harvest plans...</p>
          ) : plans.length === 0 ? (
            <p>No harvest plans added yet.</p>
          ) : (
            <div className="harvest-plan-items">
              {plans.map((plan) => (
                <article
                  key={plan.id}
                  className="harvest-plan-item"
                >
                  <div>
                    <h3>{plan.crop_name}</h3>

                    <p>
                      Harvest date: {plan.expected_harvest_date}
                    </p>

                    <p>
                      Quantity: {plan.expected_quantity} {plan.unit}
                    </p>

                    <p>
                      Price per unit:{" "}
                      {plan.price_per_unit
                        ? `₹${plan.price_per_unit} per ${plan.unit}`
                        : "Not provided"}
                    </p>

                    <p>Status: {plan.status}</p>

                    {plan.notes && (
                      <p>Notes: {plan.notes}</p>
                    )}
                  </div>

                  <div className="harvest-plan-item-actions">
                    <button
                      type="button"
                      onClick={() => handleEdit(plan)}
                    >
                      Edit
                    </button>

                    <button
                      type="button"
                      onClick={() => handleDelete(plan.id)}
                      className="harvest-delete-button"
                    >
                      Delete
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>

        {/* FARMER ADVANCE BOOKING MANAGEMENT */}
        <section className="harvest-planner-card harvest-plan-list">
          <div className="harvest-section-heading">
            <h2>Advance Booking Requests & Orders</h2>

            <button
              type="button"
              className="harvest-refresh-button"
              onClick={fetchFarmerBookings}
            >
              Refresh Bookings
            </button>
          </div>

          <p>
            Review customer requests, check payments and manage delivery
            progress for paid advance bookings.
          </p>

          {farmerBookingLoading ? (
            <p>Loading booking requests...</p>
          ) : farmerBookingError ? (
            <p className="harvest-error">{farmerBookingError}</p>
          ) : farmerBookings.length === 0 ? (
            <p>No advance booking requests yet.</p>
          ) : (
            <div className="harvest-plan-items">
              {farmerBookings.map((booking) => {
                const nextDelivery = getNextDeliveryStatus(
                  booking.delivery_status
                );

                const isPaid =
                  booking.payment_status === "captured";

                return (
                  <article
                    key={booking.id}
                    className="harvest-plan-item harvest-farmer-order-card"
                  >
                    <div className="harvest-booking-details">
                      <h3>{booking.crop_name}</h3>

                      <p>
                        Customer:{" "}
                        <strong>{booking.customer_name}</strong>
                      </p>

                      <p>
                        Expected harvest: {booking.expected_harvest_date}
                      </p>

                      <p>
                        Requested quantity: {booking.quantity}
                      </p>

                      {booking.unit_price && (
                        <p>
                          Price per unit: ₹{booking.unit_price}
                        </p>
                      )}

                      {booking.total_amount && (
                        <p>
                          Total amount: ₹{booking.total_amount}
                        </p>
                      )}

                      <p>
                        Delivery address:{" "}
                        <strong>
                          {booking.delivery_address || "Not provided"}
                        </strong>
                      </p>

                      <p>
                        Booking status:{" "}
                        <strong>{formatStatus(booking.status)}</strong>
                      </p>

                      <p>
                        Payment status:{" "}
                        <strong>
                          {formatStatus(booking.payment_status)}
                        </strong>
                      </p>

                      <p>
                        Delivery status:{" "}
                        <strong>
                          {formatStatus(booking.delivery_status)}
                        </strong>
                      </p>
                    </div>

                    {/* ACCEPT / REJECT PENDING REQUESTS */}
                    {booking.status === "pending" && (
                      <div className="harvest-plan-item-actions">
                        <button
                          type="button"
                          onClick={() =>
                            handleBookingDecision(
                              booking.id,
                              "accepted"
                            )
                          }
                        >
                          Accept
                        </button>

                        <button
                          type="button"
                          className="harvest-delete-button"
                          onClick={() =>
                            handleBookingDecision(
                              booking.id,
                              "rejected"
                            )
                          }
                        >
                          Reject
                        </button>
                      </div>
                    )}

                    {/* DELIVERY STATUS MANAGEMENT */}
                    {booking.status === "accepted" &&
                      isPaid &&
                      nextDelivery && (
                        <div className="harvest-delivery-controls">
                          <p>
                            Next delivery stage:{" "}
                            <strong>{nextDelivery.label}</strong>
                          </p>

                          <button
                            type="button"
                            onClick={() =>
                              handleDeliveryStatusUpdate(
                                booking.id,
                                nextDelivery.value
                              )
                            }
                            disabled={
                              deliveryUpdatingId === booking.id
                            }
                          >
                            {deliveryUpdatingId === booking.id
                              ? "Updating..."
                              : `Mark as ${nextDelivery.label}`}
                          </button>
                        </div>
                      )}

                    {booking.delivery_status === "delivered" && (
                      <p className="harvest-success">
                        This order has been delivered successfully.
                      </p>
                    )}

                    {booking.status === "accepted" && !isPaid && (
                      <p className="harvest-payment-warning">
                        Delivery updates are available after payment is
                        confirmed.
                      </p>
                    )}
                  </article>
                );
              })}
            </div>
          )}

          {farmerBookingError && (
            <p className="harvest-error">{farmerBookingError}</p>
          )}

          {farmerBookingMessage && (
            <p className="harvest-success">{farmerBookingMessage}</p>
          )}
        </section>

        {/* EXISTING DEMAND PREDICTION FEATURE */}
        <section className="harvest-planner-card harvest-demand-results">
          <h2>Product Demand Predictions</h2>

          <p>
            Based on completed sales during the last 90 days,
            compared with the previous 90 days.
          </p>

          {demandLoading ? (
            <p>Loading demand predictions...</p>
          ) : demandError ? (
            <p className="harvest-error">{demandError}</p>
          ) : predictions.length === 0 ? (
            <p>
              No product sales are available for demand prediction yet.
              Add products and complete customer orders to build sales
              history.
            </p>
          ) : (
            <div className="harvest-plan-items">
              {predictions.map((item) => (
                <article
                  key={item.product_id}
                  className="harvest-plan-item"
                >
                  <div>
                    <h3>{item.product_name}</h3>

                    <p>Category: {item.category}</p>

                    <p>
                      Recent sales: {item.recent_sales} {item.unit}
                    </p>

                    <p>
                      Previous sales: {item.previous_sales} {item.unit}
                    </p>

                    <p>
                      Demand level:{" "}
                      {item.demand_level === "insufficient_data"
                        ? "Insufficient data"
                        : item.demand_level.toUpperCase()}
                    </p>

                    <p>{item.explanation}</p>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

export default HarvestDemandPlanner;
