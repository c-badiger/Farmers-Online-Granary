import { useEffect, useMemo, useRef, useState } from "react";
import API from "../api";
import Navbar from "../components/Navbar";
import "./PriceComparison.css";

const APMC_COMMODITIES = [
  { id: 1, name: "Wheat" },
  { id: 5, name: "Jowar" },
  { id: 30, name: "Ragi" },
  { id: 49, name: "Tur / Arhar" },
  { id: 121, name: "Foxtail Millet" },
];

function PriceComparison() {
  const [products, setProducts] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [geographies, setGeographies] = useState([]);
  const [geographiesLoading, setGeographiesLoading] = useState(true);
  const [selectedStateId, setSelectedStateId] = useState("");
  const [selectedDistrictId, setSelectedDistrictId] = useState("");
  const [selectedCommodityId, setSelectedCommodityId] = useState("");
  const [markets, setMarkets] = useState([]);
  const [marketsLoading, setMarketsLoading] = useState(false);
  const [marketsMessage, setMarketsMessage] = useState("");
  const [selectedMarketId, setSelectedMarketId] = useState("");
  const [apmcPrices, setApmcPrices] = useState([]);
  const [apmcLoading, setApmcLoading] = useState(false);
  const [apmcError, setApmcError] = useState("");
  const [apmcFallback, setApmcFallback] = useState(false);
  const [apmcMessage, setApmcMessage] = useState("");
  const priceRequestId = useRef(0);
  const [selectedSupermarketListingId, setSelectedSupermarketListingId] =
    useState(null);
  const [supermarketLoading, setSupermarketLoading] = useState(false);
  const [supermarketError, setSupermarketError] = useState("");
  const [supermarketResult, setSupermarketResult] = useState(null);
  const supermarketRequestId = useRef(0);

  useEffect(() => {
    let active = true;

    const fetchProducts = async () => {
      try {
        const response = await API.get("products/");
        if (active) {
          setProducts(response.data);
        }
      } catch (err) {
        console.error("Fetching seller prices failed:", err);
        if (active) {
          setError("Unable to load farmer prices.");
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };

    const fetchGeographies = async () => {
      try {
        const response = await API.get("market-prices/geographies/");
        if (active) {
          setGeographies(
            Array.isArray(response.data.geographies)
              ? response.data.geographies
              : [],
          );
        }
      } catch (err) {
        console.error("Fetching APMC geographies failed:", err);
        if (active) {
          setApmcError(
            err.response?.data?.error ||
              "Unable to load APMC states and districts.",
          );
        }
      } finally {
        if (active) {
          setGeographiesLoading(false);
        }
      }
    };

    fetchProducts();
    fetchGeographies();

    return () => {
      active = false;
    };
  }, []);

  useEffect(
    () => () => {
      supermarketRequestId.current += 1;
    },
    [],
  );

  useEffect(() => {
    if (!selectedStateId || !selectedDistrictId || !selectedCommodityId) {
      return undefined;
    }

    let active = true;
    const fetchMarkets = async () => {
      setMarketsLoading(true);
      setMarketsMessage("");
      setApmcError("");

      try {
        const response = await API.get("market-prices/markets/", {
          params: {
            state_id: Number(selectedStateId),
            district_id: Number(selectedDistrictId),
            commodity_id: Number(selectedCommodityId),
          },
        });
        if (active) {
          const availableMarkets = Array.isArray(response.data.markets)
            ? response.data.markets
            : [];
          setMarkets(availableMarkets);
          setMarketsMessage(
            availableMarkets.length
              ? ""
              : response.data.message ||
                  "No APMC markets are available for this selection.",
          );
        }
      } catch (err) {
        console.error("Fetching APMC markets failed:", err);
        if (active) {
          setMarkets([]);
          setApmcError(
            err.response?.data?.error ||
              "Unable to load markets for this selection.",
          );
        }
      } finally {
        if (active) {
          setMarketsLoading(false);
        }
      }
    };

    fetchMarkets();
    return () => {
      active = false;
    };
  }, [selectedStateId, selectedDistrictId, selectedCommodityId]);

  const clearSelectedPrices = () => {
    priceRequestId.current += 1;
    setApmcPrices([]);
    setApmcLoading(false);
    setApmcFallback(false);
    setApmcMessage("");
    setApmcError("");
  };

  const handleStateChange = (event) => {
    setSelectedStateId(event.target.value);
    setSelectedDistrictId("");
    setSelectedCommodityId("");
    setSelectedMarketId("");
    setMarkets([]);
    setMarketsLoading(false);
    setMarketsMessage("");
    clearSelectedPrices();
  };

  const handleDistrictChange = (event) => {
    setSelectedDistrictId(event.target.value);
    setSelectedCommodityId("");
    setSelectedMarketId("");
    setMarkets([]);
    setMarketsLoading(false);
    setMarketsMessage("");
    clearSelectedPrices();
  };

  const handleCommodityChange = (event) => {
    setSelectedCommodityId(event.target.value);
    setSelectedMarketId("");
    setMarkets([]);
    setMarketsLoading(false);
    setMarketsMessage("");
    clearSelectedPrices();
  };

  const handleMarketChange = (event) => {
    setSelectedMarketId(event.target.value);
    clearSelectedPrices();
  };

  const handleViewPrices = async () => {
    if (
      !selectedStateId ||
      !selectedDistrictId ||
      !selectedCommodityId ||
      !selectedMarketId
    ) {
      return;
    }

    const requestId = priceRequestId.current + 1;
    priceRequestId.current = requestId;
    setApmcLoading(true);
    setApmcError("");
    setApmcPrices([]);
    setApmcFallback(false);
    setApmcMessage("");

    try {
      const response = await API.get("market-prices/apmc/", {
        params: {
          state_id: Number(selectedStateId),
          district_id: Number(selectedDistrictId),
          commodity_id: Number(selectedCommodityId),
          market_id: Number(selectedMarketId),
        },
      });

      if (priceRequestId.current === requestId) {
        setApmcPrices(
          Array.isArray(response.data.prices) ? response.data.prices : [],
        );
        setApmcFallback(response.data.fallback || false);
        setApmcMessage(response.data.message || "");
      }
    } catch (err) {
      console.error("Fetching selected APMC prices failed:", err);
      if (priceRequestId.current === requestId) {
        setApmcError(
          err.response?.data?.error ||
            "Unable to load APMC prices for this selection.",
        );
      }
    } finally {
      if (priceRequestId.current === requestId) {
        setApmcLoading(false);
      }
    }
  };

  const fetchSupermarketPrices = async (listing) => {
    const requestId = supermarketRequestId.current + 1;
    supermarketRequestId.current = requestId;
    setSelectedSupermarketListingId(listing.id);
    setSupermarketLoading(true);
    setSupermarketError("");
    setSupermarketResult(null);

    try {
      const response = await API.get("supermarket-prices/public/prices/", {
        params: { product_id: listing.id },
      });

      if (supermarketRequestId.current === requestId) {
        setSupermarketResult(response.data);
      }
    } catch (err) {
      console.error("Fetching selected supermarket prices failed:", err);
      if (supermarketRequestId.current === requestId) {
        const responseMessage =
          err.response?.data?.detail || err.response?.data?.error;
        setSupermarketError(
          typeof responseMessage === "string"
            ? responseMessage
            : "Unable to load supermarket prices for this listing.",
        );
      }
    } finally {
      if (supermarketRequestId.current === requestId) {
        setSupermarketLoading(false);
      }
    }
  };

  const cropGroups = useMemo(() => {
    const groups = {};

    products.forEach((product) => {
      const cropName = product.name.trim().toLowerCase();
      const unit = (product.unit || "").trim().toLowerCase();
      const key = `${cropName}-${unit}`;

      if (!groups[key]) {
        groups[key] = {
          name: product.name,
          unit: product.unit,
          products: [],
        };
      }

      groups[key].products.push(product);
    });

    return Object.values(groups).map((group) => {
      const prices = group.products.map((p) => Number(p.price));

      const lowest = Math.min(...prices);
      const highest = Math.max(...prices);

      const average =
        prices.reduce((sum, price) => sum + price, 0) / prices.length;

      return {
        ...group,
        lowest,
        highest,
        average,
        sellerCount: group.products.length,
      };
    });
  }, [products]);

  const filteredGroups = cropGroups.filter((group) =>
    group.name.toLowerCase().includes(search.toLowerCase()),
  );

  const apmcGroups = useMemo(() => {
    const groups = {};

    apmcPrices.forEach((item) => {
      if (!groups[item.commodity_id]) {
        groups[item.commodity_id] = {
          commodity: item.commodity,
          records: [],
        };
      }

      groups[item.commodity_id].records.push(item);
    });

    return Object.values(groups).map((group) => ({
      ...group,
      records: group.records.sort(
        (a, b) => new Date(b.date) - new Date(a.date),
      ),
    }));
  }, [apmcPrices]);

  const formatPrice = (price) =>
    new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 2,
    }).format(price);
  const latestApmcDate =
    apmcPrices.length > 0
      ? new Date(
          Math.max(...apmcPrices.map((item) => new Date(item.date).getTime())),
        )
      : null;

  const apmcDataIsHistorical =
    latestApmcDate &&
    (new Date() - latestApmcDate) / (1000 * 60 * 60 * 24) > 30;
  const selectedState = geographies.find(
    (state) => String(state.state_id) === selectedStateId,
  );
  const districts = selectedState?.districts || [];
  const selectedDistrict = districts.find(
    (district) => String(district.district_id) === selectedDistrictId,
  );
  const selectedMarket = markets.find(
    (market) => String(market.market_id) === selectedMarketId,
  );

  if (loading) {
    return (
      <>
        <Navbar />
        <div className="price-comparison-page">Loading crop prices...</div>
      </>
    );
  }

  return (
    <>
      <Navbar />
      <div className="price-comparison-page">
        <div className="price-comparison-header">
          <div>
            <p className="price-eyebrow">MARKET INSIGHTS</p>
            <h1>Crop Price Comparison</h1>
            <p>Compare prices offered by farmers on Farmer's Online Granary.</p>
          </div>
        </div>

        <div className="price-search-box">
          <input
            type="text"
            placeholder="Search for a crop..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>

        {error && <p className="price-error">{error}</p>}
        <section className="apmc-section">
          <div className="apmc-section-header">
            <div>
              <p className="price-eyebrow">OFFICIAL MARKET DATA</p>
              <h2>
                {selectedMarket
                  ? `${selectedMarket.market_name} APMC Prices`
                  : "APMC Market Prices"}
              </h2>
              <p>Wholesale prices reported by CEDA AGMARKNET.</p>
            </div>
          </div>

          <div className="apmc-selection-panel">
            <div className="apmc-select-grid">
              <label className="apmc-select-field" htmlFor="apmc-state">
                <span>State</span>
                <select
                  id="apmc-state"
                  value={selectedStateId}
                  onChange={handleStateChange}
                  disabled={geographiesLoading || geographies.length === 0}
                >
                  <option value="">
                    {geographiesLoading ? "Loading states..." : "Select state"}
                  </option>
                  {geographies.map((state) => (
                    <option key={state.state_id} value={state.state_id}>
                      {state.state_name}
                    </option>
                  ))}
                </select>
              </label>

              <label className="apmc-select-field" htmlFor="apmc-district">
                <span>District</span>
                <select
                  id="apmc-district"
                  value={selectedDistrictId}
                  onChange={handleDistrictChange}
                  disabled={!selectedStateId || districts.length === 0}
                >
                  <option value="">Select district</option>
                  {districts.map((district) => (
                    <option
                      key={district.district_id}
                      value={district.district_id}
                    >
                      {district.district_name}
                    </option>
                  ))}
                </select>
              </label>

              <label className="apmc-select-field" htmlFor="apmc-commodity">
                <span>Commodity</span>
                <select
                  id="apmc-commodity"
                  value={selectedCommodityId}
                  onChange={handleCommodityChange}
                  disabled={!selectedDistrictId}
                >
                  <option value="">Select commodity</option>
                  {APMC_COMMODITIES.map((commodity) => (
                    <option key={commodity.id} value={commodity.id}>
                      {commodity.name}
                    </option>
                  ))}
                </select>
              </label>

              <label className="apmc-select-field" htmlFor="apmc-market">
                <span>APMC market</span>
                <select
                  id="apmc-market"
                  value={selectedMarketId}
                  onChange={handleMarketChange}
                  disabled={
                    !selectedCommodityId || marketsLoading || markets.length === 0
                  }
                >
                  <option value="">
                    {marketsLoading ? "Loading markets..." : "Select market"}
                  </option>
                  {markets.map((market) => (
                    <option key={market.market_id} value={market.market_id}>
                      {market.market_name}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            {apmcError && <p className="price-error">{apmcError}</p>}
            {!apmcError && marketsMessage && (
              <p className="apmc-selection-message">{marketsMessage}</p>
            )}
            {geographies.length === 0 && !geographiesLoading && !apmcError && (
              <p className="apmc-selection-message">
                No states and districts are currently available.
              </p>
            )}

            <div className="apmc-selection-actions">
              <p>
                {selectedState && selectedDistrict && selectedCommodityId
                  ? `${selectedState.state_name} · ${selectedDistrict.district_name} · ${
                      APMC_COMMODITIES.find(
                        (commodity) =>
                          String(commodity.id) === selectedCommodityId,
                      )?.name || ""
                    }`
                  : "Choose a state, district, commodity and market."}
              </p>
              <button
                type="button"
                className="apmc-view-prices-button"
                onClick={handleViewPrices}
                disabled={
                  !selectedStateId ||
                  !selectedDistrictId ||
                  !selectedCommodityId ||
                  !selectedMarketId ||
                  marketsLoading ||
                  apmcLoading
                }
              >
                {apmcLoading ? "Loading prices..." : "View Prices"}
              </button>
            </div>
          </div>

          {apmcFallback && apmcMessage && (
            <div className="apmc-fallback-message">{apmcMessage}</div>
          )}
          {apmcDataIsHistorical && (
            <div className="apmc-historical-warning">
              <strong>Historical Market Data</strong>

              <p>
                Latest available APMC record:{" "}
                {latestApmcDate.toLocaleDateString("en-IN")}.
              </p>

              <p>
                These are historical prices, not today's market prices. CEDA
                AGMARKNET data may be temporarily unavailable.
              </p>
            </div>
          )}
          {apmcLoading ? (
            <p className="apmc-selection-message">
              Loading prices for the selected market...
            </p>
          ) : apmcPrices.length === 0 ? (
            <p>
              {selectedMarket
                ? apmcMessage ||
                  "No APMC price records are available for this selection."
                : "Select a market and choose View Prices to see its reported rates."}
            </p>
          ) : (
            <div className="apmc-price-grid">
              {apmcGroups
                .filter((group) =>
                  group.commodity.toLowerCase().includes(search.toLowerCase()),
                )
                .map((group) => (
                  <div className="apmc-price-card" key={group.commodity}>
                    <h3>{group.commodity}</h3>
                    <p>
                      {selectedMarket?.market_name || group.records[0]?.market}{" "}
                      APMC
                    </p>

                    {group.records.map((item) => (
                      <div
                        className="apmc-record-row"
                        key={`${item.commodity_id}-${item.date}`}
                      >
                        <span>
                          {new Date(item.date).toLocaleDateString("en-IN")}
                        </span>

                        <span>Min: {formatPrice(item.min_price)}</span>

                        <span>Max: {formatPrice(item.max_price)}</span>

                        <strong>Modal: {formatPrice(item.modal_price)}</strong>
                      </div>
                    ))}

                    <small>Prices per quintal · CEDA AGMARKNET</small>
                  </div>
                ))}
            </div>
          )}

          <p className="price-disclaimer">
            Farmer listing prices represent prices offered by sellers on this
            platform. Official APMC wholesale prices are displayed separately
            with their reporting dates and data source.
          </p>
        </section>

        {filteredGroups.length === 0 ? (
          <div className="price-empty">
            <h3>No crops found</h3>
            <p>Try searching for another crop.</p>
          </div>
        ) : (
          <div className="crop-comparison-grid">
            {filteredGroups.map((group) => (
              <div
                className="crop-price-card"
                key={`${group.name}-${group.unit}`}
              >
                <div className="crop-price-card-header">
                  <h2>{group.name}</h2>
                  <span>{group.sellerCount} listing(s)</span>
                </div>

                <p className="comparison-unit">Price per {group.unit}</p>

                <div className="crop-price-stats">
                  <div className="crop-price-stat lowest">
                    <span>Lowest price</span>
                    <strong>{formatPrice(group.lowest)}</strong>
                  </div>

                  <div className="crop-price-stat">
                    <span>Highest price</span>
                    <strong>{formatPrice(group.highest)}</strong>
                  </div>

                  <div className="crop-price-stat">
                    <span>Average price</span>
                    <strong>{formatPrice(group.average)}</strong>
                  </div>
                </div>

                <div className="crop-seller-list">
                  <h3>Available sellers</h3>

                  {group.products
                    .slice()
                    .sort((a, b) => Number(a.price) - Number(b.price))
                    .map((product) => {
                      const isSelectedListing =
                        selectedSupermarketListingId === product.id;
                      const supermarketPrices = Array.isArray(
                        supermarketResult?.prices,
                      )
                        ? supermarketResult.prices
                        : [];
                      const resultCount = Number(
                        supermarketResult?.result_count ??
                          supermarketPrices.length,
                      );

                      return (
                        <div className="crop-seller-entry" key={product.id}>
                          <div className="crop-seller-row">
                            <div>
                              <strong>
                                {product.seller_name || "Farmer"}
                              </strong>
                              <span>
                                {Number(product.quantity)} {product.unit}{" "}
                                available
                              </span>
                            </div>

                            <strong className="crop-seller-price">
                              {formatPrice(Number(product.price))} /{" "}
                              {product.unit}
                            </strong>
                          </div>

                          <button
                            type="button"
                            className="supermarket-compare-button"
                            onClick={() => fetchSupermarketPrices(product)}
                            disabled={isSelectedListing && supermarketLoading}
                            aria-expanded={isSelectedListing}
                            aria-controls={`supermarket-comparison-${product.id}`}
                          >
                            Compare Supermarket Prices
                          </button>

                          {isSelectedListing && (
                            <section
                              id={`supermarket-comparison-${product.id}`}
                              className="supermarket-comparison-panel"
                              aria-live="polite"
                              aria-busy={supermarketLoading}
                            >
                              <h4>Supermarket prices</h4>

                              {supermarketLoading && (
                                <p className="supermarket-state-message">
                                  Loading supermarket prices...
                                </p>
                              )}

                              {!supermarketLoading && supermarketError && (
                                <div
                                  className="supermarket-error"
                                  role="alert"
                                >
                                  <p>{supermarketError}</p>
                                  <button
                                    type="button"
                                    className="supermarket-retry-button"
                                    onClick={() =>
                                      fetchSupermarketPrices(product)
                                    }
                                  >
                                    Retry
                                  </button>
                                </div>
                              )}

                              {!supermarketLoading &&
                                !supermarketError &&
                                supermarketResult && (
                                  <>
                                    {supermarketResult.match_status ===
                                    "unmatched" ? (
                                      <p className="supermarket-state-message">
                                        No supermarket product has been matched
                                        to this listing yet.
                                      </p>
                                    ) : resultCount === 0 ? (
                                      <p className="supermarket-state-message">
                                        No active, non-expired supermarket
                                        prices are available for this listing.
                                      </p>
                                    ) : supermarketPrices.length === 0 ? (
                                      <p className="supermarket-state-message">
                                        No supermarket price details were
                                        returned.
                                      </p>
                                    ) : (
                                      <div className="supermarket-price-grid">
                                        {supermarketPrices.map(
                                          (price, index) => {
                                            const location = [
                                              price.state,
                                              price.district,
                                              price.pincode
                                                ? `PIN ${price.pincode}`
                                                : "",
                                            ].filter(Boolean);
                                            const sourceLabel =
                                              price.source_type === "manual"
                                                ? "Admin-entered / manually observed"
                                                : price.source_type ===
                                                    "automatic"
                                                  ? "Automatically collected"
                                                  : "Source type unavailable";
                                            const freshnessLabel =
                                              price.freshness_status ===
                                              "current"
                                                ? "Current"
                                                : price.freshness_status ===
                                                    "stale"
                                                  ? "Stale — verify before relying on this price"
                                                  : "Freshness unavailable";
                                            const priceTypeLabel =
                                              price.price_type === "online"
                                                ? "Online"
                                                : price.price_type ===
                                                    "physical_store"
                                                  ? "Physical store"
                                                  : price.price_type;

                                            return (
                                              <article
                                                className="supermarket-price-card"
                                                key={`${price.retailer_name}-${price.product_name}-${price.date_checked}-${index}`}
                                              >
                                                <div className="supermarket-price-card-header">
                                                  <strong>
                                                    {price.retailer_name ||
                                                      "Retailer name unavailable"}
                                                  </strong>
                                                  <span
                                                    className={`supermarket-freshness supermarket-freshness--${price.freshness_status || "unknown"}`}
                                                  >
                                                    {freshnessLabel}
                                                  </span>
                                                </div>

                                                <p className="supermarket-product-name">
                                                  {price.product_name}
                                                </p>
                                                {price.brand && (
                                                  <p>
                                                    <strong>Brand:</strong>{" "}
                                                    {price.brand}
                                                  </p>
                                                )}
                                                {price.variety && (
                                                  <p>
                                                    <strong>Variety:</strong>{" "}
                                                    {price.variety}
                                                  </p>
                                                )}
                                                <p>
                                                  <strong>Pack:</strong>{" "}
                                                  {price.pack_size}{" "}
                                                  {price.pack_unit}
                                                </p>
                                                <p>
                                                  <strong>Pack price:</strong>{" "}
                                                  {formatPrice(
                                                    Number(price.pack_price),
                                                  )}
                                                </p>
                                                {price.normalized_price_per_kg !==
                                                  null &&
                                                  price.normalized_price_per_kg !==
                                                    undefined && (
                                                    <p>
                                                      <strong>
                                                        Price per kg:
                                                      </strong>{" "}
                                                      {formatPrice(
                                                        Number(
                                                          price.normalized_price_per_kg,
                                                        ),
                                                      )}
                                                    </p>
                                                  )}
                                                <p>
                                                  <strong>Price type:</strong>{" "}
                                                  {priceTypeLabel}
                                                </p>
                                                {location.length > 0 && (
                                                  <p>
                                                    <strong>Location:</strong>{" "}
                                                    {location.join(", ")}
                                                  </p>
                                                )}
                                                <p>
                                                  <strong>Source:</strong>{" "}
                                                  {sourceLabel}
                                                </p>
                                                <p>
                                                  <strong>Date checked:</strong>{" "}
                                                  {price.date_checked
                                                    ? new Date(
                                                        `${price.date_checked}T00:00:00`,
                                                      ).toLocaleDateString(
                                                        "en-IN",
                                                      )
                                                    : "Not provided"}
                                                </p>
                                                {price.source_url && (
                                                  <a
                                                    href={price.source_url}
                                                    target="_blank"
                                                    rel="noopener noreferrer"
                                                  >
                                                    View source
                                                  </a>
                                                )}
                                              </article>
                                            );
                                          },
                                        )}
                                      </div>
                                    )}
                                  </>
                                )}
                            </section>
                          )}
                        </div>
                      );
                    })}
                </div>
              </div>
            ))}
          </div>
        )}

        <p className="price-disclaimer">
          Prices are based on currently available listings on this platform.
          Comparisons are grouped by crop and unit. They are not official mandi
          prices.
        </p>
      </div>
    </>
  );
}

export default PriceComparison;
