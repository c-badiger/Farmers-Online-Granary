/** @vitest-environment jsdom */
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import API from "../api";
import PriceComparison from "./PriceComparison";

vi.mock("../api", () => ({
  default: {
    get: vi.fn(),
  },
}));

const products = [
  {
    id: 10,
    name: "Wheat",
    unit: "kg",
    price: "100.00",
    quantity: "10.00",
    district: "Dharwad",
    seller_name: "Seller",
  },
  {
    id: 11,
    name: "Rice",
    unit: "kg",
    price: "80.00",
    quantity: "10.00",
    district: "Davanagere",
    seller_name: "Another seller",
  },
];

const geographies = {
  geographies: [
    {
      state_id: 29,
      state_name: "Karnataka",
      districts: [
        { district_id: 556, district_name: "Bagalkot" },
        { district_id: 572, district_name: "Bangalore" },
        { district_id: 583, district_name: "Bangalore Rural" },
        { district_id: 555, district_name: "Belgaum" },
        { district_id: 565, district_name: "Bellary" },
        { district_id: 558, district_name: "Bidar" },
        { district_id: 557, district_name: "Bijapur" },
        { district_id: 578, district_name: "Chamarajanagar" },
        { district_id: 582, district_name: "Chikkaballapura" },
        { district_id: 570, district_name: "Chikmagalur" },
        { district_id: 566, district_name: "Chitradurga" },
        { district_id: 575, district_name: "Dakshina Kannada" },
        { district_id: 567, district_name: "Davanagere" },
        { district_id: 562, district_name: "Dharwad" },
        { district_id: 561, district_name: "Gadag" },
        { district_id: 579, district_name: "Gulbarga" },
        { district_id: 574, district_name: "Hassan" },
        { district_id: 564, district_name: "Haveri" },
        { district_id: 576, district_name: "Kodagu" },
        { district_id: 581, district_name: "Kolar" },
        { district_id: 560, district_name: "Koppal" },
        { district_id: 573, district_name: "Mandya" },
        { district_id: 577, district_name: "Mysore" },
        { district_id: 559, district_name: "Raichur" },
        { district_id: 584, district_name: "Ramanagara" },
        { district_id: 568, district_name: "Shimoga" },
        { district_id: 571, district_name: "Tumkur" },
        { district_id: 569, district_name: "Udupi" },
        { district_id: 563, district_name: "Uttara Kannada" },
        { district_id: 580, district_name: "Yadgir" },
      ],
    },
  ],
};

const appliedFilters = {
  state: "Karnataka",
  district: null,
  pincode: null,
  price_type: null,
};

function renderWithRetailerResponse(data) {
  API.get.mockImplementation((path) => {
    if (path === "products/") {
      return Promise.resolve({ data: products });
    }
    if (path === "market-prices/geographies/") {
      return Promise.resolve({ data: geographies });
    }
    if (path === "supermarket-prices/public/prices/") {
      return Promise.resolve({ data });
    }
    throw new Error(`Unexpected API request: ${path}`);
  });

  render(
    <MemoryRouter>
      <PriceComparison />
    </MemoryRouter>,
  );
}

