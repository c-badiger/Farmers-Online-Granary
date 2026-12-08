import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import API from "../api";
import Navbar from "../components/Navbar";
import { formatQuantity } from "../utils/quantity";
import "./PriceComparison.css";

const APMC_COMMODITIES = [
  { id: 1, name: "Wheat" },
  { id: 3, name: "Rice" },
  { id: 5, name: "Jowar" },
  { id: 30, name: "Ragi" },
  { id: 49, name: "Tur / Arhar" },
  { id: 121, name: "Foxtail Millet" },
];

const APPROVED_APMC_DISTRICTS = [
  { name: "Dharwad", geographyNames: ["Dharwad"] },
  { name: "Davanagere", geographyNames: ["Davanagere"] },
  { name: "Chitradurga", geographyNames: ["Chitradurga"] },
  { name: "Ballari", geographyNames: ["Ballari", "Bellary"] },
  {
    name: "Bengaluru Rural",
    geographyNames: ["Bengaluru Rural", "Bangalore Rural"],
  },
];

const SUPERMARKET_REQUEST_CONCURRENCY = 4;
const RETAILER_RECORD_COUNT_FIELDS = [
  "matched",
  "active",
  "location_matched",
  "filtered",
  "expired",
  "eligible",
];

function isRetailerRecordCounts(value) {
  return (
    value &&
    RETAILER_RECORD_COUNT_FIELDS.every(
      (field) =>
        Number.isSafeInteger(value[field]) &&
        value[field] >= 0,
    )
  );
}

function getSupermarketEmptyMessage(result) {
  if (result.failed_listing_count > 0) {
    return "Retailer results could not be fully loaded, so availability cannot be determined.";
  }

  const counts = result.record_counts;
  if (!counts) {
    return result.match_status === "unmatched"
      ? "No matched retailer records exist for this product."
      : "No eligible retailer records are currently available.";
  }
  if (counts.matched === 0) {
    return "No matched retailer records exist for this product.";
  }

  const hasLocationFilters = ["state", "district", "pincode"].some(
    (field) => result.applied_filters?.[field],
  );
  if (
    hasLocationFilters &&
    counts.active > 0 &&
    counts.location_matched === 0
  ) {
    return "Matched retailer records exist, but active records do not match the selected location filters.";
  }
  if (counts.filtered > 0 && counts.expired === counts.filtered) {
    return "Matched retailer records exist, but all active records matching the selected filters are expired.";
  }
  return "No eligible retailer records are currently available.";
}

