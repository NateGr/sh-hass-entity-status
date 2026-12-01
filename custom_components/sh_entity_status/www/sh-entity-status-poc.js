// Packaging POC only: no availability data or suppression controls.
class SHEntityStatusPocCard extends HTMLElement {
  constructor() {
    super();
    const root = this.attachShadow({ mode: "open" });
    root.innerHTML = `
      <style>
        ha-card {
          padding: 16px;
          color: var(--primary-text-color);
          background: var(--ha-card-background, var(--card-background-color));
          border-radius: var(--ha-card-border-radius, 12px);
          font-family: var(--paper-font-body1_-_font-family, inherit);
        }
        h2 {
          margin: 0 0 8px;
          font-size: var(--ha-font-size-l, 20px);
          font-weight: var(--ha-font-weight-medium, 500);
        }
        p {
          margin: 0;
          color: var(--secondary-text-color);
        }
        small {
          display: block;
          margin-top: 8px;
          color: var(--secondary-text-color);
        }
      </style>
      <ha-card>
        <h2>Entity Status - packaging POC</h2>
        <p>Hello! The bundled dashboard card loaded successfully.</p>
        <small></small>
      </ha-card>
    `;
    root.querySelector("small").textContent =
      `Test build ${new URL(import.meta.url).searchParams.get("v") || "unversioned"} - No availability monitoring UI yet`;
  }

  setConfig(config) {
    if (!config || typeof config !== "object" || Array.isArray(config)) {
      throw new Error("Card configuration must be an object.");
    }
  }

  set hass(_hass) {}

  getCardSize() {
    return 2;
  }

  static getStubConfig() {
    return {};
  }
}

if (!customElements.get("sh-entity-status-poc")) {
  customElements.define("sh-entity-status-poc", SHEntityStatusPocCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === "sh-entity-status-poc")) {
  window.customCards.push({
    type: "sh-entity-status-poc",
    name: "Entity Status packaging POC",
    description: "Beta packaging test only; no availability or suppression UI.",
    preview: true,
  });
}
