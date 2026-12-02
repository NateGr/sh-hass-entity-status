const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { JSDOM } = require("jsdom");

const source = readFileSync(
  "custom_components/sh_entity_status/www/sh-entity-status-card.js",
  "utf8",
);
const unsuppressedId = "sensor.sh_entity_status_unsuppressed_list";
const suppressedId = "sensor.sh_entity_status_suppressed_list";
const lastRefreshId = "sensor.sh_entity_status_last_registry_refresh";
const list = (devices = [], entities = [], entry = "entry-1") => ({
  state: String(devices.length + entities.length),
  attributes: { devices, entities, config_entry_id: entry },
});
const tick = () => new Promise((resolve) => setImmediate(resolve));

function setup(callService = async () => {}) {
  const dom = new JSDOM("<!doctype html><body></body>", {
    url: "http://localhost/",
    runScripts: "dangerously",
  });
  dom.window.eval(source);
  const card = dom.window.document.createElement("sh-entity-status-card");
  card.setConfig({});
  const hass = {
    user: { is_admin: true },
    states: {
      [unsuppressedId]: list(
        [{ id: "device-1", name: "Plug", area_name: "Kitchen" }],
        [{ entity_id: "input_boolean.helper", name: "Helper" }],
      ),
      [suppressedId]: list([{ id: "device-2", name: "Garage" }]),
      [lastRefreshId]: { state: "2026-12-01T22:15:00+00:00", attributes: {} },
    },
    callService,
  };
  card.hass = hass;
  dom.window.document.body.append(card);
  return { dom, card, hass, root: card.shadowRoot };
}

test("renders items, handles suppression actions, and preserves expansion", async () => {
  const calls = [];
  const { dom, card, hass, root } = setup(async (...args) => calls.push(args));
  assert.match(root.textContent, /Plug/);
  assert.match(root.textContent, /Kitchen/);
  assert.match(root.textContent, /Helper/);
  assert.doesNotMatch(root.textContent, /Garage/);
  root.querySelector(".toggle").click();
  assert.match(root.textContent, /Garage/);
  root.querySelector('[aria-label="Suppress Helper"]').click();
  await tick();
  assert.equal(calls[0][0], "sh_entity_status");
  assert.equal(calls[0][1], "set_suppression");
  assert.equal(calls[0][2].config_entry_id, "entry-1");
  assert.equal(calls[0][2].entity_id, "input_boolean.helper");
  assert.equal(calls[0][2].suppressed, true);
  root.querySelector('[aria-label="Unsuppress Garage"]').click();
  await tick();
  assert.equal(calls[1][2].device_id, "device-2");
  assert.equal(calls[1][2].suppressed, false);
  hass.states = { ...hass.states, [unsuppressedId]: list() };
  card.hass = hass;
  assert.match(root.textContent, /Nothing needs attention/);
  assert.match(root.textContent, /Garage/);
  assert.equal(root.querySelector(".toggle").getAttribute("aria-expanded"), "true");
  dom.window.close();
});

test("missing and invalid sensors do not show a healthy empty state", () => {
  const { dom, card, hass, root } = setup();
  for (const bad of [
    undefined,
    { state: "unavailable", attributes: {} },
    { state: "0", attributes: { devices: [], entities: [] } },
    { state: "0", attributes: { devices: [{ id: "bad" }], entities: [], config_entry_id: "x" } },
    list([], [], "another-entry"),
  ]) {
    hass.states = { ...hass.states, [unsuppressedId]: bad };
    card.hass = hass;
    assert.match(root.textContent, /Cannot load unavailable items/);
    assert.doesNotMatch(root.textContent, /Nothing needs attention/);
  }
  dom.window.close();
});

test("reports failures, prevents duplicates, and opens entity details", async () => {
  let reject;
  let callCount = 0;
  const { dom, card, root } = setup(() => {
    callCount += 1;
    return new Promise((_, fail) => { reject = fail; });
  });
  let details;
  card.addEventListener("hass-more-info", (event) => { details = event.detail.entityId; });
  const entityDetails = root.querySelector('[aria-label="Open details for Helper"]');
  assert.equal(entityDetails.querySelector('[icon="mdi:arrow-top-right"]') !== null, true);
  entityDetails.click();
  assert.equal(details, "input_boolean.helper");
  root.querySelector('[aria-label="Suppress Plug"]').click();
  assert.equal(root.querySelector('[aria-label="Suppress Plug"]').disabled, true);
  root.querySelector('[aria-label="Suppress Plug"]').click();
  assert.equal(callCount, 1);
  reject(new Error("Label missing"));
  await tick();
  assert.match(root.textContent, /Suppression failed: Label missing/);
  assert.equal(root.querySelector('[aria-label="Suppress Plug"]').disabled, false);
  dom.window.close();
});

