
import "./App.css";

const features = [
  {
    icon: "⚙️",
    title: "Orchestration",
    description:
      "Centralize infrastructure operations and automate complex workflows.",
  },
  {
    icon: "🔐",
    title: "Security & Governance",
    description:
      "Manage roles, approvals and audit trails from one secure platform.",
  },
  {
    icon: "💰",
    title: "FinOps",
    description:
      "Monitor infrastructure costs and keep your cloud spending under control.",
  },
  {
    icon: "🧩",
    title: "Modular Plugins",
    description:
      "Extend the platform with ready-to-use modules adapted to your needs.",
  },
];

function App() {
  return (
    <div className="app">
      <nav className="navbar">
        <a href="#" className="brand">
          <span className="brand-icon">K</span>
          KuberWeaver
        </a>

        <div className="nav-links">
          <a href="#features">Features</a>
          <a href="#about">About</a>
          <a href="#documentation">Documentation</a>
        </div>

        <a href="#features" className="nav-button">
          Explore platform ↗
        </a>
      </nav>

      <main>
        <section className="hero" id="about">
          <div className="hero-content">
            <span className="eyebrow">
              <span className="status-dot" />
              INFRASTRUCTURE PLATFORM ENGINEERING
            </span>

            <h1>
              Your infrastructure.
              <br />
              <span>Unified. Controlled.</span>
              <br />
              Automated.
            </h1>

            <p className="hero-description">
              Simplify infrastructure operations with one modular,
              self-hosted platform. Automate workflows, secure
              deployments and keep full control of your resources.
            </p>

            <div className="hero-actions">
              <a href="#features" className="primary-button">
                Discover KuberWeaver →
              </a>
              <a href="#documentation" className="secondary-button">
                Documentation
              </a>
            </div>

            <div className="hero-note">
              <span>✓</span> Self-hosted
              <span>✓</span> Modular
              <span>✓</span> Open source
            </div>
          </div>

          <div className="dashboard">
            <div className="dashboard-header">
              <div>
                <span className="dashboard-label">KUBERWEAVER</span>
                <h3>Infrastructure overview</h3>
              </div>
              <span className="system-status">
                <span className="status-dot" />
                System ready
              </span>
            </div>

            <div className="dashboard-grid">
              <div className="metric-card">
                <span className="metric-icon">🛡️</span>
                <span className="metric-label">Security</span>
                <strong>Protected</strong>
                <span className="metric-detail">Access controlled</span>
              </div>

              <div className="metric-card">
                <span className="metric-icon">💳</span>
                <span className="metric-label">FinOps</span>
                <strong>Monitored</strong>
                <span className="metric-detail">Cost visibility</span>
              </div>

              <div className="metric-card">
                <span className="metric-icon">🔄</span>
                <span className="metric-label">Orchestration</span>
                <strong>Centralized</strong>
                <span className="metric-detail">Unified workflows</span>
              </div>

              <div className="metric-card">
                <span className="metric-icon">📋</span>
                <span className="metric-label">Approvals</span>
                <strong>Traceable</strong>
                <span className="metric-detail">Auditable actions</span>
              </div>
            </div>

            <div className="dashboard-footer">
              <span className="pulse-dot" />
              Your infrastructure, one control plane.
            </div>
          </div>
        </section>

        <section className="features-section" id="features">
          <div className="section-heading">
            <span className="eyebrow">ONE PLATFORM, MORE CONTROL</span>
            <h2>Everything you need to manage infrastructure.</h2>
            <p>
              A secure core combined with modular capabilities
              to simplify your infrastructure lifecycle.
            </p>
          </div>

          <div className="features-grid">
            {features.map((feature) => (
              <article className="feature-card" key={feature.title}>
                <div className="feature-icon">{feature.icon}</div>
                <h3>{feature.title}</h3>
                <p>{feature.description}</p>
                <a href="#documentation">Learn more ↗</a>
              </article>
            ))}
          </div>
        </section>

        <section className="cta-section" id="documentation">
          <span className="eyebrow">BUILT FOR INFRASTRUCTURE TEAMS</span>
          <h2>Take control of your infrastructure.</h2>
          <p>
            Bring automation, governance and visibility together
            with KuberWeaver.
          </p>
          <a href="#about" className="primary-button">
            Explore KuberWeaver →
          </a>
        </section>
      </main>

      <footer className="footer">
        <a href="#" className="brand">
          <span className="brand-icon">K</span>
          KuberWeaver
        </a>
        <span>Infrastructure automation, simplified.</span>
        <span>© 2026 KuberWeaver</span>
      </footer>
    </div>
  );
}

export default App;
