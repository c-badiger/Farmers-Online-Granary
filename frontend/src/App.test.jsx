/** @vitest-environment jsdom */
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import API from "./api";
import App from "./App";

vi.mock("./api", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

beforeEach(() => {
  vi.stubGlobal("localStorage", {
    getItem: vi.fn(() => null),
    setItem: vi.fn(),
    removeItem: vi.fn(),
  });
  API.get.mockResolvedValue({ data: [] });
});

afterEach(() => {
  cleanup();
  window.history.replaceState({}, "", "/");
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

describe("application navigation", () => {
  it("keeps Price Comparison and removes the Market Insights shortcut", () => {
    render(<App />);

    const navigation = screen.getByRole("navigation", {
      name: "Main navigation",
    });

    expect(
      within(navigation).getByRole("link", { name: "Price Comparison" }).getAttribute("href"),
    ).toBe("/price-comparison");
    expect(
      within(navigation).queryByRole("link", { name: /market insights/i }),
    ).toBeNull();
  });

  it("redirects an old Market Insights URL to the marketplace", async () => {
    window.history.replaceState({}, "", "/market-insights");
    render(<App />);

    await waitFor(() => {
      expect(window.location.pathname).toBe("/");
    });
    expect(
      screen.getByRole("heading", {
        name: "Fresh & Quality Grains from Karnataka Farmers",
      }),
    ).toBeTruthy();
  });
});