test("uses Home Assistant entity icons and updates them without replacing the rows", () => {
  const { dom, card, hass, root } = setup();
  const helper = { entity_id: "input_boolean.helper", state: "unavailable", attributes: { icon: "mdi:lamp" } };
  const garage = { entity_id: "switch.garage", state: "unavailable", attributes: {} };
  hass.states[unsuppressedId] = list(
    [{ id: "device-1", name: "Plug", area_name: "Kitchen", integration_domain: "esphome" }],
    [{ entity_id: "input_boolean.helper", name: "Helper" }],
  );
  hass.states[suppressedId] = list([
    { id: "device-2", name: "Garage", integration_domain: "hue" },
  ]);
  hass.entities = {
    "switch.plug": { entity_id: "switch.plug", device_id: "device-1", platform: "shelly" },
    "sensor.plug_battery": { entity_id: "sensor.plug_battery", device_id: "device-1", platform: "bluetooth_proxy", entity_category: "diagnostic" },
    "switch.garage": { entity_id: "switch.garage", device_id: "device-2", platform: "hue" },
  };
  hass.states = {
    ...hass.states,
    "input_boolean.helper": helper,
    "switch.plug": { entity_id: "switch.plug", state: "unavailable", attributes: {} },
    "switch.garage": garage,
  };
  card.hass = hass;
  const details = root.querySelector('[aria-label="Open details for Helper"]');
  const helperIcon = details.querySelector(".item-icon");
  assert.equal(helperIcon.localName, "ha-state-icon");
  assert.equal(helperIcon.stateObj, helper);
  assert.equal(helperIcon.getAttribute("aria-hidden"), "true");
  const plugIcon = root.querySelector('[aria-label="Open details for Plug"] .item-icon');
  assert.equal(plugIcon.localName, "ha-domain-icon");
  assert.equal(plugIcon.domain, "esphome");
  assert.equal(plugIcon.hasAttribute("brand-fallback"), true);
  root.querySelector(".toggle").click();
  const garageIcon = root.querySelector('[aria-label="Open details for Garage"] .item-icon');
  assert.equal(garageIcon.localName, "ha-domain-icon");
  assert.equal(garageIcon.domain, "hue");

  const currentDetails = root.querySelector('[aria-label="Open details for Helper"]');
  const updatedHelper = { ...helper, attributes: { icon: "mdi:lightbulb" } };
  card.hass = { ...hass, states: { ...hass.states, "input_boolean.helper": updatedHelper } };
  assert.equal(root.querySelector('[aria-label="Open details for Helper"]'), currentDetails);
  assert.equal(currentDetails.querySelector(".item-icon").stateObj, updatedHelper);

  card.hass = {
    ...hass,
    entities: {
      ...hass.entities,
      "light.plug": { entity_id: "light.plug", device_id: "device-1", platform: "hue" },
    },
    states: { ...hass.states, "input_boolean.helper": undefined },
  };
  assert.equal(root.querySelector('[aria-label="Open details for Plug"] .item-icon').domain, "esphome");
  assert.equal(root.querySelector('[aria-label="Open details for Helper"] .item-icon').getAttribute("icon"), "mdi:shape-outline");

  card.hass = hass;
  assert.equal(root.querySelector('[aria-label="Open details for Helper"] .item-icon').stateObj, helper);
  dom.window.close();
});

test("device icon falls back when its owning config entry is unavailable", () => {
  const { dom, card, hass, root } = setup();
  for (const entities of [
    {},
    { "switch.plug": { entity_id: "switch.plug", device_id: "device-1", platform: "esphome" } },
    {
      "switch.one": { entity_id: "switch.one", device_id: "device-1", platform: "shelly" },
      "switch.two": { entity_id: "switch.two", device_id: "device-1", platform: "hue" },
    },
    { "switch.missing": { entity_id: "switch.missing", device_id: "device-1" } },
  ]) {
    card.hass = { ...hass, entities };
    const icon = root.querySelector('[aria-label="Open details for Plug"] .item-icon');
    assert.equal(icon.localName, "ha-icon");
    assert.equal(icon.getAttribute("icon"), "mdi:devices");
  }
  dom.window.close();
});

test("displays the last registry refresh using Home Assistant relative time", () => {
  const { dom, card, hass, root } = setup();
  const relativeTime = root.querySelector("ha-relative-time");
  assert.equal(relativeTime.datetime.toISOString(), "2026-12-01T22:15:00.000Z");
  assert.equal(root.querySelector(".refresh-time").title, hass.states[lastRefreshId].state);
  assert.doesNotMatch(root.textContent, /2026-12-01T22:15:00/);

  const updatedHass = { ...hass, locale: { language: "de" } };
  card.hass = updatedHass;
  assert.equal(root.querySelector("ha-relative-time"), relativeTime);

  card.hass = {
    ...hass,
    states: { ...hass.states, [lastRefreshId]: { state: "2026-12-02T01:00:00Z", attributes: {} } },
  };
  assert.equal(root.querySelector("ha-relative-time").datetime.toISOString(), "2026-12-02T01:00:00.000Z");
  dom.window.close();
});

