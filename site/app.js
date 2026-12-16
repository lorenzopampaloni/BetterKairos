"use strict";

const WEEKDAYS = ["dom", "lun", "mar", "mer", "gio", "ven", "sab"];
const DEFAULT_PLACE = "morgagni";
const state = { places: [], place: null, data: null, day: null, from: 0, to: 0, loading: 0 };

const toMin = (hhmm) => { const [h, m] = hhmm.split(":").map(Number); return h * 60 + m; };
const toHHMM = (min) => `${String(Math.floor(min / 60)).padStart(2, "0")}:${String(min % 60).padStart(2, "0")}`;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k === "style") node.style.cssText = v;
    else node.setAttribute(k, v);
  }
  for (const c of children.flat()) {
    if (c !== null && c !== undefined && c !== false) node.append(c);
  }
  return node;
}

// Data (AAAA-MM-GG) e minuti dalla mezzanotte, in ora italiana.
function romeParts(when) {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat("en-CA", {
      timeZone: "Europe/Rome", year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit", hourCycle: "h23",
    }).formatToParts(when).map((p) => [p.type, p.value])
  );
  return { date: `${parts.year}-${parts.month}-${parts.day}`, minutes: Number(parts.hour) * 60 + Number(parts.minute) };
}

const romeNow = () => romeParts(new Date());

const weekday = (iso) => new Date(`${iso}T12:00:00Z`).getUTCDay(); // 0 = domenica

function previousDay(iso) {
  const d = new Date(`${iso}T12:00:00Z`);
  d.setUTCDate(d.getUTCDate() - 1);
  return d.toISOString().slice(0, 10);
}

function dayLabel(iso) {
  return `${WEEKDAYS[weekday(iso)]} ${iso.slice(8, 10)}/${iso.slice(5, 7)}`;
}

// Giorno dell'ultimo aggiornamento che dovrebbe già esserci: lun–sab alle 7,
// con due ore di margine per i ritardi di GitHub.
function expectedUpdateDay(now) {
  let day = now.date;
  if (weekday(day) !== 0 && now.minutes >= 9 * 60) return day;
  do day = previousDay(day); while (weekday(day) === 0);
  return day;
}

// La finestra libera che contiene tutta la fascia scelta, se c'è.
function windowCovering(room, from, to) {
  return room.free.map(([s, e]) => [toMin(s), toMin(e)]).find(([s, e]) => s <= from && e >= to) || null;
}

function defaultRange(isToday) {
  const open = toMin(state.data.open), close = toMin(state.data.close);
  let from = isToday ? Math.floor(romeNow().minutes / 30) * 30 : 9 * 60;
  from = Math.min(Math.max(from, open), close - 60);
  return [from, from + 60];
}

function fillSelects() {
  const open = toMin(state.data.open), close = toMin(state.data.close);
  const from = document.getElementById("from"), to = document.getElementById("to");
  from.replaceChildren(); to.replaceChildren();
  for (let m = open; m < close; m += 30) from.append(el("option", { value: m }, toHHMM(m)));
  for (let m = open + 30; m <= close; m += 30) to.append(el("option", { value: m }, toHHMM(m)));
  from.value = state.from; to.value = state.to;
}

function bar(room, open, close, showNow) {
  const span = close - open;
  const pct = (m) => `${((Math.min(Math.max(m, open), close) - open) / span) * 100}%`;
  const width = (a, b) => `${((Math.min(b, close) - Math.max(a, open)) / span) * 100}%`;
  const label = room.free.length
    ? `Libera ${room.free.map(([s, e]) => `${s}–${e}`).join(", ")}`
    : "Occupata tutto il giorno";
  const node = el("div", { class: "bar", role: "img", "aria-label": label });
  for (const [s, e] of room.free) {
    node.append(el("span", { class: "free", style: `left:${pct(toMin(s))};width:${width(toMin(s), toMin(e))}` }));
  }
  node.append(el("span", { class: "want", style: `left:${pct(state.from)};width:${width(state.from, state.to)}` }));
  if (showNow) {
    const now = romeNow().minutes;
    if (now >= open && now <= close) node.append(el("span", { class: "now", style: `left:${pct(now)}` }));
  }
  return node;
}

