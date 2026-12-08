import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import API from "../api";
import Navbar from "../components/Navbar";
import { formatQuantity } from "../utils/quantity";
import PublicFarmerReviews from "../components/PublicFarmerReviews";
import "./FarmerPublicProfile.css";

function isCanceledRequest(error) {
  return error?.code === "ERR_CANCELED";
}

function formatFarmingType(value) {
  return value
    ? value.replace(/_/g, " ").replace(/^\w/, (letter) => letter.toUpperCase())
    : "";
}

function FarmerPublicProfile() {
  const { id } = useParams();
  const [retryCount, setRetryCount] = useState(0);
  const [profileState, setProfileState] = useState({
    profileId: null,
    loading: true,
    profile: null,
    error: "",
    notFound: false,
  });
  const [productsState, setProductsState] = useState({
    profileId: null,
    loading: false,
    products: [],
    error: "",
  });

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    API.get(`accounts/farmers/${id}/`, { signal: controller.signal })
      .then((response) => {
        const profile = response.data;
        if (
          !profile ||
          typeof profile !== "object" ||
          profile.is_public_profile !== true
        ) {
          if (active) {
            setProfileState({
              profileId: id,
              loading: false,
              profile: null,
              error: "",
              notFound: true,
            });
          }
          return;
        }

        if (!active) return;

        if (active) {
          setProfileState({
            profileId: id,
            loading: false,
            profile,
            error: "",
            notFound: false,
          });
          setProductsState({
            profileId: id,
            loading: true,
            products: [],
            error: "",
          });
        }

        return API.get("products/", {
          params: { seller_id: profile.id },
          signal: controller.signal,
        })
          .then((productsResponse) => {
            if (!Array.isArray(productsResponse.data)) {
              throw new Error("Unexpected farmer products response.");
            }
            if (active) {
              setProductsState({
                profileId: id,
                loading: false,
                products: productsResponse.data,
                error: "",
              });
            }
          })
          .catch((requestError) => {
            if (!active || isCanceledRequest(requestError)) return;
            console.error("Farmer products failed:", requestError);
            setProductsState({
              profileId: id,
              loading: false,
              products: [],
              error: "Available products could not be loaded.",
            });
          });
      })
      .catch((requestError) => {
        if (!active || isCanceledRequest(requestError)) return;
        if (requestError.response?.status === 404) {
          setProfileState({
            profileId: id,
            loading: false,
            profile: null,
            error: "",
            notFound: true,
          });
          return;
        }
        console.error("Public farmer profile failed:", requestError);
        setProfileState({
          profileId: id,
          loading: false,
          profile: null,
          error: "Unable to load this farmer profile. Please try again.",
          notFound: false,
        });
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [id, retryCount]);

  const retryProfile = () => {
    setProfileState({
      profileId: id,
      loading: true,
      profile: null,
      error: "",
      notFound: false,
    });
    setProductsState({
      profileId: id,
      loading: false,
      products: [],
      error: "",
    });
    setRetryCount((count) => count + 1);
  };

  const profileIsCurrent = profileState.profileId === id;
  const loading = !profileIsCurrent || profileState.loading;
  const profile = profileIsCurrent ? profileState.profile : null;
  const profileError = profileIsCurrent ? profileState.error : "";
  const profileNotFound = profileIsCurrent && profileState.notFound;
  const productsAreCurrent = productsState.profileId === id;
  const productsLoading = !productsAreCurrent || productsState.loading;
  const products = productsAreCurrent ? productsState.products : [];
  const productsError = productsAreCurrent ? productsState.error : "";

  if (loading) {
    return (
      <div className="fpp-page">
        <Navbar />
        <main className="fpp-container">
          <div className="fpp-state-card" role="status">
            <span className="fpp-state-icon" aria-hidden="true">
              🌱
            </span>
            <h1>Loading farmer profile</h1>
            <p>Please wait while we load public farm information.</p>
          </div>
        </main>
      </div>
    );
  }

  if (profileNotFound) {
    return (
      <div className="fpp-page">
        <Navbar />
        <main className="fpp-container">
          <div className="fpp-state-card">
            <h1>Farmer profile not found</h1>
            <p>
              This profile is unavailable or has not been shared publicly.
            </p>
            <Link to="/farmers" className="fpp-button">
              Back to Farmer Profile Hub
            </Link>
          </div>
        </main>
      </div>
    );
  }

  if (profileError || !profile) {
    return (
      <div className="fpp-page">
        <Navbar />
        <main className="fpp-container">
          <div className="fpp-state-card fpp-error-card" role="alert">
            <h1>Profile unavailable</h1>
            <p>{profileError || "Unable to load this farmer profile."}</p>
            <button
              type="button"
              className="fpp-button"
              onClick={retryProfile}
            >
              Try again
            </button>
          </div>
        </main>
      </div>
    );
  }

  const location = [profile.village, profile.taluk, profile.district]
    .map((part) => part?.trim())
    .filter(Boolean)
    .join(", ");
  const farmName = profile.farm_name?.trim();
  const farmingType = formatFarmingType(profile.farming_type);
  const crops = profile.crops_grown?.trim();
  const hasFarmSize =
    profile.farm_size !== null &&
    profile.farm_size !== undefined &&
    profile.farm_size !== "";

  return (
    <div className="fpp-page">
      <Navbar />

      <main className="fpp-container">
        <Link to="/farmers" className="fpp-back-link">
          ← Farmer Profile Hub
        </Link>

        <section className="fpp-profile-card">
          <div className="fpp-profile-heading">
            {profile.profile_picture ? (
              <img
                className="fpp-profile-avatar"
                src={profile.profile_picture}
                alt={`${profile.display_name} profile`}
              />
            ) : (
              <div
                className="fpp-profile-avatar"
                aria-label="Default farmer avatar"
              >
                🌱
              </div>
            )}
            <div>
              <p className="fpp-eyebrow">FARMER PROFILE</p>
              <h1>{profile.display_name}</h1>
              {farmName && <p className="fpp-farm-name">{farmName}</p>}
            </div>
            <span
              className={`fpp-verification-status${
                profile.is_verified_farmer === true ? " is-verified" : ""
              }`}
            >
              {profile.is_verified_farmer === true
                ? "✓ Verified farmer"
                : "Unverified farmer"}
            </span>
          </div>

          <dl className="fpp-profile-facts">
            {location && (
              <div>
                <dt>Location</dt>
                <dd>{location}</dd>
              </div>
            )}
            {farmingType && (
              <div>
                <dt>Farming type</dt>
                <dd>{farmingType}</dd>
              </div>
            )}
            {crops && (
              <div>
                <dt>Crops grown</dt>
                <dd>{crops}</dd>
              </div>
            )}
            {hasFarmSize && (
              <div>
                <dt>Farm size</dt>
                <dd>{profile.farm_size} acres</dd>
              </div>
            )}
            {profile.mobile && (
              <div>
                <dt>Mobile</dt>
                <dd>
                  <a href={`tel:${profile.mobile}`}>{profile.mobile}</a>
                </dd>
              </div>
            )}
          </dl>
        </section>

        <PublicFarmerReviews farmerId={profile.id} />

        <section className="fpp-products-section">
          <div className="fpp-section-heading">
            <div>
              <p className="fpp-eyebrow">FROM THIS FARM</p>
              <h2>Available products</h2>
            </div>
            {!productsLoading && !productsError && (
              <span className="fpp-product-count">
                {products.length} {products.length === 1 ? "product" : "products"}
              </span>
            )}
          </div>

          {productsLoading && (
            <div className="fpp-state-card" role="status">
              <p>Loading available products...</p>
            </div>
          )}

          {!productsLoading && productsError && (
            <div className="fpp-state-card fpp-error-card" role="alert">
              <p>{productsError}</p>
              <button
                type="button"
                className="fpp-button"
                onClick={retryProfile}
              >
                Try again
              </button>
            </div>
          )}

          {!productsLoading && !productsError && products.length === 0 && (
            <div className="fpp-state-card">
              <p>There are no available products from this farm right now.</p>
            </div>
          )}

          {!productsLoading && !productsError && products.length > 0 && (
            <div className="market-product-grid fpp-product-grid">
              {products.map((product) => {
                const imageUrl = product.image
                  ? product.image.startsWith("http")
                    ? product.image
                    : `http://127.0.0.1:8000${product.image}`
                  : null;
                const inStock = Number(product.quantity) > 0;

                return (
                  <Link
                    to={`/product/${product.id}`}
                    className="market-product-card"
                    key={product.id}
                  >
                    <div className="market-product-image-wrapper">
                      {imageUrl ? (
                        <img
                          src={imageUrl}
                          alt={product.name}
                          className="market-product-image"
                          loading="lazy"
                        />
                      ) : (
                        <div className="market-no-image">
                          <span>🌾</span>
                          <p>No image available</p>
                        </div>
                      )}
                      {product.category && (
                        <span className="market-category-badge">
                          {product.category}
                        </span>
                      )}
                      <span
                        className={`market-availability-badge ${
                          inStock ? "in-stock" : "out-of-stock"
                        }`}
                      >
                        {inStock ? "Available" : "Out of Stock"}
                      </span>
                    </div>

                    <div className="market-product-details">
                      <h3>{product.name}</h3>
                      {product.price !== null &&
                        product.price !== undefined &&
                        product.price !== "" && (
                          <div className="market-product-price">
                            <strong>₹{product.price}</strong>
                            {product.unit && <span>/ {product.unit}</span>}
                          </div>
                        )}
                      {product.quantity !== null &&
                        product.quantity !== undefined &&
                        product.quantity !== "" && (
                          <div className="market-product-quantity">
                            <span aria-hidden="true">📦</span>
                            {formatQuantity(product.quantity, product.unit)}
                          </div>
                        )}
                    </div>
                  </Link>
                );
              })}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

export default FarmerPublicProfile;
