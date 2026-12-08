
import { useEffect, useState } from "react";
import API from "../api";
import { formatQuantity } from "../utils/quantity";
import "./FarmerProductManager.css";

const VALID_CATEGORIES = ["pulses", "millets", "cereals"];

const initialForm = {
  name: "",
  category: "pulses",
  description: "",
  price: "",
  quantity: "",
  unit: "kg",
  is_available: true,
};

function FarmerProductManager() {
  const [products, setProducts] = useState([]);
  const [form, setForm] = useState(initialForm);
  const [image, setImage] = useState(null);
  const [editingId, setEditingId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const token = localStorage.getItem("token");

  const fetchProducts = async () => {
    setLoading(true);
    setError("");

    try {
      const response = await API.get("products/", {
        params: { mine: "true" },
        headers: {
          Authorization: `Token ${token}`,
        },
      });

      setProducts(response.data);
    } catch (err) {
      console.error("Fetching farmer products failed:", err);
      setError("Unable to load your products.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProducts();
  }, []);

  const handleChange = (e) => {
    const { name, value } = e.target;

    setForm((prev) => ({
      ...prev,
      [name]: value,
    }));
  };

  const resetForm = () => {
    setForm(initialForm);
    setImage(null);
    setEditingId(null);

    const fileInput = document.getElementById("farmer-product-image");
    if (fileInput) fileInput.value = "";
  };

  const handleEdit = (product) => {
    setEditingId(product.id);

    setForm({
      name: product.name || "",
      // Preserve the existing category value even if it is a legacy category.
      // The form will show a warning and require the farmer to select a new one before saving.
      category: product.category || "pulses",
      description: product.description || "",
      price: product.price || "",
      quantity: product.quantity || "",
      unit: product.unit || "kg",
      is_available: product.is_available,
    });

    setImage(null);
    setMessage("");
    setError("");

    document.getElementById("farmer-product-form")?.scrollIntoView({
      behavior: "smooth",
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    setSaving(true);
    setError("");
    setMessage("");

    try {
      const formData = new FormData();

      formData.append("name", form.name.trim());
      formData.append("category", form.category);
      formData.append("description", form.description);
      formData.append("price", form.price);
      formData.append("quantity", form.quantity);
      formData.append("unit", form.unit);
      formData.append("is_available", String(form.is_available));

      if (image) {
        formData.append("image", image);
      }

      const config = {
        headers: {
          Authorization: `Token ${token}`,
        },
      };

      if (editingId) {
        await API.patch(`products/${editingId}/`, formData, config);
        setMessage("Product updated successfully.");
      } else {
        await API.post("products/", formData, config);
        setMessage("Product added successfully.");
      }

      resetForm();
      await fetchProducts();
    } catch (err) {
      console.error("Saving product failed:", err);

      const data = err.response?.data;

      if (data && typeof data === "object") {
        const firstError = Object.values(data).flat()[0];
        setError(firstError || "Unable to save product.");
      } else {
        setError("Unable to save product. Please try again.");
      }
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (productId) => {
    const confirmed = window.confirm(
      "Are you sure you want to delete this product?"
    );

    if (!confirmed) return;

    setError("");
    setMessage("");

    try {
      await API.delete(`products/${productId}/`, {
        headers: {
          Authorization: `Token ${token}`,
        },
      });

      setMessage("Product deleted successfully.");

      if (editingId === productId) {
        resetForm();
      }

      await fetchProducts();
    } catch (err) {
      console.error("Deleting product failed:", err);
      setError("Unable to delete product.");
    }
  };

  const handleAvailability = async (product) => {
    setError("");
    setMessage("");

    try {
      await API.patch(
        `products/${product.id}/`,
        { is_available: !product.is_available },
        {
          headers: {
            Authorization: `Token ${token}`,
          },
        }
      );

      setMessage("Product availability updated.");
      await fetchProducts();
    } catch (err) {
      console.error("Updating availability failed:", err);
      setError("Unable to update product availability.");
    }
  };

  return (
    <section className="farmer-product-manager">
      <div className="fpm-heading">
        <div className="fpm-heading-content">
          <span className="fpm-eyebrow">YOUR FARM · YOUR PRODUCE</span>
          <h2>My Products</h2>
          <p>Manage your harvest, prices and available stock.</p>
        </div>

        <button
          type="button"
          className="fpm-refresh"
          onClick={fetchProducts}
          disabled={loading}
        >
          <span className="fpm-refresh-icon">↻</span>
          {loading ? "Refreshing..." : "Refresh inventory"}
        </button>
      </div>

      <div className="fpm-inventory-overview">
        <div className="fpm-overview-item">
          <span className="fpm-overview-icon">🌾</span>
          <div>
            <span className="fpm-overview-label">Total products</span>
            <strong>{products.length}</strong>
          </div>
        </div>

        <div className="fpm-overview-item">
          <span className="fpm-overview-icon">🟢</span>
          <div>
            <span className="fpm-overview-label">Available</span>
            <strong>
              {products.filter((p) => p.is_available).length}
            </strong>
          </div>
        </div>

        <div className="fpm-overview-item">
          <span className="fpm-overview-icon">⏸️</span>
          <div>
            <span className="fpm-overview-label">Unavailable</span>
            <strong>
              {products.filter((p) => !p.is_available).length}
            </strong>
          </div>
        </div>
      </div>

      <form
        id="farmer-product-form"
        className="fpm-form"
        onSubmit={handleSubmit}
      >
        <div className="fpm-form-header">
          <div className="fpm-form-title-icon">
            {editingId ? "✎" : "+"}
          </div>
          <div>
            <span className="fpm-eyebrow">
              {editingId ? "UPDATE YOUR LISTING" : "GROW YOUR MARKET"}
            </span>
            <h3>{editingId ? "Edit Product" : "Add New Product"}</h3>
            <p>
              {editingId
                ? "Update the details of your produce."
                : "List your fresh produce for customers to discover."}
            </p>
          </div>
        </div>

        <div className="fpm-form-grid">
          <div className="fpm-field">
            <label htmlFor="fpm-name">Product Name</label>
            <input
              id="fpm-name"
              name="name"
              value={form.name}
              onChange={handleChange}
              placeholder="e.g. Fresh Ragi"
              required
            />
          </div>

          <div className="fpm-field">
            <label htmlFor="fpm-category">Category</label>
            <select
              id="fpm-category"
              name="category"
              value={form.category}
              onChange={handleChange}
              required
            >
              {/* Show a warning option if the product has a legacy category not in our new list */}
              {!VALID_CATEGORIES.includes(form.category) && form.category && (
                <option value={form.category} disabled>
                  ⚠ {form.category} (outdated — please select a new category)
                </option>
              )}
              <option value="pulses">Pulses</option>
              <option value="millets">Millets</option>
              <option value="cereals">Cereals</option>
            </select>
            {!VALID_CATEGORIES.includes(form.category) && form.category && (
              <small className="fpm-category-warning">
                This product's category is no longer supported. Please select Pulses, Millets or Cereals before saving.
              </small>
            )}
          </div>

          <div className="fpm-field">
            <label htmlFor="fpm-price">Price (₹)</label>
            <input
              id="fpm-price"
              name="price"
              type="number"
              min="0.01"
              step="0.01"
              value={form.price}
              onChange={handleChange}
              placeholder="Enter price"
              required
            />
          </div>

          <div className="fpm-field">
            <label htmlFor="fpm-quantity">Available Quantity</label>
            <input
              id="fpm-quantity"
              name="quantity"
              type="number"
              min="0"
              step={form.unit === "ton" ? "0.001" : "0.01"}
              value={form.quantity}
              onChange={handleChange}
              placeholder="Enter stock quantity"
              required
            />
            <span className="fpm-image-hint">
              Stock is stored in the selected selling unit.
            </span>
          </div>

          <div className="fpm-field">
            <label htmlFor="fpm-unit">Selling Unit</label>
            <select
              id="fpm-unit"
              name="unit"
              value={form.unit}
              onChange={handleChange}
            >
              <option value="kg">Kilogram (kg)</option>
              <option value="quintal">Quintal</option>
              <option value="ton">Tonne</option>
              <option value="piece">Piece</option>
            </select>
          </div>

          <div className="fpm-field fpm-image-field">
            <label htmlFor="farmer-product-image">Product Image</label>
            <input
              id="farmer-product-image"
              type="file"
              accept="image/*"
              onChange={(e) => setImage(e.target.files?.[0] || null)}
            />
            <span className="fpm-image-hint">
              {image ? `Selected: ${image.name}` : "Choose an image of your produce"}
            </span>
          </div>
        </div>

        <div className="fpm-field fpm-description-field">
          <label htmlFor="fpm-description">Product Description</label>
          <textarea
            id="fpm-description"
            name="description"
            value={form.description}
            onChange={handleChange}
            placeholder="Tell customers about your produce, its freshness or how it was grown..."
            rows="4"
          />
        </div>

        <label className="fpm-availability-input">
          <input
            type="checkbox"
            checked={form.is_available}
            onChange={(e) =>
              setForm((prev) => ({
                ...prev,
                is_available: e.target.checked,
              }))
            }
          />
          <span className="fpm-checkbox-text">
            <strong>Available for customers</strong>
            <small>Show this product in the marketplace.</small>
          </span>
        </label>

        {error && <p className="fpm-error">{error}</p>}
        {message && <p className="fpm-success">{message}</p>}

        <div className="fpm-form-actions">
          <button type="submit" disabled={saving} className="fpm-submit">
            {saving
              ? "Saving..."
              : editingId
                ? "Save Changes"
                : "+ Add Product"}
          </button>

          {editingId && (
            <button
              type="button"
              className="fpm-cancel"
              onClick={resetForm}
            >
              Cancel Edit
            </button>
          )}
        </div>
      </form>

      <div className="fpm-inventory">
        <div className="fpm-inventory-heading">
          <div>
            <span className="fpm-eyebrow">STOCK MANAGEMENT</span>
            <h3>Your Inventory</h3>
          </div>

          <span className="fpm-count-badge">
            {products.length} {products.length === 1 ? "product" : "products"}
          </span>
        </div>

        {loading && (
          <div className="fpm-loading">
            <span className="fpm-loading-spinner"></span>
            <p>Loading your inventory...</p>
          </div>
        )}

        {!loading && products.length === 0 && (
          <div className="fpm-empty">
            <div className="fpm-empty-icon">🌱</div>
            <h4>Your inventory is waiting</h4>
            <p>You haven't added any products yet. Start by listing your first harvest.</p>
          </div>
        )}

        {!loading && products.length > 0 && (
          <div className="fpm-product-list">
            {products.map((product) => (
              <article className="fpm-product-card" key={product.id}>
                <div className="fpm-product-visual">
                  {product.image ? (
                    <img
                      className="fpm-product-image"
                      src={
                        product.image.startsWith("http")
                          ? product.image
                          : `http://127.0.0.1:8000${product.image}`
                      }
                      alt={product.name}
                    />
                  ) : (
                    <div className="fpm-no-image">🌾</div>
                  )}

                  <span
                    className={`fpm-status ${
                      product.is_available ? "available" : "unavailable"
                    }`}
                  >
                    <span className="fpm-status-dot"></span>
                    {product.is_available ? "Available" : "Unavailable"}
                  </span>
                </div>

                <div className="fpm-product-info">
                  <span className="fpm-product-category">
                    {product.category}
                  </span>

                  <h4>{product.name}</h4>

                  <div className="fpm-product-price">
                    ₹{product.price}
                    <span> / {product.unit}</span>
                  </div>

                  <div className="fpm-stock-info">
                    <span>Current stock</span>
                    <strong>
                      {formatQuantity(product.quantity, product.unit)}
                    </strong>
                  </div>

                  <div className="fpm-product-actions">
                    <button
                      type="button"
                      className="fpm-edit"
                      onClick={() => handleEdit(product)}
                    >
                      ✎ Edit
                    </button>

                    <button
                      type="button"
                      className="fpm-toggle"
                      onClick={() => handleAvailability(product)}
                    >
                      {product.is_available
                        ? "Mark Unavailable"
                        : "Make Available"}
                    </button>

                    <button
                      type="button"
                      className="fpm-delete"
                      onClick={() => handleDelete(product.id)}
                    >
                      Delete
                    </button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

export default FarmerProductManager;