test("missing and invalid refresh times show an unavailable message", () => {
  const { dom, card, hass, root } = setup();
  for (const state of [undefined, "unknown", "unavailable", "", "not-a-date"]) {
    card.hass = {
      ...hass,
      states: { ...hass.states, [lastRefreshId]: state === undefined ? undefined : { state } },
    };
    assert.match(root.textContent, /Last registry refresh unavailable/);
    assert.equal(root.querySelector("ha-relative-time"), null);
    assert.equal(root.querySelector('[data-focus="refresh"]').disabled, false);
  }
  dom.window.close();
});

test("device navigation preserves the originating page for Home Assistant UI Back", async () => {
  const { dom, card, hass, root } = setup();
  const origin = "/dashboard-status/unavailable?filter=kitchen#devices";
  dom.window.history.replaceState({ root: true }, "", origin);
  let navigation;
  dom.window.addEventListener("location-changed", (event) => { navigation = event.detail; });
  const deviceDetails = root.querySelector('[aria-label="Open details for Plug"]');
  assert.equal(deviceDetails.querySelector('[icon="mdi:arrow-top-right"]') !== null, true);
  deviceDetails.click();
  assert.equal(dom.window.location.pathname, "/config/devices/device/device-1");
  assert.equal(dom.window.history.state.from, origin);
  assert.equal(dom.window.history.state.root, undefined);
  assert.equal(navigation.replace, false);

  // Home Assistant's UI Back uses history.back() when state.from is present.
  const returned = new Promise((resolve) => dom.window.addEventListener("popstate", resolve, { once: true }));
  dom.window.history.back();
  await returned;
  assert.equal(`${dom.window.location.pathname}${dom.window.location.search}${dom.window.location.hash}`, origin);
  assert.equal(dom.window.history.state.root, true);

  hass.states = { ...hass.states, [unsuppressedId]: list([{ id: "device/with?special#characters", name: "Plug" }]) };
  card.hass = hass;
  root.querySelector('[aria-label="Open details for Plug"]').click();
  assert.equal(dom.window.location.pathname, "/config/devices/device/device%2Fwith%3Fspecial%23characters");
  assert.equal(dom.window.history.state.from, origin);
  dom.window.close();
});

test("restores focus after a failed suppression request", async () => {
  let reject;
  const { dom, root } = setup(() => new Promise((_, fail) => { reject = fail; }));
  const action = root.querySelector('[aria-label="Suppress Plug"]');
  action.focus();
  action.click();
  assert.equal(root.querySelector('[aria-label="Suppress Plug"]').disabled, true);

  reject(new Error("Offline"));
  await tick();

  assert.equal(root.activeElement.dataset.focus, "action:device:device-1");
  dom.window.close();
});

test("does not restore focus after the user moves elsewhere", async () => {
  let resolve;
  const { dom, root } = setup(() => new Promise((done) => { resolve = done; }));
  const outside = dom.window.document.createElement("button");
  dom.window.document.body.append(outside);
  root.querySelector('[aria-label="Suppress Plug"]').focus();
  root.querySelector('[aria-label="Suppress Plug"]').click();
  outside.focus();

  resolve();
  await tick();

  assert.equal(dom.window.document.activeElement, outside);
  dom.window.close();
});

test("focuses the suppressed toggle when suppression removes the row", async () => {
  let resolve;
  const { dom, card, hass, root } = setup(() => new Promise((done) => { resolve = done; }));
  root.querySelector('[aria-label="Suppress Plug"]').focus();
  root.querySelector('[aria-label="Suppress Plug"]').click();
  hass.states = {
    ...hass.states,
    [unsuppressedId]: list([], [{ entity_id: "input_boolean.helper", name: "Helper" }]),
    [suppressedId]: list([
      { id: "device-2", name: "Garage" },
      { id: "device-1", name: "Plug" },
    ]),
  };
  card.hass = hass;

  resolve();
  await tick();

  assert.equal(root.activeElement.dataset.focus, "toggle");
  dom.window.close();
});

test("refresh remains available on sensor errors and reports failures", async () => {
  const { dom, card, hass, root } = setup(async () => { throw new Error("Offline"); });
  hass.states = {};
  card.hass = hass;
  root.querySelector('[aria-label="Refresh registry"]').click();
  await tick();
  assert.match(root.textContent, /Refresh failed: Offline/);
  assert.match(root.textContent, /Cannot load unavailable items/);
  dom.window.close();
});

test("restores refresh focus after the request finishes", async () => {
  let resolve;
  const { dom, root } = setup(() => new Promise((done) => { resolve = done; }));
  const refresh = root.querySelector('[data-focus="refresh"]');
  refresh.focus();
  refresh.click();
  assert.equal(root.querySelector('[data-focus="refresh"]').disabled, true);

  resolve();
  await tick();

  assert.equal(root.activeElement.dataset.focus, "refresh");
  dom.window.close();
});

test("non-administrators cannot trigger label changes from the card", () => {
  const { dom, card, hass, root } = setup();
  hass.user = { is_admin: false };
  card.hass = hass;
  assert.equal(root.querySelector('[aria-label="Suppress Plug"]').disabled, true);
  dom.window.close();
});
