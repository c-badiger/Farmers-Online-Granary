/** @vitest-environment jsdom */
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import Cart from "./Cart";

vi.mock("../components/Navbar", () => ({ default: () => null }));

let storedCart;

beforeEach(() => {
  storedCart = [
    {
      product: 1,
      name: "Ragi",
      price: 10,
      unit: "kg",
      quantity: 19,
      stock: 100,
    },
  ];
  vi.stubGlobal("localStorage", {
    getItem: vi.fn((key) =>
      key === "cart" ? JSON.stringify(storedCart) : null,
    ),
    setItem: vi.fn((key, value) => {
      if (key === "cart") storedCart = JSON.parse(value);
    }),
    removeItem: vi.fn(),
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("cart bulk quantity controls", () => {
  it("blocks an invalid persisted cart and permits increasing to 20 kg", () => {
    render(
      <MemoryRouter initialEntries={["/cart"]}>
        <Cart />
      </MemoryRouter>,
    );

    expect(screen.getByText("19 kg")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /proceed to checkout/i }));
    expect(screen.getByRole("alert").textContent).toContain(
      "Minimum order quantity is 20 kg.",
    );

    fireEvent.click(screen.getByRole("button", { name: "Increase Ragi quantity" }));
    expect(screen.getByText("20 kg")).toBeTruthy();
    expect(storedCart[0].quantity).toBe(20);
  });

  it("keeps piece quantities independent of the weight minimum", () => {
    storedCart = [
      {
        product: 2,
        name: "Seedling",
        price: 5,
        unit: "piece",
        quantity: 1,
        stock: 5,
      },
    ];
    render(
      <MemoryRouter initialEntries={["/cart"]}>
        <Cart />
      </MemoryRouter>,
    );

    expect(screen.getByText("1 piece")).toBeTruthy();
    fireEvent.click(
      screen.getByRole("button", { name: "Increase Seedling quantity" }),
    );
    expect(screen.getByText("2 pieces")).toBeTruthy();
    expect(storedCart[0].quantity).toBe(2);
  });
});
