
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Eye, EyeOff } from "lucide-react";
import API from "../api";
import "./Register.css";

function Register() {
  const navigate = useNavigate();

  const [formData, setFormData] = useState({
    username: "",
    first_name: "",
    email: "",
    password: "",
    confirm_password: "",
    role: "customer",
    mobile: "",
    village: "",
    taluk: "",
    district: "",
    farm_name: "",
    farming_type: "",
    crops_grown: "",
    farm_size: "",
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const handleChange = (e) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value,
    });
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");

    const isFarmer = formData.role === "farmer";
    if (isFarmer && formData.password !== formData.confirm_password) {
      setError("Passwords do not match.");
      return;
    }

    if (isFarmer) {
      const farmSize = Number(formData.farm_size);
      if (!Number.isFinite(farmSize) || farmSize <= 0) {
        setError("Farm size must be greater than zero acres.");
        return;
      }
    }

    setLoading(true);

    try {
      const payload = {
        username: formData.username,
        first_name: formData.first_name,
        email: formData.email,
        password: formData.password,
        role: formData.role,
        mobile: formData.mobile,
        village: formData.village,
        taluk: formData.taluk,
        district: formData.district,
      };

      if (isFarmer) {
        Object.assign(payload, {
          farm_name: formData.farm_name,
          farming_type: formData.farming_type,
          crops_grown: formData.crops_grown,
          farm_size: formData.farm_size,
        });
      }

      await API.post("accounts/register/", payload);

      setSuccess("Account created successfully! Redirecting to login...");

      setTimeout(() => {
        navigate("/login");
      }, 1500);
    } catch (err) {
      console.error("Registration failed:", err.response?.data || err);

      const data = err.response?.data;

      const formatErrors = (value) => {
        if (typeof value === "string") {
          return value;
        }

        if (Array.isArray(value)) {
          return value.map(formatErrors).filter(Boolean).join(", ");
        }

        if (value && typeof value === "object") {
          return Object.entries(value)
            .map(([field, messages]) => {
              return `${field}: ${formatErrors(messages)}`;
            })
            .join(" | ");
        }

        return "";
      };

      setError(
        data
          ? formatErrors(data) ||
              "Registration failed. Please check your details."
          : "Unable to connect to the server. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="register-page">

      {/* Background */}
      <div className="register-background"></div>

      {/* Left Story Panel */}
      <div className="register-story-panel">

        <div className="register-community">
          <div className="register-avatar-stack">
            <span className="register-avatar">🌾</span>
            <span className="register-avatar">👨‍🌾</span>
            <span className="register-avatar">🧑‍🌾</span>
            <span className="register-avatar register-count">+</span>
          </div>

          <div className="register-community-text">
            <strong>GROWING TOGETHER</strong>
            <span>Farmers and customers united</span>
          </div>
        </div>

        <div className="register-story-content">
          <h1>
            Join the
            <br />
            <span>harvest.</span>
          </h1>

          <p>
            Become a part of a community that connects
            local farmers directly with customers.
            Fresh produce, fair prices and a better way
            to shop.
          </p>
        </div>

        <div className="register-story-footer">
          <span className="register-leaf-icon">✳</span>
          <span>Grow locally. Sell directly. Buy fresh.</span>
        </div>

      </div>

      {/* Registration Card */}
      <div className="register-card">

        <div className="register-brand">
          <div className="register-brand-icon">🌾</div>

          <h1>
            FARMER'S
            <br />
            <span>ONLINE GRANARY</span>
          </h1>
        </div>

        <div className="register-heading">
          <h2>Create account</h2>
          <p>Join our farming marketplace today.</p>
        </div>

        <form onSubmit={handleRegister} className="register-form">

          <div className="register-field">
            <label htmlFor="reg-name">Full Name</label>
            <input
              id="reg-name"
              type="text"
              name="first_name"
              placeholder="Enter your full name"
              value={formData.first_name}
              onChange={handleChange}
              required
            />
          </div>

          <div className="register-field">
            <label htmlFor="reg-username">Username</label>
            <input
              id="reg-username"
              type="text"
              name="username"
              placeholder="Choose a username"
              value={formData.username}
              onChange={handleChange}
              autoComplete="username"
              required
            />
          </div>

          <div className="register-field">
            <label htmlFor="reg-email">Email</label>
            <input
              id="reg-email"
              type="email"
              name="email"
              placeholder="Enter your email"
              value={formData.email}
              onChange={handleChange}
              autoComplete="email"
              required
            />
          </div>

          <div className="register-field">
            <label htmlFor="reg-password">Password</label>
            <div className="password-input-wrapper">
              <input
                id="reg-password"
                type={showPassword ? "text" : "password"}
                name="password"
                placeholder="Minimum 8 characters"
                value={formData.password}
                onChange={handleChange}
                minLength={8}
                autoComplete="new-password"
                required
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

          {formData.role === "farmer" && (
            <div className="register-field">
              <label htmlFor="reg-confirm-password">Confirm Password</label>
              <div className="password-input-wrapper">
                <input
                  id="reg-confirm-password"
                  type={showConfirmPassword ? "text" : "password"}
                  name="confirm_password"
                  placeholder="Re-enter your password"
                  value={formData.confirm_password}
                  onChange={handleChange}
                  autoComplete="new-password"
                  required
                />
                <button
                  type="button"
                  className="password-visibility-toggle"
                  aria-label={
                    showConfirmPassword
                      ? "Hide confirm password"
                      : "Show confirm password"
                  }
                  aria-pressed={showConfirmPassword}
                  onClick={() =>
                    setShowConfirmPassword((visible) => !visible)
                  }
                >
                  {showConfirmPassword ? (
                    <EyeOff size={18} aria-hidden="true" />
                  ) : (
                    <Eye size={18} aria-hidden="true" />
                  )}
                </button>
              </div>
            </div>
          )}

          <div className="register-field">
            <label htmlFor="reg-mobile">Mobile Number</label>
            <input
              id="reg-mobile"
              type="tel"
              name="mobile"
              placeholder="Enter mobile number"
              value={formData.mobile}
              onChange={handleChange}
              maxLength={15}
              required
            />
          </div>

          <div className="register-field">
            <label htmlFor="reg-role">Register As</label>
            <select
              id="reg-role"
              name="role"
              value={formData.role}
              onChange={handleChange}
              required
            >
              <option value="customer">Customer / Buyer</option>
              <option value="farmer">Farmer / Seller</option>
            </select>
          </div>

          <div className="register-location-title">
            <span>LOCATION DETAILS</span>
            <small>Help connect you with your local community.</small>
          </div>

          <div className="register-location-grid">

            <div className="register-field">
              <label htmlFor="reg-village">Village</label>
              <input
                id="reg-village"
                type="text"
                name="village"
                placeholder="Village"
                value={formData.village}
                onChange={handleChange}
                required={formData.role === "farmer"}
              />
            </div>

            <div className="register-field">
              <label htmlFor="reg-taluk">Taluk</label>
              <input
                id="reg-taluk"
                type="text"
                name="taluk"
                placeholder="Taluk"
                value={formData.taluk}
                onChange={handleChange}
                required={formData.role === "farmer"}
              />
            </div>

          </div>

          <div className="register-field">
            <label htmlFor="reg-district">District</label>
            <input
              id="reg-district"
              type="text"
              name="district"
              placeholder="Enter district"
              value={formData.district}
              onChange={handleChange}
              required={formData.role === "farmer"}
            />
          </div>

          {formData.role === "farmer" && (
            <>
              <div className="register-location-title">
                <span>FARM DETAILS</span>
                <small>Tell customers about your farm and crops.</small>
              </div>

              <div className="register-field">
                <label htmlFor="reg-farm-name">Farm Name</label>
                <input
                  id="reg-farm-name"
                  type="text"
                  name="farm_name"
                  placeholder="Enter your farm name"
                  value={formData.farm_name}
                  onChange={handleChange}
                  maxLength={150}
                  required
                />
              </div>

              <div className="register-field">
                <label htmlFor="reg-farming-type">Farming Type</label>
                <select
                  id="reg-farming-type"
                  name="farming_type"
                  value={formData.farming_type}
                  onChange={handleChange}
                  required
                >
                  <option value="">Select farming type</option>
                  <option value="organic">Organic</option>
                  <option value="conventional">Conventional</option>
                  <option value="mixed">Mixed</option>
                  <option value="other">Other</option>
                </select>
              </div>

              <div className="register-field">
                <label htmlFor="reg-crops-grown">Crops Grown</label>
                <input
                  id="reg-crops-grown"
                  type="text"
                  name="crops_grown"
                  placeholder="e.g. Ragi, Tomato"
                  value={formData.crops_grown}
                  onChange={handleChange}
                  required
                />
              </div>

              <div className="register-field">
                <label htmlFor="reg-farm-size">Farm Size (acres)</label>
                <input
                  id="reg-farm-size"
                  type="number"
                  name="farm_size"
                  min="0.01"
                  step="0.01"
                  placeholder="Enter farm size in acres"
                  value={formData.farm_size}
                  onChange={handleChange}
                  required
                />
              </div>
            </>
          )}

          {error && (
            <div className="register-message register-error">
              {error}
            </div>
          )}

          {success && (
            <div className="register-message register-success">
              {success}
            </div>
          )}

          <button
            type="submit"
            className="register-button"
            disabled={loading}
          >
            <span>
              {loading ? "Creating Account..." : "Create your account"}
            </span>

            <span className="register-button-arrow">↗</span>
          </button>

        </form>

        <div className="register-login-text">
          <span>Already have an account?</span>
          <Link to="/login">Login</Link>
        </div>

        <Link to="/" className="register-back-home">
          ← Back to home
        </Link>

      </div>

      {/* Decorative Elements */}
      <div className="register-floating register-float-one">🌿</div>
      <div className="register-floating register-float-two">🌾</div>

    </div>
  );
}

export default Register;
