import { useEffect, useMemo, useState } from "react";
import API from "../api";
import Navbar from "../components/Navbar";
import "./PriceComparison.css";

function PriceComparison() {
  const [products, setProducts] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [apmcPrices, setApmcPrices] = useState([]);
  const [apmcError, setApmcError] = useState("");
  const [apmcFallback, setApmcFallback] = useState(false);
  const [apmcMessage, setApmcMessage] = useState("");
  useEffect(() => {
    const fetchComparisonData = async () => {
      try {
        const response = await API.get("products/");
        setProducts(response.data);
      } catch (err) {
        console.error("Fetching seller prices failed:", err);
        setError("Unable to load farmer prices.");
      }

      try {
        const response = await API.get("market-prices/apmc/");

        setApmcPrices(response.data.prices || []);
        setApmcFallback(response.data.fallback || false);
        setApmcMessage(response.data.message || "");
      } catch (err) {
        console.error("Fetching APMC prices failed:", err);
        setApmcError("Unable to load official APMC prices.");
      } finally {
        setLoading(false);
      }
    };

    fetchComparisonData();
  }, []);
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
        {apmcError && <p className="price-error">{apmcError}</p>}

        <section className="apmc-section">
          <div className="apmc-section-header">
            <div>
              <p className="price-eyebrow">OFFICIAL MARKET DATA</p>
              <h2>Hubli APMC Prices</h2>
              <p>Wholesale prices reported by CEDA AGMARKNET.</p>
            </div>
          </div>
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
          {apmcPrices.length === 0 ? (
            <p>No APMC price records available for this period.</p>
          ) : (
            <div className="apmc-price-grid">
              {apmcGroups
                .filter((group) =>
                  group.commodity.toLowerCase().includes(search.toLowerCase()),
                )
                .map((group) => (
                  <div className="apmc-price-card" key={group.commodity}>
                    <h3>{group.commodity}</h3>
                    <p>Hubli (Amaragol) APMC</p>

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
                    .map((product) => (
                      <div className="crop-seller-row" key={product.id}>
                        <div>
                          <strong>{product.seller_name || "Farmer"}</strong>
                          <span>
                            {Number(product.quantity)} {product.unit} available
                          </span>
                        </div>

                        <strong className="crop-seller-price">
                          {formatPrice(Number(product.price))} / {product.unit}
                        </strong>
                      </div>
                    ))}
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
