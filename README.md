<p align="center">
  <img src="custom_components/sh_entity_status/icon.png" alt="SmartHass Entity Status" width="96">
</p>

<p align="center">
  <a href="https://github.com/NateGr/sh-hass-entity-status/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/NateGr/sh-hass-entity-status/ci.yml?branch=main&label=CI&logo=github" alt="CI status"></a>
  <a href="https://github.com/NateGr/sh-hass-entity-status/releases/latest"><img src="https://img.shields.io/github/v/release/NateGr/sh-hass-entity-status?logo=github" alt="Latest release"></a>
  <a href="https://github.com/NateGr/sh-hass-entity-status/releases"><img src="https://img.shields.io/github/downloads/NateGr/sh-hass-entity-status/total?logo=github&label=downloads" alt="GitHub downloads"></a>
  <a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/HACS-Custom-orange.svg?logo=homeassistantcommunitystore&logoColor=white" alt="HACS Custom"></a>
  <a href="https://www.home-assistant.io/"><img src="https://img.shields.io/badge/Home%20Assistant-2026.9.0%2B-41BDF5?logo=homeassistant&logoColor=white" alt="Home Assistant 2026.9.0+"></a>
  <a href="https://github.com/NateGr/sh-hass-entity-status/stargazers"><img src="https://img.shields.io/github/stars/NateGr/sh-hass-entity-status?style=flat&logo=github" alt="GitHub stars"></a>
  <a href="https://github.com/NateGr/sh-hass-entity-status/issues"><img src="https://img.shields.io/github/issues/NateGr/sh-hass-entity-status" alt="Open issues"></a>
  <a href="https://github.com/NateGr/sh-hass-entity-status/commits/main"><img src="https://img.shields.io/github/last-commit/NateGr/sh-hass-entity-status" alt="Last commit"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/NateGr/sh-hass-entity-status" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=NateGr&repository=sh-hass-entity-status&category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open in HACS"></a>
  <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=sh_entity_status"><img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="Add integration"></a>
</p>

# SmartHass Entity Status

