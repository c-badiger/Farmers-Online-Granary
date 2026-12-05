import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import "./Navbar.css";

function readAuthState() {
  return {
    token: localStorage.getItem("token"),
    role: localStorage.getItem("role"),
    username: localStorage.getItem("username"),
  };
}

function readCartCount() {
  try {
    const parsed = JSON.parse(localStorage.getItem("cart") || "[]");
    return Array.isArray(parsed) ? parsed.length : 0;
  } catch {
    return 0;
  }
}

function Navbar() {
  const location = useLocation();
  const navigate = useNavigate();
  const dropdownRef = useRef(null);

  const [auth, setAuth] = useState(readAuthState);
  const [cartCount, setCartCount] = useState(readCartCount);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState(() => {
    const params = new URLSearchParams(location.search);
    return params.get("search") || "";
  });

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    setSearchQuery(params.get("search") || "");
    setDropdownOpen(false);
  }, [location.pathname, location.search]);

  useEffect(() => {
    const syncState = () => {
      setAuth(readAuthState());
      setCartCount(readCartCount());
    };

    syncState();

    window.addEventListener("storage", syncState);
    window.addEventListener("cartUpdated", syncState);

    return () => {
      window.removeEventListener("storage", syncState);
      window.removeEventListener("cartUpdated", syncState);
    };
  }, [location.pathname]);

  useEffect(() => {
    const handleClickOutside = (event) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
        setDropdownOpen(false);
      }
    };

    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const handleLogout = () => {
    // Clear auth
    localStorage.removeItem("token");
    localStorage.removeItem("role");
    localStorage.removeItem("username");
    // Clear cart so it doesn't leak to next user / guest session
    localStorage.removeItem("cart");
    setAuth({ token: null, role: null, username: null });
    setCartCount(0);
    setDropdownOpen(false);
    // Notify Navbar badge and any listeners
    window.dispatchEvent(new Event("cartUpdated"));
    navigate("/");
  };

  const handleSearchInput = (e) => {
    const value = e.target.value;
    setSearchQuery(value);

    if (location.pathname === "/") {
      const trimmed = value.trim();
      navigate(trimmed ? `/?search=${encodeURIComponent(trimmed)}` : "/", {
        replace: true,
      });
    }
  };

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    const trimmed = searchQuery.trim();
    navigate(trimmed ? `/?search=${encodeURIComponent(trimmed)}` : "/");
  };

  const isLoggedIn = Boolean(auth.token);
  const dashboardPath =
    auth.role === "farmer"
      ? "/farmer/dashboard"
      : auth.role === "customer"
        ? "/customer/dashboard"
        : auth.role === "admin"
          ? "/admin-dashboard"
          : null;

  const roleLabel =
    auth.role === "farmer"
      ? "Farmer"
      : auth.role === "customer"
        ? "Customer"
        : auth.role === "admin"
          ? "Admin"
        : "User";
  const isFarmerHub =
    location.pathname === "/farmers" ||
    location.pathname.startsWith("/farmers/");

  return (
    <header className="market-header">
      {/* TOP HEADER BAR */}
      <div className="market-top-bar">
        <Link to="/" className="market-brand">
          <div className="market-brand-icon">🌾</div>
          <div className="market-brand-text">
            <h2>Farmer's Online Granary</h2>
            <span>Direct from Karnataka Farms</span>
          </div>
        </Link>

        <form
          className="market-header-search"
          onSubmit={handleSearchSubmit}
          role="search"
        >
          <input
            type="text"
            placeholder="Search pulses, millets, cereals..."
            value={searchQuery}
            onChange={handleSearchInput}
            aria-label="Search products"
          />
          <button type="submit" aria-label="Search">
            Search
          </button>
        </form>

        <div className="market-header-actions">
          <Link
            to="/cart"
            className={`market-cart-link${
              location.pathname === "/cart" ? " is-active" : ""
            }`}
            aria-label={`Cart with ${cartCount} items`}
          >
            <span className="market-cart-icon">🛒</span>
            <span className="market-cart-label">Cart</span>
            <span className="market-cart-count">{cartCount}</span>
          </Link>

          <div className="market-user-menu" ref={dropdownRef}>
            <button
              type="button"
              className="market-user-trigger"
              aria-expanded={dropdownOpen}
              aria-haspopup="menu"
              onClick={() => setDropdownOpen((prev) => !prev)}
            >
              <span className="market-user-avatar">
                {isLoggedIn
                  ? auth.role === "farmer"
                    ? "👨‍🌾"
                    : auth.role === "admin"
                      ? "🛡️"
                      : "👤"
                  : "👤"}
              </span>
              <span className="market-user-text">
                {isLoggedIn ? auth.username || roleLabel : "Account"}
              </span>
              <span className="market-user-caret">▾</span>
            </button>

            {dropdownOpen && (
              <div className="market-user-dropdown" role="menu">
                {isLoggedIn ? (
                  <>
                    <div className="market-dropdown-header">
                      <strong>{auth.username || "Account"}</strong>
                      <span>{roleLabel}</span>
                    </div>

                    {dashboardPath && (
                      <Link
                        to={dashboardPath}
                        className="market-dropdown-item"
                        role="menuitem"
                        onClick={() => setDropdownOpen(false)}
                      >
                        {auth.role === "farmer"
                          ? "Farmer Dashboard"
                          : auth.role === "admin"
                            ? "Admin Dashboard"
                            : "Customer Dashboard"}
                      </Link>
                    )}

                    <button
                      type="button"
                      className="market-dropdown-item market-dropdown-logout"
                      role="menuitem"
                      onClick={handleLogout}
                    >
                      Logout
                    </button>
                  </>
                ) : (
                  <>
                    <Link
                      to="/login"
                      className="market-dropdown-item"
                      role="menuitem"
                      onClick={() => setDropdownOpen(false)}
                    >
                      Login
                    </Link>
                    <Link
                      to="/register"
                      className="market-dropdown-item"
                      role="menuitem"
                      onClick={() => setDropdownOpen(false)}
                    >
                      Register
                    </Link>
                  </>
                )}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* SECOND NAVIGATION BAR */}
      <nav className="market-nav-bar" aria-label="Main navigation">
        <div className="market-nav-links">
          <Link
            to="/"
            className={location.pathname === "/" ? "nav-active" : undefined}
          >
            Marketplace
          </Link>

          <Link
            to="/farmers"
            className={isFarmerHub ? "nav-active" : undefined}
          >
            Farmer Profile Hub
          </Link>

          <Link
            to="/price-comparison"
            className={
              location.pathname === "/price-comparison"
                ? "nav-active"
                : undefined
            }
          >
            Price Comparison
          </Link>

          <Link to="/price-comparison">Market Insights</Link>
          <Link
  to="/harvest-planner"
  className={
    location.pathname === "/harvest-planner"
      ? "nav-active"
      : undefined
  }
>
  Harvest & Demand Planner
</Link>
        </div>

        <div className="market-location-label">
          <span>📍</span>
          <span>Karnataka, India</span>
        </div>
      </nav>
    </header>
  );
}

export default Navbar;
