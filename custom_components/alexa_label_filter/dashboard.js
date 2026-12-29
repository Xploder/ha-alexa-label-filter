// Self-contained Home Assistant custom panel. All device values are escaped.
const escapeText = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const option = (value, label) =>
  `<option value="${escapeText(value)}">${escapeText(label)}</option>`;
const icon = (name) =>
  `<ha-icon icon="mdi:${name}" aria-hidden="true"></ha-icon>`;
const domainIcons = {
  light: "lightbulb-outline",
  cover: "blinds-horizontal",
  switch: "power-socket-eu",
  climate: "thermostat",
  lock: "lock-outline",
  camera: "cctv",
  media_player: "speaker",
  sensor: "gauge",
  fan: "fan",
  scene: "palette-outline",
  script: "script-text-outline",
};
const labels = {
  title: ["Device overview", "Geräteübersicht"],
  refresh: ["Refresh", "Aktualisieren"],
  search: [
    "Search devices, names or aliases",
    "Geräte, Namen oder Aliase suchen",
  ],
  rooms: ["All areas", "Alle Bereiche"],
  none: ["No area", "Kein Bereich"],
  all: ["All devices", "Alle Geräte"],
  exposed: ["Exposed", "Freigegeben"],
  blocked: ["Blocked", "Gesperrt"],
  warnings: ["Warnings", "Warnungen"],
  pending: ["Pending", "Ausstehend"],
  entity: ["Device", "Gerät"],
  name: ["Alexa name", "Alexa-Name"],
  source: ["Name source", "Namensquelle"],
  category: ["Category", "Kategorie"],
  status: ["Local status", "Lokaler Status"],
  room: ["Area", "Bereich"],
  sync: ["Sync", "Synchronisierung"],
  off: ["Automatic sync off", "Automatik aus"],
  idle: ["Ready", "Bereit"],
  running: ["Syncing", "Läuft"],
  unavailable: ["Gateway unavailable", "Gateway nicht verfügbar"],
  protected: ["Protected", "Geschützt"],
  failed: ["Error", "Fehler"],
  stale: ["Changed", "Geändert"],
  ok: ["Up to date", "Aktuell"],
  unknown: ["Not checked", "Ungeprüft"],
  sent: ["Sent", "Gesendet"],
  waiting: ["Waiting", "Wartet"],
  duplicate: ["Duplicate Alexa name", "Doppelter Alexa-Name"],
  missingAlias: ["Selected alias missing", "Gewählter Alias fehlt"],
  select: ["Select visible devices", "Sichtbare Geräte auswählen"],
  chosen: ["selected", "ausgewählt"],
  clear: ["Clear selection", "Auswahl aufheben"],
  edit: ["Edit", "Bearbeiten"],
  bulk: ["Change category", "Kategorie ändern"],
  close: ["Cancel", "Abbrechen"],
  save: ["Save", "Speichern"],
  saved: ["Settings saved", "Einstellungen gespeichert"],
  empty: ["No matching devices", "Keine passenden Geräte"],
  reset: ["Clear filters", "Filter zurücksetzen"],
  error: [
    "Could not load devices. Try refreshing.",
    "Geräte konnten nicht geladen werden. Bitte aktualisieren.",
  ],
  changed: [
    "Selection changed. Cancel and refresh before editing.",
    "Auswahl geändert. Bitte abbrechen und aktualisieren.",
  ],
  bad_name: ["Enter a valid Alexa name.", "Gültigen Alexa-Namen eingeben."],
  invalid: ["Check the selected values.", "Auswahl prüfen."],
  keep: ["Keep current value", "Aktuellen Wert behalten"],
  auto: ["YAML or default", "YAML oder Standard"],
  custom: ["Alexa-only name", "Eigener Alexa-Name"],
  first: ["Follow first alias", "Erstem Alias folgen"],
  alias: ["Alias", "Alias"],
  rule: ["Access", "Zugriff"],
  label: ["Entity label", "Entitätslabel"],
  device: ["Device label", "Gerätelabel"],
  yaml: ["YAML", "YAML"],
  both: ["YAML and label", "YAML und Label"],
  missing: ["Missing state", "Kein Zustand"],
  hidden: ["Hidden", "Ausgeblendet"],
  disabled: ["Disabled or missing device", "Deaktiviert oder Gerät fehlt"],
  excluded: ["Excluded", "Ausgeschlossen"],
  policy: ["Filter rule", "Filterregel"],
  unsupported: ["Unsupported", "Nicht unterstützt"],
  inactive: [
    "Check filter settings in Home Assistant Repairs.",
    "Filtereinstellungen unter Reparaturen prüfen.",
  ],
  note: [
    "Local sync data only. Sent means accepted by the gateway. Pending includes removals.",
    "Lokaler Stand. Gesendet bedeutet vom Gateway angenommen. Ausstehende Änderungen enthalten auch Löschungen.",
  ],
  preview: [
    "Names and access will stay unchanged.",
    "Namen und Freigaben bleiben unverändert.",
  ],
  reload: ["Refresh before editing.", "Vor dem Bearbeiten aktualisieren."],
  last: ["Last successful check", "Letzte erfolgreiche Prüfung"],
  menu: ["Open menu", "Menü öffnen"],
  loading: ["Loading devices…", "Geräte werden geladen…"],
  details: ["Details", "Details"],
  manual: ["Alexa only", "Nur Alexa"],
  unverified: [
    "Not verified in the Alexa app",
    "In der Alexa-App nicht geprüft",
  ],
  removed: ["Pending removal", "Löschung ausstehend"],
};
const css = /* css */ `
:host {
  display: block;
  height: 100%;
  overflow: auto;
  background: var(--primary-background-color, #f3f6f9);
  color: var(--primary-text-color, #162838);
  font: 14px/1.45
    var(--paper-font-body1_-_font-family, Roboto, Arial, sans-serif);
  --surface: var(--card-background-color, #fff);
  --line: var(--divider-color, #dce3e9);
  --dim: var(--secondary-text-color, #586a79);
  --accent: #007d97;
  --green: #107c5b;
  --amber: #9d5a08;
  --tint: color-mix(in srgb, var(--accent) 9%, var(--surface));
}
:host([dark]) {
  --accent: #66ddf5;
  --green: #70e1b5;
  --amber: #ffc26b;
}
* {
  box-sizing: border-box;
}
[hidden] {
  display: none !important;
}
button,
input,
select {
  font: inherit;
  color: inherit;
}
button,
select {
  cursor: pointer;
}
button {
  background: none;
  border: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 38px;
  border-radius: 10px;
  padding: 7px 12px;
  font-weight: 550;
}
button:hover {
  background: var(--tint);
}
button:disabled {
  opacity: 0.5;
  cursor: default;
}
input:focus-visible,
select:focus-visible,
button:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
ha-icon {
  --mdc-icon-size: 20px;
  display: inline-flex;
  min-width: 20px;
  vertical-align: middle;
}
header {
  height: 60px;
  background: var(--surface);
  border-bottom: 1px solid var(--line);
  display: flex;
  align-items: center;
  padding: 0 16px;
  gap: 10px;
  font-size: 18px;
  font-weight: 550;
}
header button {
  padding: 7px;
}
main {
  max-width: 1380px;
  margin: auto;
  padding: 26px clamp(14px, 3vw, 44px) 50px;
}
h1,
h2,
p {
  margin: 0;
}
h1 {
  font-size: clamp(23px, 3vw, 30px);
  letter-spacing: -0.7px;
  line-height: 1.2;
}
h2 {
  font-size: 21px;
}
small,
.hint {
  color: var(--dim);
  font-size: 12px;
}
small {
  display: block;
  overflow-wrap: anywhere;
  margin-top: 3px;
  font-weight: 400;
}
.line,
.tools,
.actions,
.device {
  display: flex;
  align-items: center;
  gap: 10px;
}
.line,
.actions {
  justify-content: space-between;
}
.line p {
  margin-top: 7px;
  color: var(--dim);
  font-size: 13px;
}
.line p b {
  color: var(--accent);
}
.box,
.metric,
dialog {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: 16px;
}
.box {
  overflow: hidden;
}
.metrics {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
  margin: 22px 0;
}
.metric:hover,
.metric[aria-pressed="true"] {
  border-color: var(--accent);
  background: var(--tint);
}
.metric {
  justify-content: flex-start;
  text-align: left;
  padding: 17px 18px;
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
}
.metric b {
  font-size: 26px;
  line-height: 1.18;
  font-variant-numeric: tabular-nums;
}
.metric span {
  font-weight: 400;
  display: block;
  font-size: 13px;
  color: var(--dim);
}
.badge {
  color: var(--accent);
  background: var(--tint);
  display: inline-grid;
  place-items: center;
  flex: none;
  width: 38px;
  height: 38px;
  border-radius: 12px;
}
.metric .badge {
  width: 44px;
  height: 44px;
  border-radius: 14px;
  background: color-mix(in srgb, currentColor 10%, var(--surface));
}
.metric ha-icon {
  --mdc-icon-size: 24px;
}
.good {
  color: var(--green);
}
.warn {
  color: var(--amber);
}
.muted {
  color: var(--dim);
}
.outline,
select,
input:not([type="checkbox"]),
.search {
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface);
  padding: 10px 12px;
  min-width: 0;
}
.tools {
  padding: 16px;
  flex-wrap: wrap;
}
.search {
  display: flex;
  align-items: center;
  gap: 9px;
  flex: 1;
  min-width: 180px;
  color: var(--dim);
}
.search input:not([type="checkbox"]) {
  background: none;
  color: var(--primary-text-color, #162838);
  border: 0;
  padding: 0;
  width: 100%;
  outline: 0;
}
.search:focus-within {
  outline: 2px solid var(--accent);
}
select {
  max-width: 100%;
  height: 43px;
}
.primary {
  background: #00758e;
  color: white;
}
.primary:hover {
  background: #00647b;
}
table {
  color: inherit;
  font: inherit;
  width: 100%;
  border-spacing: 0;
  table-layout: fixed;
  text-align: left;
}
th,
td {
  border-top: 1px solid var(--line);
  padding: 14px 9px;
  overflow-wrap: anywhere;
}
th {
  font-size: 12px;
  color: var(--dim);
  font-weight: 550;
  padding-block: 10px;
  background: color-mix(in srgb, var(--dim) 5%, var(--surface));
}
th:first-child,
td:first-child {
  width: 44px;
  text-align: right;
}
th:last-child {
  width: 55px;
}
th:nth-child(2) {
  width: 27%;
}
th:nth-child(3) {
  width: 21%;
}
th:nth-child(4) {
  width: 14%;
}
.device div {
  min-width: 0;
}
.device b,
td strong {
  font-weight: 550;
}
.device small {
  font-size: 11.5px;
}
input[type="checkbox"] {
  accent-color: var(--accent);
  width: 17px;
  height: 17px;
  cursor: pointer;
  vertical-align: middle;
}
tr.selected {
  background: var(--tint);
}
.pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border-radius: 20px;
  padding: 5px 9px;
  background: color-mix(in srgb, currentColor 9%, var(--surface));
  font-size: 12px;
  font-weight: 550;
}
.pill:before {
  content: "";
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
  flex: none;
}
.edit {
  color: var(--accent);
  padding: 7px;
}
.actions {
  padding: 9px 16px;
  background: var(--tint);
  flex-wrap: wrap;
}
.actions b {
  margin-right: auto;
}
.empty {
  padding: 36px 15px;
  text-align: center;
}
.hint {
  margin-top: 14px;
}
.message {
  color: var(--amber);
  margin: 10px 0;
}
.message.success {
  color: var(--green);
}
dialog {
  color: inherit;
  width: min(460px, 94vw);
  max-height: 90vh;
  padding: 24px;
  box-shadow: 0 18px 70px #0003;
}
dialog::backdrop {
  background: #07152680;
}
dialog label {
  font-weight: 550;
  display: grid;
  gap: 6px;
  margin-top: 16px;
}
dialog input,
dialog select {
  width: 100%;
  font-weight: 400;
}
dialog p {
  overflow-wrap: anywhere;
}
dialog footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 22px;
}
dialog ul {
  max-height: 180px;
  overflow: auto;
  padding-left: 18px;
  overflow-wrap: anywhere;
}
@media (max-width: 980px) {
  .metrics {
    gap: 9px;
  }
  .metric {
    padding: 12px;
    gap: 8px;
  }
  .metric .badge {
    width: 32px;
    height: 32px;
  }
  .metric b {
    font-size: 22px;
  }
  .metric span {
    font-size: 12px;
  }
  th:nth-child(4),
  td:nth-child(4) {
    display: none;
  }
  th:nth-child(2) {
    width: 32%;
  }
  .room {
    display: block !important;
  }
}
.room {
  display: none;
}
@media (max-width: 760px) {
  header {
    height: 52px;
    padding-left: 8px;
  }
  main {
    padding-top: 18px;
  }
  .metrics {
    grid-template-columns: 1fr 1fr;
    margin: 16px 0;
  }
  .tools {
    padding: 12px;
    gap: 8px;
  }
  .tools select {
    flex: 1;
    font-size: 13px;
    padding: 8px;
  }
  .search {
    flex-basis: 100%;
  }
  .refresh span {
    display: none;
  }
  .line {
    gap: 4px;
  }
  .line p {
    font-size: 12px;
  }
  .actions {
    padding: 8px;
  }
  .actions button {
    font-size: 12px;
    padding: 6px;
  }
  .actions b {
    font-size: 12px;
  }
  table,
  tbody,
  thead {
    display: block;
  }
  tr {
    display: grid;
    grid-template-columns: 32px minmax(0, 1fr) 40px;
    align-items: center;
    padding: 10px 8px;
    gap: 5px;
    border-top: 1px solid var(--line);
  }
  th,
  td {
    display: block;
    border: none;
    padding: 0;
  }
  th:not(:first-child) {
    display: none;
  }
  thead tr {
    display: flex;
    padding: 7px 10px;
  }
  th:first-child,
  td:first-child {
    width: auto;
    text-align: left;
    background: none;
  }
  td:nth-child(2) {
    grid-column: 2;
  }
  td:last-child {
    grid-column: 3;
    grid-row: 1;
  }
  td:nth-child(3),
  td:nth-child(5),
  td:nth-child(6) {
    grid-column: 2/4;
    font-size: 13px;
    padding-left: 48px;
  }
  td:nth-child(3) small,
  td:nth-child(6) small {
    display: inline;
    margin-left: 6px;
  }
  .pill {
    padding: 3px 8px;
  }
  th:first-child:after {
    content: attr(aria-label);
    margin-left: 8px;
    font-weight: 400;
  }
  .metric {
    padding: 10px;
  }
  .metric .badge {
    width: 30px;
    height: 32px;
  }
  .metric ha-icon {
    --mdc-icon-size: 19px;
  }
}
`;
class AlexaDashboard extends HTMLElement {
  constructor() {
    super();
    this.root = this.attachShadow({ mode: "open" });
    this.selected = new Set();
  }
  $(selector) {
    return this.root.querySelector(selector);
  }
  t(key) {
    return labels[key]?.[this.de ? 1 : 0] ?? key;
  }
  set hass(value) {
    this.ha = value;
    this.toggleAttribute("dark", !!value.themes?.darkMode);
    const de = (value.language || "en").startsWith("de");
    if (this.de !== de) {
      this.de = de;
      this.build();
    }
    if (this.isConnected && !this.attempted) this.load();
  }
  connectedCallback() {
    if (this.ha) this.load();
    this.timer = setInterval(() => {
      if (!document.hidden && !this.selected.size && !this.$("dialog")?.open)
        this.load(true);
    }, 30000);
  }
  disconnectedCallback() {
    clearInterval(this.timer);
  }
  build() {
    const t = (k) => this.t(k);
    this.selected.clear();
    this.root.innerHTML = `<style>${css}</style><header><button id="menu" aria-label="${t("menu")}">${icon("menu")}</button>Alexa Label Filter</header>
 <main><div class="line"><div><h1>${t("title")}</h1><p id="sync">${t("loading")}</p></div><button class="outline refresh">${icon("refresh")}<span>${t("refresh")}</span></button></div>
 <div role="status" id="message" class="message" hidden></div>
 <div class="metrics"></div>
 <section class="box" hidden>
 <div class="tools"><label class="search">${icon("magnify")}<input type="search" aria-label="${t("search")}" placeholder="${t("search")}"></label>
 <select id="area" aria-label="${t("room")}"></select>
 <select id="filter" aria-label="${t("status")}">${["all", "exposed", "blocked", "warnings", "pending"].map((k) => option(k, t(k))).join("")}</select></div>
 <div class="actions" hidden><b></b><button id="clear">${t("clear")}</button><button class="primary" id="bulk">${t("bulk")}</button></div>
 <table><thead><tr><th aria-label="${t("select")}"><input id="all" type="checkbox" aria-label="${t("select")}"></th>${["entity", "name", "room", "category", "status"].map((k) => `<th>${t(k)}</th>`).join("")}<th></th></tr></thead><tbody></tbody></table>
 <div class="empty" hidden><p>${t("empty")}</p><button id="reset">${t("reset")}</button></div></section>
 <div class="hint">${t("note")}</div></main><dialog></dialog>`;
    this.$("#menu").onclick = () =>
      this.dispatchEvent(
        new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }),
      );
    this.$(".refresh").onclick = () => this.load();
    for (const field of this.root.querySelectorAll(
      ".tools input,.tools select",
    ))
      field.oninput = () => {
        this.selected.clear();
        this.list();
      };
    this.$(".metrics").onclick = (event) => {
      const key = event.target.closest("button")?.dataset.filter;
      if (!key) return;
      const filter = this.$("#filter");
      filter.value = filter.value === key ? "all" : key;
      this.$("#area").value = "";
      this.$(".search input").value = "";
      this.selected.clear();
      this.list();
    };
    this.$("#reset").onclick = () => {
      this.$(".search input").value = "";
      this.$("#area").value = "";
      this.$("#filter").value = "all";
      this.list();
    };
    this.$("#clear").onclick = () => {
      this.selected.clear();
      this.list();
    };
    this.$("#bulk").onclick = () =>
      this.openEditor(
        this.data.rows.filter((r) => this.selected.has(r.id)),
        true,
      );
    this.$("#all").onchange = (e) => {
      this.selected.clear();
      if (e.target.checked)
        for (const r of this.visible) if (r.exposed) this.selected.add(r.id);
      this.list();
    };
    this.$("tbody").onclick = (e) => {
      const id = e.target.closest("tr")?.dataset.id;
      if (!id) return;
      if (e.target.closest("button"))
        this.openEditor([this.visible.find((r) => r.id === id)], false);
      if (e.target.matches("input")) {
        if (e.target.checked) this.selected.add(id);
        else this.selected.delete(id);
        this.selection();
      }
    };
    if (this.data) this.render();
  }
  message(key, success = false) {
    const node = this.$("#message");
    node.hidden = !key;
    node.classList.toggle("success", success);
    node.textContent = key ? this.t(key) : "";
  }
  async load(quiet = false) {
    if (!this.ha || this.busy || this.saving) return;
    this.attempted = true;
    this.busy = true;
    this.$(".refresh").disabled = true;
    if (!quiet) this.message(null);
    try {
      const result = await this.ha.callWS({
        type: "alexa_label_filter/dashboard",
      });
      if (quiet && (this.$("dialog").open || this.selected.size)) return;
      this.data = result;
      this.selected.clear();
      this.message(result.healthy ? null : "inactive");
      this.render();
      return true;
    } catch {
      this.message("error");
      this.$(".box").hidden = true;
      this.$("#sync").textContent = "";
      this.$(".metrics").replaceChildren();
    } finally {
      this.busy = false;
      this.$(".refresh").disabled = false;
    }
  }
  warnings(r) {
    return [
      r.duplicate && "duplicate",
      r.source?.includes("⚠") && "missingAlias",
      r.status === "failed" && "failed",
    ].filter(Boolean);
  }
  render() {
    const { rows, sync, pending, last } = this.data;
    this.$(".box").hidden = false;
    this.$("#sync").innerHTML =
      `${this.t("sync")} · <b>${this.t(sync)}</b>${last ? ` · ${this.t("last")} ${escapeText(new Date(last).toLocaleString(this.ha.language))}` : ""}`;
    const count = rows.filter((r) => r.exposed).length;
    this.$(".metrics").innerHTML = [
      ["exposed", count, "check-circle-outline", "good"],
      ["blocked", rows.length - count, "lock-outline", "muted"],
      [
        "warnings",
        rows.filter((r) => this.warnings(r).length).length,
        "alert-outline",
        "warn",
      ],
      ["pending", pending, "sync", ""],
    ]
      .map(
        ([key, num, svg, color]) =>
          `<button class="metric" data-filter="${key}"><div class="badge ${color}">${icon(svg)}</div><div><b>${num}</b><span>${this.t(key)}</span></div></button>`,
      )
      .join("");
    const area = this.$("#area"),
      old = area.value,
      rooms = [...new Set(rows.map((r) => r.room || this.t("none")))].sort(
        (a, b) => a.localeCompare(b),
      );
    area.innerHTML =
      option("", this.t("rooms")) + rooms.map((r) => option(r, r)).join("");
    if (rooms.includes(old)) area.value = old;
    this.list();
  }
  list() {
    if (!this.data) return;
    const filter = this.$("#filter").value,
      room = this.$("#area").value,
      q = this.$(".search input").value.trim().toLowerCase();
    for (const card of this.root.querySelectorAll(".metric"))
      card.setAttribute("aria-pressed", String(card.dataset.filter === filter));
    this.visible = this.data.rows
      .filter((r) => {
        if (room && room !== (r.room || this.t("none"))) return false;
        if (
          (filter === "exposed" && !r.exposed) ||
          (filter === "blocked" && r.exposed) ||
          (filter === "warnings" && !this.warnings(r).length) ||
          (filter === "pending" &&
            r.status !== "pending" &&
            r.status !== "removed")
        )
          return false;
        return [
          r.entity,
          r.id,
          r.room,
          r.name,
          ...r.aliases.map((a) => a.name),
          ...(r.categories || []),
        ]
          .join(" ")
          .toLowerCase()
          .includes(q);
      })
      .sort((a, b) =>
        a.entity.localeCompare(b.entity, this.ha.language, { numeric: true }),
      );
    this.$(".empty").hidden = !!this.visible.length;
    this.$("tbody").innerHTML = this.visible
      .map((r) => {
        const esc = escapeText,
          id = esc(r.id),
          room = esc(r.room || this.t("none")),
          color =
            r.status === "removed"
              ? "warn"
              : !r.exposed
                ? "muted"
                : r.status === "sent"
                  ? "good"
                  : ["failed", "waiting"].includes(r.status)
                    ? "warn"
                    : "";
        const status = r.status === "off" ? "exposed" : r.status;
        const category =
          (r.categories || []).map((c) => c.replaceAll("_", " ")).join(", ") ||
          "—";
        const source = r.source === "UI" ? this.t("manual") : r.source;
        return `<tr data-id="${id}"><td>${r.exposed ? `<input type="checkbox" aria-label="${id}" ${this.selected.has(r.id) ? "checked" : ""}>` : ""}</td>
 <td><div class="device"><span class="badge">${icon(domainIcons[r.id.split(".")[0]] || "devices")}</span><div><b>${esc(r.entity)}</b><small>${id}</small><small class="room">${room}</small></div></div></td>
 <td><strong>${esc(r.name || "—")}</strong><small>${esc(source)}</small>${this.warnings(
   r,
 )
   .map((w) => `<small class="warn">${this.t(w)}</small>`)
   .join("")}</td>
 <td>${room}</td><td>${esc(category)}</td><td><span class="pill ${color}">${this.t(status)}</span><small>${this.t(r.reason)}</small></td>
 <td>${r.exposed ? `<button class="edit" aria-label="${this.t("edit")} ${id}">${icon("pencil-outline")}</button>` : ""}</td></tr>`;
      })
      .join("");
    this.selection();
  }
  selection() {
    const count = this.visible.filter((r) => r.exposed).length;
    const all = this.$("#all");
    all.disabled = !count;
    all.checked = count > 0 && this.selected.size === count;
    all.indeterminate = this.selected.size > 0 && !all.checked;
    this.$(".actions").hidden = !this.selected.size;
    this.$(".actions b").textContent =
      this.selected.size + " " + this.t("chosen");
    for (const tr of this.root.querySelectorAll("tbody tr"))
      tr.classList.toggle("selected", this.selected.has(tr.dataset.id));
  }
  openEditor(rows, bulk) {
    if (!rows.length || this.busy || this.saving) return;
    const dlg = this.$("dialog"),
      r = rows[0],
      t = (k) => this.t(k),
      esc = escapeText;
    dlg.innerHTML = `<form><h2>${t(bulk ? "bulk" : "edit")}</h2>
 ${
   bulk
     ? `<p>${rows.length} ${t("chosen")} · ${t("preview")}</p><ul>${rows.map((v) => `<li>${esc(v.name)} · ${esc(v.id)} · ${esc(v.categories.join(", "))}</li>`).join("")}</ul>`
     : `<p>${esc(r.entity)} · ${esc(r.id)}</p><small>${t("name")} · ${esc(r.name)} · ${esc(r.source)}</small>
 <label>${t("source")}<select id="source">${["keep", "custom", "first"].map((k) => option(k, t(k))).join("")}${r.aliases.map((a, i) => option("a" + i, `${t("alias")} ${i + 1} · ${a.name}${a.default ? " ★" : ""}`)).join("")}${option("auto", t("auto") + (r.yaml_name ? " · " + r.yaml_name : ""))}</select></label>
 <label hidden id="nameLabel">${t("custom")}<input maxlength="128" id="name" value="${esc(r.name)}"></label>`
 }
 <label>${t("category")}<select id="category" ${bulk ? "required" : ""}>${bulk ? option("", "—") : option("keep", t("keep")) + option("", t("auto") + (r.yaml_category ? " · " + r.yaml_category : ""))}${this.data.categories.map((c) => option(c, c)).join("")}</select></label>
 <p class="message" role="alert"></p><footer><button type="button">${t("close")}</button><button type="submit" class="primary">${t("save")}</button></footer></form>`;
    if (!bulk)
      this.$("#source").onchange = (e) => {
        this.$("#nameLabel").hidden = e.target.value !== "custom";
        if (!this.$("#nameLabel").hidden) this.$("#name").select();
      };
    dlg.querySelector("button").onclick = () => dlg.close();
    dlg.oncancel = (e) => {
      if (this.saving) e.preventDefault();
    };
    dlg.querySelector("form").onsubmit = async (e) => {
      e.preventDefault();
      if (this.saving) return;
      const payload = {
        type: "alexa_label_filter/dashboard/update",
        selection: Object.fromEntries(rows.map((v) => [v.id, v.revision])),
      };
      if (!bulk) {
        const mode = this.$("#source").value;
        if (/^a\d+$/.test(mode)) {
          payload.source = "selected";
          payload.index = Number(mode.slice(1));
        } else {
          payload.source = mode;
          if (mode === "custom") payload.name = this.$("#name").value;
        }
      }
      if (this.$("#category").value !== "keep")
        payload.category = this.$("#category").value;
      if (
        !bulk &&
        payload.source === "keep" &&
        payload.category === undefined
      ) {
        dlg.close();
        return;
      }
      this.saving = true;
      for (const button of dlg.querySelectorAll("button"))
        button.disabled = true;
      try {
        await this.ha.callWS(payload);
        dlg.close();
        this.saving = false;
        if (await this.load()) this.message("saved", true);
      } catch (err) {
        dlg.querySelector(".message").textContent = this.t(
          ["changed", "invalid", "bad_name"].includes(err?.code)
            ? err.code
            : "error",
        );
      } finally {
        this.saving = false;
        for (const button of dlg.querySelectorAll("button"))
          button.disabled = false;
      }
    };
    dlg.showModal();
  }
}
if (!customElements.get("alexa-label-filter"))
  customElements.define("alexa-label-filter", AlexaDashboard);
