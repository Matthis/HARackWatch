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
    summary: (n, all) => `${n} of ${all} online`, vm_off: (n) => `${n} ${n > 1 ? "VMs" : "VM"} offline`,
    free: (n) => `${n} U free`, on_battery: "On battery", missing: "unavailable",
    edit: "Edit rack", done: "Done", up: "Up", down: "Down", hide: "Hide", show: "Show", remove: "Delete", manage: "Add or edit devices",
    hint: "Drag a device to free units, or select it.", confirm: (n) => `Delete ${n}?`, cancel: "Cancel",
    empty: "No devices yet.", no_rack: "No rack found. Add RackWatch under Settings, Devices & services.", failed: "The change was not saved.",
    no_ping: "Home Assistant could not send pings, so the status is unknown. The log has details.",
    entry: "Rack", collapse: "Combine empty units", description: "Shows your server rack with status and power",
  },
  de: {
    switch: "Switch", server: "Server", host: "Server mit VMs", metal: "Baremetal-Server", ups: "USV",
    online: "Online", degraded: "Pings verloren", offline: "Offline", none: "Nicht überwacht", pending: "Wird geprüft",
    type: "Typ", status: "Status", ping: "Ping", power: "Verbrauch", battery: "Akku", load: "Last", runtime: "Restlaufzeit", ups_status: "USV-Status",
    answered: (r, s) => `${r} von ${s} beantwortet`, seen: "Letzte Antwort", address: "Adresse", unresolved: "Hostname nicht gefunden", never: "nie",
    total: "Gesamtleistung", temperature: "Temperatur",
    summary: (n, all) => `${n} von ${all} online`, vm_off: (n) => `${n} ${n > 1 ? "VMs" : "VM"} offline`,
    free: (n) => `${n} HE frei`, on_battery: "Akkubetrieb", missing: "nicht verfügbar",
    edit: "Rack bearbeiten", done: "Fertig", up: "Hoch", down: "Runter", hide: "Ausblenden", show: "Einblenden", remove: "Löschen", manage: "Geräte hinzufügen oder bearbeiten",
    hint: "Ziehe ein Gerät auf freie HE oder wähle es aus.", confirm: (n) => `${n} löschen?`, cancel: "Abbrechen",
    empty: "Noch keine Geräte.", no_rack: "Kein Rack gefunden. Füge RackWatch unter Einstellungen, Geräte & Dienste hinzu.", failed: "Die Änderung wurde nicht gespeichert.",
    no_ping: "Home Assistant konnte keine Pings senden, deshalb ist der Status unbekannt. Details stehen im Protokoll.",
    entry: "Rack", collapse: "Leere HE zusammenfassen", description: "Zeigt dein Server-Rack mit Status und Verbrauch",
  },
};
const text = (lang) => TEXT[(lang || "en").slice(0, 2)] || TEXT.en;
const esc = (value) => String(value).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const MINUTES = { s: 1 / 60, min: 1, h: 60, d: 1440 };
const WATTS = { mW: 0.001, W: 1, kW: 1000, MW: 1e6 };
const RETRY = 3000;

