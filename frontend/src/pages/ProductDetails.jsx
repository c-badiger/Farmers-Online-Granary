import { useEffect, useState } from "react";
import { Link, useParams, useNavigate } from "react-router-dom";
import API from "../api";
import Navbar from "../components/Navbar";
import {
  formatQuantity,
  isWeightUnit,
  isQuantityValid,
  minimumQuantity,
  minimumQuantityMessage,
  quantityStep,
} from "../utils/quantity";
import "./ProductDetails.css";

function ProductDetails() {
  const { id } = useParams();
  const navigate = useNavigate();

  const [productInfo, setProductInfo] = useState({
    productId: null,
    loading: true,
    product: null,
    error: "",
  });
  const [qualityInfo, setQualityInfo] = useState({
    productId: null,
    loading: true,
    report: null,
    error: "",
  });
  const [quantity, setQuantity] = useState("");
  const [cartMessage, setCartMessage] = useState("");

  useEffect(() => {
    let active = true;

    API.get(`products/${id}/`)
      .then((response) => {
        if (active) {
          setProductInfo({
            productId: id,
            loading: false,
            product: response.data,
            error: "",
          });
        }
      })
      .catch((err) => {
        if (active) {
          console.error("Product details failed:", err);
          setProductInfo({
            productId: id,
            loading: false,
            product: null,
            error: "Unable to load product details.",
          });
        }
      });

    API.get(`products/${id}/quality/`)
      .then((response) => {
        if (!active) return;
        if (
          !response.data ||
          !Object.prototype.hasOwnProperty.call(response.data, "quality_report")
        ) {
          throw new Error("The public quality response was incomplete.");
        }
        setQualityInfo({
          productId: id,
          loading: false,
          report: response.data.quality_report,
          error: "",
        });
      })
      .catch((qualityError) => {
        if (active) {
          console.error("Product quality information failed:", qualityError);
          setQualityInfo({
            productId: id,
            loading: false,
            report: null,
            error: "Quality verification information could not be loaded.",
          });
        }
      });

    return () => {
      active = false;
    };
  }, [id]);

  const productInfoIsCurrent = productInfo.productId === id;
  const loading = !productInfoIsCurrent || productInfo.loading;
  const error = productInfoIsCurrent ? productInfo.error : "";
  const product = productInfoIsCurrent ? productInfo.product : null;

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

  const qualityInfoIsCurrent = qualityInfo.productId === id;
  const qualityLoading = !qualityInfoIsCurrent || qualityInfo.loading;
  const qualityError = qualityInfoIsCurrent ? qualityInfo.error : "";
  const qualityReport = qualityInfoIsCurrent ? qualityInfo.report : null;
  const hasApprovedQuality =
    qualityReport?.is_verified === true &&
    qualityReport.admin_verification?.status === "verified";

  const availableStock = Number(product.quantity);
  const inStock = availableStock > 0;
  const minimum = minimumQuantity(product.unit);
  const numericQuantity = Number(quantity === "" ? minimum : quantity);
  const step = quantityStep(product.unit);
  const canOrder = availableStock >= minimum;

  const handleStepQuantity = (delta) => {
    const next = Number((numericQuantity + delta * step).toFixed(3));
    if (next < minimum || next > availableStock) return;
    setQuantity(next);
    setCartMessage("");
  };

  const handleAddToCart = () => {
    const selectedQuantity = Number(quantity);

    if (
      !isQuantityValid(selectedQuantity, product.unit, availableStock)
    ) {
      setCartMessage(
        selectedQuantity < minimum
          ? minimumQuantityMessage(product.unit) ||
            "Please enter a valid available quantity."
          : "Please enter a valid available quantity.",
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
        setCartMessage(
          "The selling unit changed. Remove this cart item and add it again.",
        );
        return;
      }

      const updatedQuantity =
        Number(existingItem.quantity) + selectedQuantity;

      if (!isQuantityValid(existingItem.quantity, product.unit, availableStock)) {
        setCartMessage(
          minimumQuantityMessage(product.unit) ||
            "The existing cart quantity is invalid.",
        );
        return;
      }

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
                {formatQuantity(product.quantity, product.unit)}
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
                {isWeightUnit(product.unit) && (
                  <aside
                    className="details-bulk-order-info"
                    aria-label="Bulk ordering information"
                  >
                    <strong>Bulk Ordering</strong>
                    <p>
                      Farmer’s Online Granary supports bulk purchasing directly
                      from farmers. The minimum order quantity is{" "}
                      <strong>20 kg per product.</strong>
                    </p>
                  </aside>
                )}

                <div className="quantity-selector">
                  <label htmlFor="product-quantity">Quantity</label>

                  <div className="details-qty-stepper">
                    <button
                      type="button"
                      className="details-qty-btn"
                      onClick={() => handleStepQuantity(-1)}
                      disabled={numericQuantity <= minimum}
                      aria-label="Decrease quantity"
                    >
                      −
                    </button>

                    <input
                      id="product-quantity"
                      type="number"
                      min={minimum}
                      step={step}
                      max={product.quantity}
                      value={quantity === "" ? minimum : quantity}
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
                  <span className="details-qty-unit">
                    {formatQuantity(numericQuantity, product.unit)}
                  </span>
                </div>

                <button
                  type="button"
                  className="add-to-cart-btn"
                  onClick={handleAddToCart}
                  disabled={!canOrder}
                >
                  🛒 Add to Cart
                </button>
                {!canOrder && (
                  <p className="cart-message" role="status">
                    {minimumQuantityMessage(product.unit)}
                  </p>
                )}
              </div>
            ) : (
              <p className="out-of-stock">Out of stock</p>
            )}

            {cartMessage && (
              <p className="cart-message">{cartMessage}</p>
            )}
          </div>
        </div>

        <section
          className="details-quality-section"
          aria-labelledby="details-quality-title"
          aria-live="polite"
        >
          <div className="details-quality-heading">
            <div>
              <p className="details-quality-eyebrow">Product verification</p>
              <h2 id="details-quality-title">Product Quality</h2>
            </div>
            {hasApprovedQuality && (
              <span className="details-quality-approved-badge">
                ✓ Approved Quality
              </span>
            )}
          </div>

          {qualityLoading && (
            <p className="details-quality-state" role="status">
              Loading public quality information…
            </p>
          )}
          {qualityError && (
            <p className="details-quality-error" role="alert">
              {qualityError}
            </p>
          )}
          {!qualityLoading && !qualityError && !hasApprovedQuality && (
            <p className="details-quality-state">
              No approved quality verification is currently available for this
              product.
            </p>
          )}

          {hasApprovedQuality && (
            <>
              <p className="details-quality-summary">
                This product has an approved quality report following manual
                review.
              </p>
              <dl className="details-quality-details">
                <div>
                  <dt>Farmer-provided grade</dt>
                  <dd>{qualityReport.farmer_submitted?.grade || "Not provided"}</dd>
                </div>
                <div>
                  <dt>Harvest date</dt>
                  <dd>
                    {qualityReport.farmer_submitted?.harvest_date || "Not provided"}
                  </dd>
                </div>
                <div>
                  <dt>Variety</dt>
                  <dd>{qualityReport.farmer_submitted?.variety || "Not provided"}</dd>
                </div>
                <div>
                  <dt>Storage method</dt>
                  <dd>
                    {qualityReport.farmer_submitted?.storage_method || "Not provided"}
                  </dd>
                </div>
                <div>
                  <dt>Cleaning status</dt>
                  <dd>
                    {qualityReport.farmer_submitted?.cleaning_status
                      ?.replace(/_/g, " ")
                      .replace(/\b\w/g, (letter) => letter.toUpperCase()) ||
                      "Not provided"}
                  </dd>
                </div>
                <div>
                  <dt>Packaging information</dt>
                  <dd>
                    {qualityReport.farmer_submitted?.packaging_information ||
                      "Not provided"}
                  </dd>
                </div>
                <div>
                  <dt>Moisture percentage</dt>
                  <dd>
                    {qualityReport.farmer_submitted?.moisture_percentage === null ||
                    qualityReport.farmer_submitted?.moisture_percentage ===
                      undefined ||
                    qualityReport.farmer_submitted?.moisture_percentage === ""
                      ? "Not provided"
                      : `${qualityReport.farmer_submitted.moisture_percentage}%`}
                  </dd>
                </div>
                <div className="details-quality-description">
                  <dt>Description</dt>
                  <dd>
                    {qualityReport.farmer_submitted?.description || "Not provided"}
                  </dd>
                </div>
              </dl>

              {qualityReport.images?.length > 0 && (
                <div className="details-quality-photos">
                  <h3>Approved report photos</h3>
                  <div className="details-quality-photo-grid">
                    {qualityReport.images.map((image, index) => (
                      <a
                        key={image.id}
                        href={image.image}
                        target="_blank"
                        rel="noreferrer"
                        className="details-quality-photo-link"
                      >
                        <img
                          src={image.image}
                          alt={`${product.name} approved quality photo ${index + 1}`}
                          loading="lazy"
                        />
                      </a>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </section>
      </main>
    </div>
  );
}

export default ProductDetails;
