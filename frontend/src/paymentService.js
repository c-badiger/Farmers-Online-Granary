import API from "./api";

// Initiate Razorpay payment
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
// Verify payment on the backend
// Verify payment on the backend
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

// Fetch payment status
export const getPaymentStatus = (orderId, token) => {
  return API.get(`orders/${orderId}/payment/status/`, {
    headers: {
      Authorization: `Token ${token}`,
    },
  });
};
