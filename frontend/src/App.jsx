
import Checkout from "./pages/Checkout";
import PriceComparison from "./pages/PriceComparison";
import Cart from "./pages/Cart";
import FarmerDashboard from "./pages/FarmerDashboard";
import Navbar from "./components/Navbar";
import { useEffect, useState } from "react";
import API from "./api";
import "./App.css";

import {
  BrowserRouter,
  Routes,
  Route,
  Link,
  Navigate,
  useSearchParams,
} from "react-router-dom";

import ProductDetails from "./pages/ProductDetails";
import FarmerProfileHub from "./pages/FarmerProfileHub";
import FarmerPublicProfile from "./pages/FarmerPublicProfile";
import Login from "./pages/Login";
import Register from "./pages/Register";
import ForgotPassword from "./pages/ForgotPassword";
import CustomerDashboard from "./pages/CustomerDashboard";
import HarvestDemandPlanner from "./pages/HarvestDemandPlanner";
import AdminDashboard from "./pages/AdminDashboard";
import GranaryAssistant from "./components/GranaryAssistant";
import {
  formatQuantity,
  isWeightUnit,
  minimumQuantity,
} from "./utils/quantity";

const CATEGORY_PILLS = [
  { value: "", label: "All" },
  { value: "pulses", label: "Pulses" },
  { value: "millets", label: "Millets" },
  { value: "cereals", label: "Cereals" },
];

function AdminRoute({ children }) {
  const isAdmin =
    localStorage.getItem("role") === "admin" &&
    Boolean(localStorage.getItem("token"));

  return isAdmin ? children : <Navigate to="/login" replace />;
}

function MarketplacePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlSearch = searchParams.get("search") || "";

  const [products, setProducts] = useState([]);
  const [search, setSearch] = useState(urlSearch);
  const [category, setCategory] = useState("");
  const [district, setDistrict] = useState("");
  const [ordering, setOrdering] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [cardFeedback, setCardFeedback] = useState({});

  useEffect(() => {
    setSearch(urlSearch);
  }, [urlSearch]);

  useEffect(() => {
    const params = {};

    if (search.trim()) params.search = search.trim();
    if (category) params.category = category;
    if (district.trim()) params.district = district.trim();
    if (ordering) params.ordering = ordering;

    setLoading(true);
    setError("");

    API.get("products/", { params })
      .then((response) => {
        setProducts(response.data);
      })
      .catch((err) => {
        console.error("Product fetching failed:", err);
        setError("Unable to load products. Please try again.");
      })
      .finally(() => {
        setLoading(false);
      });
  }, [search, category, district, ordering]);

  const handleSearchChange = (value) => {
    setSearch(value);
    const nextParams = new URLSearchParams(searchParams);

    if (value.trim()) {
      nextParams.set("search", value);
    } else {
      nextParams.delete("search");
    }

    setSearchParams(nextParams, { replace: true });
  };

  const clearAllFilters = () => {
    setSearch("");
    setCategory("");
    setDistrict("");
    setOrdering("");

    const nextParams = new URLSearchParams(searchParams);
    nextParams.delete("search");
    setSearchParams(nextParams, { replace: true });
  };

  const showCardMessage = (productId, text, isError = false) => {
    setCardFeedback((prev) => ({
      ...prev,
      [productId]: { text, isError },
    }));

    setTimeout(() => {
      setCardFeedback((prev) => {
        const next = { ...prev };
        delete next[productId];
        return next;
      });
    }, 2200);
  };

  const handleAddToCart = (e, product) => {
    e.preventDefault();
    e.stopPropagation();

    const selectedQuantity = minimumQuantity(product.unit);
    const availableStock = Number(product.quantity);

    if (availableStock < selectedQuantity) {
      showCardMessage(
        product.id,
        isWeightUnit(product.unit)
          ? "At least 20 kg is required to order this product."
          : "Out of stock.",
        true,
      );
      return;
    }

    let existingCart;

    try {
      existingCart = JSON.parse(localStorage.getItem("cart") || "[]");

      if (!Array.isArray(existingCart)) {
        existingCart = [];
      }
    } catch {
      existingCart = [];
    }

    const existingItem = existingCart.find(
      (item) => Number(item.product) === Number(product.id)
    );

    if (existingItem) {
      if (existingItem.unit && existingItem.unit !== product.unit) {
        showCardMessage(
          product.id,
          "The selling unit changed. Remove this cart item and add it again.",
          true,
        );
        return;
      }

      const currentQuantity = Number(existingItem.quantity);
      if (currentQuantity < minimumQuantity(product.unit)) {
        showCardMessage(
          product.id,
          isWeightUnit(product.unit)
            ? "Update the cart quantity to at least 20 kg."
            : "The cart quantity is invalid.",
          true,
        );
        return;
      }

      const updatedQuantity = currentQuantity + selectedQuantity;

      if (updatedQuantity > availableStock) {
        showCardMessage(product.id, "Not enough stock available.", true);
        return;
      }

      existingItem.quantity = updatedQuantity;
      existingItem.stock = availableStock;
    } else {
      existingCart.push({
        product: product.id,
        name: product.name,
        price: Number(product.price),
        unit: product.unit,
        quantity: selectedQuantity,
        image: product.image,
        seller_name: product.seller_name,
        stock: availableStock,
      });
    }

    try {
      localStorage.setItem("cart", JSON.stringify(existingCart));
      window.dispatchEvent(new Event("cartUpdated"));
      showCardMessage(product.id, "✓ Added to cart", false);
    } catch (err) {
      console.error("Cart saving failed:", err);
      showCardMessage(product.id, "Unable to save product to cart.", true);
    }
  };

  return (
    <div className="app marketplace-page">
      <Navbar />

      <section className="market-hero">
        <div className="market-hero-inner">
          <div className="market-hero-content">
            <span className="market-hero-label">
              <span>●</span> KARNATAKA FARMER MARKETPLACE
            </span>

            <h1>Fresh &amp; Quality Grains from Karnataka Farmers</h1>

            <p className="market-hero-subtitle">
              Direct from Farms to Your Home
            </p>

            <a href="#market-products" className="market-hero-button">
              Explore Products <span>↓</span>
            </a>
          </div>

          <aside className="market-hero-karnataka-card">
            <span className="market-hero-card-eyebrow">
              SUPPORTING LOCAL GROWERS
            </span>
            <h3>Grown Across Karnataka</h3>
            <p>
              Connect directly with verified farmers across Karnataka districts
              for authentic pulses, millets, and cereals without middlemen.
            </p>
            <div className="market-hero-highlights">
              <div>
                <strong>100%</strong>
                <span>Farm-Direct</span>
              </div>
              <div>
                <strong>Verified</strong>
                <span>Local Sellers</span>
              </div>
              <div>
                <strong>Fair</strong>
                <span>Farmer Pricing</span>
              </div>
            </div>
          </aside>
        </div>
      </section>

      <main className="market-main" id="market-products">
        <section className="market-section-heading">
          <div>
            <span className="market-section-eyebrow">
              THE FARMER&apos;S MARKET
            </span>
            <h2>Explore Fresh Produce</h2>
            <p>
              Browse pulses, millets, and cereals directly from Karnataka farms.
            </p>
          </div>

          <div className="market-product-count">
            <span>🌾</span>
            <div>
              <strong>{products.length}</strong>
              <p>Products available</p>
            </div>
          </div>
        </section>

        <section className="market-filter-panel">
          <div
            className="market-category-pills"
            role="group"
            aria-label="Category filter"
          >
            {CATEGORY_PILLS.map((pill) => (
              <button
                key={pill.label}
                type="button"
                className={`market-category-pill${
                  category === pill.value ? " is-active" : ""
                }`}
                onClick={() => setCategory(pill.value)}
              >
                {pill.label}
              </button>
            ))}
          </div>

          <div className="market-filter-controls">
            <div className="market-filter-item">
              <label htmlFor="market-search-input">Search</label>
              <input
                id="market-search-input"
                type="text"
                placeholder="Search pulses, millets, cereals..."
                value={search}
                onChange={(e) => handleSearchChange(e.target.value)}
              />
            </div>

            <div className="market-filter-item">
              <label htmlFor="market-district-input">District</label>
              <input
                id="market-district-input"
                type="text"
                placeholder="Filter by district"
                value={district}
                onChange={(e) => setDistrict(e.target.value)}
              />
            </div>

            <div className="market-filter-item">
              <label htmlFor="market-sort-select">Sort by price</label>
              <select
                id="market-sort-select"
                value={ordering}
                onChange={(e) => setOrdering(e.target.value)}
              >
                <option value="">Default sorting</option>
                <option value="price">Price: Low to High</option>
                <option value="-price">Price: High to Low</option>
              </select>
            </div>
          </div>

          {(search || category || district || ordering) && (
            <button
              type="button"
              className="market-clear-filters"
              onClick={clearAllFilters}
            >
              Clear filters ×
            </button>
          )}
        </section>

        {loading && (
          <div className="market-message">
            <span>🌱</span>
            <h3>Gathering fresh products...</h3>
            <p>Please wait while we load the marketplace.</p>
          </div>
        )}

        {error && (
          <div className="market-message market-error">
            <span>⚠️</span>
            <h3>Something went wrong</h3>
            <p>{error}</p>
            <button type="button" onClick={() => setSearch((prev) => prev)}>
              Try again
            </button>
          </div>
        )}

        {!loading && !error && products.length === 0 && (
          <div className="market-message">
            <span>🧺</span>
            <h3>No products found</h3>
            <p>
              Try adjusting your filters or searching for another product.
            </p>
            <button type="button" onClick={clearAllFilters}>
              Explore all products
            </button>
          </div>
        )}

        {!loading && !error && products.length > 0 && (
          <div className="market-product-grid">
            {products.map((product) => {
              const farmName = product.farm_name?.trim();
              const farmerLocation = [product.village, product.district]
                .map((part) => part?.trim())
                .filter(Boolean)
                .join(", ");

              const inStock = Number(product.quantity) > 0;
              const canOrder =
                Number(product.quantity) >= minimumQuantity(product.unit);
              const feedback = cardFeedback[product.id];

              return (
                <Link
                  to={`/product/${product.id}`}
                  className="market-product-card"
                  key={product.id}
                >
                  <div className="market-product-image-wrapper">
                    {product.image ? (
                      <img
                        src={
                          product.image.startsWith("http")
                            ? product.image
                            : `http://127.0.0.1:8000${product.image}`
                        }
                        alt={product.name}
                        className="market-product-image"
                      />
                    ) : (
                      <div className="market-no-image">
                        <span>🌾</span>
                        <p>Farm fresh</p>
                      </div>
                    )}

                    <span className="market-category-badge">
                      {product.category}
                    </span>

                    <span
                      className={`market-availability-badge ${
                        inStock ? "in-stock" : "out-of-stock"
                      }`}
                    >
                      {inStock ? "Available" : "Out of Stock"}
                    </span>
                  </div>

                  <div className="market-product-details">
                    <div className="market-product-name-row">
                      <h3>{product.name}</h3>
                    </div>

                    <div className="market-product-price">
                      <strong>₹{product.price}</strong>
                      <span>/ {product.unit}</span>
                    </div>

                    <div className="market-product-quantity">
                      <span>📦</span>
                      {formatQuantity(product.quantity, product.unit)} available
                    </div>

                    <div className="market-farmer-info">
                      <span className="market-farmer-icon">👨‍🌾</span>
                      <div className="market-farmer-meta">
                        <div className="market-farmer-name-row">
                          <strong>{product.seller_name}</strong>
                          {product.is_verified_farmer === true && (
                            <span className="market-verified-badge">
                              ✓ Verified
                            </span>
                          )}
                        </div>

                        {farmName && (
                          <span className="market-farmer-farm">
                            {farmName}
                          </span>
                        )}

                        {farmerLocation && (
                          <span className="market-farmer-location">
                            📍 {farmerLocation}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="market-card-actions">
                      <button
                        type="button"
                        className="market-add-cart-btn"
                        disabled={!canOrder}
                        onClick={(e) => handleAddToCart(e, product)}
                      >
                        {!inStock
                          ? "Out of Stock"
                          : canOrder
                            ? `🛒 Add ${formatQuantity(
                                minimumQuantity(product.unit),
                                product.unit,
                              )}`
                          : isWeightUnit(product.unit)
                            ? "Minimum order is 20 kg"
                            : "Unavailable"}
                      </button>

                      <span className="market-view-link">Details →</span>
                    </div>

                    {feedback && (
                      <p
                        className={`market-card-feedback${
                          feedback.isError ? " is-error" : ""
                        }`}
                      >
                        {feedback.text}
                      </p>
                    )}
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </main>

      <footer className="market-footer">
        <div className="market-footer-brand">
          <span>🌾</span>
          <strong>Farmer&apos;s Online Granary</strong>
        </div>
        <p>
          Connecting Karnataka farmers and customers, one harvest at a time.
        </p>
        <span className="market-footer-copy">
          © Farmer&apos;s Online Granary
        </span>
      </footer>
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<MarketplacePage />} />
        <Route path="/product/:id" element={<ProductDetails />} />
        <Route path="/farmers" element={<FarmerProfileHub />} />
        <Route path="/farmers/:id" element={<FarmerPublicProfile />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/customer/dashboard" element={<CustomerDashboard />} />
        <Route path="/farmer/dashboard" element={<FarmerDashboard />} />

        <Route
          path="/admin-dashboard"
          element={
            <AdminRoute>
              <AdminDashboard />
            </AdminRoute>
          }
        />

        <Route path="/cart" element={<Cart />} />
        <Route path="/checkout" element={<Checkout />} />
        <Route path="/price-comparison" element={<PriceComparison />} />

        {/* Harvest Demand Planner */}
        <Route
          path="/harvest-planner"
          element={<HarvestDemandPlanner />}
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <GranaryAssistant />
    </BrowserRouter>
  );
}

export default App;
