/** @vitest-environment jsdom */
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import API from "../api";
import ProductDetails from "./ProductDetails";

vi.mock("../api", () => ({
  default: {
    get: vi.fn(),
  },
}));
vi.mock("../components/Navbar", () => ({ default: () => null }));

beforeEach(() => {
  API.get.mockImplementation((path) =>
    path.endsWith("/quality/")
      ? Promise.resolve({ data: { quality_report: null } })
      : Promise.resolve({
          data: {
            id: 1,
            name: "Ragi",
            unit: "ton",
            quantity: "1.000",
            price: "100.00",
            description: "",
            seller_name: "Farmer",
          },
        }),
  );
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it("starts at 20 kg and advances tonne orders one kilogram at a time", async () => {
  render(
    <MemoryRouter initialEntries={["/product/1"]}>
      <Routes>
        <Route path="/product/:id" element={<ProductDetails />} />
      </Routes>
    </MemoryRouter>,
  );

  const quantity = await screen.findByLabelText("Quantity");
  await waitFor(() => expect(quantity.value).toBe("0.02"));
  expect(screen.getByText("20 kg")).toBeTruthy();
  expect(
    screen.getByText(/supports bulk purchasing directly from farmers/i),
  ).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: "Increase quantity" }));
  expect(quantity.value).toBe("0.021");
  expect(screen.getByText("21 kg")).toBeTruthy();
});
