import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import API from "../api";
import "./ForgotPassword.css";

function extractErrorMessage(err) {
  if (!err.response) {
    return "Unable to connect to the server. Please try again.";
  }

  const data = err.response.data;
  if (typeof data === "string") {
    return data;
  }

  if (data && typeof data === "object") {
    return (
      data.detail ||
      data.non_field_errors?.[0] ||
      data.mobile?.[0] ||
      data.otp?.[0] ||
      data.new_password?.[0] ||
      data.confirm_password?.[0] ||
      "Unable to process your request. Please try again."
    );
  }

  return "Unable to process your request. Please try again.";
}

function ForgotPassword() {
  const navigate = useNavigate();
  const redirectTimerRef = useRef(null);

  const [step, setStep] = useState(1);
  const [mobile, setMobile] = useState("");
  const [otp, setOtp] = useState("");
  const [verificationId, setVerificationId] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const [cooldown, setCooldown] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    if (cooldown <= 0) return undefined;

    const timer = setInterval(() => {
      setCooldown((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);

    return () => clearInterval(timer);
  }, [cooldown]);

  useEffect(() => {
    return () => {
      if (redirectTimerRef.current) {
        clearTimeout(redirectTimerRef.current);
      }
    };
  }, []);

  const handleRequestOtp = async (e) => {
    e.preventDefault();
    const trimmedMobile = mobile.trim();

    if (!trimmedMobile) {
      setError("Please enter your registered mobile number.");
      return;
    }

    setLoading(true);
    setError("");
    setSuccess("");

    try {
      const response = await API.post("accounts/password-reset/request-otp/", {
        mobile: trimmedMobile,
      });

      setMobile(trimmedMobile);
      setStep(2);
      setCooldown(60);
      setSuccess(
        response.data?.detail ||
          "If this mobile number is registered, an OTP has been sent."
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const handleResendOtp = async () => {
    if (cooldown > 0 || loading) return;

    setLoading(true);
    setError("");
    setSuccess("");

    try {
      const response = await API.post("accounts/password-reset/request-otp/", {
        mobile: mobile.trim(),
      });

      setCooldown(60);
      setSuccess(
        response.data?.detail ||
          "If this mobile number is registered, an OTP has been sent."
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    const cleanedOtp = otp.trim();

    if (cleanedOtp.length !== 6) {
      setError("Please enter the 6-digit OTP.");
      return;
    }

    setLoading(true);
    setError("");
    setSuccess("");

    try {
      const response = await API.post("accounts/password-reset/verify-otp/", {
        mobile: mobile.trim(),
        otp: cleanedOtp,
      });

      setVerificationId(response.data?.verification_id || "");
      setOtp("");
      setStep(3);
      setSuccess("OTP verified. Please set your new password.");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const handleBackToMobile = () => {
    setStep(1);
    setOtp("");
    setVerificationId("");
    setNewPassword("");
    setConfirmPassword("");
    setError("");
    setSuccess("");
  };

  const handleConfirmReset = async (e) => {
    e.preventDefault();

    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setLoading(true);
    setError("");
    setSuccess("");

    try {
      const response = await API.post("accounts/password-reset/confirm/", {
        mobile: mobile.trim(),
        verification_id: verificationId,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });

      setVerificationId("");
      setNewPassword("");
      setConfirmPassword("");
      setSuccess(
        response.data?.detail ||
          "Password has been reset successfully. Redirecting to login..."
      );

      redirectTimerRef.current = setTimeout(() => {
        navigate("/login");
      }, 1500);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="forgot-page">
      <div className="forgot-background"></div>

      <div className="forgot-story-panel">
        <div className="forgot-community">
          <div className="forgot-avatar-stack">
            <span className="forgot-avatar">🌾</span>
            <span className="forgot-avatar">👨‍🌾</span>
            <span className="forgot-avatar">🧑‍🌾</span>
            <span className="forgot-avatar forgot-count">+</span>
          </div>

          <div className="forgot-community-text">
            <strong>ACCOUNT RECOVERY</strong>
            <span>Secure mobile verification</span>
          </div>
        </div>

        <div className="forgot-story-content">
          <h1>
            Back to the
            <br />
            <span>granary.</span>
          </h1>

          <p>
            Verify your registered mobile number with a one-time code to
            securely reset your password and continue trading directly.
          </p>
        </div>

        <div className="forgot-story-footer">
          <span className="forgot-leaf-icon">✳</span>
          <span>Grow locally. Sell directly. Buy fresh.</span>
        </div>
      </div>

      <div className="forgot-card">
        <div className="forgot-brand">
          <div className="forgot-brand-icon">🌾</div>
          <h2>
            FARMER'S
            <br />
            <span>ONLINE GRANARY</span>
          </h2>
        </div>

        <div className="forgot-heading">
          <h2>Reset password</h2>
          <p>
            {step === 1 && "Enter your registered mobile number to receive an OTP."}
            {step === 2 && "Enter the 6-digit OTP sent to your mobile number."}
            {step === 3 && "Create a strong new password for your account."}
          </p>
        </div>

        <div className="forgot-steps" aria-label="Password reset progress">
          <div className={`forgot-step${step >= 1 ? " is-active" : ""}`}>
            <span className="forgot-step-num">1</span>
            <span>Mobile</span>
          </div>
          <span className="forgot-step-line"></span>
          <div className={`forgot-step${step >= 2 ? " is-active" : ""}`}>
            <span className="forgot-step-num">2</span>
            <span>Verify OTP</span>
          </div>
          <span className="forgot-step-line"></span>
          <div className={`forgot-step${step >= 3 ? " is-active" : ""}`}>
            <span className="forgot-step-num">3</span>
            <span>Password</span>
          </div>
        </div>

        {step === 1 && (
          <form onSubmit={handleRequestOtp} className="forgot-form">
            <div className="forgot-input-group">
              <label htmlFor="forgot-mobile">Registered Mobile Number</label>
              <input
                id="forgot-mobile"
                type="tel"
                maxLength={15}
                placeholder="Enter your mobile number"
                value={mobile}
                onChange={(e) => setMobile(e.target.value)}
                required
                autoComplete="tel"
              />
            </div>

            {error && <p className="forgot-error">{error}</p>}
            {success && <p className="forgot-success">{success}</p>}

            <button
              type="submit"
              className="forgot-submit-button"
              disabled={loading}
            >
              <span>{loading ? "Sending OTP..." : "Send OTP"}</span>
              <span className="forgot-button-arrow">↗</span>
            </button>
          </form>
        )}

        {step === 2 && (
          <form onSubmit={handleVerifyOtp} className="forgot-form">
            <div className="forgot-input-group">
              <label htmlFor="forgot-otp">6-Digit OTP</label>
              <input
                id="forgot-otp"
                type="text"
                inputMode="numeric"
                maxLength={6}
                placeholder="Enter 6-digit OTP"
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
                required
                autoComplete="one-time-code"
              />
            </div>

            <div className="forgot-otp-actions">
              <button
                type="button"
                className="forgot-secondary-btn"
                onClick={handleBackToMobile}
                disabled={loading}
              >
                ← Back
              </button>

              <button
                type="button"
                className="forgot-resend-btn"
                onClick={handleResendOtp}
                disabled={loading || cooldown > 0}
              >
                {cooldown > 0 ? `Resend OTP in ${cooldown}s` : "Resend OTP"}
              </button>
            </div>

            {error && <p className="forgot-error">{error}</p>}
            {success && <p className="forgot-success">{success}</p>}

            <button
              type="submit"
              className="forgot-submit-button"
              disabled={loading}
            >
              <span>{loading ? "Verifying..." : "Verify OTP"}</span>
              <span className="forgot-button-arrow">↗</span>
            </button>
          </form>
        )}

        {step === 3 && (
          <form onSubmit={handleConfirmReset} className="forgot-form">
            <div className="forgot-input-group">
              <label htmlFor="forgot-new-password">New Password</label>
              <div className="forgot-password-wrapper">
                <input
                  id="forgot-new-password"
                  type={showNewPassword ? "text" : "password"}
                  placeholder="Enter new password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                  autoComplete="new-password"
                />
                <button
                  type="button"
                  className="forgot-visibility-btn"
                  aria-label={showNewPassword ? "Hide new password" : "Show new password"}
                  aria-pressed={showNewPassword}
                  onClick={() => setShowNewPassword((prev) => !prev)}
                >
                  {showNewPassword ? "Hide" : "Show"}
                </button>
              </div>
            </div>

            <div className="forgot-input-group">
              <label htmlFor="forgot-confirm-password">Confirm Password</label>
              <div className="forgot-password-wrapper">
                <input
                  id="forgot-confirm-password"
                  type={showConfirmPassword ? "text" : "password"}
                  placeholder="Confirm new password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                  autoComplete="new-password"
                />
                <button
                  type="button"
                  className="forgot-visibility-btn"
                  aria-label={
                    showConfirmPassword
                      ? "Hide confirm password"
                      : "Show confirm password"
                  }
                  aria-pressed={showConfirmPassword}
                  onClick={() => setShowConfirmPassword((prev) => !prev)}
                >
                  {showConfirmPassword ? "Hide" : "Show"}
                </button>
              </div>
            </div>

            {error && <p className="forgot-error">{error}</p>}
            {success && <p className="forgot-success">{success}</p>}

            <button
              type="submit"
              className="forgot-submit-button"
              disabled={loading}
            >
              <span>{loading ? "Resetting..." : "Reset Password"}</span>
              <span className="forgot-button-arrow">↗</span>
            </button>
          </form>
        )}

        <div className="forgot-login-text">
          <span>Remembered your password?</span>
          <Link to="/login">Back to Login</Link>
        </div>

        <Link to="/" className="forgot-back-home">
          ← Back to home
        </Link>
      </div>
    </div>
  );
}

export default ForgotPassword;
