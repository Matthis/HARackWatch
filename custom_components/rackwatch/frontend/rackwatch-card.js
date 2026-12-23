/* RackWatch card: shows a server rack in a Home Assistant dashboard. */

// Home Assistant replaces customElements and HTMLElement while it starts. A card
// defined before that is never found, so wait until the app itself is defined.
customElements.whenDefined("home-assistant").then(() => {
const TEXT = {
  en: {
    switch: "Switch", server: "Server", host: "Server with VMs", metal: "Bare-metal server", ups: "UPS",
    online: "Online", degraded: "Pings lost", offline: "Offline", none: "Not monitored", pending: "Checking",
    type: "Type", status: "Status", ping: "Ping", power: "Power", battery: "Battery", load: "Load", runtime: "Runtime", ups_status: "UPS status",
    answered: (r, s) => `${r} of ${s} answered`, seen: "Last answer", address: "Address", unresolved: "hostname not found", never: "never",
    total: "Total power", temperature: "Temperature",
    summary: (n, all) => `${n} of ${all} online`, free: (n) => `${n} U free`, on_battery: "On battery", missing: "unavailable",
    edit: "Edit rack", done: "Done", up: "Up", down: "Down", hide: "Hide", show: "Show", remove: "Delete", manage: "Add or edit devices",
    hint: "Drag a device to free units, or select it.", confirm: (n) => `Delete ${n}?`, cancel: "Cancel",
    empty: "No devices yet.", no_rack: "No rack found. Add RackWatch under Settings, Devices & services.", failed: "The change was not saved.",
    entry: "Rack", collapse: "Combine empty units", description: "Shows your server rack with status and power",
  },
  de: {
    switch: "Switch", server: "Server", host: "Server mit VMs", metal: "Baremetal-Server", ups: "USV",
    online: "Online", degraded: "Pings verloren", offline: "Offline", none: "Nicht überwacht", pending: "Wird geprüft",
    type: "Typ", status: "Status", ping: "Ping", power: "Verbrauch", battery: "Akku", load: "Last", runtime: "Restlaufzeit", ups_status: "USV-Status",
    answered: (r, s) => `${r} von ${s} beantwortet`, seen: "Letzte Antwort", address: "Adresse", unresolved: "Hostname nicht gefunden", never: "nie",
    total: "Gesamtleistung", temperature: "Temperatur",
    summary: (n, all) => `${n} von ${all} online`, free: (n) => `${n} HE frei`, on_battery: "Akkubetrieb", missing: "nicht verfügbar",
    edit: "Rack bearbeiten", done: "Fertig", up: "Hoch", down: "Runter", hide: "Ausblenden", show: "Einblenden", remove: "Löschen", manage: "Geräte hinzufügen oder bearbeiten",
    hint: "Ziehe ein Gerät auf freie HE oder wähle es aus.", confirm: (n) => `${n} löschen?`, cancel: "Abbrechen",
    empty: "Noch keine Geräte.", no_rack: "Kein Rack gefunden. Füge RackWatch unter Einstellungen, Geräte & Dienste hinzu.", failed: "Die Änderung wurde nicht gespeichert.",
    entry: "Rack", collapse: "Leere HE zusammenfassen", description: "Zeigt dein Server-Rack mit Status und Verbrauch",
  },
};
const text = (lang) => TEXT[(lang || "en").slice(0, 2)] || TEXT.en;
const esc = (value) => String(value).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const MINUTES = { s: 1 / 60, min: 1, h: 60, d: 1440 };
const WATTS = { mW: 0.001, W: 1, kW: 1000, MW: 1e6 };

const STYLE = `
:host{--ok:light-dark(#1f9d4d,#43d17a);--warn:light-dark(#e07a00,#ffa02e);--off:light-dark(#d32f2f,#ff5c54);
--well:light-dark(#c5cacd,#0a0b0c);--rail:light-dark(#646c72,#2b2e31);--p1:light-dark(#fbfcfc,#45494d);--p2:light-dark(#dfe3e5,#303337);
--hole:light-dark(#4b5257,#0e0f10);--plate:light-dark(#1b1d1f,#ececec);
--soft:var(--secondary-text-color);--line:var(--divider-color);--pri:var(--primary-color)}
*{box-sizing:border-box;min-width:0}
ha-card{padding:14px;color:var(--primary-text-color)}
button{font:inherit;color:inherit;cursor:pointer}
:focus-visible{outline:2px solid var(--pri);outline-offset:2px}
.top{display:flex;align-items:center;gap:8px;margin-bottom:12px}
.top b{font-weight:500;font-size:18px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.top span{margin-left:auto;color:var(--soft);font-size:14px;text-align:right}
.icon{border:0;background:none;width:40px;height:40px;flex:none;padding:9px;border-radius:50%;color:var(--soft)}
.icon[aria-pressed=true]{color:var(--pri)}
svg{width:22px;height:22px;display:block;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.rack{container-type:inline-size;background:var(--well);border:6px solid var(--rail);border-radius:6px}
.head{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 12px;background:var(--rail);color:#fff;padding:4px 6px 8px 24px;font-size:13px}
.head span{display:flex;align-items:center;gap:6px}.head .lcd{margin:0;border:0}
.row{display:flex;position:relative;height:calc(var(--h)*max(34px,9.6cqw))}
.nums{width:24px;flex:none;display:grid;align-items:center;text-align:center;font-size:12px;background:var(--rail);color:#fff}
.slot{flex:1;box-shadow:inset 0 -1px var(--rail);display:grid;place-items:center;color:var(--plate);font-size:13px}
.dev{flex:1;margin:1px 0;border:0;border-radius:2px;padding:0 20px;position:relative;overflow:hidden;text-align:left;color:var(--plate);
display:flex;flex-direction:column;justify-content:space-evenly;background:linear-gradient(var(--p1),var(--p2));box-shadow:inset 0 1px light-dark(#fff,#666b70),0 1px 2px #0006}
.dev::before,.dev::after{content:"";position:absolute;width:6px;height:6px;border-radius:50%;background:var(--hole);top:calc(50% - 3px)}
.dev::before{left:7px}.dev::after{right:7px}
.dev[aria-pressed=true]{outline:2px solid var(--pri);outline-offset:-2px}
.hid{opacity:.4}
.edit .dev{cursor:grab;touch-action:none}
.drag{z-index:5}.drag .dev{cursor:grabbing;box-shadow:0 8px 20px #0007}
.l{display:flex;align-items:center;gap:8px;white-space:nowrap}
.l b{font-weight:500;font-size:15px;overflow:hidden;text-overflow:ellipsis}
.led{width:10px;height:10px;border-radius:50%;background:var(--ok);flex:none}
.led.degraded{background:var(--warn);border-radius:2px}
.led.offline{background:var(--off);border-radius:0;transform:rotate(45deg)}
.led.none,.led.pending{background:none;border:2px solid var(--hole)}
.lcd{margin-left:auto;flex:none;font-size:14px;font-weight:400;font-variant-numeric:tabular-nums;background:#10222a;color:#8fe3ff;border-radius:3px;padding:1px 7px}
.lcd.degraded{color:#ffb454}.lcd.offline{color:#ff8a84}
.ports{display:grid;grid-template-columns:repeat(8,9px);gap:2px;margin-left:auto;flex:none}
.ports i{height:8px;background:var(--hole);border-radius:1px}
.more{position:relative;display:flex;flex-wrap:wrap;gap:2px 10px;font-size:13px;line-height:18px;overflow:hidden;max-height:calc((var(--h) - 1)*max(34px,9.6cqw) - 4px)}
.more span{display:flex;align-items:center;gap:4px;white-space:nowrap}
.more .led{width:7px;height:7px}
.dev.one{flex-direction:row;align-items:center;justify-content:flex-start;gap:8px}
.one .text{flex:1}.one .more{font-size:12px;line-height:14px;max-height:14px}
.one .more:not(:empty){margin-top:1px}.one .text:has(.more:not(:empty)) b{font-size:14px;line-height:16px}
.plus{font-size:12px;line-height:14px;opacity:.75}
.vent{height:9px;background:repeating-linear-gradient(90deg,var(--hole) 0 3px,transparent 3px 7px);opacity:.55;border-radius:2px}
.below{margin-top:12px;border-top:1px solid var(--line);padding-top:10px}
.below h3{margin:0 0 4px;font-size:16px;font-weight:500;overflow-wrap:anywhere}
.below p{margin:0 0 8px;color:var(--soft);font-size:14px}
dl{display:grid;grid-template-columns:auto minmax(0,1fr);gap:4px 16px;margin:0;font-size:15px}
dt{color:var(--soft);overflow-wrap:anywhere}dd{margin:0}
dd button{border:0;background:none;padding:0;text-decoration:underline;text-decoration-color:var(--line);text-underline-offset:3px}
.acts{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px}
.acts button{min-height:40px;padding:0 14px;border:1px solid var(--line);border-radius:8px;background:none;font-size:14px}
.acts .bad{color:var(--off)}
.err{color:var(--off)!important}
`;
const icon = (path) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`;
// "web.example.org" is shown as "web" on the front, but addresses stay whole
const short = (name) => (/^[\d.]+$/.test(name) || name.includes(" ") ? name : name.split(".")[0] || name);
const led = (status) => `<i class="led ${status}"></i>`;

class RackWatchCard extends HTMLElement {
  static getStubConfig() {
    return {};
  }

  static getConfigForm() {
    const t = text(document.querySelector("home-assistant")?.hass?.language);
    return {
      schema: [
        { name: "entry", selector: { config_entry: { integration: "rackwatch" } } },
        { name: "collapse", selector: { boolean: {} } },
      ],
      computeLabel: (field) => t[field.name],
    };
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" }).innerHTML = `<style>${STYLE}</style><ha-card></ha-card>`;
    this._root = this.shadowRoot.querySelector("ha-card");
    new ResizeObserver(() => this._count()).observe(this._root);
    this._root.addEventListener("click", (e) => this._click(e));
    this._root.addEventListener("pointerdown", (e) => this._grab(e));
    this._root.addEventListener("pointermove", (e) => this._move(e));
    this._root.addEventListener("pointerup", () => this._drop(true));
    this._root.addEventListener("pointercancel", () => this._drop(false));
  }

  setConfig(config) {
    const other = this._config && this._config.entry !== config.entry;
    this._config = config;
    if (other) {
      this._unsubscribe();
      this._rack = undefined;
      this._subscribe();
    }
    this._draw();
  }

  set hass(hass) {
    this._hass = hass;
    this._subscribe();
    this._draw();
  }

  connectedCallback() {
    this._subscribe();
  }

  disconnectedCallback() {
    this._unsubscribe();
  }

  getCardSize() {
    return Math.ceil((this._rack?.units || 12) * 0.75) + 2;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  _subscribe() {
    if (this._sub || !this._hass || !this._config || !this.isConnected) return;
    const sub = this._hass.connection.subscribeMessage(
      (rack) => {
        if (this._sub !== sub) return;
        this._rack = rack;
        this._draw();
      },
      { type: "rackwatch/subscribe", entry_id: this._config.entry || null }
    );
    this._sub = sub;
    sub.catch(() => {
      if (this._sub !== sub) return;
      this._rack = null;
      this._draw();
    });
  }

  _unsubscribe() {
    this._sub?.then((stop) => stop()).catch(() => {});
    this._sub = undefined;
  }

  /* Values of the assigned sensors */

  _state(device, key) {
    const id = device.entities[key];
    const state = id && this._hass.states[id];
    return state && !["unavailable", "unknown"].includes(state.state) ? state : undefined;
  }

  _number(device, key, units) {
    const state = this._state(device, key);
    const value = state ? parseFloat(state.state) : NaN;
    if (!Number.isFinite(value)) return undefined;
    return value * (units ? units[state.attributes.unit_of_measurement] ?? 1 : 1);
  }

  _total() {
    const { entities, devices } = this._rack;
    if (entities.power_entity) return { entity: entities.power_entity, watts: this._watts(this._rack) };
    // Hidden servers use power too
    const metered = devices.filter((d) => d.entities.power_entity);
    const known = metered.map((d) => this._watts(d)).filter((w) => w !== undefined);
    if (!metered.length) return undefined;
    return { watts: known.length ? known.reduce((a, b) => a + b, 0) : undefined, partial: known.length < metered.length };
  }

  _head(t) {
    const parts = [];
    const lcd = (label, value, entity) => {
      const tag = entity ? "button" : "b";
      const link = entity ? ` data-key="r-${esc(entity)}" data-entity="${esc(entity)}"` : "";
      parts.push(`<span>${label}<${tag} class="lcd ${value === undefined ? "offline" : ""}"${link}>${value === undefined ? t.missing : esc(value)}</${tag}></span>`);
    };
    const total = this._total();
    if (total) lcd(t.total, total.watts === undefined ? undefined : `${total.partial ? "≥ " : ""}${this._format(total.watts)} W`, total.entity);
    if (this._rack.entities.temperature_entity) {
      const state = this._state(this._rack, "temperature_entity");
      const value = this._number(this._rack, "temperature_entity");
      lcd(t.temperature, value === undefined ? undefined : `${this._format(value, 1)} ${state.attributes.unit_of_measurement || "°C"}`, this._rack.entities.temperature_entity);
    }
    return parts.length ? `<div class="head">${parts.join("")}</div>` : "";
  }

  _watts(device) {
    return this._number(device, "power_entity", WATTS);
  }

  _runtime(device) {
    const state = this._state(device, "runtime_entity");
    // NUT reports seconds
    return this._number(device, "runtime_entity", state?.attributes.unit_of_measurement ? MINUTES : { undefined: 1 / 60 });
  }

  _onBattery(device) {
    const state = this._state(device, "ups_status_entity");
    return !!state && /\bOB\b|on battery/i.test(state.state);
  }

  _status(device) {
    if (device.ping) return device.ping.status;
    // A UPS on USB has no address of its own, so its sensors stand in for the ping
    const keys = Object.keys(device.entities);
    if (device.type !== "ups" || !keys.length) return "none";
    return keys.some((key) => this._state(device, key)) ? "online" : "offline";
  }

  _format(value, digits = 0) {
    return new Intl.NumberFormat(this._hass.language, { maximumFractionDigits: digits }).format(value);
  }

  /* Drawing */

  _face(device, t) {
    const status = this._status(device);
    const lcd = (value, tone = status) => `<span class="lcd ${tone}">${esc(value)}</span>`;
    let right = "";
    let more = "";
    let light = status;
    if (device.type === "switch") right = `<span class="ports">${"<i></i>".repeat(16)}</span>`;
    if (device.type === "server") {
      const watts = this._watts(device);
      if (watts !== undefined) right = lcd(`${this._format(watts)} W`);
      if (device.height > 1) more = '<div class="vent"></div>';
    }
    if (device.type === "server" && device.guests.length) {
      // On one unit there may not be room for all, so problems come first
      const rank = (g) => ["offline", "degraded"].indexOf(g.ping?.status) + 1 || 3;
      const guests = device.height > 1 ? device.guests : [...device.guests].sort((a, b) => rank(a) - rank(b));
      more = `<div class="more vms">${guests.map((g) => `<span title="${esc(g.name)}">${led(g.ping?.status || "none")}${esc(short(g.name))}</span>`).join("")}</div>`;
    }
    if (device.type === "ups") {
      const battery = this._number(device, "battery_entity");
      const load = this._number(device, "load_entity");
      const runtime = this._runtime(device);
      if (status !== "none") right = lcd(t[status]);
      if (this._onBattery(device)) {
        right = lcd(t.on_battery, "degraded");
        light = "degraded";
      }
      const values = [];
      if (battery !== undefined) values.push(`${t.battery} ${this._format(battery)} %`);
      if (runtime !== undefined) values.push(`${this._format(runtime)} min`);
      if (load !== undefined) values.push(`${t.load} ${this._format(load)} %`);
      more = `<div class="more">${values.map((v) => `<span>${esc(v)}</span>`).join("")}</div>`;
    }
    if (status === "offline") {
      right = lcd(t.offline);
      light = status;
    }
    const name = `${led(light)}<b>${esc(device.name)}</b><span class="plus"></span>`;
    return device.height > 1
      ? `<div class="l">${name}${right}</div>${more}`
      : `<div class="text"><div class="l">${name}</div>${more}</div>${right}`;
  }

  _rows(t) {
    const { units, devices } = this._rack;
    const shown = devices.filter((d) => this._edit || !d.hidden);
    const at = (unit) => shown.find((d) => d.position + d.height - 1 === unit);
    const nums = (top, n) => `<div class="nums">${Array.from({ length: n }, (_, i) => `<span>${top - i}</span>`).join("")}</div>`;
    let html = "";
    for (let unit = units; unit > 0; ) {
      const device = at(unit);
      if (device) {
        html += `<div class="row" style="--h:${device.height}">${nums(unit, device.height)}<button class="dev ${device.height > 1 ? "" : "one"} ${device.hidden ? "hid" : ""}" data-key="d-${esc(device.id)}" data-device="${esc(device.id)}" aria-pressed="${this._selected === device.id}">${this._face(device, t)}</button></div>`;
        unit -= device.height;
        continue;
      }
      let gap = 1;
      if (this._config.collapse && !this._edit) while (unit - gap > 0 && !at(unit - gap)) gap++;
      html += gap > 1
        ? `<div class="row" style="--h:.8"><div class="nums"></div><div class="slot">${t.free(gap)}</div></div>`
        : `<div class="row" style="--h:1">${nums(unit, 1)}<div class="slot"></div></div>`;
      unit -= gap;
    }
    return html;
  }

  _details(device, t) {
    const status = this._status(device);
    const rows = [
      [t.type, esc(device.type === "server" ? (device.guests.length ? t.host : t.metal) : t[device.type])],
      [t.status, t[status]],
    ];
    if (device.ping && status !== "pending") {
      const { host, address } = device.ping;
      rows.push([t.address, address === host ? esc(host) : `${esc(host)} (${address ? esc(address) : t.unresolved})`]);
      if (address) rows.push([t.ping, t.answered(device.ping.received, device.ping.sent)]);
      if (status !== "online") {
        const seen = device.ping.last_seen;
        rows.push([t.seen, seen ? esc(new Date(seen).toLocaleString(this._hass.language)) : t.never]);
      }
    }
    const sensor = (label, key, value) => {
      if (device.entities[key])
        rows.push([label, `<button data-key="e-${key}" data-entity="${esc(device.entities[key])}">${value === undefined ? t.missing : esc(value)}</button>`]);
    };
    const show = (value, unit) => (value === undefined ? undefined : `${this._format(value, 1)} ${unit}`);
    sensor(t.power, "power_entity", show(this._watts(device), "W"));
    sensor(t.battery, "battery_entity", show(this._number(device, "battery_entity"), "%"));
    sensor(t.load, "load_entity", show(this._number(device, "load_entity"), "%"));
    sensor(t.runtime, "runtime_entity", show(this._runtime(device), "min"));
    sensor(t.ups_status, "ups_status_entity", this._state(device, "ups_status_entity")?.state);
    for (const guest of device.guests) {
      const ping = guest.ping;
      rows.push([esc(guest.name), `${t[ping?.status || "none"]}${ping?.sent && !ping.address ? ` (${t.unresolved})` : ""}`]);
    }
    return `<div class="below"><h3>${esc(device.name)}</h3><dl>${rows.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join("")}</dl></div>`;
  }

  _tools(device, t) {
    const act = (name, label, cls = "") => `<button class="${cls}" data-key="a-${name}" data-act="${name}">${label}</button>`;
    let html = `<p>${t.hint}</p>`;
    if (device && this._confirm)
      html = `<p>${esc(t.confirm(device.name))}</p><div class="acts">${act("delete", t.remove, "bad")}${act("cancel", t.cancel)}</div>`;
    else if (device)
      html = `<h3>${esc(device.name)}</h3><div class="acts">${act("up", t.up)}${act("down", t.down)}${act("hide", device.hidden ? t.show : t.hide)}${act("ask", t.remove, "bad")}</div>`;
    return `<div class="below">${this._error ? `<p class="err" role="alert">${t.failed}</p>` : ""}${html}<div class="acts">${act("manage", t.manage)}</div></div>`;
  }

  _draw() {
    if (!this._hass || !this._config || this._drag) return;
    const t = text(this._hass.language);
    const rack = this._rack;
    this.style.colorScheme = this._hass.themes?.darkMode ? "dark" : "light";
    let html = "";
    if (rack === null) html = `<p>${t.no_rack}</p>`;
    else if (rack) {
      const visible = rack.devices.filter((d) => !d.hidden);
      const checked = visible.filter((d) => !["none", "pending"].includes(this._status(d)));
      const summary = [];
      if (checked.length) summary.push(t.summary(checked.filter((d) => this._status(d) !== "offline").length, checked.length));
      const device = rack.devices.find((d) => d.id === this._selected && (this._edit || !d.hidden));
      const label = this._edit ? t.done : t.edit;
      const pencil = this._hass.user?.is_admin
        ? `<button class="icon" data-key="edit" data-act="edit" aria-pressed="${!!this._edit}" aria-label="${label}" title="${label}">${icon(this._edit ? "M5 13l4 4L19 7" : "M4 20h4L19 9l-4-4L4 16zM13 7l4 4")}</button>`
        : "";
      html = `<div class="top"><b>${esc(rack.name)}</b><span>${summary.join(", ")}</span>${pencil}</div><div class="rack ${this._edit ? "edit" : ""}">${this._head(t)}${this._rows(t)}</div>`;
      if (this._edit) html += this._tools(device, t);
      else if (device) html += this._details(device, t);
      else if (!rack.devices.length) html += `<div class="below"><p>${t.empty}</p></div>`;
    }
    // hass changes many times a second; only touch the page when something is new
    if (html === this._html) return;
    this._html = html;
    const key = this.shadowRoot.activeElement?.dataset.key;
    this._root.innerHTML = html;
    this._count();
    if (key) this._root.querySelector(`[data-key="${CSS.escape(key)}"]`)?.focus({ preventScroll: true });
  }

  _count() {
    // Show how many virtual machines did not fit on the front
    for (const more of this._root.querySelectorAll(".vms")) {
      const cut = [...more.children].filter((c) => c.offsetTop >= more.clientHeight - 4).length;
      const plus = more.closest(".dev").querySelector(".plus");
      plus.textContent = cut ? `+${cut}` : "";
    }
  }

  /* Interaction */

  _device(id = this._selected) {
    return this._rack?.devices.find((d) => d.id === id);
  }

  _fits(device, position) {
    const top = position + device.height - 1;
    return position >= 1 && top <= this._rack.units
      && this._rack.devices.every((d) => d === device || top < d.position || position > d.position + d.height - 1);
  }

  async _save(device, change) {
    const before = { position: device.position, hidden: device.hidden };
    this._error = false;
    Object.assign(device, change);
    this._draw();
    try {
      await this._hass.callWS({ type: "rackwatch/device/update", entry_id: this._rack.entry_id, device_id: device.id, ...change });
    } catch {
      Object.assign(device, before);
      this._error = true;
      this._draw();
    }
  }

  async _delete(device) {
    this._error = this._confirm = false;
    try {
      await this._hass.callWS({ type: "rackwatch/device/delete", entry_id: this._rack.entry_id, device_id: device.id });
      this._selected = undefined;
    } catch {
      this._error = true;
    }
    this._draw();
  }

  _click(event) {
    const button = event.target.closest("button");
    if (!button) return;
    const { device: id, entity, act } = button.dataset;
    const device = this._device();
    if (id) {
      if (this._dragged) return;
      this._selected = this._selected === id ? undefined : id;
      this._confirm = false;
    } else if (entity) {
      this.dispatchEvent(new CustomEvent("hass-more-info", { bubbles: true, composed: true, detail: { entityId: entity } }));
    } else if (act === "edit") {
      this._edit = !this._edit;
      this._confirm = this._error = false;
    } else if (act === "manage") {
      history.pushState(null, "", "/config/integrations/integration/rackwatch");
      window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
    } else if (act === "ask") this._confirm = true;
    else if (act === "cancel") this._confirm = false;
    else if (device && act === "delete") this._delete(device);
    else if (device && act === "hide") this._save(device, { hidden: !device.hidden });
    else if (device && (act === "up" || act === "down")) {
      const step = act === "up" ? 1 : -1;
      // Skip over neighbours to the next place where the device fits
      for (let p = device.position + step; p >= 1 && p <= this._rack.units; p += step)
        if (this._fits(device, p)) {
          this._save(device, { position: p });
          break;
        }
    }
    this._draw();
  }

  _grab(event) {
    this._dragged = false;
    const button = event.target.closest(".dev");
    if (!this._edit || !button || event.button) return;
    const row = button.closest(".row");
    const device = this._device(button.dataset.device);
    this._drag = { row, device, y: event.pageY, unit: row.offsetHeight / device.height, steps: 0 };
    button.setPointerCapture(event.pointerId);
  }

  _move(event) {
    const drag = this._drag;
    if (!drag) return;
    const y = event.pageY - drag.y;
    if (!this._dragged && Math.abs(y) < 5) return;
    this._dragged = true;
    drag.steps = Math.round(-y / drag.unit);
    drag.row.classList.add("drag");
    drag.row.style.transform = `translateY(${y}px)`;
    drag.row.style.opacity = this._fits(drag.device, drag.device.position + drag.steps) ? 1 : 0.45;
  }

  _drop(commit) {
    const drag = this._drag;
    if (!drag) return;
    this._drag = undefined;
    if (!this._dragged) return;
    this._html = undefined; // the dragged row carries inline styles
    // An update may have arrived during the drag
    const device = this._device(drag.device.id);
    const position = drag.device.position + drag.steps;
    if (commit && device && drag.steps && this._fits(device, position)) this._save(device, { position });
    else this._draw();
  }
}

if (!customElements.get("rackwatch-card")) {
  customElements.define("rackwatch-card", RackWatchCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "rackwatch-card",
    name: "RackWatch",
    description: text(navigator.language).description,
    documentationURL: "https://github.com/Matthis/HARackWatch",
    // Offered when one of our entities is picked in the "add card" dialog
    getEntitySuggestion: (hass, id) => {
      const entity = hass.entities?.[id];
      if (entity?.platform !== "rackwatch") return null;
      const entry = hass.devices?.[entity.device_id]?.primary_config_entry;
      return { config: { type: "custom:rackwatch-card", ...(entry && { entry }) } };
    },
  });
}
});
