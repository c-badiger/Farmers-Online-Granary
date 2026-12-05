import API from "./api";

// ========================================
// EXISTING PRODUCT ORDER PAYMENT FUNCTIONS
// Keep these unchanged
// ========================================

// Initiate Razorpay payment for a product order
export const initiatePayment = (orderId, idempotencyKey, token) => {
  return API.post(
    `orders/${orderId}/payment/initiate/`,
    {},
    {
      headers: {
        Authorization: `Token ${token}`,
        "Idempotency-Key": idempotencyKey,
      },
    },
  );
};

// Verify product order payment
export const verifyPayment = (orderId, paymentData, token) => {
  return API.post(
    `orders/${orderId}/payment/verify/`,
    paymentData,
    {
      headers: {
        Authorization: `Token ${token}`,
      },
    },
  );
};

// Fetch product order payment status
export const getPaymentStatus = (orderId, token) => {
  return API.get(`orders/${orderId}/payment/status/`, {
    headers: {
      Authorization: `Token ${token}`,
    },
  });
};


// ========================================
// NEW HARVEST ADVANCE BOOKING PAYMENT FUNCTIONS
// Separate from product order payments
// ========================================

// Initiate Razorpay payment for a harvest booking
export const initiateHarvestBookingPayment = (
  bookingId,
  idempotencyKey,
  token,
) => {
  return API.post(
    `harvest-planner/bookings/${bookingId}/payment/initiate/`,
    {},
    {
      headers: {
        Authorization: `Token ${token}`,
        "Idempotency-Key": idempotencyKey,
      },
    },
  );
};

// Verify harvest booking payment
export const verifyHarvestBookingPayment = (
  bookingId,
  paymentData,
  token,
) => {
  return API.post(
    `harvest-planner/bookings/${bookingId}/payment/verify/`,
    paymentData,
    {
      headers: {
        Authorization: `Token ${token}`,
      },
    },
  );
};

// Fetch harvest booking payment status
export const getHarvestBookingPaymentStatus = (bookingId, token) => {
  return API.get(
    `harvest-planner/bookings/${bookingId}/payment/status/`,
    {
      headers: {
        Authorization: `Token ${token}`,
      },
    },
  );
};