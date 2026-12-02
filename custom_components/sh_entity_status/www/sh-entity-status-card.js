const DEFAULTS = {
  unsuppressed: "sensor.sh_entity_status_unsuppressed_list",
  suppressed: "sensor.sh_entity_status_suppressed_list",
  last_refresh: "sensor.sh_entity_status_last_registry_refresh",
};

class SHEntityStatusCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._expanded = false;
    this._pending = new Set();
    this._error = "";
    this._focusTarget = null;
    this._deviceDomains = new Map();
    this._handleFocusIn = () => {
      if (this._focusTarget &&
          this.shadowRoot.activeElement?.dataset.focus !== this._focusTarget) {
        this._focusTarget = null;
      }
    };
  }

  connectedCallback() {
    document.addEventListener("focusin", this._handleFocusIn);
  }

  disconnectedCallback() {
    document.removeEventListener("focusin", this._handleFocusIn);
  }

  setConfig(config) {
    if (!config || typeof config !== "object" || Array.isArray(config)) {
      throw new Error("Card configuration must be an object");
    }
    this._config = { ...DEFAULTS, ...config };
    for (const key of Object.keys(DEFAULTS)) {
      if (typeof this._config[key] !== "string" || !this._config[key].startsWith("sensor.")) {
        throw new Error(`${key} must be a sensor entity ID`);
      }
    }
    this._lastStates = null;
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._config) return;
    if (this._entityRegistry !== hass.entities) {
      this._entityRegistry = hass.entities;
      this._deviceDomains = new Map();
      for (const entity of Object.values(hass.entities || {})) {
        if (!entity.device_id) continue;
        const domain = typeof entity.platform === "string" ? entity.platform : null;
        if (!this._deviceDomains.has(entity.device_id)) {
          this._deviceDomains.set(entity.device_id, domain);
        } else if (this._deviceDomains.get(entity.device_id) !== domain) {
          this._deviceDomains.set(entity.device_id, null);
        }
      }
    }
    const states = Object.keys(DEFAULTS).map((key) => hass.states[this._config[key]]);
    if (!this._lastStates || states.some((state, index) => state !== this._lastStates[index]) ||
        this._lastAdmin !== hass.user?.is_admin) {
      this._lastStates = states;
      this._lastAdmin = hass.user?.is_admin;
      this._render();
    } else {
      this._updateItemIcons();
    }
  }

  static getStubConfig() {
    return {};
  }

  getCardSize() {
    return 3;
  }

  _node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  }

  _icon(name) {
    const icon = document.createElement("ha-icon");
    icon.setAttribute("icon", name);
    icon.setAttribute("aria-hidden", "true");
    return icon;
  }

  _itemState(type, id) {
    if (type === "device") return undefined;
    const entityId = id;
    return entityId && this._hass.states[entityId];
  }

  _itemIcon(type, id) {
    let icon;
    if (type === "device") {
      const domain = this._deviceDomains.get(id);
      if (domain) {
        icon = this._node("ha-domain-icon");
        icon.domain = domain;
        icon.setAttribute("brand-fallback", "");
      } else {
        icon = this._icon("mdi:devices");
      }
    } else {
      const state = this._itemState(type, id);
      icon = state ? this._node("ha-state-icon") : this._icon("mdi:shape-outline");
      if (state) icon.stateObj = state;
    }
    icon.classList.add("item-icon");
    icon.dataset.type = type;
    icon.dataset.id = id;
    icon.setAttribute("aria-hidden", "true");
    return icon;
  }

  _updateItemIcons() {
    for (const icon of this.shadowRoot.querySelectorAll(".item-icon")) {
      if (icon.dataset.type === "device") {
        const domain = this._deviceDomains.get(icon.dataset.id);
        if (domain && icon.localName === "ha-domain-icon") {
          if (icon.domain !== domain) icon.domain = domain;
        } else if (!domain && icon.localName === "ha-icon") {
          continue;
        } else {
          icon.replaceWith(this._itemIcon("device", icon.dataset.id));
        }
        continue;
      }
      const state = this._itemState(icon.dataset.type, icon.dataset.id);
      if (state && icon.localName === "ha-state-icon") {
        if (icon.stateObj !== state) icon.stateObj = state;
      } else if (!state && icon.localName === "ha-icon") {
        continue;
      } else {
        icon.replaceWith(this._itemIcon(icon.dataset.type, icon.dataset.id));
      }
    }
  }

  _button(label, icon, onClick) {
    const button = this._node("button", "icon-button");
    button.type = "button";
    button.title = label;
    button.setAttribute("aria-label", label);
    button.append(this._icon(icon));
    button.addEventListener("click", onClick);
    return button;
  }

  _readList(key) {
    const state = this._hass.states[this._config[key]];
    if (!state || state.state === "unknown" || state.state === "unavailable") {
      throw new Error(`${this._config[key]} is unavailable or missing`);
    }
    const attrs = state.attributes;
    const count = Number(state.state);
    if (!attrs || !/^\d+$/.test(state.state) || !Number.isSafeInteger(count) ||
        !Array.isArray(attrs.devices) || !Array.isArray(attrs.entities) ||
        typeof attrs.config_entry_id !== "string" || !attrs.config_entry_id ||
        count !== attrs.devices.length + attrs.entities.length ||
        attrs.devices.some((item) => !item || typeof item.id !== "string" || !item.id) ||
        attrs.entities.some((item) => !item || typeof item.entity_id !== "string" || !item.entity_id)) {
      throw new Error(`${this._config[key]} has invalid data`);
    }
    return { count, ...attrs };
  }

  async _action(key, service, data) {
    if (this._pending.has(key)) return;
    this._pending.add(key);
    this._error = "";
    this._render();
    try {
      await this._hass.callService("sh_entity_status", service, data);
    } catch (error) {
      this._error = `${service === "refresh_registry" ? "Refresh" : "Suppression"} failed: ${error.message || error}`;
    } finally {
      this._pending.delete(key);
      this._render();
    }
  }

  _details(item, type) {
    if (type === "device") {
      const from = `${window.location.pathname}${window.location.search}${window.location.hash}`;
      history.pushState({ from }, "", `/config/devices/device/${encodeURIComponent(item.id)}`);
      window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
    } else {
      this.dispatchEvent(new CustomEvent("hass-more-info", {
        detail: { entityId: item.entity_id }, bubbles: true, composed: true,
      }));
    }
  }

  _row(item, type, suppressed, entryId) {
    const id = type === "device" ? item.id : item.entity_id;
    const key = `${type}:${id}`;
    const name = item.name || id;
    const row = this._node("div", "row");
    const details = this._node("button", "details");
    details.type = "button";
    details.setAttribute("aria-label", `Open details for ${name}`);
    details.dataset.focus = `details:${key}`;
    details.append(this._itemIcon(type, id));
    const text = this._node("span", "row-text");
    text.append(this._node("span", "name", name));
    text.append(this._node("span", "secondary",
      item.area_name || (type === "device" ? "Device" : "Entity without a device")));
    details.append(text);
    const navigation = this._icon("mdi:arrow-top-right");
    navigation.classList.add("navigation");
    details.append(navigation);
    details.addEventListener("click", () => this._details(item, type));
    row.append(details);

    const label = `${suppressed ? "Unsuppress" : "Suppress"} ${name}`;
    const button = this._button(label, suppressed ? "mdi:bell-off-outline" : "mdi:bell-outline",
      () => this._action(key, "set_suppression", {
        config_entry_id: entryId,
        [type === "device" ? "device_id" : "entity_id"]: id,
        suppressed: !suppressed,
      }));
    button.dataset.focus = `action:${key}`;
    button.disabled = this._pending.has(key) || this._hass.user?.is_admin === false;
    if (this._hass.user?.is_admin === false) button.title = "Administrator access required";
    if (this._pending.has(key)) button.classList.add("busy");
    row.append(button);
    return row;
  }

  _rows(container, list, suppressed) {
    for (const [type, items] of [["device", list.devices], ["entity", list.entities]]) {
      for (const item of items) container.append(this._row(item, type, suppressed, list.config_entry_id));
    }
  }

  _render() {
    if (!this._config) return;
    const focused = this.shadowRoot.activeElement?.dataset.focus;
    if (focused) this._focusTarget = focused;
    this.shadowRoot.innerHTML = `
      <style>
        ha-card { padding: 16px; color: var(--primary-text-color); }
        .header { display: flex; align-items: center; gap: 12px; }
        .heading { flex: 1; min-width: 0; }
        h2 { font-size: var(--ha-font-size-l, 20px); font-weight: var(--ha-font-weight-medium, 500); margin: 0; }
        .secondary { display: block; color: var(--secondary-text-color); font-size: var(--ha-font-size-s, 14px); }
        button { font: inherit; color: inherit; cursor: pointer; border: 0; background: transparent; }
        button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
        button:disabled { opacity: .5; cursor: default; }
        .icon-button { flex: none; width: 44px; height: 44px; display: grid; place-items: center; border-radius: 50%; }
        .icon-button:hover:not(:disabled), .details:hover, .toggle:hover { background: var(--secondary-background-color); }
        ha-icon, ha-state-icon { --mdc-icon-size: 24px; flex: none; color: var(--secondary-text-color); }
        .row { display: flex; align-items: center; gap: 4px; }
        .details { flex: 1; display: flex; align-items: center; gap: 16px; text-align: start; min-width: 0; padding: 8px; border-radius: var(--ha-card-border-radius, 12px); }
        .navigation { margin-inline-start: auto; }
        .row-text { min-width: 0; }
        .name { display: block; overflow-wrap: anywhere; }
        .secondary { overflow-wrap: anywhere; }
        .toggle { display: flex; align-items: center; width: 100%; padding: 12px 8px; gap: 8px; border-radius: var(--ha-card-border-radius, 12px); text-align: start; }
        .empty, .error { display: flex; align-items: center; gap: 12px; padding: 16px 8px; }
        .error { color: var(--error-color); overflow-wrap: anywhere; }
        .busy ha-icon { animation: spin 1s linear infinite; }
        @keyframes spin { to { transform: rotate(360deg); } }
        @media (prefers-reduced-motion: reduce) { .busy ha-icon { animation: none; } }
      </style>`;
    const card = this._node("ha-card");
    const header = this._node("div", "header");
    const heading = this._node("div", "heading");
    heading.append(this._node("h2", "", "Unavailable items"));
    const subtitle = this._node("span", "secondary");
    heading.append(subtitle);
    const timestamp = this._hass?.states[this._config.last_refresh]?.state;
    const refreshDate = timestamp ? new Date(timestamp) : null;
    const validTimestamp = refreshDate && !Number.isNaN(refreshDate.getTime());
    const refreshTime = this._node("span", "secondary refresh-time",
      validTimestamp ? "Last registry refresh: " : "Last registry refresh unavailable");
    if (validTimestamp) {
      const relativeTime = this._node("ha-relative-time");
      relativeTime.datetime = refreshDate;
      refreshTime.title = timestamp;
      refreshTime.append(relativeTime);
    }
    heading.append(refreshTime);
    header.append(heading);
    const refreshLabel = validTimestamp
      ? `Refresh registry (last refreshed ${timestamp})` : "Refresh registry";
    const refresh = this._button(refreshLabel, "mdi:refresh",
      () => this._action("refresh", "refresh_registry", {}));
    refresh.dataset.focus = "refresh";
    refresh.disabled = !this._hass || this._pending.has("refresh");
    if (this._pending.has("refresh")) refresh.classList.add("busy");
    header.append(refresh);
    card.append(header);

    if (this._error) {
      const error = this._node("div", "error", this._error);
      error.setAttribute("role", "alert");
      card.append(error);
    }
    if (!this._hass) {
      card.append(this._node("div", "secondary empty", "Loading unavailable items..."));
    } else {
      try {
        const needs = this._readList("unsuppressed");
        const suppressed = this._readList("suppressed");
        if (needs.config_entry_id !== suppressed.config_entry_id) {
          throw new Error("List sensors belong to different integration entries");
        }
        subtitle.textContent = `${needs.count} need${needs.count === 1 ? "s" : ""} attention`;
        if (needs.count === 0) {
          const empty = this._node("div", "empty");
          empty.append(this._icon("mdi:check-circle-outline"), this._node("span", "", "Nothing needs attention"));
          card.append(empty);
        } else {
          this._rows(card, needs, false);
        }
        const toggle = this._node("button", "toggle");
        toggle.type = "button";
        toggle.dataset.focus = "toggle";
        toggle.setAttribute("aria-expanded", String(this._expanded));
        toggle.append(this._icon(this._expanded ? "mdi:chevron-down" : "mdi:chevron-right"),
          this._node("span", "", `Suppressed · ${suppressed.count}`));
        toggle.addEventListener("click", () => {
          this._expanded = !this._expanded;
          this._render();
        });
        card.append(toggle);
        if (this._expanded) {
          if (suppressed.count === 0) {
            card.append(this._node("div", "secondary empty", "No suppressed items"));
          } else {
            this._rows(card, suppressed, true);
          }
        }
      } catch (error) {
        const message = this._node("div", "error", `Cannot load unavailable items: ${error.message}`);
        message.setAttribute("role", "alert");
        card.append(message);
      }
    }
    this.shadowRoot.append(card);
    if (this._focusTarget) {
      const replacement = [...this.shadowRoot.querySelectorAll("[data-focus]")]
        .find((element) => element.dataset.focus === this._focusTarget);
      if (replacement && !replacement.disabled) {
        replacement.focus();
        this._focusTarget = null;
      } else if (!replacement && this._focusTarget.startsWith("action:")) {
        const key = this._focusTarget.slice("action:".length);
        if (!this._pending.has(key)) {
          const fallback = this.shadowRoot.querySelector('[data-focus="toggle"]') ||
            [...this.shadowRoot.querySelectorAll("[data-focus]")]
              .find((element) => !element.disabled);
          if (fallback && !fallback.disabled) {
            fallback.focus();
            this._focusTarget = null;
          }
        }
      }
    }
  }
}

if (!customElements.get("sh-entity-status-card")) {
  customElements.define("sh-entity-status-card", SHEntityStatusCard);
}
window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === "sh-entity-status-card")) {
  window.customCards.push({
    type: "sh-entity-status-card",
    name: "SmartHass Entity Status",
    description: "Unavailable devices and entities, with suppression controls.",
    preview: true,
  });
}
