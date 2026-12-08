/** @vitest-environment jsdom */
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { Link, MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import API from "../api";
import GranaryAssistant from "./GranaryAssistant";
import {
  matchSupportQuestion,
  UNKNOWN_RESPONSE,
  WELCOME_MESSAGE,
} from "../data/granaryAssistantKnowledge";
import {
  getContextualSuggestions,
  getPageContext,
  PAGE_CONTEXTS,
} from "../data/granaryAssistantPageContexts";

vi.mock("../api", () => ({
  default: {
    post: vi.fn(),
  },
}));

beforeEach(() => {
  API.post.mockRejectedValue(new Error("Ollama unavailable"));
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

function openAssistant(pathname = "/") {
  render(
    <MemoryRouter initialEntries={[pathname]}>
      <GranaryAssistant />
      <nav aria-label="Test navigation">
        <Link to="/cart">Go to Cart</Link>
        <Link to="/checkout">Go to Checkout</Link>
        <Link to="/farmer/dashboard">Go to Farmer Dashboard</Link>
      </nav>
    </MemoryRouter>,
  );
  fireEvent.click(
    screen.getByRole("button", { name: "Open Granary Assistant" }),
  );
  return screen.getByRole("log", {
    name: "Granary Assistant conversation",
  });
}

function chooseRole(role) {
  fireEvent.click(
    screen.getByRole("button", { name: `I'm a ${role}` }),
  );
}

describe("Granary Assistant", () => {
  it("detects the actual route contexts, including parameterized routes", () => {
    const routePaths = [
      "/",
      "/product/12",
      "/farmers",
      "/farmers/12",
      "/login",
      "/register",
      "/forgot-password",
      "/customer/dashboard",
      "/farmer/dashboard",
      "/admin-dashboard",
      "/cart",
      "/checkout",
      "/price-comparison",
      "/harvest-planner",
    ];

    expect(routePaths.map((path) => getPageContext(path)?.id)).toEqual(
      PAGE_CONTEXTS.map(({ id }) => id),
    );
    expect(getPageContext("/not-a-route")).toBeNull();
  });

  it("shows checkout context and prioritized customer payment suggestions", () => {
    const conversation = openAssistant("/checkout");
    expect(screen.getByTestId("granary-assistant-page-context").textContent).toContain(
      "Need help with checkout or payments?",
    );

    chooseRole("Customer");
    const suggestedQuestions = screen.getByLabelText(
      "Suggested questions for this page",
    );
    expect(
      within(suggestedQuestions).getByRole("button", {
        name: "How can I pay with COD or UPI?",
      }),
    ).toBeTruthy();

    const topicButtons = within(
      screen.getByText("Choose a support topic:").parentElement,
    ).getAllByRole("button");
    expect(topicButtons[0].textContent).toBe(
      "COD and UPI/Razorpay payments",
    );

    fireEvent.click(
      within(suggestedQuestions).getByRole("button", {
        name: "How can I pay with COD or UPI?",
      }),
    );
    expect(conversation.textContent).toContain(
      "Checkout offers Cash on Delivery (COD) and UPI / Online Payment through Razorpay.",
    );
  });

  it("offers farmer verification help from the farmer dashboard context", () => {
    const conversation = openAssistant("/farmer/dashboard");
    expect(screen.getByTestId("granary-assistant-page-context").textContent).toContain(
      "Need help with your products, orders, verification, or pricing?",
    );
    chooseRole("Farmer");

    fireEvent.click(
      screen.getByRole("button", {
        name: "How do I submit verification documents?",
      }),
    );
    expect(conversation.textContent).toContain(
      "The Verification Status section shows your review status",
    );
  });

  it("updates page context and suggestions after client-side navigation", () => {
    openAssistant("/cart");
    chooseRole("Customer");
    expect(screen.getByTestId("granary-assistant-page-context").textContent).toContain(
      "Need help with your cart?",
    );
    expect(
      screen.getByRole("button", {
        name: "How do I change or remove a cart item?",
      }),
    ).toBeTruthy();

    fireEvent.click(screen.getByRole("link", { name: "Go to Checkout" }));
    expect(screen.getByTestId("granary-assistant-page-context").textContent).toContain(
      "Need help with checkout or payments?",
    );
    expect(
      screen.getByRole("button", {
        name: "My online payment is pending. What should I check?",
      }),
    ).toBeTruthy();
  });

  it("uses page context only to rank an already relevant match", () => {
    const checkoutContext = getPageContext("/checkout");
    expect(
      getContextualSuggestions(checkoutContext, "customer").map(
        ({ topicId }) => topicId,
      ),
    ).toContain("payments");
    expect(
      matchSupportQuestion("checkout payment", "customer"),
    ).toBeNull();
    expect(
      matchSupportQuestion("checkout payment", "customer", checkoutContext)?.id,
    ).toBe("payments");
    expect(
      matchSupportQuestion("where is my order", "customer", checkoutContext)?.id,
    ).toBe("orders");
    expect(
      matchSupportQuestion(
        "What will tomorrow's weather be?",
        "customer",
        checkoutContext,
      ),
    ).toBeNull();
  });

  it("sends a natural-language question, shows loading, and renders an AI answer", async () => {
    let resolveRequest;
    API.post.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveRequest = resolve;
        }),
    );
    const conversation = openAssistant("/checkout");
    expect(
      screen.queryByRole("status", { name: "Support mode: AI Support" }),
    ).toBeNull();
    chooseRole("Customer");
    fireEvent.change(
      screen.getByRole("textbox", { name: "Ask a support question" }),
      { target: { value: "payment is not working" } },
    );
    fireEvent.click(screen.getByRole("button", { name: "Send question" }));

    expect(screen.getByRole("status").textContent).toContain(
      "Checking the support guide...",
    );
    await waitFor(() =>
      expect(API.post).toHaveBeenCalledWith(
        "granary-support/ask/",
        expect.objectContaining({
          question: "payment is not working",
          role: "customer",
          context: "checkout",
          topic_ids: expect.arrayContaining(["payments"]),
        }),
      ),
    );

    resolveRequest({
      data: {
        mode: "ai",
        topic_id: "payments",
        answer: {
          intro: "Verified payment guidance.",
          steps: ["Check the payment option shown at checkout."],
        },
      },
    });

    await waitFor(() => {
      expect(conversation.textContent).toContain(
        "Verified payment guidance.",
      );
      expect(conversation.textContent).toContain("AI support");
      expect(
        screen.getByRole("status", { name: "Support mode: AI Support" }),
      ).toBeTruthy();
    });
    expect(conversation.textContent).toContain("I'm a Customer");
    expect(conversation.textContent).toContain("payment is not working");
    expect(screen.queryByText("Checking the support guide...")).toBeNull();
  });

  it("uses the backend Basic mode indicator when the server selects basic support", async () => {
    API.post.mockResolvedValue({
      data: { mode: "basic", text: UNKNOWN_RESPONSE },
    });
    const conversation = openAssistant("/checkout");
    chooseRole("Customer");
    fireEvent.change(
      screen.getByRole("textbox", { name: "Ask a support question" }),
      { target: { value: "How do I pay by UPI?" } },
    );
    fireEvent.click(screen.getByRole("button", { name: "Send question" }));

    await waitFor(() => {
      expect(conversation.textContent).toContain(
        "Checkout offers Cash on Delivery (COD) and UPI / Online Payment through Razorpay.",
      );
      expect(
        screen.getByRole("status", { name: "Support mode: Basic Support" }),
      ).toBeTruthy();
    });
  });

  it("falls back to the local matcher in clearly labeled Basic support mode", async () => {
    API.post.mockRejectedValue(new Error("connection refused"));
    const conversation = openAssistant("/checkout");
    chooseRole("Customer");
    fireEvent.change(
      screen.getByRole("textbox", { name: "Ask a support question" }),
      { target: { value: "How do I cancle my order?" } },
    );
    fireEvent.click(screen.getByRole("button", { name: "Send question" }));

    await waitFor(() => {
      expect(conversation.textContent).toContain(
        "Customer Dashboard → My Orders shows order and item progress",
      );
      expect(conversation.textContent).toContain("Basic support");
    });
  });

  it("does not display raw backend errors to the user", async () => {
    API.post.mockRejectedValue({
      response: { data: { detail: "Traceback: private server error" } },
    });
    const conversation = openAssistant();
    chooseRole("Customer");
    fireEvent.change(
      screen.getByRole("textbox", { name: "Ask a support question" }),
      { target: { value: "Tell me tomorrow's weather" } },
    );
    fireEvent.click(screen.getByRole("button", { name: "Send question" }));

    await waitFor(() =>
      expect(conversation.textContent).toContain(UNKNOWN_RESPONSE),
    );
    expect(conversation.textContent).not.toContain("Traceback");
    expect(conversation.textContent).not.toContain("private server error");
    expect(conversation.textContent).toContain("Basic support");
  });

  it("shows customer topics and renders the selected topic answer", () => {
    const conversation = openAssistant();
    expect(conversation.textContent).toContain(WELCOME_MESSAGE);

    chooseRole("Customer");
    fireEvent.click(
      screen.getByRole("button", { name: "Cart and checkout" }),
    );

    expect(conversation.textContent).toContain("Cart and checkout");
    expect(conversation.textContent).toContain(
      "Your cart lets you review selected products before placing an order.",
    );
    expect(
      screen.getByRole("status", { name: "Support mode: Basic Support" }),
    ).toBeTruthy();
    expect(within(conversation).getByRole("list").children).toHaveLength(3);
    expect(
      screen.getByRole("button", { name: "Back to topics" }),
    ).toBeTruthy();
  });

  it("matches wording variations and a common spelling mistake", () => {
    expect(
      matchSupportQuestion("How do I cancle my order?", "customer")?.id,
    ).toBe("orders");
    expect(
      matchSupportQuestion("where can I upload a verifcation document", "farmer")
        ?.id,
    ).toBe("verification");
  });

  it("answers a matched question submitted with Enter", async () => {
    const conversation = openAssistant();
    chooseRole("Customer");
    const input = screen.getByRole("textbox", {
      name: "Ask a support question",
    });

    fireEvent.change(input, {
      target: { value: "How do I cancle my order?" },
    });
    fireEvent.keyDown(input, { key: "Enter", code: "Enter" });

    await waitFor(() => {
      expect(conversation.textContent).toContain("How do I cancle my order?");
      expect(conversation.textContent).toContain(
        "Customer Dashboard → My Orders shows order and item progress",
      );
    });
  });

  it("uses the exact fallback for an unmatched question", async () => {
    const conversation = openAssistant("/checkout");
    chooseRole("Customer");
    fireEvent.change(
      screen.getByRole("textbox", { name: "Ask a support question" }),
      { target: { value: "What will tomorrow's weather be?" } },
    );
    fireEvent.click(screen.getByRole("button", { name: "Send question" }));

    await waitFor(() =>
      expect(conversation.textContent).toContain(UNKNOWN_RESPONSE),
    );
  });

  it("returns to topics and changes roles without clearing conversation history", () => {
    const conversation = openAssistant();
    chooseRole("Customer");
    fireEvent.click(
      screen.getByRole("button", { name: "Customer reviews" }),
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Back to topics" }),
    );

    expect(
      screen.getByRole("button", { name: "Customer reviews" }),
    ).toBeTruthy();
    expect(conversation.textContent).toContain(
      "You can review a farmer who supplied items in one of your completed orders.",
    );

    fireEvent.change(
      screen.getByRole("textbox", { name: "Ask a support question" }),
      { target: { value: "A customer question" } },
    );
    fireEvent.click(screen.getByRole("button", { name: "Change role" }));
    chooseRole("Farmer");
    expect(
      screen.getByRole("button", {
        name: "Farmer verification and document submission",
      }),
    ).toBeTruthy();
    expect(conversation.textContent).toContain("Customer reviews");
    expect(conversation.textContent).toContain("I'm a Farmer");
    expect(
      screen.getByRole("textbox", { name: "Ask a support question" }).value,
    ).toBe("");

    fireEvent.click(
      screen.getByRole("button", {
        name: "Farmer verification and document submission",
      }),
    );
    expect(conversation.textContent).toContain(
      "The Verification Status section shows your review status",
    );
  });

  it("resets role, input, and prior messages with Start again", () => {
    const conversation = openAssistant();
    chooseRole("Customer");
    fireEvent.click(
      screen.getByRole("button", { name: "Customer reviews" }),
    );
    fireEvent.change(
      screen.getByRole("textbox", { name: "Ask a support question" }),
      { target: { value: "A question I have not sent" } },
    );
    fireEvent.click(screen.getByRole("button", { name: "Start again" }));

    expect(conversation.children).toHaveLength(1);
    expect(conversation.textContent).toContain(WELCOME_MESSAGE);
    expect(
      screen.getByRole("button", { name: "I'm a Customer" }),
    ).toBeTruthy();
    expect(
      screen.queryByRole("textbox", { name: "Ask a support question" }),
    ).toBeNull();
    expect(
      screen.queryByRole("status", { name: /Support mode:/ }),
    ).toBeNull();
    chooseRole("Farmer");
    expect(
      screen.getByRole("textbox", { name: "Ask a support question" }).value,
    ).toBe("");
  });

  it("minimizes and restores the panel without losing conversation history", () => {
    const conversation = openAssistant();
    chooseRole("Customer");
    fireEvent.click(
      screen.getByRole("button", {
        name: "Minimize Granary Assistant panel",
      }),
    );

    expect(screen.queryByRole("log")).toBeNull();
    expect(
      screen.getByRole("button", { name: "Restore Granary Assistant" }),
    ).toBeTruthy();
    expect(
      screen.getByRole("button", {
        name: "Restore Granary Assistant panel",
      }),
    ).toBeTruthy();

    fireEvent.click(
      screen.getByRole("button", {
        name: "Restore Granary Assistant panel",
      }),
    );
    expect(screen.getByRole("log")).toBe(conversation);
    expect(conversation.textContent).toContain("I'm a Customer");

    fireEvent.click(
      screen.getByRole("button", {
        name: "Minimize Granary Assistant panel",
      }),
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Restore Granary Assistant" }),
    );
    expect(screen.getByRole("log")).toBe(conversation);
  });

  it("can reposition the widget to either desktop side", () => {
    openAssistant();
    const widget = screen
      .getByRole("dialog", { name: "Granary Assistant" })
      .closest(".granary-assistant");

    expect(widget.classList.contains("granary-assistant--left")).toBe(false);
    fireEvent.click(
      screen.getByRole("button", {
        name: "Move Granary Assistant to the left",
      }),
    );
    expect(widget.classList.contains("granary-assistant--left")).toBe(true);

    fireEvent.click(
      screen.getByRole("button", {
        name: "Move Granary Assistant to the right",
      }),
    );
    expect(widget.classList.contains("granary-assistant--left")).toBe(false);
  });
});
