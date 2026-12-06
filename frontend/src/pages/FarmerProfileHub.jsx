import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import API from "../api";
import Navbar from "../components/Navbar";
import "./FarmerProfileHub.css";

const EMPTY_FILTERS = {
  search: "",
  district: "",
  farming_type: "",
  crop: "",
};

function isCanceledRequest(error) {
  return error?.code === "ERR_CANCELED";
}

function formatFarmingType(value) {
  return value
    ? value.replace(/_/g, " ").replace(/^\w/, (letter) => letter.toUpperCase())
    : "";
}

function getDistrictOptions(farmers) {
  return Array.from(
    new Set(
      farmers
        .filter((farmer) => farmer?.is_public_profile === true)
        .map((farmer) => farmer.district?.trim())
        .filter(Boolean)
    )
  ).sort((first, second) => first.localeCompare(second));
}

function FarmerProfileHub() {
  const [filters, setFilters] = useState(EMPTY_FILTERS);
  const { search, district, farming_type, crop } = filters;
  const [farmers, setFarmers] = useState([]);
  const [districts, setDistricts] = useState([]);
  const [districtError, setDistrictError] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retryCount, setRetryCount] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    API.get("accounts/farmers/", { signal: controller.signal })
      .then((response) => {
        if (!Array.isArray(response.data)) {
          throw new Error("Unexpected farmer list response.");
        }
        if (active) {
          setDistricts(getDistrictOptions(response.data));
          setDistrictError("");
        }
      })
      .catch((requestError) => {
        if (active && !isCanceledRequest(requestError)) {
          console.error("Farmer district options failed:", requestError);
          setDistrictError(
            "District options could not be loaded. Other filters are still available."
          );
        }
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const params = {};
    if (search.trim()) params.search = search.trim();
    if (district.trim()) params.district = district.trim();
    if (farming_type.trim()) params.farming_type = farming_type.trim();
    if (crop.trim()) params.crop = crop.trim();

    API.get("accounts/farmers/", {
      params,
      signal: controller.signal,
    })
      .then((response) => {
        if (!Array.isArray(response.data)) {
          throw new Error("Unexpected farmer list response.");
        }
        if (active) {
          setFarmers(
            response.data.filter(
              (farmer) => farmer?.is_public_profile === true
            )
          );
        }
      })
      .catch((requestError) => {
        if (!active || isCanceledRequest(requestError)) return;
        console.error("Farmer profiles failed:", requestError);
        setFarmers([]);
        setError("Unable to load farmer profiles. Please try again.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [
    search,
    district,
    farming_type,
    crop,
    retryCount,
  ]);

  const updateFilter = (field, value) => {
    setLoading(true);
    setError("");
    setFilters((current) => ({ ...current, [field]: value }));
  };

  const clearFilters = () => {
    setLoading(true);
    setError("");
    setFilters({ ...EMPTY_FILTERS });
  };
  const retryRequest = () => {
    setLoading(true);
    setError("");
    setRetryCount((count) => count + 1);
  };
  const hasActiveFilters = Object.values(filters).some(Boolean);

  return (
    <div className="fph-page">
      <Navbar />

      <main className="fph-container">
        <header className="fph-heading">
          <p className="fph-eyebrow">MEET THE GROWERS</p>
          <h1>Farmer Profile Hub</h1>
          <p>
            Discover local farmers, learn about their farms, and explore the
            crops they grow.
          </p>
        </header>

        <section className="fph-filter-panel" aria-label="Find farmers">
          <div className="fph-filter-grid">
            <div className="fph-filter-field fph-search-field">
              <label htmlFor="fph-search">Search farmers and farms</label>
              <input
                id="fph-search"
                type="search"
                value={filters.search}
                onChange={(event) => updateFilter("search", event.target.value)}
                placeholder="Name, farm, village or district"
              />
            </div>

            <div className="fph-filter-field">
              <label htmlFor="fph-district">District</label>
              <select
                id="fph-district"
                value={filters.district}
                onChange={(event) =>
                  updateFilter("district", event.target.value)
                }
                disabled={Boolean(districtError)}
              >
                <option value="">All districts</option>
                {districts.map((district) => (
                  <option key={district} value={district}>
                    {district}
                  </option>
                ))}
              </select>
            </div>

            <div className="fph-filter-field">
              <label htmlFor="fph-farming-type">Farming type</label>
              <select
                id="fph-farming-type"
                value={filters.farming_type}
                onChange={(event) =>
                  updateFilter("farming_type", event.target.value)
                }
              >
                <option value="">All farming types</option>
                <option value="organic">Organic</option>
                <option value="conventional">Conventional</option>
                <option value="mixed">Mixed</option>
                <option value="other">Other</option>
              </select>
            </div>

            <div className="fph-filter-field">
              <label htmlFor="fph-crop">Crop</label>
              <input
                id="fph-crop"
                type="search"
                value={filters.crop}
                onChange={(event) => updateFilter("crop", event.target.value)}
                placeholder="Filter by crop"
              />
            </div>
          </div>

          {districtError && (
            <p className="fph-filter-note" role="status">
              {districtError}
            </p>
          )}

          {hasActiveFilters && (
            <button
              type="button"
              className="fph-clear-button"
              onClick={clearFilters}
            >
              Clear filters
            </button>
          )}
        </section>

        <section className="fph-results" aria-live="polite">
          {loading && (
            <div className="fph-state-card" role="status">
              <span className="fph-state-icon" aria-hidden="true">
                🌱
              </span>
              <h2>Loading farmer profiles</h2>
              <p>Please wait while we find public farms.</p>
            </div>
          )}

          {!loading && error && (
            <div className="fph-state-card fph-error-card" role="alert">
              <h2>Profiles are temporarily unavailable</h2>
              <p>{error}</p>
              <button
                type="button"
                className="fph-primary-button"
                onClick={retryRequest}
              >
                Try again
              </button>
            </div>
          )}

          {!loading && !error && farmers.length === 0 && (
            <div className="fph-state-card">
              <span className="fph-state-icon" aria-hidden="true">
                🌾
              </span>
              <h2>No public farms found</h2>
              <p>Try changing your search or clearing the filters.</p>
              {hasActiveFilters && (
                <button
                  type="button"
                  className="fph-primary-button"
                  onClick={clearFilters}
                >
                  Clear filters
                </button>
              )}
            </div>
          )}

          {!loading && !error && farmers.length > 0 && (
            <>
              <p className="fph-result-count">
                {farmers.length} {farmers.length === 1 ? "farmer" : "farmers"}
              </p>
              <div className="fph-farmer-grid">
                {farmers.map((farmer) => {
                  const location = [farmer.village, farmer.district]
                    .map((part) => part?.trim())
                    .filter(Boolean)
                    .join(", ");
                  const farmName = farmer.farm_name?.trim();
                  const crops = farmer.crops_grown?.trim();
                  const farmingType = formatFarmingType(farmer.farming_type);
                  const hasFarmSize =
                    farmer.farm_size !== null &&
                    farmer.farm_size !== undefined &&
                    farmer.farm_size !== "";

                  return (
                    <article className="fph-farmer-card" key={farmer.id}>
                      <div className="fph-card-heading">
                        {farmer.profile_picture ? (
                          <img
                            className="fph-avatar"
                            src={farmer.profile_picture}
                            alt={`${farmer.display_name} profile`}
                          />
                        ) : (
                          <div
                            className="fph-avatar"
                            aria-label="Default farmer avatar"
                          >
                            🌱
                          </div>
                        )}
                        <div className="fph-card-title">
                          <h2>{farmer.display_name}</h2>
                          {farmName && <p>{farmName}</p>}
                        </div>
                        <span
                          className={
                            farmer.is_verified_farmer === true
                              ? "fph-verified-badge"
                              : "fph-unverified-badge"
                          }
                        >
                          {farmer.is_verified_farmer === true
                            ? "✓ Verified farmer"
                            : "Unverified farmer"}
                        </span>
                      </div>

                      <dl className="fph-farmer-facts">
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
                            <dd>{farmer.farm_size} acres</dd>
                          </div>
                        )}
                      </dl>

                      <Link
                        className="fph-primary-button"
                        to={`/farmers/${farmer.id}`}
                      >
                        View Farm Profile
                      </Link>
                    </article>
                  );
                })}
              </div>
            </>
          )}
        </section>
      </main>
    </div>
  );
}

export default FarmerProfileHub;