function renderWithApmcResponse({ noPrices = false } = {}) {
  const marketsByDistrict = {
    562: [
      {
        market_id: 115,
        market_name: "Dharwar",
        state_id: 29,
        district_id: 562,
      },
      {
        market_id: 116,
        market_name: "Hubli (Amaragol)",
        state_id: 29,
        district_id: 562,
      },
      {
        market_id: 114,
        market_name: "Davangere",
        state_id: 29,
        district_id: 567,
      },
    ],
    567: [
      {
        market_id: 114,
        market_name: "Davangere",
        state_id: 29,
        district_id: 567,
      },
      {
        market_id: 116,
        market_name: "Hubli (Amaragol)",
        state_id: 29,
        district_id: 562,
      },
    ],
  };
  const marketNames = {
    114: "Davangere",
    115: "Dharwar",
    116: "Hubli (Amaragol)",
  };

  API.get.mockImplementation((path, options = {}) => {
    if (path === "products/") {
      return Promise.resolve({ data: products });
    }
    if (path === "market-prices/geographies/") {
      return Promise.resolve({ data: geographies });
    }
    if (path === "supermarket-prices/public/prices/") {
      return Promise.resolve({
        data: {
          prices: [],
          match_status: "unmatched",
          applied_filters: appliedFilters,
          record_counts: {
            matched: 0,
            active: 0,
            location_matched: 0,
            filtered: 0,
            expired: 0,
            eligible: 0,
          },
        },
      });
    }
    if (path === "market-prices/markets/") {
      return Promise.resolve({
        data: {
          markets: marketsByDistrict[options.params.district_id] || [],
        },
      });
    }
    if (path === "market-prices/apmc/") {
      const { commodity_id: commodityId, market_id: marketId } =
        options.params;
      const commodityName = commodityId === 3 ? "Rice" : "Wheat";
      return Promise.resolve({
        data: {
          prices: noPrices
            ? []
            : [
                {
                  commodity: commodityName,
                  commodity_id: commodityId,
                  market: marketNames[marketId],
                  market_id: marketId,
                  date: "2026-10-10",
                  min_price: 2220,
                  max_price: 2369,
                  modal_price: 2260,
                  unit: "quintal",
                  source: "CEDA AGMARKNET",
                },
              ],
        },
      });
    }
    throw new Error(`Unexpected API request: ${path}`);
  });

  render(
    <MemoryRouter>
      <PriceComparison />
    </MemoryRouter>,
  );
}

async function selectWheat() {
  await waitFor(() => {
    expect(
      screen
        .getByLabelText("Marketplace product")
        .querySelector('option[value="wheat::kg"]'),
    ).toBeTruthy();
  });
  fireEvent.change(screen.getByLabelText("Marketplace product"), {
    target: { value: "wheat::kg" },
  });
}

