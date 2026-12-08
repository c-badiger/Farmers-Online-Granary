import { getContextualSuggestions } from "./granaryAssistantPageContexts";

export const WELCOME_MESSAGE =
  "Hello! Welcome to Farmer's Online Granary. I'm your support assistant. How can I help you today?";

export const UNKNOWN_RESPONSE =
  "I'm not fully sure about that. Please choose one of the help topics or contact the website administrator.";

export const SUPPORT_KNOWLEDGE = {
  customer: [
    {
      id: "registration-login",
      label: "Registration and login",
      matches: [
        "register",
        "registration",
        "sign up",
        "create account",
        "login",
        "log in",
        "sign in",
        "forgot password",
      ],
      answer: {
        intro:
          "You can create a customer account from the registration page, or sign in with an existing account.",
        steps: [
          "Open Register and choose Customer / Buyer. Enter your name, username, email, password, mobile number, and the requested location details.",
          "Select Create your account. After registration, open Login.",
          "On Login, choose Login as Customer, then enter your username and password. The selected role must match your account.",
        ],
        note:
          "The login form asks for your username, not your email address. To reset a password, choose Forgot password? on Login, enter your registered mobile number, verify the 6-digit OTP, then set a new password.",
      },
    },
    {
      id: "browse-search",
      label: "Browsing and searching products",
      matches: [
        "browse products",
        "search products",
        "find products",
        "look for products",
        "product search",
        "marketplace",
        "filter products",
        "filter by district",
        "filter by category",
        "sort products",
        "sort by price",
        "product categories",
        "search marketplace",
        "find a product",
      ],
      answer: {
        intro:
          "The Marketplace lets you browse products and narrow the list with its available filters.",
        steps: [
          "Open Marketplace and use the Search field to look for a product.",
          "Choose a category, enter a district, or select a price sort order to filter the results.",
          "Open a product card to see its details. Use Add to Cart when the product is available.",
        ],
        note:
          "Only products marked available and with stock can be added from the marketplace.",
      },
    },
    {
      id: "cart-checkout",
      label: "Cart and checkout",
      matches: [
        "cart",
        "shopping cart",
        "checkout",
        "add to cart",
        "place order",
        "pay for order",
        "pay for my order",
        "change quantity",
        "remove cart item",
      ],
      answer: {
        intro:
          "Your cart lets you review selected products before placing an order.",
        steps: [
          "Open Cart from the site header. Use the quantity controls to adjust an item or choose Remove.",
          "Select Proceed to Checkout. You need to sign in as a customer before checkout.",
          "On Checkout, enter the delivery details and choose a payment method before confirming the order.",
        ],
        note:
          "Some delivery fields may be filled from your saved profile; check them before placing the order.",
      },
    },
    {
      id: "payments",
      label: "COD and UPI/Razorpay payments",
      matches: [
        "payment",
        "payments",
        "pay online",
        "online payment",
        "upi",
        "razorpay",
        "cod",
        "cash on delivery",
        "cash delivery",
        "retry payment",
      ],
      answer: {
        intro:
          "Checkout offers Cash on Delivery (COD) and UPI / Online Payment through Razorpay.",
        steps: [
          "Choose Cash on Delivery (COD) to pay in cash when the produce is delivered.",
          "Choose UPI / Online Payment to open Razorpay checkout and complete the online payment there.",
          "If an online payment is pending or failed, check My Orders. Retry Payment is shown only for eligible orders.",
        ],
        note:
          "Payment verification can remain pending. Check the order's payment status before retrying; the assistant cannot make or verify payments.",
      },
    },
    {
      id: "orders",
      label: "Order tracking and cancellation",
      matches: [
        "track order",
        "order tracking",
        "order status",
        "order history",
        "cancel order",
        "cancel my order",
        "order cancellation",
        "where is my order",
      ],
      answer: {
        intro:
          "Customer Dashboard → My Orders shows order and item progress, delivery details, and payment status.",
        steps: [
          "Sign in as a customer and open Customer Dashboard from the account menu.",
          "Find the order in My Orders and review its status and payment information.",
          "Cancel Order is offered for pending orders. Select it only if you want to cancel that order.",
        ],
        note:
          "Cancellation is not available after an order has been processed, or while payment is confirmed or in progress. If cancellation is rejected, check the displayed status and contact the website administrator for help.",
      },
    },
    {
      id: "reviews",
      label: "Customer reviews",
      matches: [
        "review",
        "reviews",
        "write a review",
        "rate farmer",
        "review farmer",
        "submit feedback",
        "farmer rating",
      ],
      answer: {
        intro:
          "You can review a farmer who supplied items in one of your completed orders.",
        steps: [
          "Open Customer Dashboard → My Orders and find a completed order.",
          "In its farmer review section, choose Write Review.",
          "Select a required 1–5 star overall rating. The quality, freshness, packaging, and communication ratings and the comment are optional.",
          "Choose Submit review. The same farmer can be reviewed once for that order.",
        ],
      },
    },
    {
      id: "farmer-directory",
      label: "Finding public farmer profiles",
      matches: [
        "farmer profiles",
        "find farmer",
        "find farmers",
        "search farmers",
        "farmer directory",
        "public farmer profile",
        "farmers page",
        "farmer profile hub",
        "farmers near me",
      ],
      answer: {
        intro:
          "The Farmer Profile Hub lets you find farmer profiles that are public on the website.",
        steps: [
          "Open Farmers from the site navigation.",
          "Search by a farmer's name, farm name, village, or district.",
          "Use the district, farming type, or crop filters to narrow the results, then open a profile.",
          "A public profile can show farmer details, available products, and customer reviews.",
        ],
        note:
          "Only profiles made public by the farmer appear in the hub. The assistant does not access private profile information.",
      },
    },
  ],
  farmer: [
    {
      id: "farmer-profile",
      label: "Farmer registration and profile",
      matches: [
        "farmer registration",
        "register as farmer",
        "farmer account",
        "farmer profile",
        "farm profile",
        "edit profile",
        "update profile",
        "edit farm details",
        "update farm details",
        "change profile",
        "profile details",
      ],
      answer: {
        intro:
          "Farmer accounts are created on the registration page and managed from Farmer Dashboard.",
        steps: [
          "Open Register and choose Farmer / Seller. Fill in the account and location fields, plus the required farm name, farming type, crops grown, and farm size.",
          "Create the account, then use Login and choose Login as Farmer.",
          "In Farmer Dashboard, open Profile or My Farm Profile to review and manage the profile information available there.",
        ],
        note:
          "The registration form requires a farm size greater than zero acres. Keep your login role set to Farmer when signing in. To reset a password, choose Forgot password? on Login, enter your registered mobile number, verify the 6-digit OTP, then set a new password.",
      },
    },
    {
      id: "verification",
      label: "Farmer verification and document submission",
      matches: [
        "verification",
        "farmer verification",
        "verify farmer",
        "verification status",
        "verification document",
        "upload document",
        "submit documents",
        "identity document",
      ],
      answer: {
        intro:
          "The Verification Status section shows your review status and lets you submit verification documents.",
        steps: [
          "Sign in as a farmer and open Farmer Dashboard → Verification Status.",
          "Choose a PDF, JPG, PNG, or WEBP file that is not empty and is 10 MB or smaller.",
          "Submit the document. The section lists submitted files and displays the status updates recorded by the administrator.",
        ],
        note:
          "Possible displayed statuses include Pending, Approved, Rejected, More Information Required, and Suspended. Public farm-profile visibility is a separate setting.",
      },
    },
    {
      id: "products",
      label: "Adding and managing products",
      matches: [
        "add product",
        "new product",
        "manage products",
        "edit product",
        "update product",
        "delete product",
        "product listing",
        "edit listing",
        "update listing",
        "product availability",
        "change product availability",
        "inventory",
      ],
      answer: {
        intro:
          "My Products in Farmer Dashboard is where you manage your marketplace listings.",
        steps: [
          "Choose My Products and complete Add New Product with a name, category, price, quantity, and selling unit.",
          "You can also add a description or image, and set whether the product is available for customers.",
          "Use Edit Product and Save Changes to update a listing. Availability can be changed separately; Delete Product removes a listing after confirmation.",
        ],
        note:
          "The supported categories are Pulses, Millets, and Cereals. Units include kg, quintal, tonne, and piece.",
      },
    },
    {
      id: "farmer-orders",
      label: "Receiving and managing orders",
      matches: [
        "incoming orders",
        "farmer orders",
        "manage customer orders",
        "accept order",
        "reject order",
        "complete order",
        "process order",
        "order management",
      ],
      answer: {
        intro:
          "My Orders in Farmer Dashboard lists incoming orders and the status of the items supplied by you.",
        steps: [
          "Open Farmer Dashboard → My Orders and review the order and item details.",
          "For a pending item, choose Accept or Reject.",
          "After accepting an item, use the completion action when it is complete. The dashboard refreshes the order information after an update.",
        ],
        note:
          "An item can be accepted or rejected only while pending, and only an accepted item can be marked completed. The server blocks rejection while payment is confirmed or in progress.",
      },
    },
    {
      id: "price-comparison",
      label: "APMC and supermarket price comparison",
      matches: [
        "price comparison",
        "compare prices",
        "apmc",
        "mandi price",
        "market price",
        "supermarket price",
        "retail price",
        "wholesale price",
        "compare supermarket and mandi",
        "price freshness",
        "data freshness",
        "current prices",
        "are prices current",
        "how current are prices",
      ],
      answer: {
        intro:
          "Price Comparison compares a selected marketplace product with available farmer, APMC / Mandi, and supermarket price records.",
        steps: [
          "Open Price Comparison from the site navigation and select or search for a marketplace product.",
          "For APMC / Mandi data, choose a state, district, commodity, and market where available.",
          "Review the farmer listing and supermarket retail records in the comparison panels.",
        ],
        note:
          "APMC records can be historical, and supermarket records show source and freshness information. A comparison may be unavailable when no supported commodity or matched retail listing exists.",
      },
    },
    {
      id: "price-advisor",
      label: "Smart Fair Price Advisor",
      matches: [
        "fair price advisor",
        "smart fair price",
        "price advisor",
        "calculate fair price",
        "suggested selling price",
        "production costs",
        "price based on costs",
        "selling price",
      ],
      answer: {
        intro:
          "The Smart Fair Price Advisor estimates a suggested price from your entered costs and may include an APMC benchmark.",
        steps: [
          "Open Farmer Dashboard → Fair Price Advisor and choose Load My Products.",
          "Select a product and enter production, harvesting, packaging, transport, and desired profit amounts in rupees per kg.",
          "Choose Calculate Fair Price to see the suggested range and any available market benchmark.",
        ],
        note:
          "Some products have no matching APMC commodity. Market records may be historical, and the suggested range does not guarantee a sale at that price.",
      },
    },
  ],
};