function roomRow(room, covering, open, close, showNow) {
  const until = covering
    ? `Libera fino alle ${toHHMM(covering[1])}`
    : room.free.length ? `Libera ${room.free.map(([s, e]) => `${s}–${e}`).join(", ")}` : "Occupata tutto il giorno";
  const list = (pairs) => (pairs.length ? pairs.map(([s, e]) => `${s}–${e}`).join(", ") : "nessuna");
  return el("details", { class: covering ? "room" : "room taken" },
    el("summary", {},
      el("div", { class: "head" },
        el("span", { class: "name" }, room.name),
        el("span", { class: "seats" }, `${room.seats} posti`)),
      el("p", { class: "until" }, until),
      bar(room, open, close, showNow)),
    el("div", { class: "details" },
      el("p", {}, el("b", {}, "Libera:"), " ", list(room.free)),
      el("p", {}, el("b", {}, "Occupata:"), " ", list(room.busy))));
}

function axis(open, close) {
  const node = el("div", { class: "axis", "aria-hidden": "true" });
  for (let m = open; m <= close; m += 120) {
    node.append(el("span", { style: `left:${((m - open) / (close - open)) * 100}%` }, String(m / 60)));
  }
  return node;
}

function render() {
  if (!state.data) return;
  const day = state.data.days.find((d) => d.date === state.day);
  const open = toMin(state.data.open), close = toMin(state.data.close);
  const showNow = state.day === romeNow().date;
  const main = document.getElementById("floors");
  main.replaceChildren();

  for (const floor of day.floors) {
    const section = el("section", { class: "floor" });
    if (!floor.available) {
      section.append(el("h2", {}, floor.name), el("p", { class: "notice" }, "Dati non disponibili per questo piano: Kairos non ha risposto."));
      main.append(section);
      continue;
    }
    const matches = [], others = [];
    for (const room of floor.rooms) {
      const covering = windowCovering(room, state.from, state.to);
      (covering ? matches : others).push({ room, covering });
    }
    matches.sort((a, b) => b.covering[1] - a.covering[1] || a.room.name.localeCompare(b.room.name));

    section.append(el("h2", {}, floor.name, el("small", {}, `${matches.length} ${matches.length === 1 ? "libera" : "libere"} su ${floor.rooms.length}`)));
    section.append(axis(open, close));
    if (!matches.length) section.append(el("p", { class: "notice" }, `Nessuna aula libera dalle ${toHHMM(state.from)} alle ${toHHMM(state.to)}.`));
    for (const { room, covering } of matches) section.append(roomRow(room, covering, open, close, showNow));
    if (others.length) {
      section.append(el("details", { class: "others" },
        el("summary", {}, `Occupate in questa fascia (${others.length})`),
        others.map(({ room }) => roomRow(room, null, open, close, showNow))));
    }
    main.append(section);
  }
}

function selectDay(iso, keepRange = false) {
  state.day = iso;
  if (!keepRange) [state.from, state.to] = defaultRange(iso === romeNow().date);
  for (const b of document.querySelectorAll(".days button")) b.setAttribute("aria-pressed", String(b.dataset.day === iso));
  fillSelects();
  render();
}

