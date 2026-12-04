import Navbar from "../components/Navbar";
import "./HarvestDemandPlanner.css";

function HarvestDemandPlanner() {
  return (
    <div className="harvest-planner-page">
      <Navbar />

      <main className="harvest-planner-container">
        <header className="harvest-planner-header">
          <span>SMART FARM MANAGEMENT</span>
          <h1>Farmer Harvest & Demand Planner</h1>
          <p>
            Plan your harvest, understand product demand,
            and manage advance bookings in one place.
          </p>
        </header>

        <section className="harvest-planner-sections">
          <div className="harvest-planner-card">
            <h2>Harvest Calendar</h2>
            <p>Manage crops and upcoming harvest dates.</p>
          </div>

          <div className="harvest-planner-card">
            <h2>Product Demand Prediction</h2>
            <p>Understand expected demand for your crops.</p>
          </div>

          <div className="harvest-planner-card">
            <h2>Advance Product Booking</h2>
            <p>Manage reservations for upcoming harvests.</p>
          </div>
        </section>
      </main>
    </div>
  );
}

export default HarvestDemandPlanner;