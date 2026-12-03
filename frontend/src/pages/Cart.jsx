import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import Navbar from "../components/Navbar";
import "./Cart.css";

function readInitialCart() {
  try {
    const parsed = JSON.parse(localStorage.getItem("cart") || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function Cart() {
  const navigate = useNavigate();

  const [cart, setCart] = useState(readInitialCart);

  // Guard: redirect guest users to login when they click Proceed to Checkout
  const handleProceedToCheckout = () => {
    const token = localStorage.getItem("token");
    if (!token) {
      navigate("/login", { state: { from: "/checkout" } });
      return;
    }
    navigate("/checkout");
  };

  const saveCart = (updatedCart) => {
    setCart(updatedCart);
    localStorage.setItem("cart", JSON.stringify(updatedCart));
    window.dispatchEvent(new Event("cartUpdated"));
  };

  const updateQuantity = (productId, newQuantity) => {
    const item = cart.find((entry) => entry.product === productId);

    if (!item || newQuantity < 1) return;

    if (newQuantity > Number(item.stock)) {
      alert(`Only ${item.stock} ${item.unit} available.`);
      return;
    }

    const updatedCart = cart.map((entry) =>
      entry.product === productId
        ? { ...entry, quantity: newQuantity }
        : entry
    );

    saveCart(updatedCart);
  };

  const removeItem = (productId) => {
    const updatedCart = cart.filter((entry) => entry.product !== productId);
    saveCart(updatedCart);
  };

  const totalQuantity = cart.reduce(
    (total, item) => total + Number(item.quantity),
    0
  );

  const grandTotal = cart.reduce(
    (total, item) => total + Number(item.price) * Number(item.quantity),
    0
  );

  const getImageUrl = (image) => {
    if (!image) return null;

    return image.startsWith("http")
      ? image
      : `http://127.0.0.1:8000${image}`;
  };

  return (
    <div className="cart-page">
      <Navbar />

      <main className="cart-main">
        <div className="cart-header-row">
          <div className="cart-title-section">
            <span className="cart-eyebrow">FARMER&apos;S ONLINE GRANARY</span>
            <h1>Shopping Cart</h1>
            <p>
              {cart.length === 0
                ? "Review your selected farm products."
                : `You have ${cart.length} ${
                    cart.length === 1 ? "item" : "items"
                  } (${totalQuantity} total units) ready for checkout.`}
            </p>
          </div>

          <Link to="/" className="cart-back-link">
            ← Continue Shopping
          </Link>
        </div>

        {cart.length === 0 ? (
          <div className="cart-empty">
            <div className="cart-empty-icon">🛒</div>
            <h2>Your cart is empty</h2>
            <p>
              Explore fresh pulses, millets, and cereals directly from Karnataka
              farmers.
            </p>
            <Link to="/" className="cart-shop-btn">
              Continue Shopping
            </Link>
          </div>
        ) : (
          <div className="cart-layout">
            <section className="cart-items-section">
              <div className="cart-items-heading">
                <h2>Your Items</h2>
                <span className="cart-count-pill">
                  {cart.length} {cart.length === 1 ? "product" : "products"}
                </span>
              </div>

              <div className="cart-items-list">
                {cart.map((item) => {
                  const imageUrl = getImageUrl(item.image);

                  return (
                    <article className="cart-item" key={item.product}>
                      <Link
                        to={`/product/${item.product}`}
                        className="cart-item-media"
                      >
                        {imageUrl ? (
                          <img
                            src={imageUrl}
                            alt={item.name}
                            className="cart-item-image"
                          />
                        ) : (
                          <div className="cart-no-image">🌾</div>
                        )}
                      </Link>

                      <div className="cart-item-details">
                        <Link
                          to={`/product/${item.product}`}
                          className="cart-item-name"
                        >
                          {item.name}
                        </Link>

                        <p className="cart-item-farmer">
                          <span>👨‍🌾</span> Farmer: {item.seller_name}
                        </p>

                        <p className="cart-item-price">
                          ₹{Number(item.price).toFixed(2)}{" "}
                          <span>/ {item.unit}</span>
                        </p>

                        <div className="cart-item-controls-row">
                          <div className="cart-quantity-controls">
                            <button
                              type="button"
                              onClick={() =>
                                updateQuantity(
                                  item.product,
                                  Number(item.quantity) - 1
                                )
                              }
                              disabled={Number(item.quantity) <= 1}
                              aria-label={`Decrease ${item.name} quantity`}
                            >
                              −
                            </button>

                            <span>{item.quantity}</span>

                            <button
                              type="button"
                              onClick={() =>
                                updateQuantity(
                                  item.product,
                                  Number(item.quantity) + 1
                                )
                              }
                              disabled={
                                Number(item.quantity) >= Number(item.stock)
                              }
                              aria-label={`Increase ${item.name} quantity`}
                            >
                              +
                            </button>
                          </div>

                          <button
                            type="button"
                            className="cart-remove-btn"
                            onClick={() => removeItem(item.product)}
                          >
                            Remove
                          </button>
                        </div>
                      </div>

                      <div className="cart-item-subtotal-block">
                        <span className="cart-subtotal-label">Subtotal</span>
                        <div className="cart-item-subtotal">
                          ₹
                          {(
                            Number(item.price) * Number(item.quantity)
                          ).toFixed(2)}
                        </div>
                      </div>
                    </article>
                  );
                })}
              </div>
            </section>

            <aside className="cart-summary">
              <h2>Order Summary</h2>

              <div className="cart-summary-row">
                <span>Products</span>
                <span>{cart.length}</span>
              </div>

              <div className="cart-summary-row">
                <span>Total quantity</span>
                <span>{totalQuantity}</span>
              </div>

              <div className="cart-summary-row">
                <span>Subtotal</span>
                <span>₹{grandTotal.toFixed(2)}</span>
              </div>

              <div className="cart-summary-row">
                <span>Delivery</span>
                <span>₹0.00</span>
              </div>

              <div className="cart-summary-total">
                <span>Total</span>
                <strong>₹{grandTotal.toFixed(2)}</strong>
              </div>

              <button
                type="button"
                className="cart-checkout-btn"
                onClick={handleProceedToCheckout}
              >
                Proceed to Checkout →
              </button>

              <p className="cart-summary-note">
                Your order will be sent directly to the respective farmers for
                confirmation.
              </p>
            </aside>
          </div>
        )}
      </main>
    </div>
  );
}

export default Cart;