function showHeader() {
  const generated = new Date(state.data.generated_at);
  const fmt = new Intl.DateTimeFormat("it-IT", { timeZone: "Europe/Rome", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  document.getElementById("updated").textContent = `Aggiornato il ${fmt.format(generated).replace(",", " alle")}`;
  document.getElementById("stale").hidden = romeParts(generated).date >= expectedUpdateDay(romeNow());
}

// Niente dati per il luogo scelto: via tutto quello del luogo precedente, con un tasto per riprovare.
function showProblem(text) {
  state.data = null;
  document.getElementById("updated").textContent = "";
  document.getElementById("stale").hidden = true;
  document.getElementById("days").replaceChildren();
  for (const id of ["from", "to"]) document.getElementById(id).disabled = true;
  const retry = el("button", { type: "button", class: "retry" }, "Riprova");
  retry.addEventListener("click", () => loadPlace(state.place, true));
  document.getElementById("floors").replaceChildren(el("p", { class: "notice" }, text, " ", retry));
}

// Il luogo da aprire: quello nell'indirizzo, poi l'ultimo scelto, poi il Morgagni.
function choosePlace() {
  const known = new Set(state.places.map((p) => p.slug));
  let saved = null;
  try { saved = localStorage.getItem("place"); } catch { /* memoria del browser non disponibile */ }
  const wanted = [new URLSearchParams(location.search).get("sede"), saved, DEFAULT_PLACE];
  return wanted.find((slug) => slug && known.has(slug)) || state.places[0].slug;
}

function rememberPlace(slug) {
  try { localStorage.setItem("place", slug); } catch { /* pazienza */ }
  const url = new URL(location.href);
  url.searchParams.delete("ref"); // un link condiviso non è una visita da Telegram
  url.searchParams.set("sede", slug);
  history.replaceState(null, "", url);
}

async function loadPlace(slug, keepView) {
  const ticket = ++state.loading;
  state.place = slug;
  document.getElementById("place").value = slug;
  let data;
  try {
    const response = await fetch(`data/${slug}.json`, { cache: "no-cache" });
    if (!response.ok) throw new Error(response.status);
    data = await response.json();
  } catch {
    if (ticket === state.loading) showProblem("Non riesco a caricare i dati. Controlla la connessione e ricarica la pagina.");
    return;
  }
  if (ticket !== state.loading) return; // nel frattempo è stato scelto un altro luogo
  state.data = data;
  for (const id of ["from", "to"]) document.getElementById(id).disabled = false;
  showHeader();
  // I giorni già passati non servono; se sono tutti passati (dati vecchi) li mostro comunque.
  const today = romeNow().date;
  const upcoming = state.data.days.filter((d) => d.date >= today);
  if (upcoming.length) state.data.days = upcoming;
  document.getElementById("days").replaceChildren(...state.data.days.map((d) =>
    el("button", { type: "button", "data-day": d.date, "aria-pressed": "false" }, dayLabel(d.date))));
  const sameDay = keepView && state.data.days.some((d) => d.date === state.day);
  selectDay(sameDay ? state.day : state.data.days[0].date, sameDay);
}

async function start() {
  try {
    const response = await fetch("data/index.json", { cache: "no-cache" });
    if (!response.ok) throw new Error(response.status);
    state.places = (await response.json()).places;
  } catch {
    state.places = [];
  }
  if (!state.places.length) state.places = [{ slug: DEFAULT_PLACE, name: "Centro Didattico Morgagni" }];

  const place = document.getElementById("place");
  place.replaceChildren(...state.places.map((p) => el("option", { value: p.slug }, p.name)));
  place.addEventListener("change", () => { rememberPlace(place.value); loadPlace(place.value, true); });

  const nav = document.getElementById("days");
  nav.addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) selectDay(b.dataset.day); });

  const from = document.getElementById("from"), to = document.getElementById("to");
  from.addEventListener("change", () => {
    state.from = Number(from.value);
    if (state.to <= state.from) state.to = state.from + 30;
    to.value = state.to;
    render();
  });
  to.addEventListener("change", () => {
    state.to = Number(to.value);
    if (state.to <= state.from) state.from = state.to - 30;
    from.value = state.from;
    render();
  });

  await loadPlace(choosePlace(), false);
}

start();