function normalizeText(value) {
  return String(value || "")
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/&/g, " and ")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

function oneEditApart(left, right) {
  if (Math.abs(left.length - right.length) > 1) {
    return false;
  }

  let leftIndex = 0;
  let rightIndex = 0;
  let edits = 0;

  while (leftIndex < left.length && rightIndex < right.length) {
    if (left[leftIndex] === right[rightIndex]) {
      leftIndex += 1;
      rightIndex += 1;
      continue;
    }

    edits += 1;
    if (edits > 1) {
      return false;
    }

    if (
      left.length === right.length &&
      left[leftIndex] === right[rightIndex + 1] &&
      left[leftIndex + 1] === right[rightIndex]
    ) {
      leftIndex += 2;
      rightIndex += 2;
    } else if (left.length > right.length) {
      leftIndex += 1;
    } else if (right.length > left.length) {
      rightIndex += 1;
    } else {
      leftIndex += 1;
      rightIndex += 1;
    }
  }

  if (leftIndex < left.length || rightIndex < right.length) {
    edits += 1;
  }

  return edits === 1;
}

function tokensMatch(left, right) {
  if (left === right) {
    return true;
  }

  return (
    Math.min(left.length, right.length) >= 5 && oneEditApart(left, right)
  );
}

function phraseScore(queryTokens, phrase) {
  const phraseTokens = normalizeText(phrase).split(" ").filter(Boolean);
  if (!phraseTokens.length) {
    return 0;
  }

  const exactPhraseIndex = queryTokens.findIndex((_, index) =>
    phraseTokens.every((token, offset) => queryTokens[index + offset] === token),
  );
  if (exactPhraseIndex >= 0) {
    return 5 + phraseTokens.length;
  }

  const unmatchedTokens = [...queryTokens];
  for (const phraseToken of phraseTokens) {
    const tokenIndex = unmatchedTokens.findIndex((queryToken) =>
      tokensMatch(queryToken, phraseToken),
    );
    if (tokenIndex < 0) {
      return 0;
    }
    unmatchedTokens.splice(tokenIndex, 1);
  }

  return 3 + phraseTokens.length;
}

