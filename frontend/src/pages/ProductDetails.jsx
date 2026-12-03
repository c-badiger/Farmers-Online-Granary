import { useEffect, useState } from "react";
import { Link, useParams, useNavigate } from "react-router-dom";
import API from "../api";
import Navbar from "../components/Navbar";
import "./ProductDetails.css";

function ProductDetails() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [product, setProduct] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [quantity, setQuantity] = useState(1);
  const [cartMessage, setCartMessage] = useState("");

  useEffect(() => {
    setLoading(true);
    setError("");

    API.get(`products/${id}/`)
      .then((response) => {
        setProduct(response.data);
      })
      .catch((err) => {
        console.error("Product details failed:", err);
        setError("Unable to load product details.");
      })
      .finally(() => {
        setLoading(false);
      });
  }, [id]);

  if (loading) {
    return (
      <div className="details-page">
        <Navbar />
        <main className="details-container">
          <div className="details-state-card">
            <div className="details-state-icon">🌱</div>
            <h2>Loading product details...</h2>
            <p>Please wait while we fetch fresh produce information.</p>
          </div>
        </main>
      </div>
    );
  }

  if (error) {
    return (
      <div className="details-page">
        <Navbar />
        <main className="details-container">
          <div className="details-state-card is-error">
            <div className="details-state-icon">⚠️</div>
            <h2>Something went wrong</h2>
            <p>{error}</p>
            <Link to="/" className="details-back-link">
              ← Back to Marketplace
            </Link>
          </div>
        </main>
      </div>
    );
  }

  if (!product) {
    return (
      <div className="details-page">
        <Navbar />
        <main className="details-container">
          <div className="details-state-card">
            <div className="details-state-icon">🌾</div>
            <h2>Product not found</h2>
            <p>This listing may have been removed or is no longer available.</p>
            <Link to="/" className="details-back-link">
              ← Back to Marketplace
            </Link>
          </div>
        </main>
      </div>
    );
  }

  const imageUrl = product.image
    ? product.image.startsWith("http")
      ? product.image
      : `http://127.0.0.1:8000${product.image}`
    : null;

  const farmName = product.farm_name?.trim();
  const farmerLocation = [product.village, product.district]
    .map((part) => part?.trim())
    .filter(Boolean)
    .join(", ");

  const availableStock = Number(product.quantity);
  const inStock = availableStock > 0;
  const numericQuantity = Number(quantity) || 1;

  const handleStepQuantity = (delta) => {
    const next = numericQuantity + delta;
    if (next < 1 || next > availableStock) return;
    setQuantity(next);
    setCartMessage("");
  };

  const handleAddToCart = () => {
    const selectedQuantity = Number(quantity);

    if (
      !Number.isInteger(selectedQuantity) ||
      selectedQuantity <= 0 ||
      selectedQuantity > availableStock
    ) {
      setCartMessage("Please enter a valid available quantity.");
      return;
    }

    let existingCart = [];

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
      const updatedQuantity =
        Number(existingItem.quantity) + selectedQuantity;

      if (updatedQuantity > availableStock) {
        setCartMessage("Not enough stock available.");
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
      navigate("/cart");
    } catch (err) {
      console.error("Cart saving failed:", err);
      setCartMessage("Unable to save product to cart.");
    }
  };

  return (
    <div className="details-page">
      <Navbar />

      <main className="details-container">
        <Link to="/" className="details-back-link">
          ← Back to Marketplace
        </Link>

        <div className="details-card">
          <div className="details-media">
            {imageUrl ? (
              <img
                src={imageUrl}
                alt={product.name}
                className="details-image"
              />
            ) : (
              <div className="details-no-image">
                <span>🌾</span>
                <p>Farm fresh produce</p>
              </div>
            )}
          </div>

          <div className="details-info">
            <div className="details-badges">
              <span className="details-category">{product.category}</span>
              <span
                className={`details-stock-badge ${
                  inStock ? "in-stock" : "out-of-stock-badge"
                }`}
              >
                {inStock ? "✓ Available" : "Out of Stock"}
              </span>
            </div>

            <h1>{product.name}</h1>

            <div className="details-price-row">
              <h2>₹{product.price}</h2>
              <span className="details-price-unit">/ {product.unit}</span>
            </div>

            <p className="details-description">
              {product.description || "No description available."}
            </p>

            <div className="details-stock-box">
              <span>Available quantity</span>
              <strong>
                {product.quantity} {product.unit}
              </strong>
            </div>

            <div className="details-farmer-card">
              <div className="details-farmer-header">
                <div className="details-farmer-identity">
                  <span className="details-farmer-avatar">👨‍🌾</span>
                  <p className="details-farmer-name">
                    <strong>Farmer:</strong> {product.seller_name}
                  </p>
                </div>

                {product.is_verified_farmer === true && (
                  <span className="details-verified-badge">
                    ✓ Verified Farmer
                  </span>
                )}
              </div>

              {(farmName || farmerLocation) && (
                <div className="details-farmer-meta">
                  {farmName && (
                    <p className="details-farmer-detail">
                      <strong>Farm:</strong> {farmName}
                    </p>
                  )}

                  {farmerLocation && (
                    <p className="details-farmer-detail">
                      <strong>Location:</strong> 📍 {farmerLocation}
                    </p>
                  )}
                </div>
              )}
            </div>

            {inStock ? (
              <div className="details-purchase-box">
                <div className="quantity-selector">
                  <label htmlFor="product-quantity">Quantity</label>

                  <div className="details-qty-stepper">
                    <button
                      type="button"
                      className="details-qty-btn"
                      onClick={() => handleStepQuantity(-1)}
                      disabled={numericQuantity <= 1}
                      aria-label="Decrease quantity"
                    >
                      −
                    </button>

                    <input
                      id="product-quantity"
                      type="number"
                      min="1"
                      max={product.quantity}
                      value={quantity}
                      onChange={(e) => {
                        const value = e.target.value;
                        setQuantity(value === "" ? "" : Number(value));
                        setCartMessage("");
                      }}
                    />

                    <button
                      type="button"
                      className="details-qty-btn"
                      onClick={() => handleStepQuantity(1)}
                      disabled={numericQuantity >= availableStock}
                      aria-label="Increase quantity"
                    >
                      +
                    </button>
                  </div>

                  <span className="details-qty-unit">{product.unit}</span>
                </div>

                <button
                  type="button"
                  className="add-to-cart-btn"
                  onClick={handleAddToCart}
                >
                  🛒 Add to Cart
                </button>
              </div>
            ) : (
              <p className="out-of-stock">Out of stock</p>
            )}

            {cartMessage && (
              <p className="cart-message">{cartMessage}</p>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}

export default ProductDetails;