describe("Price Comparison retailer empty states", () => {
  beforeEach(() => {
    API.get.mockReset();
    vi.stubGlobal("localStorage", {
      getItem: vi.fn(() => null),
      setItem: vi.fn(),
      removeItem: vi.fn(),
    });
  });

  describe("Price Comparison APMC district selection", () => {
    beforeEach(() => {
      API.get.mockReset();
      vi.stubGlobal("localStorage", {
        getItem: vi.fn(() => null),
        setItem: vi.fn(),
        removeItem: vi.fn(),
      });
    });

    afterEach(() => {
      cleanup();
      vi.unstubAllGlobals();
    });

    it("shows exactly the five approved districts with live CEDA IDs", async () => {
      renderWithApmcResponse();
      await selectWheat();

      await waitFor(() => {
        expect(screen.getByLabelText("District").disabled).toBe(false);
      });

      const districts = screen.getByLabelText("District");
      const options = Array.from(districts.options).filter(
        (option) => option.value,
      );
      expect(
        options.map((option) => [option.textContent, option.value]),
      ).toEqual([
        ["Dharwad", "562"],
        ["Davanagere", "567"],
        ["Chitradurga", "566"],
        ["Ballari", "565"],
        ["Bengaluru Rural", "583"],
      ]);
    });

    it("loads only the selected district's markets and refreshes on district changes", async () => {
      renderWithApmcResponse();
      await selectWheat();

      const districtSelect = screen.getByLabelText("District");
      fireEvent.change(districtSelect, { target: { value: "562" } });

      await screen.findByRole("option", { name: "Hubli (Amaragol)" });
      const marketSelect = screen.getByLabelText("APMC market");
      expect(marketSelect.querySelector('option[value="115"]')).toBeTruthy();
      expect(marketSelect.querySelector('option[value="116"]')).toBeTruthy();
      expect(marketSelect.querySelector('option[value="114"]')).toBeNull();
      expect(API.get).toHaveBeenCalledWith(
        "market-prices/markets/",
        expect.objectContaining({
          params: { state_id: 29, district_id: 562, commodity_id: 1 },
        }),
      );

      fireEvent.change(marketSelect, { target: { value: "116" } });
      await waitFor(() => {
        expect(API.get).toHaveBeenCalledWith(
          "market-prices/apmc/",
          expect.objectContaining({
            params: {
              state_id: 29,
              district_id: 562,
              commodity_id: 1,
              market_id: 116,
            },
          }),
        );
      });

      fireEvent.change(districtSelect, { target: { value: "567" } });
      await screen.findByRole("option", { name: "Davangere" });
      expect(marketSelect.querySelector('option[value="114"]')).toBeTruthy();
      expect(marketSelect.querySelector('option[value="116"]')).toBeNull();
      expect(API.get).toHaveBeenCalledWith(
        "market-prices/markets/",
        expect.objectContaining({
          params: { state_id: 29, district_id: 567, commodity_id: 1 },
        }),
      );

      fireEvent.change(marketSelect, { target: { value: "114" } });
      await waitFor(() => {
        expect(API.get).toHaveBeenCalledWith(
          "market-prices/apmc/",
          expect.objectContaining({
            params: {
              state_id: 29,
              district_id: 567,
              commodity_id: 1,
              market_id: 114,
            },
          }),
        );
      });
    });

    it("preserves Rice's AGMARKNET commodity mapping", async () => {
      renderWithApmcResponse();
      await waitFor(() => {
        expect(
          screen
            .getByLabelText("Marketplace product")
            .querySelector('option[value="rice::kg"]'),
        ).toBeTruthy();
      });
      fireEvent.change(screen.getByLabelText("Marketplace product"), {
        target: { value: "rice::kg" },
      });
      fireEvent.change(screen.getByLabelText("District"), {
        target: { value: "567" },
      });

      await waitFor(() => {
        expect(API.get).toHaveBeenCalledWith(
          "market-prices/markets/",
          expect.objectContaining({
            params: { state_id: 29, district_id: 567, commodity_id: 3 },
          }),
        );
      });
    });

    it("shows a clear empty state when the selected market has no prices", async () => {
      renderWithApmcResponse({ noPrices: true });
      await selectWheat();
      fireEvent.change(screen.getByLabelText("District"), {
        target: { value: "567" },
      });
      const marketSelect = await screen.findByRole("option", {
        name: "Davangere",
      });

      fireEvent.change(screen.getByLabelText("APMC market"), {
        target: { value: marketSelect.value },
      });

      expect(
        await screen.findByText(
          "No Wheat wholesale records are available for Davangere.",
        ),
      ).toBeTruthy();
    });
  });

  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("reports when no matched retailer records exist", async () => {
    renderWithRetailerResponse({
      prices: [],
      match_status: "unmatched",
      applied_filters: appliedFilters,
      record_counts: {
        matched: 0,
        active: 0,
        location_matched: 0,
        filtered: 0,
        expired: 0,
        eligible: 0,
      },
    });

    await selectWheat();

    expect(
      await screen.findByText("No matched retailer records exist for this product."),
    ).toBeTruthy();
  });

  it("reports when active matched records do not match the location filters", async () => {
    renderWithRetailerResponse({
      prices: [],
      match_status: "matched",
      applied_filters: appliedFilters,
      record_counts: {
        matched: 1,
        active: 1,
        location_matched: 0,
        filtered: 0,
        expired: 0,
        eligible: 0,
      },
    });

    await selectWheat();

    expect(
      await screen.findByText(
        "Matched retailer records exist, but active records do not match the selected location filters.",
      ),
    ).toBeTruthy();
  });

  it("reports when all active records matching the filters are expired", async () => {
    renderWithRetailerResponse({
      prices: [],
      match_status: "matched",
      applied_filters: appliedFilters,
      record_counts: {
        matched: 1,
        active: 1,
        location_matched: 1,
        filtered: 1,
        expired: 1,
        eligible: 0,
      },
    });

    await selectWheat();

    expect(
      await screen.findByText(
        "Matched retailer records exist, but all active records matching the selected filters are expired.",
      ),
    ).toBeTruthy();
  });

  it("uses a neutral message when counts cannot establish an exclusion reason", async () => {
    renderWithRetailerResponse({
      prices: [],
      match_status: "matched",
      applied_filters: appliedFilters,
    });

    await selectWheat();

    expect(
      await screen.findByText(
        "No eligible retailer records are currently available.",
      ),
    ).toBeTruthy();
  });
});
