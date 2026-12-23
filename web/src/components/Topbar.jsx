import { Link } from "react-router-dom";

const NAV = [
  {
    id: "demo",
    label: "Demo",
    icon: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M8 5.5v13l10-6.5z" />
      </svg>
    ),
  },
  {
    id: "guardrails",
    label: "Guardrails",
    icon: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 7h9m7 0h3M4 17h3m7 0h7M17 4v4m0 8v4M4 12h5" />
      </svg>
    ),
  },
  {
    id: "activity",
    label: "Activity",
    icon: (
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 5h16M4 12h10m4 0h4M4 19h16" />
        <circle cx="18" cy="12" r="2" />
      </svg>
    ),
  },
];

export function Topbar({
  view,
  onView,
  activityCount,
  scenarioCount,
  apiStatus,
}) {
  return (
    <header className="topbar">
      <Link
        className="topbar-brand"
        to="/"
        aria-label="PayPermit — go to homepage"
      >
        <span className="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 32 32">
            <path d="M16 3 5 8v8c0 7.2 4.8 12.4 11 14 6.2-1.6 11-6.8 11-14V8z" />
            <path d="m11 16 3.2 3.2L21 13" />
          </svg>
        </span>
        <span className="brand-text">
          <strong>PayPermit</strong>
          <span>payment firewall / local demo</span>
        </span>
      </Link>

      <nav className="topnav" aria-label="Main">
        {NAV.map((item) => (
          <button
            key={item.id}
            type="button"
            className={`topnav-item ${view === item.id ? "is-active" : ""}`}
            onClick={() => onView(item.id)}
            aria-current={view === item.id ? "page" : undefined}
          >
            <span className="topnav-icon">{item.icon}</span>
            <span>{item.label}</span>
            {item.id === "activity" && activityCount > 0 && (
              <span className="topnav-count">{activityCount}</span>
            )}
          </button>
        ))}
      </nav>

      <div className="topbar-meta">
        <span
          className={`status-dot ${apiStatus === "offline" ? "is-offline" : ""}`}
          aria-hidden="true"
        />
        <span className="topbar-status">
          {apiStatus === "offline" ? "API offline" : "API connected"}
        </span>
        <span className="topbar-cases">{scenarioCount} cases</span>
        <span className="topbar-note">Simulated only</span>
      </div>
    </header>
  );
}