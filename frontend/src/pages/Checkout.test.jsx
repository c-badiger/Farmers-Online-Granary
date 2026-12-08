/** @vitest-environment jsdom */
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import API from "../api";
import Checkout from "./Checkout";

vi.mock("../api", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));
vi.mock("../components/Navbar", () => ({ default: () => null }));
vi.mock("../paymentService", () => ({
  initiatePayment: vi.fn(),
  verifyPayment: vi.fn(),
  getPaymentStatus: vi.fn(),
}));

beforeEach(() => {
  vi.stubGlobal("localStorage", {
    getItem: vi.fn((key) => {
      if (key === "token") return "test-token";
      if (key === "cart") {
        return JSON.stringify([
          {
            product: 1,
            name: "Ragi",
            price: 10,
            unit: "kg",
            quantity: 19,
            stock: 100,
          },
        ]);
      }
      return null;
    }),
    setItem: vi.fn(),
    removeItem: vi.fn(),
  });
  API.get.mockResolvedValue({ data: {} });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

it("blocks checkout before submitting an invalid weight quantity", async () => {
  render(
    <MemoryRouter initialEntries={["/checkout"]}>
      <Checkout />
    </MemoryRouter>,
  );

  await waitFor(() => expect(API.get).toHaveBeenCalled());
  fireEvent.submit(
    screen.getByRole("button", { name: "Place Order" }).closest("form"),
  );

  expect(await screen.findByText(/minimum order quantity is 20 kg/i)).toBeTruthy();
  expect(API.post).not.toHaveBeenCalled();
});