const normalizeName = (value) =>
  String(value || "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();

const inferApmcCommodity = (productName) => {
  const productWords = new Set(normalizeName(productName).split(" "));
  let commodityName = "";

  if (productWords.has("rice")) {
    commodityName = "Rice";
  } else if (productWords.has("foxtail") || productWords.has("navane")) {
    commodityName = "Foxtail Millet";
  } else if (productWords.has("wheat")) {
    commodityName = "Wheat";
  } else if (productWords.has("jowar") || productWords.has("sorghum")) {
    commodityName = "Jowar";
  } else if (
    productWords.has("ragi") ||
    (productWords.has("finger") && productWords.has("millet"))
  ) {
    commodityName = "Ragi";
  } else if (productWords.has("tur") || productWords.has("arhar")) {
    commodityName = "Tur / Arhar";
  }

  const commodity = APMC_COMMODITIES.find(
    (option) => option.name === commodityName,
  );
  return commodity ? String(commodity.id) : "";
};

const formatPrice = (price) => {
  const numericPrice = Number(price);
  if (!Number.isFinite(numericPrice)) {
    return "Not available";
  }
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(numericPrice);
};

const formatDate = (date) => {
  if (!date) {
    return "Not provided";
  }
  const parsedDate = new Date(
    /^\d{4}-\d{2}-\d{2}$/.test(date) ? `${date}T00:00:00` : date,
  );
  return Number.isNaN(parsedDate.getTime())
    ? "Not provided"
    : parsedDate.toLocaleDateString("en-IN");
};

const normalizePricePerKg = (price, unit) => {
  const kilogramsPerUnit = {
    kg: 1,
    quintal: 100,
    ton: 1000,
  }[String(unit || "").toLowerCase()];
  return kilogramsPerUnit
    ? Number(price) / kilogramsPerUnit
    : null;
};

function PriceComparison() {
  const [products, setProducts] = useState([]);
  const [search, setSearch] = useState("");
  const [selectedProductKey, setSelectedProductKey] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [productsRetryCount, setProductsRetryCount] = useState(0);
  const [geographies, setGeographies] = useState([]);
  const [geographiesLoading, setGeographiesLoading] = useState(true);
  const [geographiesError, setGeographiesError] = useState("");
  const [geographiesRetryCount, setGeographiesRetryCount] = useState(0);
  const [selectedStateId, setSelectedStateId] = useState("");
  const [selectedDistrictId, setSelectedDistrictId] = useState("");
  const [selectedCommodityId, setSelectedCommodityId] = useState("");
  const [markets, setMarkets] = useState([]);
  const [marketsLoading, setMarketsLoading] = useState(false);
  const [marketsError, setMarketsError] = useState("");
  const [marketsMessage, setMarketsMessage] = useState("");
  const [selectedMarketId, setSelectedMarketId] = useState("");
  const [apmcPrices, setApmcPrices] = useState([]);
  const [apmcLoading, setApmcLoading] = useState(false);
  const [apmcError, setApmcError] = useState("");
  const [apmcFallback, setApmcFallback] = useState(false);
  const [apmcMessage, setApmcMessage] = useState("");
  const priceRequestId = useRef(0);
  const marketRequestId = useRef(0);
  const [supermarketLoading, setSupermarketLoading] = useState(false);
  const [supermarketError, setSupermarketError] = useState("");
  const [supermarketWarning, setSupermarketWarning] = useState("");
  const [supermarketResult, setSupermarketResult] = useState(null);
  const supermarketRequestId = useRef(0);

  useEffect(() => {
    let active = true;

    const fetchProducts = async () => {
      try {
        const response = await API.get("products/");
        if (active) {
          setProducts(Array.isArray(response.data) ? response.data : []);
        }
      } catch (requestError) {
        console.error("Fetching seller prices failed:", requestError);
        if (active) {
          setError("Unable to load farmer prices.");
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };

    fetchProducts();

    return () => {
      active = false;
    };
  }, [productsRetryCount]);

  useEffect(() => {
    let active = true;
    const fetchGeographies = async () => {
      try {
        const response = await API.get("market-prices/geographies/");
        if (active) {
          const availableStates = Array.isArray(response.data.geographies)
            ? response.data.geographies
            : [];
          const karnataka = availableStates.find(
            (state) => normalizeName(state.state_name) === "karnataka",
          );
          if (
            !karnataka ||
            karnataka.state_id === undefined ||
            karnataka.state_id === null
          ) {
            setGeographies([]);
            setSelectedStateId("");
            setGeographiesError(
              "Karnataka is not available in the APMC geography data.",
            );
            return;
          }

          const approvedDistricts = APPROVED_APMC_DISTRICTS.map(
            ({ name, geographyNames }) => {
              const district = karnataka.districts.find((candidate) =>
                geographyNames.some(
                  (geographyName) =>
                    normalizeName(candidate.district_name) ===
                    normalizeName(geographyName),
                ),
              );
              return district
                ? { ...district, district_name: name }
                : null;
            },
          );
          const districtIds = approvedDistricts
            .filter(Boolean)
            .map((district) => String(district.district_id));
          if (
            approvedDistricts.some((district) => !district) ||
            approvedDistricts.some(
              (district) =>
                !Number.isSafeInteger(district.district_id) ||
                district.district_id <= 0,
            ) ||
            new Set(districtIds).size !== APPROVED_APMC_DISTRICTS.length
          ) {
            setGeographies([]);
            setSelectedStateId("");
            setGeographiesError(
              "The APMC geography data does not contain all five approved Karnataka districts.",
            );
            return;
          }

          setGeographies([
            { ...karnataka, districts: approvedDistricts },
          ]);
          setSelectedStateId(String(karnataka.state_id));
          setGeographiesError("");
        }
      } catch (requestError) {
        console.error("Fetching APMC geographies failed:", requestError);
        if (active) {
          setGeographiesError(
            requestError.response?.data?.error ||
              "Unable to load APMC states and districts.",
          );
        }
      } finally {
        if (active) {
          setGeographiesLoading(false);
        }
      }
    };

    fetchGeographies();
    return () => {
      active = false;
    };
  }, [geographiesRetryCount]);

  const productGroups = useMemo(() => {
    const groups = new Map();
    products.forEach((product) => {
      const name = String(product.name || "").trim();
      const unit = String(product.unit || "").trim();
      const key = `${normalizeName(name)}::${unit.toLowerCase()}`;
      if (!name || !groups.has(key)) {
        if (!name) {
          return;
        }
        groups.set(key, { key, name, unit, products: [] });
      }
      groups.get(key).products.push(product);
    });

    return Array.from(groups.values())
      .map((group) => ({
        ...group,
        products: group.products
          .slice()
          .sort((a, b) => Number(a.price) - Number(b.price)),
      }))
      .sort((a, b) => a.name.localeCompare(b.name));
  }, [products]);

  const selectedProduct = productGroups.find(
    (group) => group.key === selectedProductKey,
  );
  const filteredProducts = productGroups.filter((group) =>
    group.name.toLowerCase().includes(search.toLowerCase()),
  );
  const selectedState = geographies.find(
    (state) => String(state.state_id) === selectedStateId,
  );
  const districts = selectedState?.districts || [];
  const selectedDistrict = districts.find(
    (district) => String(district.district_id) === selectedDistrictId,
  );
  const selectedStateName = selectedState?.state_name || "";
  const selectedDistrictName = selectedDistrict?.district_name || "";
  const selectedMarket = markets.find(
    (market) => String(market.market_id) === selectedMarketId,
  );
  const selectedCommodity = APMC_COMMODITIES.find(
    (commodity) => String(commodity.id) === selectedCommodityId,
  );

  const fetchSupermarketPrices = useCallback(async (productGroup, location = {}) => {
    if (!productGroup) {
      return;
    }

    const requestId = supermarketRequestId.current + 1;
    supermarketRequestId.current = requestId;
    setSupermarketLoading(true);
    setSupermarketError("");
    setSupermarketWarning("");
    setSupermarketResult(null);

    try {
      const listings = Array.isArray(productGroup.products)
        ? productGroup.products
        : [];
      const pricesById = new Map();
      const failures = [];
      const recordCounts = Object.fromEntries(
        RETAILER_RECORD_COUNT_FIELDS.map((field) => [field, 0]),
      );
      let recordCountsAvailable = true;
      let appliedFilters = null;
      let loadedListingCount = 0;
      let matchedListingCount = 0;

      for (
        let offset = 0;
        offset < listings.length;
        offset += SUPERMARKET_REQUEST_CONCURRENCY
      ) {
        const batch = listings.slice(
          offset,
          offset + SUPERMARKET_REQUEST_CONCURRENCY,
        );
        const outcomes = await Promise.allSettled(
          batch.map(async (product) => {
            const params = { product_id: product.id };
            if (location.state) {
              params.state = location.state;
            }
            if (location.district) {
              params.district = location.district;
            }
            const response = await API.get(
              "supermarket-prices/public/prices/",
              { params },
            );
            const result = response.data;
            if (
              !result ||
              !Array.isArray(result.prices) ||
              !["matched", "unmatched"].includes(result.match_status)
            ) {
              throw new Error(
                "The supermarket prices API returned an unexpected response.",
              );
            }

            const prices = result.prices.map((price) => {
              const recordId = Number(price?.id);
              if (!Number.isSafeInteger(recordId) || recordId <= 0) {
                throw new Error(
                  "A supermarket price record did not include a valid identifier.",
                );
              }
              return { ...price, id: recordId };
            });
            return { result, prices };
          }),
        );

        if (supermarketRequestId.current !== requestId) {
          return;
        }

        outcomes.forEach((outcome, index) => {
          const product = batch[index];
          if (outcome.status === "rejected") {
            failures.push({ product, error: outcome.reason });
            return;
          }

          loadedListingCount += 1;
          const { result, prices } = outcome.value;
          if (result.match_status === "matched") {
            matchedListingCount += 1;
          }
          if (isRetailerRecordCounts(result.record_counts)) {
            RETAILER_RECORD_COUNT_FIELDS.forEach((field) => {
              recordCounts[field] += result.record_counts[field];
            });
          } else {
            recordCountsAvailable = false;
          }
          if (!appliedFilters && result.applied_filters) {
            appliedFilters = result.applied_filters;
          }
          prices.forEach((price) => {
            if (!pricesById.has(price.id)) {
              pricesById.set(price.id, {
                ...price,
                matched_listing_id: product.id,
                matched_product_name: product.name,
                matched_farmer_name: product.seller_name,
                matched_farmer_district: product.district,
              });
            }
          });
        });
      }

      if (supermarketRequestId.current !== requestId) {
        return;
      }

      if (failures.length > 0) {
        console.error("Some supermarket price requests failed:", failures);
      }
      if (loadedListingCount === 0 && failures.length > 0) {
        const firstError = failures[0].error;
        const responseMessage =
          firstError.response?.data?.detail || firstError.response?.data?.error;
        setSupermarketError(
          typeof responseMessage === "string"
            ? responseMessage
            : `Unable to load supermarket prices for any of the ${listings.length} farmer listings.`,
        );
        return;
      }

      const prices = Array.from(pricesById.values());
      setSupermarketResult({
        match_status: matchedListingCount > 0 ? "matched" : "unmatched",
        result_count: prices.length,
        listing_count: listings.length,
        loaded_listing_count: loadedListingCount,
        matched_listing_count: matchedListingCount,
        failed_listing_count: failures.length,
        record_counts: recordCountsAvailable ? recordCounts : null,
        applied_filters: appliedFilters,
        prices,
      });
      if (failures.length > 0) {
        setSupermarketWarning(
          `Retailer results could not be loaded for ${failures.length} of ${listings.length} farmer listings. Successful results are shown.`,
        );
      }
    } catch (requestError) {
      console.error("Fetching selected supermarket prices failed:", requestError);
      if (supermarketRequestId.current === requestId) {
        const responseMessage =
          requestError.response?.data?.detail ||
          requestError.response?.data?.error;
        setSupermarketError(
          typeof responseMessage === "string"
            ? responseMessage
            : requestError.message ||
                "Unable to load supermarket prices for this product.",
        );
      }
    } finally {
      if (supermarketRequestId.current === requestId) {
        setSupermarketLoading(false);
      }
    }
  }, []);

  const fetchMarkets = useCallback(
    async (stateId, districtId, commodityId) => {
      if (!stateId || !districtId || !commodityId) {
        return;
      }

      const requestId = marketRequestId.current + 1;
      marketRequestId.current = requestId;
      setMarketsLoading(true);
      setMarketsError("");
      setMarketsMessage("");
      setMarkets([]);

      try {
        const response = await API.get("market-prices/markets/", {
          params: {
            state_id: Number(stateId),
            district_id: Number(districtId),
            commodity_id: Number(commodityId),
          },
        });
        if (marketRequestId.current === requestId) {
          const availableMarkets = Array.isArray(response.data.markets)
            ? response.data.markets
            : [];
          const districtMarkets = availableMarkets.filter(
            (market) =>
              String(market.state_id) === String(stateId) &&
              String(market.district_id) === String(districtId),
          );
          setMarkets(districtMarkets);
          setMarketsMessage(
            districtMarkets.length
              ? ""
              : response.data.message ||
                  "No APMC markets are available for this selection.",
          );
        }
      } catch (requestError) {
        console.error("Fetching APMC markets failed:", requestError);
        if (marketRequestId.current === requestId) {
          setMarkets([]);
          setMarketsError(
            requestError.response?.data?.error ||
              "Unable to load markets for this selection.",
          );
        }
      } finally {
        if (marketRequestId.current === requestId) {
          setMarketsLoading(false);
        }
      }
    },
    [],
  );

  const fetchApmcPrices = useCallback(async (selection) => {
    const { stateId, districtId, commodityId, marketId } = selection || {};
    if (
      !stateId ||
      !districtId ||
      !commodityId ||
      !marketId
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
          state_id: Number(stateId),
          district_id: Number(districtId),
          commodity_id: Number(commodityId),
          market_id: Number(marketId),
        },
      });
      if (priceRequestId.current === requestId) {
        setApmcPrices(
          Array.isArray(response.data.prices) ? response.data.prices : [],
        );
        setApmcFallback(response.data.fallback || false);
        setApmcMessage(response.data.message || "");
      }
    } catch (requestError) {
      console.error("Fetching selected APMC prices failed:", requestError);
      if (priceRequestId.current === requestId) {
        setApmcError(
          requestError.response?.data?.error ||
            "Unable to load APMC prices for this selection.",
        );
      }
    } finally {
      if (priceRequestId.current === requestId) {
        setApmcLoading(false);
      }
    }
  }, []);

  useEffect(
    () => () => {
      priceRequestId.current += 1;
      marketRequestId.current += 1;
      supermarketRequestId.current += 1;
    },
    [],
  );

  const handleProductChange = (event) => {
    const nextProduct = productGroups.find(
      (group) => group.key === event.target.value,
    );
    const nextCommodityId = nextProduct
      ? inferApmcCommodity(nextProduct.name)
      : "";
    setSelectedProductKey(event.target.value);
    if (nextProduct) {
      fetchSupermarketPrices(nextProduct, {
        state: selectedStateName,
        district: selectedDistrictName,
      });
    } else {
      supermarketRequestId.current += 1;
      setSupermarketLoading(false);
      setSupermarketError("");
      setSupermarketWarning("");
      setSupermarketResult(null);
    }
    if (selectedCommodityId !== nextCommodityId || !nextCommodityId) {
      setSelectedCommodityId(nextCommodityId);
      clearMarkets();
      clearApmcPrices();
      if (selectedStateId && selectedDistrictId && nextCommodityId) {
        fetchMarkets(selectedStateId, selectedDistrictId, nextCommodityId);
      }
    }
  };

  const handleApmcProductChange = (event) => {
    setSearch("");
    handleProductChange(event);
  };

  const handleStateChange = (event) => {
    const nextStateId = event.target.value;
    const nextState = geographies.find(
      (state) => String(state.state_id) === nextStateId,
    );
    setSelectedStateId(nextStateId);
    setSelectedDistrictId("");
    clearMarkets();
    clearApmcPrices();
    fetchSupermarketPrices(selectedProduct, {
      state: nextState?.state_name || "",
      district: "",
    });
  };

  const handleDistrictChange = (event) => {
    const nextDistrictId = event.target.value;
    const nextDistrict = districts.find(
      (district) => String(district.district_id) === nextDistrictId,
    );
    setSelectedDistrictId(nextDistrictId);
    clearMarkets();
    clearApmcPrices();
    fetchSupermarketPrices(selectedProduct, {
      state: selectedStateName,
      district: nextDistrict?.district_name || "",
    });
    if (selectedStateId && selectedCommodityId && event.target.value) {
      fetchMarkets(
        selectedStateId,
        event.target.value,
        selectedCommodityId,
      );
    }
  };

  const handleMarketChange = (event) => {
    const marketId = event.target.value;
    setSelectedMarketId(marketId);
    if (
      selectedStateId &&
      selectedDistrictId &&
      selectedCommodityId &&
      marketId
    ) {
      fetchApmcPrices({
        stateId: selectedStateId,
        districtId: selectedDistrictId,
        commodityId: selectedCommodityId,
        marketId,
      });
    } else {
      clearApmcPrices();
    }
  };

  const latestApmcDate =
    apmcPrices.length > 0
      ? new Date(
          Math.max(...apmcPrices.map((item) => new Date(item.date).getTime())),
        )
      : null;
  const apmcDataIsHistorical =
    latestApmcDate &&
    (new Date() - latestApmcDate) / (1000 * 60 * 60 * 24) > 30;

  const clearApmcPrices = () => {
    priceRequestId.current += 1;
    setApmcPrices([]);
    setApmcLoading(false);
    setApmcFallback(false);
    setApmcMessage("");
    setApmcError("");
  };

  const clearMarkets = () => {
    marketRequestId.current += 1;
    setMarkets([]);
    setMarketsLoading(false);
    setMarketsError("");
    setMarketsMessage("");
    setSelectedMarketId("");
  };

  const handleGeographiesRetry = () => {
    setGeographiesLoading(true);
    setGeographiesError("");
    setGeographiesRetryCount((count) => count + 1);
  };

  const handleProductsRetry = () => {
    setLoading(true);
    setError("");
    setProductsRetryCount((count) => count + 1);
  };

  const allValidFarmerProducts = (selectedProduct?.products || []).filter(
    (product) => Number.isFinite(Number(product.price)),
  );
  const farmerSummaryProducts = selectedDistrictName
    ? allValidFarmerProducts.filter(
        (product) =>
          normalizeName(product.district) ===
          normalizeName(selectedDistrictName),
      )
    : allValidFarmerProducts;
  const farmerPrices = farmerSummaryProducts.map((product) =>
    Number(product.price),
  );
  const farmerAverage = farmerPrices.length
    ? farmerPrices.reduce((total, price) => total + price, 0) /
      farmerPrices.length
    : null;
  const supermarketPrices = Array.isArray(supermarketResult?.prices)
    ? supermarketResult.prices
    : [];
  const supermarketLocationLabel = selectedDistrictName
    ? `Retailer records filtered to ${selectedDistrictName}, ${selectedStateName}.`
    : selectedStateName
      ? `Retailer records filtered to ${selectedStateName}; no district filter selected.`
      : "Retailer records are not location-filtered; check each record’s location.";
  const selectedCommodityName = selectedCommodity?.name || "Selected commodity";

  return (
    <>
      <Navbar />
      <main className="price-comparison-page">
        <header className="price-comparison-header">
          <p className="price-eyebrow">PRICE COMPARISON</p>
          <h1>Compare prices for one product</h1>
          <p>
            Compare reported wholesale mandi rates, direct farmer offers and
            public supermarket prices. Each source uses its own clearly labelled
            price unit.
          </p>
        </header>

        <section className="product-selection-panel" aria-label="Product selection">
          <label className="apmc-select-field" htmlFor="marketplace-product">
            <span>Marketplace product</span>
            <select
              id="marketplace-product"
              value={selectedProductKey}
              onChange={handleProductChange}
              disabled={loading || productGroups.length === 0}
            >
              <option value="">
                {loading ? "Loading marketplace products…" : "Select a product"}
              </option>
              {filteredProducts.map((product) => (
                <option key={product.key} value={product.key}>
                  {product.name} · ₹/{product.unit} ·{" "}
                  {product.products.length} farmer listing
                  {product.products.length === 1 ? "" : "s"}
                </option>
              ))}
            </select>
          </label>
          <label className="product-search-field" htmlFor="product-search">
            <span>Find a product</span>
            <input
              id="product-search"
              type="search"
              placeholder="Search marketplace products"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </label>
        </section>

        {loading && (
          <p className="source-state" role="status">
            Loading farmer marketplace products…
          </p>
        )}
        {error && (
          <div className="source-state source-state--error" role="alert">
            <p>{error}</p>
            <button
              type="button"
              className="source-retry-button"
              onClick={handleProductsRetry}
            >
              Retry farmer prices
            </button>
          </div>
        )}
        {productGroups.length === 0 && !loading && !error && (
          <div className="source-state">
            <p>No farmer products are currently available to compare.</p>
          </div>
        )}
        {productGroups.length > 0 && filteredProducts.length === 0 && (
          <div className="source-state">
            <p>No marketplace products match this search.</p>
          </div>
        )}

        {selectedProduct && (
          <>
            <section className="selected-product-heading">
              <div>
                <p className="price-eyebrow">SELECTED MARKETPLACE PRODUCT</p>
                <h2>{selectedProduct.name}</h2>
                <p>
                  Farmer selling prices are shown per {selectedProduct.unit}.
                  Wholesale and retail data are labelled separately and are not
                  assumed to be like-for-like.
                </p>
              </div>
              <span className="product-listing-count">
                {farmerSummaryProducts.length} farmer listing
                {farmerSummaryProducts.length === 1 ? "" : "s"}
              </span>
            </section>

            <section className="apmc-selection-panel" aria-label="APMC filters">
              <div className="apmc-panel-heading">
                <div>
                  <p className="price-eyebrow">APMC MARKET FILTERS</p>
                  <h2>Select a market for wholesale rates</h2>
                </div>
                <p>
                  {selectedCommodity
                    ? `${selectedProduct.name} — APMC benchmark: ${selectedCommodity.name}.`
                    : `${selectedProduct.name} — no supported APMC benchmark is available.`}
                </p>
              </div>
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
                      {geographiesLoading ? "Loading states…" : "Select state"}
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
                  <span>Farmer-listed product for APMC comparison</span>
                  <select
                    id="apmc-commodity"
                    value={selectedProductKey}
                    onChange={handleApmcProductChange}
                  >
                    <option value="">Select a marketplace product</option>
                    {productGroups.map((productGroup) => {
                      const commodityId = inferApmcCommodity(productGroup.name);
                      const benchmark = APMC_COMMODITIES.find(
                        (commodity) =>
                          String(commodity.id) === commodityId,
                      );
                      const listingCount = productGroup.products.length;
                      const unitLabel = productGroup.unit
                        ? `₹/${productGroup.unit}`
                        : "unit not provided";
                      const benchmarkLabel = benchmark
                        ? `APMC benchmark: ${benchmark.name}`
                        : "APMC benchmark unavailable";

                      return (
                        <option
                          key={productGroup.key}
                          value={productGroup.key}
                        >
                          {productGroup.name} · {unitLabel} · {listingCount}{" "}
                          farmer listing{listingCount === 1 ? "" : "s"} —{" "}
                          {benchmarkLabel}
                        </option>
                      );
                    })}
                  </select>
                </label>
                <label className="apmc-select-field" htmlFor="apmc-market">
                  <span>APMC market</span>
                  <select
                    id="apmc-market"
                    value={selectedMarketId}
                    onChange={handleMarketChange}
                    disabled={
                      !selectedCommodityId ||
                      marketsLoading ||
                      markets.length === 0
                    }
                  >
                    <option value="">
                      {marketsLoading ? "Loading markets…" : "Select market"}
                    </option>
                    {markets.map((market) => (
                      <option key={market.market_id} value={market.market_id}>
                        {market.market_name}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              {(geographiesError || marketsError) && (
                <div className="source-state source-state--error" role="alert">
                  <p>{geographiesError || marketsError}</p>
                  {geographiesError && (
                    <button
                      type="button"
                      className="source-retry-button"
                      onClick={handleGeographiesRetry}
                    >
                      Retry geography lookup
                    </button>
                  )}
                  {marketsError && (
                    <button
                      type="button"
                      className="source-retry-button"
                      onClick={() =>
                        fetchMarkets(
                          selectedStateId,
                          selectedDistrictId,
                          selectedCommodityId,
                        )
                      }
                    >
                      Retry market lookup
                    </button>
                  )}
                </div>
              )}
              {!geographiesError && marketsMessage && (
                <p className="apmc-selection-message">{marketsMessage}</p>
              )}
              {geographies.length === 0 &&
                !geographiesLoading &&
                !geographiesError && (
                  <p className="apmc-selection-message">
                    No APMC states and districts are currently available.
                  </p>
                )}
              <p className="apmc-selection-summary">
                {selectedCommodity
                  ? selectedState && selectedDistrict
                    ? `${selectedState.state_name} · ${selectedDistrict.district_name} · ${selectedCommodity.name}${
                        selectedMarket ? ` · ${selectedMarket.market_name}` : ""
                      }`
                    : "Choose a district and market for this APMC benchmark."
                  : selectedState && selectedDistrict
                    ? `${selectedState.state_name} · ${selectedDistrict.district_name}`
                    : "Choose a district for APMC comparison."}
              </p>
            </section>

            <section
              className="comparison-columns"
              aria-label={`${selectedProduct.name} price comparison`}
            >
              <article className="comparison-source-card comparison-source-card--apmc">
                <header className="comparison-source-header">
                  <span className="source-badge">WHOLESALE · CEDA AGMARKNET</span>
                  <h3>APMC / Mandi prices</h3>
                  <p>
                    {selectedCommodity
                      ? `${selectedProduct.name} — APMC benchmark: ${selectedCommodity.name}${
                          selectedMarket
                            ? ` · ${selectedMarket.market_name} · ${selectedDistrictName} · ${selectedStateName}`
                            : ""
                        }`
                      : `${selectedProduct.name} — APMC benchmark unavailable`}
                  </p>
                </header>
                <div className="comparison-source-content" aria-live="polite">
                  {geographiesLoading && (
                    <p className="source-state" role="status">
                      Loading available APMC locations…
                    </p>
                  )}
                  {apmcLoading && (
                    <p className="source-state" role="status">
                      Loading {selectedCommodityName} wholesale prices…
                    </p>
                  )}
                  {!apmcLoading && apmcError && (
                    <div className="source-state source-state--error" role="alert">
                      <p>{apmcError}</p>
                      <button
                        type="button"
                        className="source-retry-button"
                        onClick={() =>
                          fetchApmcPrices({
                            stateId: selectedStateId,
                            districtId: selectedDistrictId,
                            commodityId: selectedCommodityId,
                            marketId: selectedMarketId,
                          })
                        }
                      >
                        Retry APMC prices
                      </button>
                    </div>
                  )}
                  {!apmcLoading && !apmcError && apmcFallback && apmcMessage && (
                    <p className="source-notice">{apmcMessage}</p>
                  )}
                  {!selectedCommodity && (
                    <p className="source-state">
                      No supported APMC benchmark is available for this
                      farmer-listed product. APMC prices cannot be compared.
                    </p>
                  )}
                  {!apmcLoading &&
                    !apmcError &&
                    selectedCommodity &&
                    apmcPrices.length === 0 && (
                      <p className="source-state">
                        {selectedMarket
                          ? apmcMessage ||
                            `No ${selectedCommodityName} wholesale records are available for ${selectedMarket.market_name}.`
                          : "Choose an APMC district and market to see reported rates. A market with no returned records will be identified here."}
                      </p>
                    )}
                  {!apmcLoading && !apmcError && apmcPrices.length > 0 && (
                    <>
                      {apmcDataIsHistorical && latestApmcDate && (
                        <p className="source-notice source-notice--stale">
                          Historical observation — latest available{" "}
                          {formatDate(latestApmcDate.toISOString())}. This is
                          not a live quote.
                        </p>
                      )}
                      {apmcPrices
                        .slice()
                        .sort(
                          (a, b) => new Date(b.date) - new Date(a.date),
                        )
                        .map((record, index) => (
                          <section
                            className="apmc-price-record"
                            key={`${record.commodity_id}-${record.date}-${index}`}
                          >
                            <div className="record-heading">
                              <strong>{record.commodity}</strong>
                              <span>{formatDate(record.date)}</span>
                            </div>
                            <dl className="comparison-metrics">
                              <div>
                                <dt>Minimum · ₹/quintal</dt>
                                <dd>
                                  {formatPrice(record.min_price)}
                                  <small>
                                    {formatPrice(Number(record.min_price) / 100)}{" "}
                                    /kg
                                  </small>
                                </dd>
                              </div>
                              <div>
                                <dt>Maximum · ₹/quintal</dt>
                                <dd>
                                  {formatPrice(record.max_price)}
                                  <small>
                                    {formatPrice(Number(record.max_price) / 100)}{" "}
                                    /kg
                                  </small>
                                </dd>
                              </div>
                              <div className="metric-highlight">
                                <dt>Modal · ₹/quintal</dt>
                                <dd>
                                  {formatPrice(record.modal_price)}
                                  <small>
                                    {formatPrice(
                                      Number(record.modal_price) / 100,
                                    )}{" "}
                                    /kg
                                  </small>
                                </dd>
                              </div>
                            </dl>
                            <small>
                              {record.market || selectedMarket?.market_name} ·
                              CEDA AGMARKNET · observation{" "}
                              {formatDate(record.date)}
                            </small>
                          </section>
                        ))}
                    </>
                  )}
                </div>
                <footer className="source-card-footer">
                  <span>APMC wholesale rate · ₹/quintal and ₹/kg</span>
                  {selectedMarket && (
                    <button
                      type="button"
                      className="source-retry-button"
                      onClick={() =>
                        fetchApmcPrices({
                          stateId: selectedStateId,
                          districtId: selectedDistrictId,
                          commodityId: selectedCommodityId,
                          marketId: selectedMarketId,
                        })
                      }
                      disabled={apmcLoading}
                    >
                      {apmcLoading ? "Refreshing…" : "Refresh"}
                    </button>
                  )}
                </footer>
              </article>

              <article className="comparison-source-card comparison-source-card--farmer">
                <header className="comparison-source-header">
                  <span className="source-badge">DIRECT FARMER SELLING PRICE</span>
                  <h3>Farmer’s Online Granary</h3>
                  <p>
                    {farmerSummaryProducts.length} listing
                    {farmerSummaryProducts.length === 1 ? "" : "s"} in the
                    price summary · farmer state is not recorded
                  </p>
                </header>
                <div className="comparison-source-content">
                  <p className="source-notice">
                    {selectedDistrictName
                      ? `Summary includes listings in ${selectedDistrictName}. Farmer profiles do not expose state, so state alignment cannot be confirmed. Listings with another or unspecified district are excluded from the summary.`
                      : selectedStateName
                        ? `Farmer profiles expose district but not state. Listings are not scoped to ${selectedStateName}; the summary includes all available districts.`
                        : "No district filter is selected. The summary includes listings across available districts; farmer state is not recorded."}
                  </p>
                  {allValidFarmerProducts.length === 0 ? (
                    <p className="source-state">
                      No valid farmer listing prices are available for this
                      product.
                    </p>
                  ) : (
                    <>
                      {farmerSummaryProducts.length > 0 ? (
                        <>
                          <dl className="comparison-metrics">
                            <div className="metric-highlight">
                              <dt>Lowest · ₹/{selectedProduct.unit}</dt>
                              <dd>{formatPrice(Math.min(...farmerPrices))}</dd>
                            </div>
                            <div>
                              <dt>Highest · ₹/{selectedProduct.unit}</dt>
                              <dd>{formatPrice(Math.max(...farmerPrices))}</dd>
                            </div>
                            <div>
                              <dt>Average · ₹/{selectedProduct.unit}</dt>
                              <dd>{formatPrice(farmerAverage)}</dd>
                            </div>
                          </dl>
                          {normalizePricePerKg(
                            farmerAverage,
                            selectedProduct.unit,
                          ) !== null && (
                            <p className="normalized-price">
                              Average normalized:{" "}
                              {formatPrice(
                                normalizePricePerKg(
                                  farmerAverage,
                                  selectedProduct.unit,
                                ),
                              )}{" "}
                              /kg
                            </p>
                          )}
                        </>
                      ) : (
                        <p className="source-state">
                          No farmer listings match the selected district. Other
                          listings are shown below but excluded from the price
                          summary.
                        </p>
                      )}
                      <ul className="farmer-list">
                        {allValidFarmerProducts.map((product) => {
                          const matchesDistrict =
                            selectedDistrictName &&
                            normalizeName(product.district) ===
                              normalizeName(selectedDistrictName);
                          const farmerLocationStatus = selectedDistrictName
                            ? matchesDistrict
                              ? `District matches ${selectedDistrictName}; state unknown`
                              : product.district
                                ? `${product.district}; outside selected district`
                                : "District unspecified; excluded from summary"
                            : product.district
                              ? `${product.district}; state unknown`
                              : "Location unspecified";

                          return (
                            <li className="farmer-listing" key={product.id}>
                              <div>
                                <strong>{product.seller_name || "Farmer"}</strong>
                                <span>
                                  {farmerLocationStatus} ·{" "}
                                  {formatQuantity(product.quantity, product.unit)}{" "}
                                  available
                                </span>
                              </div>
                              <strong className="farmer-listing-price">
                                {formatPrice(product.price)} / {product.unit}
                              </strong>
                            </li>
                          );
                        })}
                      </ul>
                    </>
                  )}
                </div>
                <footer className="source-card-footer">
                  <span>
                    Direct farmer selling price · ₹/{selectedProduct.unit}
                  </span>
                </footer>
              </article>

              <article className="comparison-source-card comparison-source-card--retail">
                <header className="comparison-source-header">
                  <span className="source-badge">PUBLIC RETAIL PRICE RECORDS</span>
                  <h3>Supermarket retail prices</h3>
                  <p>{supermarketLocationLabel} Active, non-expired records only.</p>
                </header>
                <div
                  className="comparison-source-content"
                  aria-live="polite"
                  aria-busy={supermarketLoading}
                >
                  {supermarketLoading && (
                    <p className="source-state" role="status">
                      Loading matched supermarket prices…
                    </p>
                  )}
                  {!supermarketLoading && supermarketWarning && (
                    <p className="source-notice" role="status">
                      {supermarketWarning}
                    </p>
                  )}
                  {!supermarketLoading && supermarketError && (
                    <div className="source-state source-state--error" role="alert">
                      <p>{supermarketError}</p>
                      <button
                        type="button"
                        className="source-retry-button"
                        onClick={() =>
                          fetchSupermarketPrices(selectedProduct, {
                            state: selectedStateName,
                            district: selectedDistrictName,
                          })
                        }
                      >
                        Retry supermarket prices
                      </button>
                    </div>
                  )}
                  {!supermarketLoading &&
                    !supermarketError &&
                    supermarketResult &&
                    supermarketPrices.length === 0 && (
                      <p className="source-state">
                      {getSupermarketEmptyMessage(supermarketResult)}
                      </p>
                    )}
                  {!supermarketLoading &&
                    !supermarketError &&
                    supermarketPrices.length > 0 && (
                      <div className="retailer-list">
                        {supermarketPrices.map((price) => {
                          const location = [
                            price.state,
                            price.district,
                            price.pincode ? `PIN ${price.pincode}` : "",
                          ].filter(Boolean);
                          const sourceLabel =
                            price.source_type === "manual"
                              ? "Manual-only record · not a live feed"
                              : price.source_type === "automatic"
                                ? "Automatically sourced record"
                                : "Source type unavailable";
                          const freshnessLabel =
                            price.freshness_status === "current"
                              ? "Current"
                              : price.freshness_status === "stale"
                                ? "Stale · verify this price"
                                : "Freshness unavailable";
                          const normalizedPrice =
                            price.normalized_price_per_kg;
                          const retailPriceType =
                            price.price_type === "online"
                              ? "Online"
                              : price.price_type === "physical_store"
                                ? "Physical store"
                                : price.price_type;
                          const farmerListingLocationStatus =
                            selectedDistrictName
                              ? price.matched_farmer_district &&
                                normalizeName(price.matched_farmer_district) ===
                                  normalizeName(selectedDistrictName)
                                ? `Farmer listing district matches ${selectedDistrictName}; state unknown`
                                : price.matched_farmer_district
                                  ? `Farmer listing is in ${price.matched_farmer_district}, outside the selected district`
                                  : "Farmer listing district unspecified"
                              : selectedStateName
                                ? price.matched_farmer_district
                                  ? `${price.matched_farmer_district}; farmer state unavailable, so state match cannot be verified`
                                  : "Farmer listing location unspecified"
                                : price.matched_farmer_district
                                  ? `${price.matched_farmer_district}; farmer state unknown`
                                  : "Farmer listing location unspecified";

                          return (
                            <section
                              className="retailer-record"
                              key={price.id}
                            >
                              <div className="retailer-record-heading">
                                <strong>
                                  {price.retailer_name || "Retailer unavailable"}
                                </strong>
                                <span
                                  className={`freshness-badge freshness-badge--${price.freshness_status || "unknown"}`}
                                >
                                  {freshnessLabel}
                                </span>
                              </div>
                              <p className="retailer-product-name">
                                {price.product_name ||
                                  "Product name unavailable in API record"}
                              </p>
                              <p>
                                <strong>Matched farmer listing:</strong>{" "}
                                {price.matched_farmer_name || "Farmer"} ·{" "}
                                {price.matched_product_name} (listing #
                                {price.matched_listing_id}) ·{" "}
                                {farmerListingLocationStatus}
                              </p>
                              {(price.brand || price.variety) && (
                                <p>
                                  {[price.brand, price.variety]
                                    .filter(Boolean)
                                    .join(" · ")}
                                </p>
                              )}
                              <dl className="retailer-details">
                                <div>
                                  <dt>Pack</dt>
                                  <dd>
                                    {price.pack_size} {price.pack_unit}
                                  </dd>
                                </div>
                                <div>
                                  <dt>Pack price</dt>
                                  <dd>{formatPrice(price.pack_price)}</dd>
                                </div>
                                {normalizedPrice !== null &&
                                  normalizedPrice !== undefined && (
                                    <div className="metric-highlight">
                                      <dt>Normalized retail · ₹/kg</dt>
                                      <dd>{formatPrice(normalizedPrice)}</dd>
                                    </div>
                                  )}
                              </dl>
                              <p>
                                <strong>Price type:</strong>{" "}
                                {retailPriceType || "Not provided"}
                              </p>
                              <p>
                                <strong>Location:</strong>{" "}
                                {location.length
                                  ? location.join(", ")
                                  : "Unspecified; location cannot be compared"}
                              </p>
                              <p>
                                <strong>Source:</strong> {sourceLabel}
                              </p>
                              <p>
                                <strong>Checked:</strong>{" "}
                                {formatDate(price.date_checked)}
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
                            </section>
                          );
                        })}
                      </div>
                    )}
                </div>
                <footer className="source-card-footer">
                  <span>
                    Retail pack price and normalized ₹/kg when pack units allow
                    conversion
                  </span>
                  <button
                    type="button"
                    className="source-retry-button"
                    onClick={() =>
                      fetchSupermarketPrices(selectedProduct, {
                        state: selectedStateName,
                        district: selectedDistrictName,
                      })
                    }
                    disabled={supermarketLoading}
                  >
                    {supermarketLoading ? "Refreshing…" : "Refresh"}
                  </button>
                </footer>
              </article>
            </section>

            <p className="price-disclaimer">
              APMC values are wholesale observations and may be historical;
              farmer prices are direct seller offers; supermarket prices are
              retail pack records returned by the public API. Compare price
              types and units carefully. Retailer or market prices appear only
              when matching records are available.
            </p>
          </>
        )}
      </main>
    </>
  );
}

export default PriceComparison;
