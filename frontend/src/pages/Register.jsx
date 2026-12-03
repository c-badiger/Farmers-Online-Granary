
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import API from "../api";
import "./Register.css";

function Register() {
  const navigate = useNavigate();

  const [formData, setFormData] = useState({
    username: "",
    first_name: "",
    email: "",
    password: "",
    role: "customer",
    mobile: "",
    village: "",
    taluk: "",
    district: "",
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const handleChange = (e) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value,
    });
  };

  const handleRegister = async (e) => {
    e.preventDefault();

    setLoading(true);
    setError("");
    setSuccess("");

    try {
      await API.post("accounts/register/", formData);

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
            <input
              id="reg-password"
              type="password"
              name="password"
              placeholder="Minimum 8 characters"
              value={formData.password}
              onChange={handleChange}
              minLength={8}
              autoComplete="new-password"
              required
            />
          </div>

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
            />
          </div>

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
