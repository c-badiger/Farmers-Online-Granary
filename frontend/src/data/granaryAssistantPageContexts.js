import { matchPath } from "react-router-dom";

export const PAGE_CONTEXTS = [
  {
    id: "marketplace",
    path: "/",
    label: "Marketplace",
    welcomeSuggestion: "Need help browsing or searching products?",
    suggestions: [
      {
        role: "customer",
        topicId: "browse-search",
        question: "How can I search for products?",
      },
      {
        role: "customer",
        topicId: "cart-checkout",
        question: "How do I add an available product to my cart?",
      },
    ],
  },
  {
    id: "product-details",
    path: "/product/:id",
    label: "Product details",
    welcomeSuggestion: "Need help understanding product details or availability?",
    suggestions: [
      {
        role: "customer",
        topicId: "browse-search",
        question: "How do I check product availability?",
      },
      {
        role: "customer",
        topicId: "cart-checkout",
        question: "How do I add an available product to my cart?",
      },
    ],
  },
  {
    id: "farmer-directory",
    path: "/farmers",
    label: "Farmer Profile Hub",
    welcomeSuggestion: "Want help finding public farmer profiles?",
    suggestions: [
      {
        role: "customer",
        topicId: "farmer-directory",
        question: "How do I find public farmer profiles?",
      },
    ],
  },
  {
    id: "public-farmer-profile",
    path: "/farmers/:id",
    label: "Public Farmer Profile",
    welcomeSuggestion: "Need help understanding a public farmer profile?",
    suggestions: [
      {
        role: "customer",
        topicId: "farmer-directory",
        question: "What can I see on a public farmer profile?",
      },
      {
        role: "customer",
        topicId: "reviews",
        question: "How can I submit a review for a farmer?",
      },
    ],
  },
  {
    id: "login",
    path: "/login",
    label: "Login",
    welcomeSuggestion: "Need help with login or a forgotten password?",
    suggestions: [
      {
        role: "customer",
        topicId: "registration-login",
        question: "How do I log in or reset my password?",
      },
      {
        role: "farmer",
        topicId: "farmer-profile",
        question: "How do I log in or reset my password?",
      },
    ],
  },
  {
    id: "registration",
    path: "/register",
    label: "Registration",
    welcomeSuggestion: "Need help creating a customer or farmer account?",
    suggestions: [
      {
        role: "customer",
        topicId: "registration-login",
        question: "How do I register as a customer?",
      },
      {
        role: "farmer",
        topicId: "farmer-profile",
        question: "How do I register as a farmer?",
      },
    ],
  },
  {
    id: "forgot-password",
    path: "/forgot-password",
    label: "Password reset",
    welcomeSuggestion: "Need help resetting your password?",
    suggestions: [
      {
        role: "customer",
        topicId: "registration-login",
        question: "How do I reset my password?",
      },
      {
        role: "farmer",
        topicId: "farmer-profile",
        question: "How do I reset my password?",
      },
    ],
  },
  {
    id: "customer-dashboard",
    path: "/customer/dashboard",
    label: "Customer Dashboard",
    welcomeSuggestion: "Need help with orders, reviews, or your customer account?",
    suggestions: [
      {
        role: "customer",
        topicId: "orders",
        question: "How can I track or cancel an order?",
      },
      {
        role: "customer",
        topicId: "reviews",
        question: "How can I submit a customer review?",
      },
      {
        role: "customer",
        topicId: "registration-login",
        question: "How do I reset my password?",
      },
    ],
  },
  {
    id: "farmer-dashboard",
    path: "/farmer/dashboard",
    label: "Farmer Dashboard",
    welcomeSuggestion:
      "Need help with your products, orders, verification, or pricing?",
    suggestions: [
      {
        role: "farmer",
        topicId: "products",
        question: "How can I add or edit a product?",
      },
      {
        role: "farmer",
        topicId: "farmer-orders",
        question: "How do I manage incoming orders?",
      },
      {
        role: "farmer",
        topicId: "verification",
        question: "How do I submit verification documents?",
      },
      {
        role: "farmer",
        topicId: "price-advisor",
        question: "How does the Smart Fair Price Advisor work?",
      },
    ],
  },
  {
    id: "admin-dashboard",
    path: "/admin-dashboard",
    label: "Admin Dashboard",
    welcomeSuggestion:
      "Use the site's main navigation for general website pages. I can help with customer and farmer website topics, but not administrative information.",
    suggestions: [],
  },
  {
    id: "cart",
    path: "/cart",
    label: "Cart",
    welcomeSuggestion: "Need help with your cart?",
    suggestions: [
      {
        role: "customer",
        topicId: "cart-checkout",
        question: "How do I change or remove a cart item?",
      },
      {
        role: "customer",
        topicId: "cart-checkout",
        question: "How do I continue from my cart to checkout?",
      },
    ],
  },
  {
    id: "checkout",
    path: "/checkout",
    label: "Checkout",
    welcomeSuggestion: "Need help with checkout or payments?",
    suggestions: [
      {
        role: "customer",
        topicId: "payments",
        question: "How can I pay with COD or UPI?",
      },
      {
        role: "customer",
        topicId: "payments",
        question: "My online payment is pending. What should I check?",
      },
      {
        role: "customer",
        topicId: "cart-checkout",
        question: "What should I check before confirming checkout?",
      },
    ],
  },
  {
    id: "price-comparison",
    path: "/price-comparison",
    label: "Price Comparison",
    welcomeSuggestion: "Want to understand APMC or supermarket prices?",
    suggestions: [
      {
        role: "farmer",
        topicId: "price-comparison",
        question: "How do I compare APMC and supermarket prices?",
      },
      {
        role: "farmer",
        topicId: "price-comparison",
        question: "Are the market prices always current?",
      },
    ],
  },
  {
    id: "harvest-planner",
    path: "/harvest-planner",
    label: "Harvest Demand Planner",
    welcomeSuggestion: "Need help finding general website support?",
    suggestions: [],
  },
];

export function getPageContext(pathname) {
  return (
    PAGE_CONTEXTS.find(({ path }) =>
      matchPath({ path, end: true }, pathname),
    ) || null
  );
}

export function getContextualSuggestions(pageContext, role) {
  return pageContext?.suggestions?.filter(
    (suggestion) => suggestion.role === role,
  ) || [];
}
