
import { useState } from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import { Eye, EyeOff } from "lucide-react";
import API from "../api";
import "./Login.css";

function Login() {
  const navigate = useNavigate();
  const location = useLocation();

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [selectedRole, setSelectedRole] = useState("farmer");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleLogin = async (e) => {
    e.preventDefault();

    setLoading(true);
    setError("");

    try {
      const response = await API.post("accounts/login/", {
        username,
        password,
      });

      const { token, role, username: loggedInUser } = response.data;

      if (!["farmer", "customer", "admin"].includes(role)) {
        localStorage.removeItem("token");
        localStorage.removeItem("role");
        localStorage.removeItem("username");
        setError("Invalid user role.");
        return;
      }

      // Role mismatch: the account's actual role differs from what the user selected.
      // Clear any previously stored auth data, do NOT store new auth data, and do NOT redirect.
      if (role !== selectedRole) {
        localStorage.removeItem("token");
        localStorage.removeItem("role");
        localStorage.removeItem("username");
        const accountType = role.charAt(0).toUpperCase() + role.slice(1);
        const selectLabel = `Login as ${accountType}`;
        setError(
          `This account is registered as a ${accountType}. Please select "${selectLabel}" and try again.`
        );
        return;
      }

      localStorage.setItem("token", token);
      localStorage.setItem("role", role);
      localStorage.setItem("username", loggedInUser);

      // Redirect back to the page the user came from (e.g. /checkout),
      // otherwise go to the appropriate dashboard.
      const from = location.state?.from;
      if (from && role === "customer" && from !== "/login") {
        navigate(from, { replace: true });
      } else if (role === "admin") {
        navigate("/admin-dashboard", { replace: true });
      } else {
        const dashboardPath = {
          farmer: "/farmer/dashboard",
          customer: "/customer/dashboard",
        }[role];
        navigate(dashboardPath);
      }
    } catch (err) {
      console.error("Login failed:", err);

      if (err.response?.data) {
        const data = err.response.data;

        setError(
          typeof data === "string"
            ? data
            : data.non_field_errors?.[0] ||
              data.detail ||
              data.username?.[0] ||
              "Invalid username or password."
        );
      } else {
        setError("Unable to connect to the server. Please try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="granary-login-page">

      {/* Full Background */}
      <div className="granary-login-background"></div>

      {/* Left Story Panel */}
      <div className="granary-story-panel">

        <div className="granary-community">
          <div className="granary-avatar-stack">
            <span className="granary-avatar">🌾</span>
            <span className="granary-avatar">👨‍🌾</span>
            <span className="granary-avatar">🧑‍🌾</span>
            <span className="granary-avatar granary-count">+</span>
          </div>

          <div className="granary-community-text">
            <strong>GROWING TOGETHER</strong>
            <span>Farmers and customers united</span>
          </div>
        </div>

        <div className="granary-story-content">
          <h1>
            From farm
            <br />
            <span>to home.</span>
          </h1>

          <p>
            Discover fresh produce directly from the farmers
            who grow it. No middlemen. Just fresh goodness.
          </p>
        </div>

        <div className="granary-story-footer">
          <span className="granary-leaf-icon">✳</span>
          <span>Grow locally. Sell directly. Buy fresh.</span>
        </div>

      </div>

      {/* Login Card */}
      <div className="granary-login-card">

        <div className="granary-brand">
          <div className="granary-brand-icon">🌾</div>

          <h2>
            FARMER'S
            <br />
            <span>ONLINE GRANARY</span>
          </h2>
        </div>

        <div className="granary-login-heading">
          <h2>Welcome back!</h2>
          <p>Welcome back! Please enter your details.</p>
        </div>

        {/* ROLE SELECTOR */}
        <div
          className="granary-role-selector"
          role="group"
          aria-label="Select account role"
        >
          <button
            type="button"
            className={`granary-role-btn${selectedRole === "farmer" ? " granary-role-active" : ""}`}
            aria-pressed={selectedRole === "farmer"}
            onClick={() => {
              setSelectedRole("farmer");
              setError("");
            }}
          >
            <span className="granary-role-icon">👨‍🌾</span>
            Login as Farmer
          </button>

          <button
            type="button"
            className={`granary-role-btn${selectedRole === "customer" ? " granary-role-active" : ""}`}
            aria-pressed={selectedRole === "customer"}
            onClick={() => {
              setSelectedRole("customer");
              setError("");
            }}
          >
            <span className="granary-role-icon">🛒</span>
            Login as Customer
          </button>

          <button
            type="button"
            className={`granary-role-btn granary-role-admin${selectedRole === "admin" ? " granary-role-active" : ""}`}
            aria-pressed={selectedRole === "admin"}
            onClick={() => {
              setSelectedRole("admin");
              setError("");
            }}
          >
            <span className="granary-role-icon">🛡️</span>
            Login as Admin
          </button>
        </div>

        <form onSubmit={handleLogin} className="granary-login-form">

          <div className="granary-input-group">
            <label htmlFor="granary-username">Username</label>

            <input
              id="granary-username"
              type="text"
              placeholder="Enter your username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              autoComplete="username"
            />
          </div>

          <div className="granary-input-group">
            <label htmlFor="granary-password">Password</label>

            <div className="password-input-wrapper">
              <input
                id="granary-password"
                type={showPassword ? "text" : "password"}
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete="current-password"
              />
              <button
                type="button"
                className="password-visibility-toggle"
                aria-label={showPassword ? "Hide password" : "Show password"}
                aria-pressed={showPassword}
                onClick={() => setShowPassword((visible) => !visible)}
              >
                {showPassword ? (
                  <EyeOff size={18} aria-hidden="true" />
                ) : (
                  <Eye size={18} aria-hidden="true" />
                )}
              </button>
            </div>
          </div>

          <div className="granary-login-options">
            <span className="granary-secure-note">
              <span>✦</span> Secure farmer marketplace
            </span>

            <Link to="/forgot-password" className="granary-forgot-link">
              Forgot password?
            </Link>
          </div>

          {error && (
            <p className="granary-login-error">{error}</p>
          )}

          <button
            type="submit"
            className="granary-login-button"
            disabled={loading}
          >
            <span>
              {loading ? "Logging in..." : "Login to your account"}
            </span>

            <span className="granary-button-arrow">
              ↗
            </span>
          </button>

        </form>

        <div className="granary-register-text">
          <span>Don't have an account?</span>
          <Link to="/register">Register</Link>
        </div>

        <Link to="/" className="granary-back-home">
          ← Back to home
        </Link>

      </div>

      {/* Floating Decorative Elements */}
      <div className="granary-floating-element granary-float-one">🌿</div>
      <div className="granary-floating-element granary-float-two">🌾</div>
      <div className="granary-floating-element granary-float-three">🍃</div>

    </div>
  );
}

export default Login;