// Colours switch with the dark attribute, which also works in browsers without light-dark()
const SCREW = "var(--screw1) 0 1px,var(--screw2) 1.4px 3.1px,transparent 3.6px";
// Three square holes per unit, as on a real rail
const HOLES = "repeating-linear-gradient(transparent 0 calc(var(--u)/6 - 2px),var(--hole) 0 calc(var(--u)/6 + 2px),transparent 0 calc(var(--u)/3))";
const STYLE = `
:host{--ok:#1f9d4d;--warn:#e07a00;--off:#d32f2f;
--frame1:#6d767e;--frame2:#4d555c;--well:#b3bbc0;--shade:#0000003d;
--p1:#fff;--p2:#eff2f4;--p3:#d9dee2;--ear1:#e7eaec;--ear2:#c8ced2;--hi:#fff;--lo:#0000002e;
--screw1:#fafbfb;--screw2:#7a838a;--hole:#394045;--chip:#0000000f;--plate:#1b1d1f;
--soft:var(--secondary-text-color);--line:var(--divider-color);--pri:var(--primary-color)}
:host([dark]){--ok:#43d17a;--warn:#ffa02e;--off:#ff5c54;
--frame1:#3d4247;--frame2:#25282b;--well:#050607;--shade:#000000b8;
--p1:#52575d;--p2:#3d4146;--p3:#2c2f33;--ear1:#3b3f44;--ear2:#26292c;--hi:#ffffff30;--lo:#00000090;
--screw1:#a2a9af;--screw2:#131517;--hole:#0a0b0c;--chip:#00000047;--plate:#eceff1}
*{box-sizing:border-box;min-width:0}
ha-card{padding:14px;color:var(--primary-text-color)}
button{font:inherit;color:inherit;cursor:pointer}
:focus-visible{outline:2px solid var(--pri);outline-offset:2px}
.top{display:flex;align-items:center;gap:8px;margin-bottom:12px}
.top b{font-weight:500;font-size:18px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sum{margin-left:auto;display:flex;align-items:center;gap:7px;color:var(--soft);font-size:14px;text-align:right}
.sum.degraded,.sum.offline{color:inherit;font-weight:500}
.icon{border:0;background:none;width:40px;height:40px;flex:none;padding:9px;border-radius:50%;color:var(--soft)}
.icon[aria-pressed=true]{color:var(--pri)}
svg{width:22px;height:22px;display:block;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.err{margin:0 0 10px;color:var(--off);font-size:14px}
.rack{container-type:inline-size;position:relative;margin-bottom:8px;border-radius:10px 10px 5px 5px;background:var(--frame2);box-shadow:0 1px 3px #0006}
.rack::after{content:"";position:absolute;inset:auto 16px -6px;height:6px;border-radius:0 0 3px 3px;
background:linear-gradient(90deg,var(--frame2) 0 28px,transparent 28px calc(100% - 28px),var(--frame2) calc(100% - 28px))}
.head{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:4px 12px;min-height:12px;padding:6px 14px 7px 30px;
color:#fff;font-size:13px;border-radius:10px 10px 0 0;background:linear-gradient(var(--frame1),var(--frame2));box-shadow:inset 0 1px #ffffff38}
.head:empty{padding:0}
.head span{display:flex;align-items:center;gap:6px}.head .lcd{margin:0;border:0}
.base{height:10px;border-radius:0 0 5px 5px;background:linear-gradient(var(--frame2),var(--frame1))}
.row{--u:max(34px,9.6cqw);display:flex;position:relative;height:calc(var(--h)*var(--u))}
.nums,.rail{flex:none;background:${HOLES} right 3px top 0/4px 100% no-repeat,linear-gradient(90deg,var(--frame1),var(--frame2))}
.nums{width:30px;padding-right:10px;display:grid;align-items:center;text-align:center;font-size:11px;color:#ffffffe0}
.rail{width:10px;background:${HOLES} 50% 0/4px 100% no-repeat,linear-gradient(270deg,var(--frame1),var(--frame2))}
.slot{flex:1;display:grid;place-items:center;color:var(--plate);font-size:13px;box-shadow:inset 0 -1px var(--shade);
background:linear-gradient(90deg,var(--shade),transparent 10%,transparent 90%,var(--shade)),var(--well)}
.edit .slot{outline:1px dashed #ffffff8c;outline-offset:-4px}
.dev{flex:1;margin:1px 0;border:0;border-radius:3px;padding:0 25px;position:relative;overflow:hidden;text-align:left;color:var(--plate);
display:flex;flex-direction:column;justify-content:space-evenly;background:linear-gradient(var(--p1),var(--p2) 55%,var(--p3));
box-shadow:inset 0 1px var(--hi),inset 0 -1px var(--lo),0 1px 2px #0008}
.dev::before,.dev::after{content:"";position:absolute;top:0;bottom:0;width:17px;
background:radial-gradient(circle at 50% 9px,${SCREW}),radial-gradient(circle at 50% calc(100% - 9px),${SCREW}),linear-gradient(var(--ear1),var(--ear2))}
.dev.one::before,.dev.one::after{background:radial-gradient(circle,${SCREW}),linear-gradient(var(--ear1),var(--ear2))}
.dev::before{left:0;box-shadow:inset -1px 0 var(--lo)}.dev::after{right:0;box-shadow:inset 1px 0 var(--lo)}
.dev[aria-pressed=true]{outline:2px solid var(--pri);outline-offset:0;z-index:1}
.hid{opacity:.4}
.edit .dev{cursor:grab;touch-action:none}
.drag{z-index:5}.drag .dev{cursor:grabbing;box-shadow:0 8px 20px #0008}
.l{display:flex;align-items:center;gap:8px;white-space:nowrap}
.l b{font-weight:500;font-size:15px;overflow:hidden;text-overflow:ellipsis}
.led{width:10px;height:10px;border-radius:50%;flex:none;background:var(--ok);box-shadow:0 0 5px var(--ok),inset 0 1px 1px #fff9}
.led.degraded{background:var(--warn);border-radius:2px;box-shadow:0 0 5px var(--warn),inset 0 1px 1px #fff9}
.led.offline{background:var(--off);border-radius:1px;transform:rotate(45deg);box-shadow:0 0 6px var(--off);animation:blink 1.8s ease-in-out infinite}
.led.none,.led.pending{background:none;box-shadow:inset 0 0 0 2px var(--hole)}
.led.pending{animation:blink 1s ease-in-out infinite}
@keyframes blink{50%{opacity:.5}}
@media(prefers-reduced-motion:reduce){.led{animation:none!important}}
.lcd{margin-left:auto;flex:none;font-size:14px;font-weight:400;font-variant-numeric:tabular-nums;border-radius:3px;padding:1px 7px;
background:#0b1a21;color:#8fe3ff;text-shadow:0 0 7px #5fd2ff8c;box-shadow:inset 0 1px 3px #000d,0 1px #ffffff2b}
.lcd.degraded{color:#ffb454;text-shadow:0 0 7px #ffa02e8c}.lcd.offline{color:#ff8a84;text-shadow:0 0 7px #ff5c548c}
.ports{display:grid;grid-template-columns:repeat(8,10px);gap:2px;margin-left:auto;flex:none;padding:3px;border-radius:3px;background:var(--chip);box-shadow:inset 0 1px 2px var(--lo)}
.ports i{height:8px;border-radius:1.5px;background:var(--hole);box-shadow:inset 0 -2px #ffffff24}
.more{position:relative;display:flex;flex-wrap:wrap;gap:3px 5px;font-size:13px;line-height:18px;overflow:hidden;max-height:calc((var(--h) - 1)*var(--u) - 6px)}
.more span{display:flex;align-items:center;gap:4px;white-space:nowrap}
.more [hidden]{display:none}
.more .led{width:7px;height:7px}
.vms span{padding:0 7px 0 5px;border-radius:9px;background:var(--chip);box-shadow:inset 0 0 0 1px var(--lo)}
.ups span{margin-right:5px}
.bat{width:27px;height:12px;flex:none;position:relative;margin-right:4px;padding:3px;border-radius:3px;box-shadow:inset 0 0 0 1.5px currentColor;opacity:.92}
.bat::after{content:"";position:absolute;right:-3px;top:3.5px;width:2px;height:5px;border-radius:0 1px 1px 0;background:currentColor}
.bat i{display:block;height:100%;width:calc(var(--v)*1%);border-radius:1px;background:var(--ok)}
.bat.degraded i{background:var(--warn)}.bat.offline i{background:var(--off)}
.dev.one{flex-direction:row;align-items:center;justify-content:flex-start;gap:8px}
.one .text{flex:1}.one .more{font-size:12px;line-height:14px;max-height:14px}
.one .more:not(:empty){margin-top:1px}.one .text:has(.more:not(:empty)) b{font-size:14px;line-height:16px}
.plus{font-size:12px;line-height:14px;opacity:.75}
.vent{height:10px;border-radius:2px;opacity:.55;background:radial-gradient(circle,var(--hole) 1px,transparent 1.35px) 0 0/5px 5px}
.below{margin-top:14px;border-top:1px solid var(--line);padding-top:10px}
.below h3{margin:0 0 4px;font-size:16px;font-weight:500;overflow-wrap:anywhere}
.below p{margin:0 0 8px;color:var(--soft);font-size:14px}
dl{display:grid;grid-template-columns:auto minmax(0,1fr);gap:4px 16px;margin:0;font-size:15px}
dt{color:var(--soft);overflow-wrap:anywhere}dd{margin:0;display:flex;align-items:center;gap:7px}
dd button{border:0;background:none;padding:0;text-decoration:underline;text-decoration-color:var(--line);text-underline-offset:3px}
.acts{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:8px}
.acts button{min-height:40px;padding:0 14px;border:1px solid var(--line);border-radius:8px;background:none;font-size:14px}
.acts .bad{color:var(--off)}
`;
const icon = (path) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`;
// "web.example.org" is shown as "web" on the front, but addresses stay whole
const short = (name) => (/^[\d.]+$/.test(name) || name.includes(" ") ? name : name.split(".")[0] || name);
// The shape differs per status, and the label tells screen readers what the light means
const led = (status, label) => `<i class="led ${status}"${label ? ` role="img" aria-label="${label}" title="${label}"` : ""}></i>`;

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
    this._ids = [];
    this._fails = 0;
    this._dropped = 0;
    // After Home Assistant restarts, the old subscription is gone
    this._ready = () => {
      this._unsubscribe();
      this._subscribe();
    };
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
      this._show(undefined);
      this._subscribe();
    }
    this._draw();
  }

  set hass(hass) {
    const old = this._hass;
    this._hass = hass;
    this._subscribe();
    // hass changes many times a second, but only a few entities matter here
    if (
      old && old.language === hass.language && old.themes?.darkMode === hass.themes?.darkMode
      && old.user?.is_admin === hass.user?.is_admin && this._ids.every((id) => old.states[id] === hass.states[id])
    ) return;
    this._draw();
  }

  connectedCallback() {
    this._subscribe();
  }

  disconnectedCallback() {
    this._unsubscribe();
    this._connection?.removeEventListener("ready", this._ready);
    this._connection = undefined;
  }

  getCardSize() {
    return Math.ceil((this._rack?.units || 12) * 0.75) + 2;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6 };
  }

  _show(rack) {
    this._rack = rack;
    this._ids = rack ? [rack, ...rack.devices].flatMap((item) => Object.values(item.entities)) : [];
  }

  _subscribe() {
    if (this._sub || this._retry || !this._hass || !this._config || !this.isConnected) return;
    const connection = this._hass.connection;
    if (this._connection !== connection) {
      this._connection?.removeEventListener("ready", this._ready);
      connection.addEventListener("ready", this._ready);
      this._connection = connection;
    }
    const sub = connection.subscribeMessage(
      (rack) => {
        if (this._sub !== sub) return;
        this._fails = 0;
        this._show(rack);
        this._draw();
      },
      { type: "rackwatch/subscribe", entry_id: this._config.entry || null },
      { resubscribe: false }
    );
    this._sub = sub;
    sub.catch(() => {
      if (this._sub !== sub) return;
      this._sub = undefined;
      // Right after a restart the integration is not loaded yet, so keep trying
      if (++this._fails > 2 && !this._rack) {
        this._show(null);
        this._draw();
      }
      this._retry = setTimeout(() => {
        this._retry = undefined;
        this._subscribe();
      }, RETRY);
    });
  }

  _unsubscribe() {
    clearTimeout(this._retry);
    this._retry = undefined;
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
    return `<div class="head">${parts.join("")}</div>`;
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
      const chip = (g) => `<span title="${esc(g.name)}">${led(g.ping?.status || "none", t[g.ping?.status || "none"])}${esc(short(g.name))}</span>`;
      more = `<div class="more vms">${guests.map(chip).join("")}</div>`;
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
      if (battery !== undefined) {
        const tone = battery < 20 ? "offline" : battery < 50 ? "degraded" : "";
        const fill = Math.max(0, Math.min(100, battery));
        values.push(`<i class="bat ${tone}" style="--v:${fill}" role="img" aria-label="${t.battery}" title="${t.battery}"><i></i></i>${esc(this._format(battery))} %`);
      }
      if (runtime !== undefined) values.push(`${esc(this._format(runtime))} min`);
      if (load !== undefined) values.push(`${t.load} ${esc(this._format(load))} %`);
      more = `<div class="more ups">${values.map((v) => `<span>${v}</span>`).join("")}</div>`;
    }
    if (status === "offline") {
      right = lcd(t.offline);
      light = status;
    }
    const label = light === status ? t[status] : t.on_battery;
    const name = `${led(light, label)}<b>${esc(device.name)}</b><span class="plus"></span>`;
    return device.height > 1
      ? `<div class="l">${name}${right}</div>${more}`
      : `<div class="text"><div class="l">${name}</div>${more}</div>${right}`;
  }

  _rows(t) {
    const { units, devices } = this._rack;
    const shown = devices.filter((d) => this._edit || !d.hidden);
    const at = (unit) => shown.find((d) => d.position + d.height - 1 === unit);
    const nums = (top, n) => `<div class="nums">${Array.from({ length: n }, (_, i) => `<span>${top - i}</span>`).join("")}</div>`;
    const rail = '<div class="rail"></div>';
    let html = "";
    for (let unit = units; unit > 0; ) {
      const device = at(unit);
      if (device) {
        const cls = `dev ${device.type} ${device.height > 1 ? "" : "one"} ${device.hidden ? "hid" : ""}`;
        html += `<div class="row" style="--h:${device.height}">${nums(unit, device.height)}<button class="${cls}" data-key="d-${esc(device.id)}" data-device="${esc(device.id)}" aria-pressed="${this._selected === device.id}">${this._face(device, t)}</button>${rail}</div>`;
        unit -= device.height;
        continue;
      }
      let gap = 1;
      if (this._config.collapse && !this._edit) while (unit - gap > 0 && !at(unit - gap)) gap++;
      html += gap > 1
        ? `<div class="row" style="--h:.8"><div class="nums"></div><div class="slot">${t.free(gap)}</div>${rail}</div>`
        : `<div class="row" style="--h:1">${nums(unit, 1)}<div class="slot"></div>${rail}</div>`;
      unit -= gap;
    }
    return html;
  }

  _summary(t) {
    const visible = this._rack.devices.filter((d) => !d.hidden);
    const checked = visible.filter((d) => !["none", "pending"].includes(this._status(d)));
    const guests = visible.flatMap((d) => d.guests);
    const down = checked.filter((d) => this._status(d) === "offline").length;
    const guestsDown = guests.filter((g) => g.ping?.status === "offline").length;
    const shaky = checked.some((d) => this._status(d) === "degraded" || this._onBattery(d))
      || guests.some((g) => g.ping?.status === "degraded");
    const parts = [];
    if (checked.length) parts.push(t.summary(checked.length - down, checked.length));
    if (guestsDown) parts.push(t.vm_off(guestsDown));
    if (!parts.length) return '<span class="sum"></span>';
    const tone = down ? "offline" : guestsDown || shaky ? "degraded" : "online";
    return `<span class="sum ${tone}">${led(tone)}${parts.join(", ")}</span>`;
  }

  _details(device, t) {
    const status = this._status(device);
    const rows = [
      [t.type, esc(device.type === "server" ? (device.guests.length ? t.host : t.metal) : t[device.type])],
      [t.status, `${led(status)}${t[status]}`],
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
      const state = ping?.status || "none";
      rows.push([esc(guest.name), `${led(state)}${t[state]}${ping?.sent && !ping.address ? ` (${t.unresolved})` : ""}`]);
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
    this.toggleAttribute("dark", !!this._hass.themes?.darkMode);
    let html = "";
    if (rack === null) html = `<p>${t.no_rack}</p>`;
    else if (rack) {
      const device = rack.devices.find((d) => d.id === this._selected && (this._edit || !d.hidden));
      const label = this._edit ? t.done : t.edit;
      const pencil = this._hass.user?.is_admin
        ? `<button class="icon" data-key="edit" data-act="edit" aria-pressed="${!!this._edit}" aria-label="${label}" title="${label}">${icon(this._edit ? "M5 13l4 4L19 7" : "M4 20h4L19 9l-4-4L4 16zM13 7l4 4")}</button>`
        : "";
      html = `<div class="top"><b>${esc(rack.name)}</b>${this._summary(t)}${pencil}</div>`;
      if (rack.error) html += `<p class="err" role="alert">${t.no_ping}</p>`;
      html += `<div class="rack ${this._edit ? "edit" : ""}">${this._head(t)}${this._rows(t)}<div class="base"></div></div>`;
      if (this._edit) html += this._tools(device, t);
      else if (device) html += this._details(device, t);
      else if (!rack.devices.length) html += `<div class="below"><p>${t.empty}</p></div>`;
    }
    if (html === this._html) return;
    this._html = html;
    const key = this.shadowRoot.activeElement?.dataset.key;
    this._root.innerHTML = html;
    this._count();
    if (key) this._root.querySelector(`[data-key="${CSS.escape(key)}"]`)?.focus({ preventScroll: true });
  }

  _count() {
    // Hide what does not fit on the front, and show how many virtual machines that is
    for (const more of this._root.querySelectorAll(".more")) {
      let cut = 0;
      for (const item of more.children) item.hidden = false;
      for (const item of [...more.children].reverse()) {
        if (item.offsetTop + item.offsetHeight <= more.clientHeight + 1) break;
        item.hidden = true;
        cut++;
      }
      const plus = more.closest(".dev").querySelector(".plus");
      plus.textContent = cut && more.classList.contains("vms") ? `+${cut}` : "";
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
      // The click that ends a drag is not a selection
      if (performance.now() - this._dropped < 400) return;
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
    const button = event.target.closest(".dev");
    if (!this._edit || !button || event.button) return;
    const row = button.closest(".row");
    const device = this._device(button.dataset.device);
    this._drag = { row, device, y: event.pageY, unit: row.offsetHeight / device.height, steps: 0, moved: false };
    button.setPointerCapture(event.pointerId);
  }

  _move(event) {
    const drag = this._drag;
    if (!drag) return;
    const y = event.pageY - drag.y;
    if (!drag.moved && Math.abs(y) < 5) return;
    drag.moved = true;
    drag.steps = Math.round(-y / drag.unit);
    drag.row.classList.add("drag");
    drag.row.style.transform = `translateY(${y}px)`;
    drag.row.style.opacity = this._fits(drag.device, drag.device.position + drag.steps) ? 1 : 0.45;
  }

  _drop(commit) {
    const drag = this._drag;
    if (!drag) return;
    this._drag = undefined;
    if (!drag.moved) return;
    this._dropped = performance.now();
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