export function getSupportTopic(role, topicId) {
  return SUPPORT_KNOWLEDGE[role]?.find((topic) => topic.id === topicId) || null;
}

export function matchSupportQuestion(question, role, pageContext = null) {
  const queryTokens = normalizeText(question).split(" ").filter(Boolean);
  if (!queryTokens.length || !SUPPORT_KNOWLEDGE[role]) {
    return null;
  }

  const contextualPriorities = new Map();
  getContextualSuggestions(pageContext, role).forEach(
    (suggestion, index) => {
      const priority = 1 / (index + 1);
      contextualPriorities.set(
        suggestion.topicId,
        Math.max(contextualPriorities.get(suggestion.topicId) || 0, priority),
      );
    },
  );

  const rankedTopics = SUPPORT_KNOWLEDGE[role]
    .map((topic) => ({
      topic,
      score: Math.max(
        ...[topic.label, ...topic.matches].map((phrase) =>
          phraseScore(queryTokens, phrase),
        ),
      ),
    }))
    .filter(({ score }) => score >= 4)
    .map(({ topic, score }) => ({
      topic,
      score,
      contextualScore: score + (contextualPriorities.get(topic.id) || 0),
    }))
    .sort((left, right) => right.contextualScore - left.contextualScore);

  if (
    !rankedTopics.length ||
    (rankedTopics[1] &&
      rankedTopics[0].contextualScore === rankedTopics[1].contextualScore)
  ) {
    return null;
  }

  return rankedTopics[0].topic;
}