A Home Assistant custom integration that monitors entity availability across your entire HA instance and exposes configurable **suppression** — so that "expected" unavailability (a device under maintenance, a sensor you don't care about) doesn't pollute your dashboards or trigger false alerts.

---

## Minimum HA Version

**2026.9.0**

---

## Installation

### Via HACS (recommended)

1. In HACS, go to **Integrations → Custom Repositories**.
2. Add `https://github.com/NateGr/sh-hass-entity-status` (type: Integration).
3. Install **SmartHass Entity Status** and restart Home Assistant.

### Manual

1. Download or clone this repository.
2. Copy `custom_components/sh_entity_status/` into your HA config's `custom_components/` directory.
3. Restart Home Assistant.

---

## What It Does

- Periodically polls HA entity states for `unavailable` (not `unknown`).
- Classifies unavailable items into **unsuppressed** (needs attention) and **suppressed** (deliberately ignored) categories.
- Tracks unavailable **devices** and **orphaned entities** (entities with no parent device, such as Helpers) separately.
- Counts a device once when one or more of its entities are unavailable.
- Exposes sensors for automation, dashboards, and notifications based on the real health of your devices.
- Provides a `display_name` for registered devices and entities, formatted as `Name (Area)` if an area exists, otherwise just `Name`.

### Suppression Model

Suppression is controlled by a configurable HA **label** (default: `ignore_unavailable`).

| Applied to             | Effect                                     |
| ---------------------- | ------------------------------------------ |
| A **device**           | That device appears in the suppressed list |
| An **orphaned entity** | That entity appears in the suppressed list |

For a device-linked entity, the device's label determines suppression; a label
on the entity itself does not suppress the device.

### Orphaned Entities

An entity is considered **orphaned** if it has no valid parent device — for example a Helper (`input_boolean`, `input_text`, etc.) or an entity whose device has been removed from the registry. Unavailable state-only entities without a registry entry are also shown as orphans. Orphaned entities are tracked separately from device-linked entities.

---

## Dashboard card

The bundled card shows unavailable devices and orphan entities, with a
collapsible suppressed section and a refresh button. After installing and
configuring the integration, restart Home Assistant. In a dashboard, select
**Edit dashboard → Add card**, then choose **SmartHass Entity Status** from the
card picker. Alternatively, add a Manual card with this configuration:

```yaml
type: custom:sh-entity-status-card
```

The last registry refresh is shown as an automatically updating relative time;
hover over it for the exact timestamp. Device details open with Home Assistant's
Back button returning to the originating dashboard view. If the timestamp sensor
is missing or its state cannot be parsed, the card shows that the refresh time
is unavailable.

The card loads automatically in UI/storage and YAML dashboards; do not add a
dashboard resource. After an integration upgrade, restart HA and refresh open
browser tabs. The earlier packaging POC card (`custom:sh-entity-status-poc`)
must be replaced with this card.

Click an item to open device details or entity More Info. The bell button adds or
removes the configured ignore label; only administrators can change labels. The
label must already exist in **Settings → Labels**, with the label ID matching the
integration's configured ignore label. Entities without a registry entry can be
shown, but cannot be labelled. The card reports errors rather than treating
unavailable list sensors as an empty list.

Entity rows use Home Assistant's entity icons. Device rows use the owning
integration's brand icon, resolved directly from the device's config entry;
devices without an available config entry use a generic device icon.

If you renamed the integration's sensors, specify their entity IDs:

```yaml
type: custom:sh-entity-status-card
unsuppressed: sensor.my_unsuppressed_list
suppressed: sensor.my_suppressed_list
last_refresh: sensor.my_last_registry_refresh
```

Each field is optional and defaults to the corresponding sensor ID listed below.
The original [YAML dashboard](dashboard/unavailable_devices.yaml) remains
available as an alternative; it uses Mushroom cards.

## Configuration

After installation, go to **Settings → Devices & Services → Add Integration** and search for **SmartHass Entity Status**.

| Field                      | Default                   | Description                                                |
| -------------------------- | ------------------------- | ---------------------------------------------------------- |
| Integration name           | `SmartHass Entity Status` | Display name for this entry                                |
| Ignore label name          | `ignore_unavailable`      | HA label slug that marks entities/devices to suppress      |
| Refresh interval (minutes) | `60`                      | How often to rebuild the registry hierarchy. Must be >= 1. |
| Poll interval (seconds)    | `30`                      | How often to check for unavailable entities. Must be >= 5. |

All options are editable post-setup via the **Configure** button on the integration card.
Only one integration entry can be added through the config flow. Registry data
is rebuilt at startup, at the refresh interval, and when entity, device, or label
registry changes are observed; each rebuild also requests an availability poll.

---

## Entities

By default, entity IDs are prefixed with `sh_entity_status_`. All entities appear together under a single **SmartHass Entity Status** device in Settings → Devices & Services.

### Button

| Entity ID                                  | Description                                                        |
| ------------------------------------------ | ------------------------------------------------------------------ |
| `button.sh_entity_status_refresh_registry` | Immediately rebuilds the internal device/entity registry hierarchy |

### List Sensors

- `sensor.sh_entity_status_unsuppressed_list`
- `sensor.sh_entity_status_suppressed_list`

**State:**

- The number of unavailable devices plus orphaned entities in that list's category.

**Attributes:**

- `devices`: List of unavailable devices
- `entities`: List of unavailable orphaned entities
- `devices_count`: Number of unavailable devices
- `entities_count`: Number of unavailable orphaned entities
- `config_entry_id`: Integration entry used by the dashboard suppression action.

### Attributes on `unsuppressed_list`

```yaml
devices:
  - id: abc123
    name: Philips Hue Bulb
    display_name: Philips Hue Bulb (Living Room)
    integration_domain: hue
    area_id: living_room
    area_name: Living Room
    labels: []
    label_map:
      ignore_unavailable: false
entities:
  - entity_id: input_boolean.vacation_mode
    name: Vacation Mode
    display_name: Vacation Mode
    device_id: null
    area_id: null
    area_name: ""
    labels: []
    label_map:
      ignore_unavailable: false
```

Unavailable state-only entities have no registry metadata: their name falls back
to the entity ID and they lack `display_name`.

### Attributes on `suppressed_list`

Same structure with `devices` and `entities` keys, containing suppressed items.
The sensor state is their count.

### Diagnostic Sensors

| Entity ID | Description |
| --- | --- |
| `sensor.sh_entity_status_last_registry_refresh` | Timestamp of the last registry rebuild |
| `sensor.sh_entity_status_last_status_poll` | Timestamp of the last availability poll |
| `sensor.sh_entity_status_heartbeat` | Reports `active`, with a coordinator heartbeat every 60 seconds |

---

## Services

| Service                             | Description                                                                                         |
| ----------------------------------- | --------------------------------------------------------------------------------------------------- |
| `sh_entity_status.refresh_registry` | Rebuild the in-memory device/entity/label hierarchy immediately (also available as a button entity) |
| `sh_entity_status.poll_unavailable` | Immediately re-poll for unavailable entities                                                        |
| `sh_entity_status.reload`           | Reload all SmartHass Entity Status config entries                                                   |
| `sh_entity_status.get_registry`     | Return the complete mapped device/entity hierarchy as response data (no entity storage)            |
| `sh_entity_status.set_suppression`  | Add or remove the configured ignore label on one device or orphan entity                          |

Services are also visible and callable from **Developer Tools → Actions** in the HA UI.

### Set suppression

Use the list sensor's `config_entry_id` attribute and exactly one of `device_id`
or `entity_id`. `suppressed` is a required boolean; the action preserves other
labels and is safe to repeat. The configured label must exist. User-initiated
calls require administrator access; automations with a system context are also
supported. A device-linked entity cannot be targeted: suppress its device instead.

```yaml
action: sh_entity_status.set_suppression
data:
  config_entry_id: YOUR_CONFIG_ENTRY_ID
  entity_id: input_boolean.example
  suppressed: true
```

### Export all mapped devices and entities

`sh_entity_status.get_registry` is a **response-only action** with no input fields.
It returns a JSON-compatible object directly to the caller, without creating an
entity, updating sensor attributes, or writing the document to Home Assistant's
state/history.

The response includes **all mapped items**, regardless of availability or
suppression, including disabled registered entities. Each mapped device contains
its entities; entities without a valid parent device are in `orphan_entities`.
Devices without registered entities and state-only entities outside the entity
registry are not part of the integration's mapping.

This is a snapshot of the existing in-memory mapping, not a live state export.
For a fresh registry snapshot, call `sh_entity_status.refresh_registry` first and
wait for it to finish. `last_registry_refresh` is an ISO 8601 UTC timestamp (or
`null` if the mapping has not yet been built).

#### Home Assistant action

Capture the response in an automation or script:

```yaml
- action: sh_entity_status.get_registry
  response_variable: mapped_registry
```

The result is available as `mapped_registry.entries`. Calls must request response
data; calling this action without requesting a response is rejected.

#### REST API / Node-RED

Use Home Assistant's existing authenticated service API:

```text
POST /api/services/sh_entity_status/get_registry?return_response
Content-Type: application/json

{}
```

In Node-RED, configure an **HTTP Request** node with this URL on your Home
Assistant server, method `POST`, an empty JSON object as the request payload, and
the content-type header above. Set the `Authorization` header to `Bearer` followed
by a space and your Home Assistant access token. Configure the response as a parsed
JSON object. Keep the access token in secure credentials, not exported flow JSON.
Use HTTPS when accessing Home Assistant over an untrusted network.

Home Assistant wraps the action response in `service_response`; the mapping is
therefore at **`msg.payload.service_response`**. The `changed_states` array is
normally empty because this action does not change entity states. Omitting
`?return_response` results in HTTP 400.

#### Response format

The action response (the REST API's `service_response` object) has this shape:

```json
{
  "schema_version": 1,
  "entries": {
    "example_config_entry_id": {
      "last_registry_refresh": "2026-03-01T12:00:00+00:00",
      "devices_count": 1,
      "entities_count": 2,
      "devices": [
        {
          "id": "abc123",
          "name": "Kitchen Light",
          "display_name": "Kitchen Light (Kitchen)",
          "integration_domain": "hue",
          "area_id": "kitchen",
          "area_name": "Kitchen",
          "labels": [],
          "label_map": {"ignore_unavailable": false},
          "entities": [
            {
              "entity_id": "light.kitchen",
              "name": "Kitchen Light",
              "display_name": "Kitchen Light",
              "device_id": "abc123",
              "area_id": null,
              "area_name": "",
              "labels": [],
              "label_map": {"ignore_unavailable": false}
            }
          ]
        }
      ],
      "orphan_entities": [
        {
          "entity_id": "input_boolean.vacation_mode",
          "name": "Vacation Mode",
          "display_name": "Vacation Mode",
          "device_id": null,
          "area_id": null,
          "area_name": "",
          "labels": [],
          "label_map": {"ignore_unavailable": false}
        }
      ]
    }
  }
}
```

- `entries` is keyed by config entry ID and includes every loaded integration
  entry, keeping the same shape for one or multiple entries.
- `devices_count` counts mapped devices; `entities_count` counts both device-linked
  and orphaned entities. Empty mappings return empty arrays and zero counts.
- Entity areas/labels are their own registry assignments, not inherited device
  values. `label_map` contains every known label ID with an explicit boolean.
- `integration_domain` identifies the device's owning integration, or is `null`
  when its config entry is unavailable.
- Orphans with a missing parent retain the original `device_id`; they are still
  returned in `orphan_entities`.

For example, a Node-RED **Function** node can flatten the REST response into lists:

```javascript
const entries = Object.values(msg.payload.service_response.entries);
msg.devices = entries.flatMap(entry => entry.devices);
msg.entities = entries.flatMap(entry => [
    ...entry.devices.flatMap(device => device.entities),
    ...entry.orphan_entities
]);
return msg;
```

Multiple integration entries map the same Home Assistant registry, so choose one
entry (or deduplicate by device `id` / `entity_id`) when combining their lists.

---

## Using Suppression Labels

### Suppress a device

1. Open the device in HA.
2. Go to **Settings** and add the label `ignore_unavailable` (or your custom label name).
3. The device moves to the suppressed list after the registry update and poll.

### Suppress an orphaned entity

1. Open the entity in HA.
2. Go to **Settings** and add the label `ignore_unavailable`.
3. The entity moves to the suppressed list after the registry update and poll.

---

## Automation Example

```yaml
automation:
  - alias: Alert on new unavailable items
    trigger:
      - platform: numeric_state
        entity_id: sensor.sh_entity_status_unsuppressed_list
        above: 0
    action:
      - service: notify.mobile_app_my_phone
        data:
          message: >
            {{ states('sensor.sh_entity_status_unsuppressed_list') }} unavailable items need attention.
```

### Template: list unsuppressed items

```yaml
{% set devices = state_attr('sensor.sh_entity_status_unsuppressed_list', 'devices') or [] %}
{% set orphans = state_attr('sensor.sh_entity_status_unsuppressed_list', 'entities') or [] %}
Devices:
{% for d in devices %}  - {{ d.name }} ({{ d.area_name or 'no area' }})
{% endfor %}
Orphaned entities:
{% for e in orphans %}  - {{ e.name }} ({{ e.entity_id }})
{% endfor %}
```

---

## Roadmap

- Temporary / time-based suppression (suppress for N minutes)
- Multiple ignore labels with ANY / ALL logic
- Dynamic label picker in the config flow UI
- Filter monitoring scope by area, device class, or entity type

---

## Contributing

If you want to submit a pull request, use this flow:

1. Fork this repository.
2. Create a branch from `main` in your fork.
3. Make your change.
4. Run the local checks against both Home Assistant test environments described
   in [`docs/developer_spec.md`](docs/developer_spec.md#development-environment-setup).

5. Open a pull request with a short summary of the change.

If your change affects behavior, update tests and user-facing docs in the same pull request.
Review the repository license before submitting changes. See [`LICENSE`](LICENSE).

For release workflow details, see [`docs/maintainer.md`](docs/maintainer.md).
