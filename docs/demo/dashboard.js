import { mountChart } from "./charts.js";
import { selectPerformance, trendSeries } from "./performance.js";

const results = document.querySelector("#dashboard");
const filters = document.querySelector("#filters");
const title = document.querySelector("#page-title");
const description = document.querySelector("#page-description");
const breadcrumb = document.querySelector("#breadcrumb");
const announcement = document.querySelector("#announcement");
const pages = {
  overview: ["Overview", "Customer performance", "See how much the company earned, then trace it to customers, accounts and products."],
  products: ["Products", "Product performance", "See which products traded the most and which contributed the most profit."],
  targets: ["Targets", "Are we meeting our goals?", "Compare the company’s results with its targets."],
  billing: ["Monthly billing", "Monthly billing", "See how fees, rebates and credits changed what the company earned."],
  accounts: ["Accounts", "Account register", "See when accounts opened or closed and which pricing plan they use."],
};
const metricNames = {
  "Net Company PnL": "Company profit",
  "Average Daily Volume": "Average daily trading amount",
  "Active Clients": "Active customers",
  "Managed DPM": "Profit per $1M traded · Managed accounts",
  "Risk Book DPM": "Profit per $1M traded · Risk activity",
  "All-Time Onboarded": "Customers signed up to date",
};
const integer = new Intl.NumberFormat("en-US");
const dollar = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const compactDollar = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", notation: "compact", maximumFractionDigits: 1 });
const monthDate = new Intl.DateTimeFormat("en-US", { year: "numeric", month: "short", timeZone: "UTC" });
const fullDate = new Intl.DateTimeFormat("en-US", { day: "numeric", year: "numeric", month: "short", timeZone: "UTC" });
const escape = (input) => String(input ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
const fmtMonth = (month) => monthDate.format(new Date(`${month}-01T00:00:00Z`));
const fmtDate = (date) => date ? fullDate.format(new Date(`${date}T00:00:00Z`)) : "—";
const money = (cents) => dollar.format(cents / 100);
const compact = (cents) => compactDollar.format(cents / 100);
const volume = (dollars) => compactDollar.format(dollars);
const empty = (label) => `<p class="empty">${escape(label)}</p>`;
const value = (amount, formatted = money(amount)) => `<span class="number ${amount < 0 ? "loss" : ""}">${escape(formatted)}</span>`;
const total = (rows, key) => rows.reduce((sum, row) => sum + row[key], 0);

let data;
let activity;
let state;
let defaultRange;
let accountById;
let customerById;
let periods;
let units;
let sort = { view: "", key: "", direction: -1 };
const expanded = new Set();
let unmount = [];

function readState() {
  const query = new URLSearchParams(location.search);
  const view = query.get("view");
  const end = activity.dates.includes(query.get("end")) ? query.get("end") : defaultRange.end;
  const first = activity.dates.includes(query.get("start")) ? query.get("start") : defaultRange.start;
  const account = accountById.get(query.get("account"));
  return {
    view: Object.hasOwn(pages, view) ? view : "overview",
    start: first > end ? end : first, end,
    month: data.months.includes(query.get("month")) ? query.get("month") : end.slice(0, 7),
    customer: account?.customer ?? (customerById.has(query.get("customer")) ? query.get("customer") : ""),
    account: account?.id ?? "",
    product: data.products.some((p) => p.id === query.get("product")) ? query.get("product") : "",
    unit: units.includes(query.get("unit")) ? query.get("unit") : "",
    matrix: query.get("matrix") === "month" ? "month" : "account",
    period: periods.includes(query.get("period")) ? query.get("period") : periods.at(-1),
    status: ["open", "closed"].includes(query.get("status")) ? query.get("status") : "",
  };
}
function urlFor(next) {
  const query = new URLSearchParams({ view: next.view });
  if (next.start !== defaultRange.start || next.end !== defaultRange.end) {
    query.set("start", next.start);
    query.set("end", next.end);
  }
  if (next.month !== next.end.slice(0, 7) || next.view === "billing") query.set("month", next.month);
  for (const field of ["customer", "account", "unit"]) if (next[field]) query.set(field, next[field]);
  if (next.view === "overview" && next.matrix === "month") query.set("matrix", next.matrix);
  if (next.view === "products" && next.product) query.set("product", next.product);
  if (next.view === "accounts" && next.status) query.set("status", next.status);
  if (next.view === "targets") query.set("period", next.period);
  return "?" + query.toString();
}
function toView(view) {
  return {
    ...state, view,
    account: view === "products" || view === "billing" ? state.account : "",
    product: view === "products" ? state.product : "",
  };
}
function apply(changes, { focus, message } = {}) {
  state = { ...state, ...changes };
  const next = urlFor(state);
  if (next !== location.search) history.pushState(null, "", next);
  render();
  if (focus) document.querySelector(focus)?.focus();
  if (message) announcement.textContent = message;
}
function control(id, label, options, selected) {
  return `<label class="field" for="${id}">${label}<select id="${id}" data-filter="${id}">
    ${options.map(([key, name]) => `<option value="${escape(key)}"${key === selected ? " selected" : ""}>${escape(name)}</option>`).join("")}
  </select></label>`;
}
function dateControl(id, label) {
  return `<label class="field" for="${id}">${label}<input id="${id}" name="${id}" data-filter="${id}" type="date"
    min="${activity.dates[0]}" max="${activity.dates.at(-1)}" value="${state[id]}" required></label>`;
}
function unitLabel(unit) {
  return { NovaTech_Global: "NovaTech Global", NovaTech_APAC: "NovaTech APAC", SkyLink: "SkyLink" }[unit] ?? unit;
}
function renderControls() {
  document.querySelectorAll("[data-view]").forEach((link) => {
    const view = link.dataset.view;
    link.href = urlFor(toView(view));
    if (view === state.view) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  const [label, heading, text] = pages[state.view];
  title.textContent = heading;
  description.textContent = text;
  document.title = heading + " | NovaTech";
  const trails = state.view === "overview" ? ["Company overview"] :
    [`<a href="${escape(urlFor(toView("overview")))}" data-overview>Company overview</a>`, escape(label)];
  if (state.customer && state.view !== "targets") trails.push(escape(customerById.get(state.customer).name));
  if (state.account && state.view !== "targets") trails.push(escape(accountById.get(state.account).name));
  breadcrumb.innerHTML = trails.join(' <span aria-hidden="true">/</span> ');

  const customer = control("customer", "Customer", [["", "All customers"], ...data.customers.map((c) => [c.id, c.name])], state.customer);
  const unit = control("unit", "Business unit", [["", "All units"], ...units.map((u) => [u, unitLabel(u)])], state.unit);
  if (state.view === "targets") {
    filters.innerHTML = control("period", "Target period", periods.map((p) => [p, p]), state.period);
    return;
  }
  if (state.view === "accounts") {
    filters.innerHTML = customer + control("status", "Account status", [["", "All accounts"], ["open", "Open"], ["closed", "Closed"]], state.status);
    return;
  }
  if (state.view === "billing") {
    filters.innerHTML = control("month", "Billing month", [...data.months].reverse().map((m) => [m, fmtMonth(m)]), state.month) + customer + unit;
    return;
  }
  const eligible = data.accounts.filter((a) => (!state.customer || a.customer === state.customer) && (!state.unit || a.unit === state.unit)
    && a.unit !== "SkyLink" && ["Prime", "Core"].includes(a.plan));
  const accounts = state.view === "products" ? control("account", "Account", [["", "All accounts"], ...eligible.map((a) => [a.id, a.name])], state.account) : "";
  filters.innerHTML = dateControl("start", "From") + dateControl("end", "To") + unit + customer + accounts
    + '<button type="button" class="reset" data-reset>Reset filters</button>';
}
function selected(id) {
  const account = accountById.get(id);
  if (state.view === "accounts") return !state.customer || account.customer === state.customer;
  return (!state.customer || account.customer === state.customer) && (!state.account || id === state.account)
    && (!state.unit || account.unit === state.unit);
}
function billingRow(row) {
  const [month, account, before, fee, rebate, credit, after, trading, commission] = row;
  return { month, account, before, fee, rebate, credit, after, trading, commission, adjustment: fee - rebate - credit };
}
function billsFor(month) {
  return data.bills.filter(([m, id]) => month === m && selected(id)).map(billingRow);
}
function customersFor(rows) {
  const groups = new Map();
  for (const row of rows) {
    const customer = accountById.get(row.account).customer;
    const record = groups.get(customer) ?? {
      id: customer, name: customerById.get(customer).name, before: 0, fee: 0, rebate: 0, credit: 0, after: 0,
    };
    for (const key of ["before", "fee", "rebate", "credit", "after"]) record[key] += row[key];
    groups.set(customer, record);
  }
  return [...groups.values()];
}
function panel(heading, note, body) {
  return `<section class="panel"><header class="panel-head"><h2>${escape(heading)}</h2>
    ${note ? `<p>${escape(note)}</p>` : ""}</header>${body}</section>`;
}
function kpis(list) {
  return `<div class="kpis">${list.map(([label, display, note, extra]) =>
    `<article class="kpi ${extra ?? ""}"><p class="kpi-label">${escape(label)}</p><p class="kpi-value">${display}</p><p class="kpi-note">${escape(note)}</p></article>`
  ).join("")}</div>`;
}
function sorted(rows, id, defaultKey) {
  const { key, direction } = sort.view === id ? sort : { key: defaultKey, direction: -1 };
  const output = [...rows];
  if (key) output.sort((a, b) => direction * (typeof a[key] === "number" ? a[key] - b[key] : String(a[key]).localeCompare(String(b[key]))));
  return { output, key, direction };
}
function headings(columns, id, key, direction) {
  return columns.map(([field, label, , numeric]) => {
    const order = field === key && key ? ` aria-sort="${direction === 1 ? "ascending" : "descending"}"` : "";
    const head = id && field ? `<button class="table-heading" type="button" data-sort="${field}" data-table="${id}" title="Sort by ${escape(label)}">${escape(label)}${field === key ? (direction === 1 ? " ▴" : " ▾") : ""}</button>` : escape(label);
    return `<th scope="col"${numeric ? ' class="num"' : ""}${order}>${head}</th>`;
  }).join("");
}
function dataTable(rows, columns, label, { defaultKey = "", id = "" } = {}) {
  if (!rows.length) return empty("No records match these filters.");
  const { output, key, direction } = sorted(rows, id, defaultKey);
  return `<div class="table-scroll" role="region" aria-label="${escape(label)}" tabindex="0"><table aria-label="${escape(label)}">
    <thead><tr>${headings(columns, id, key, direction)}</tr></thead><tbody>${output.map((row) => `<tr>${columns.map(([field, , cell, numeric]) =>
      `<td${numeric ? ' class="num"' : ""}>${cell ? cell(row[field], row) : escape(row[field])}</td>`
    ).join("")}</tr>`).join("")}</tbody></table></div>`;
}
const moneyColumn = (key, label) => [key, label, (amount) => value(amount), true];
const volumeColumn = () => ["volume", "Trading volume", (amount) => value(amount, volume(amount)), true];
const equityValue = (row, formatter = money) => row.hasEquity ? value(row.equity, formatter(row.equity)) : "—";

function dataRange() {
  return `${fmtDate(state.start)} to ${fmtDate(state.end)}`;
}
function chartMarkup(id, label) {
  return `<figure class="chart-wrap"><canvas id="${id}" tabindex="0" aria-label="${escape(label)}. Use left and right arrow keys to explore points." aria-describedby="${id}-value"></canvas><figcaption id="${id}-value"></figcaption></figure>`;
}
function modeSwitch() {
  return `<div class="segment" role="group" aria-label="Group performance">
    <button type="button" data-matrix="account" aria-pressed="${state.matrix === "account"}">By account</button>
    <button type="button" data-matrix="month" aria-pressed="${state.matrix === "month"}">By month</button></div>`;
}
function performanceMatrix(performance) {
  const mode = state.matrix;
  const period = mode === "month";
  const id = period ? "monthly-performance" : "customer-performance";
  const rows = period && performance.customers.length ? performance.months : performance.customers;
  const showBilling = period && state.customer;
  const columns = [[period ? "date" : "name", period ? "Month" : "Customer or account"], moneyColumn("profit", "Company profit"),
    volumeColumn(), ["equity", "Closing balance", null, true], moneyColumn("deposits", "Money in"), moneyColumn("withdrawals", "Money out"), ["", "Products"]];
  if (showBilling) columns.push(["", "Monthly billing"]);
  const { output, key, direction } = sorted(rows, id, period ? "date" : "profit");
  const cells = (row) => `<td class="num">${value(row.profit)}</td><td class="num">${value(row.volume, volume(row.volume))}</td>
    <td class="num">${equityValue(row, compact)}</td><td class="num">${value(row.deposits)}</td><td class="num">${value(row.withdrawals)}</td>`;
  const productLink = (next, label) => `<a class="table-button" data-drilldown="products" href="${escape(urlFor({ ...state, view: "products", product: "", ...next }))}">${escape(label)}</a>`;
  const billingLink = (month) => {
    if (!data.months.includes(month)) return "—";
    const href = urlFor({ ...toView("billing"), month, account: "" });
    return `<a class="table-button" data-drilldown="billing" href="${escape(href)}" aria-label="View billing for ${fmtMonth(month)}">View billing</a>`;
  };
  const body = period ? output.map((row) => `<tr><th class="row-label" scope="row">${fmtMonth(row.date)}</th>${cells(row)}
    <td>${productLink({ start: row.first, end: row.last, month: row.date }, "View products")}</td>
    ${showBilling ? `<td>${billingLink(row.date)}</td>` : ""}</tr>`).join("") :
    output.map((row) => {
      const open = expanded.has(row.id);
      const members = open ? row.accounts.map((account) => `<tr class="account-row"><th scope="row">${escape(account.name)}
        <small>${escape(unitLabel(account.unit))}</small></th>${cells(account)}
        <td>${productLink({ customer: row.id, account: account.id }, "View products")}</td></tr>`).join("") : "";
      return `<tr class="matrix-row ${open ? "open" : ""}"><th class="row-label" scope="row">
        <button type="button" class="disclosure" data-expand="${row.id}" aria-expanded="${open}"><span aria-hidden="true">${open ? "−" : "+"}</span>${escape(row.name)}</button></th>
        ${cells(row)}<td>${productLink({ customer: row.id, account: "" }, "View products")}</td></tr>${members}`;
    }).join("");
  const table = body ? `<div class="table-scroll" role="region" aria-label="Customer performance table" tabindex="0">
    <table class="matrix" aria-label="${period ? "Performance by month" : "Performance by customer and account"}">
    <thead><tr>${headings(columns, id, key, direction)}</tr></thead><tbody>${body}</tbody>
    <tfoot><tr><th scope="row">Total</th>${cells(performance.summary)}<td></td>${showBilling ? "<td></td>" : ""}</tr></tfoot></table></div>` :
    empty("No customer activity matches these filters.");
  const note = period
    ? `Performance covers the selected days. Closing balance is for the last selected day in each month. ${showBilling ? "Billing covers the full calendar month." : "Select a customer to open monthly billing."}`
    : "Expand a customer to see its accounts, then open the products behind the result.";
  return `<section class="panel"><header class="panel-head split-head"><div><h2>${period ? "Performance by month" : "Performance by customer"}</h2>
    <p>${note}</p></div>${modeSwitch()}</header>${table}</section>`;
}
function overviewPage(performance) {
  const { summary: s, active } = performance;
  const sumCards = kpis([
    ["Net Company PnL", value(s.profit), "Company profit before monthly billing adjustments", "emphasis"],
    ["Trading volume", value(s.volume, volume(s.volume)), "Total amount traded"],
    ["Closing balance", equityValue(s, compact), `Money in accounts on ${fmtDate(state.end)}`],
    ["Active customers", integer.format(active), "Funded accounts with recent activity"],
  ]);
  const flow = `<dl class="cash"><div><dt>Money in</dt><dd>${value(s.deposits, compact(s.deposits))}</dd></div>
    <div><dt>Money out</dt><dd>${value(s.withdrawals, compact(s.withdrawals))}</dd></div>
    <div><dt>Net deposits</dt><dd>${value(s.deposits - s.withdrawals, compact(s.deposits - s.withdrawals))}</dd></div></dl>`;
  const byMonth = performance.daily.length > 100;
  const visuals = `<div class="visuals">
    ${panel("Cumulative company profit", "Running total from the start of the selected period.", chartMarkup("profit-trend", "Cumulative company profit"))}
    ${panel(byMonth ? "Monthly trading volume" : "Daily trading volume", byMonth ? "Trading activity grouped by month." : "Trading activity for each selected day.", chartMarkup("volume-trend", "Trading volume"))}
  </div>`;
  return sumCards + flow + (performance.customers.length ? visuals : panel("Profit and trading trends", "", empty("No customer activity matches these filters."))) + performanceMatrix(performance);
}
function ranks(rows, field) {
  if (!rows.length) return empty("No products traded in this selection.");
  const share = field === "volume";
  const sum = total(rows, "volume");
  const max = share ? sum : Math.max(0, ...rows.map((r) => r.profit));
  const min = share ? 0 : Math.min(0, ...rows.map((r) => r.profit));
  const span = max - min || 1;
  const pos = (amount) => 100 * (amount - min) / span;
  const ordered = [...rows].sort((a, b) => b[field] - a[field]);
  return `<ul class="rank-list">${ordered.map((row) => {
    const amount = row[field];
    const word = share ? `${sum ? (100 * amount / sum).toFixed(1) : "0.0"}%` : compact(amount);
    const hint = share ? volume(amount) + " traded" : money(amount) + " company profit";
    const styled = share ? `width:${pos(amount)}%` : `left:${Math.min(pos(0), pos(amount))}%;width:${Math.abs(pos(amount) - pos(0))}%`;
    return `<li><button type="button" class="rank-button" data-product="${row.id}" data-ranking="${field}" aria-pressed="${state.product === row.id}"
      aria-label="${escape(row.name + " · " + hint)}" title="${escape(hint)}"><span class="rank-name">${escape(row.name)}</span>
      <span class="rank-track ${share ? "" : "signed"}" aria-hidden="true">${share ? "" : `<i class="rank-axis" style="left:${pos(0)}%"></i>`}
      <i class="rank-fill ${share ? "share" : amount < 0 ? "negative" : ""}" style="${styled}"></i></span><span class="rank-amount">${word}</span></button></li>`;
  }).join("")}</ul>`;
}
function productsPage(performance) {
  const rows = performance.products;
  const list = state.product ? rows.filter((row) => row.id === state.product) : rows;
  const columns = [["name", "Product"], ["category", "Category"], volumeColumn(), moneyColumn("profit", "Company profit"),
    moneyColumn("commission", "Commission"), moneyColumn("cost", "Service cost")];
  const clear = state.product ? ' <button class="reset" type="button" data-product="" data-ranking="clear">Show all products</button>' : "";
  const detail = `<section class="panel"><header class="panel-head split-head"><div><h2>Product details</h2><p>${escape(dataRange())}</p></div>${clear}</header>
    ${dataTable(list, columns, "Product details", { defaultKey: "profit", id: "products" })}</section>`;
  return kpis([
    ["Company profit", value(performance.summary.profit), "From the selected accounts", "emphasis"],
    ["Trading volume", value(performance.summary.volume, volume(performance.summary.volume)), "Total amount traded"],
    ["Products traded", integer.format(rows.length), "Products with trades in the period"],
  ]) + `<div class="visuals">
    ${panel("Share of trading volume", "Each product’s share of the selected trading volume.", ranks(rows, "volume"))}
    ${panel("Products ranked by profit", "Select a product to see its details below.", ranks(rows, "profit"))}
  </div>` + detail;
}

function billingPage() {
  const bills = billsFor(state.month);
  const rows = customersFor(bills);
  const display = (key) => bills.length ? value(total(bills, key)) : "—";
  const table = dataTable(rows.map((row) => ({ ...row, credits: row.rebate + row.credit })), [
    ["name", "Customer", (name, row) => `<button type="button" class="table-button" data-billing-customer="${row.id}">${escape(name)}</button>`],
    moneyColumn("before", "Before adjustments"), moneyColumn("fee", "Extra fees"),
    moneyColumn("credits", "Rebates and credits"), moneyColumn("after", "Final profit"),
  ], "Monthly profit by customer", { defaultKey: "after", id: "bills" });
  const customerColumns = [
    moneyColumn("before", "Operating profit"), moneyColumn("fee", "Extra fees"),
    moneyColumn("rebate", "Trading rebates"), moneyColumn("credit", "Partner credits"),
    moneyColumn("after", "Final profit"),
  ];
  const exceptions = data.exceptions.filter(([month, id]) => month === state.month && selected(id));
  let detail = "";
  if (state.customer) {
    const customer = customerById.get(state.customer);
    const accounts = bills.map((row) => ({ ...row, name: accountById.get(row.account).name }));
    const breakdown = dataTable(rows, customerColumns, `${customer.name} billing totals`);
    const accountDetail = bills.length ? `<details><summary class="panel-head">Account details</summary>
      ${dataTable(accounts, [["name", "Account"], ...customerColumns], `${customer.name} account breakdown`, { defaultKey: "name", id: "account-bills" })}</details>` : "";
    detail = `<section class="panel detail" id="customer-detail" tabindex="-1"><header class="panel-head"><div>
      <h2>${escape(customer.name)} billing breakdown</h2><p>${fmtMonth(state.month)} · Full calendar month. Fees increase profit. Rebates and credits reduce it.</p></div>
      <button type="button" class="subtle" data-clear>Show all customers</button></header>${breakdown}${accountDetail}</section>`;
  }
  const exceptionsPanel = exceptions.length ? panel("Special billing terms", "", dataTable(exceptions.map(([, id, type, floor]) => ({
    name: accountById.get(id).name, type, floor,
  })), [["name", "Account"], ["type", "Exception"], moneyColumn("floor", "Replacement threshold")], "Special billing terms")) : "";
  return `${billingExample()}${kpis([
    ["Operating profit", display("before"), "Before monthly adjustments"],
    ["Extra fees", display("fee"), "Added where commissions fell short"],
    ["Rebates and credits", bills.length ? money(total(bills, "rebate") + total(bills, "credit")) : "—", "Subtracted from profit"],
    ["Final profit", display("after"), "After all adjustments", "emphasis"],
  ])}<div class="page-stack">${detail || panel("Bills by customer", `${fmtMonth(state.month)} · Select a customer to see its billing breakdown.`, table)}
    ${exceptionsPanel}</div>`;
}

function targetsPage() {
  const rows = data.scores.filter((r) => r.period === state.period).map((r) => ({ ...r, name: metricNames[r.metric] ?? r.metric }));
  const format = (amount, row) => amount === null ? "—" :
    row.metric === "Active Clients" || row.metric === "All-Time Onboarded" ? integer.format(amount) : dollar.format(amount);
  const status = (row) => {
    if (row.target === null || row.target === 0 || row.actual === null) return "Tracked only";
    const ratio = row.actual / row.target;
    if (ratio >= 1) return "Reached";
    if (ratio >= .75) return "On track";
    return ratio >= .5 ? "Needs attention" : "Behind";
  };
  const progress = (row) => {
    if (row.target === null || row.target === 0 || row.actual === null) return "—";
    const percent = Math.round(100 * row.actual / row.target);
    return `<div class="progress"><span>${percent}% of target</span><progress max="100" value="${Math.min(100, Math.max(0, percent))}" aria-label="${escape(row.name)} progress"></progress></div>`;
  };
  const columns = [
    ["name", "What we measure"], ["actual", "Actual result", format, true], ["target", "Target", format, true],
    ["", "Progress", (_, row) => progress(row)], ["", "Status", (_, row) => `<span class="tag ${status(row) === "Behind" || status(row) === "Needs attention" ? "caution" : ""}">${status(row)}</span>`],
  ];
  const note = rows.length ? `${fmtDate(rows[0].start)} to ${fmtDate(rows[0].end)} · Company-wide targets.` : "";
  return panel("Target scorecard", note, dataTable(rows, columns, "Performance targets"));
}

function accountsPage() {
  const rows = data.accounts.filter((a) => selected(a.id)).map((a) => ({
    ...a, customerName: customerById.get(a.customer).name,
    status: a.closed && a.closed <= data.asOf ? "Closed" : a.opened <= data.asOf ? "Open" : "Scheduled",
  })).filter((a) => !state.status || a.status.toLowerCase() === state.status);
  return panel("Account register", `Status as of ${fmtDate(data.asOf)} · Prime and Core are NovaTech pricing plans.`, dataTable(rows, [
    ["customerName", "Customer"], ["name", "Account"], ["plan", "Pricing plan"],
    ["opened", "Opened", fmtDate], ["closed", "Closed", fmtDate],
    ["status", "Status", (status) => `<span class="tag ${status === "Closed" ? "neutral" : ""}">${status}</span>`],
  ], "Account opening and closing dates", { id: "accounts" }));
}

function billingExample() {
  const inExample = state.month === "2026-05" && state.customer === "CL-015" && !state.account && !state.unit;
  if (inExample) return "";
  const rows = data.bills.filter(([month, id]) => month === "2026-05" && accountById.get(id).customer === "CL-015").map(billingRow);
  return `<aside class="story"><div><h2>Example · Customer 15</h2><p>In May 2026, two accounts earned <strong>${money(total(rows, "before"))}</strong>.
    A <strong>${money(total(rows, "rebate") + total(rows, "credit"))}</strong> credit left the company with <strong>${money(total(rows, "after"))}</strong>.</p></div>
    <button type="button" class="primary" data-example>Explore Customer 15</button></aside>`;
}

function render() {
  unmount.forEach((dispose) => dispose());
  unmount = [];
  renderControls();
  const usesDates = state.view === "overview" || state.view === "products";
  const performance = usesDates ? selectPerformance(data, activity, state) : null;
  const view = { overview: overviewPage, products: productsPage, billing: billingPage, targets: targetsPage, accounts: accountsPage };
  results.innerHTML = view[state.view](performance);
  if (state.view === "overview" && performance.customers.length) {
    const grouped = performance.daily.length > 100;
    unmount = [
      mountChart(document.querySelector("#profit-trend"), trendSeries(performance, "profit", true),
        { mode: "line", label: "Cumulative profit", exact: money, compact, grouped }),
      mountChart(document.querySelector("#volume-trend"), trendSeries(performance, "volume"),
        { mode: "bar", label: "Trading volume", exact: (n) => dollar.format(n), compact: volume, grouped }),
    ];
  }
  results.setAttribute("aria-busy", "false");
}
function isRegularClick(event) {
  return !event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey && event.button === 0;
}
document.querySelector(".navigation").addEventListener("click", (event) => {
  const link = event.target.closest("[data-view]");
  if (!link || !data || !isRegularClick(event)) return;
  event.preventDefault();
  apply(toView(link.dataset.view), { message: `${pages[link.dataset.view][0]} loaded` });
});
breadcrumb.addEventListener("click", (event) => {
  if (!event.target.closest("[data-overview]") || !isRegularClick(event)) return;
  event.preventDefault();
  apply(toView("overview"));
});
filters.addEventListener("submit", (event) => event.preventDefault());
filters.addEventListener("click", (event) => {
  if (!event.target.closest("[data-reset]")) return;
  apply({ ...defaultRange, month: defaultRange.end.slice(0, 7), customer: "", account: "", unit: "", product: "" },
    { focus: "[data-reset]", message: "Filters reset" });
});
filters.addEventListener("change", (event) => {
  const input = event.target.closest("[data-filter]");
  if (!input) return;
  const field = input.dataset.filter;
  const next = { [field]: input.value };
  if (field === "start" || field === "end") {
    if (!activity.dates.includes(input.value)) {
      input.value = state[field];
      announcement.textContent = "Select a date within the sample period.";
      return;
    }
    if (field === "start" && next.start > state.end) next.end = next.start;
    if (field === "end" && next.end < state.start) next.start = next.end;
    next.month = (next.end ?? state.end).slice(0, 7);
  }
  if (field === "customer" || field === "unit") Object.assign(next, { account: "", product: "" });
  if (field === "account") {
    next.product = "";
    if (input.value) next.customer = accountById.get(input.value).customer;
  }
  apply(next, { focus: "#" + input.id, message: "Filters updated" });
});
results.addEventListener("click", (event) => {
  const link = event.target.closest("[data-drilldown]");
  if (link && isRegularClick(event)) {
    event.preventDefault();
    history.pushState(null, "", link.href);
    state = readState();
    render();
    const destination = link.dataset.drilldown === "billing" ? document.querySelector("#customer-detail") : title;
    destination.tabIndex = -1;
    destination.focus();
    return;
  }
  const button = event.target.closest("button");
  if (!button) return;
  const { expand, matrix, billingCustomer, product, ranking, sort: key, table } = button.dataset;
  if (expand) {
    if (expanded.has(expand)) expanded.delete(expand);
    else expanded.add(expand);
    render();
    results.querySelector(`[data-expand="${expand}"]`)?.focus();
  } else if (matrix) {
    apply({ matrix }, { focus: `[data-matrix="${matrix}"]`, message: "Table grouping updated" });
  } else if (billingCustomer) {
    apply({ customer: billingCustomer, account: "" }, { focus: "#customer-detail" });
  } else if (button.hasAttribute("data-example")) {
    apply({ view: "billing", month: "2026-05", customer: "CL-015", account: "", unit: "" }, { focus: "#customer-detail" });
  } else if (button.hasAttribute("data-clear")) {
    apply({ customer: "", account: "" }, { focus: "#customer", message: "Showing all customers" });
  } else if (product !== undefined) {
    apply({ product: state.product === product ? "" : product },
      { focus: product ? `[data-ranking="${ranking}"][data-product="${product}"]` : "#account", message: "Product details updated" });
  } else if (key) {
    sort = { view: table, key, direction: button.closest("th").getAttribute("aria-sort") === "descending" ? 1 : -1 };
    render();
    const heading = results.querySelector(`[data-table="${table}"][data-sort="${key}"]`);
    const disclosure = heading?.closest("details");
    if (disclosure) disclosure.open = true;
    heading?.focus();
  }
});
window.addEventListener("popstate", () => {
  if (!data) return;
  state = readState();
  render();
});

async function readJSON(file) {
  const response = await fetch(new URL(file, import.meta.url));
  if (!response.ok) throw new Error(`Could not load ${file}: ${response.status}`);
  return response.json();
}
try {
  [data, activity] = await Promise.all([readJSON("./data.json"), readJSON("./activity.json")]);
  accountById = new Map(data.accounts.map((row) => [row.id, row]));
  customerById = new Map(data.customers.map((row) => [row.id, row]));
  periods = [...new Set(data.scores.map((row) => row.period))];
  units = [...new Set(data.accounts.filter((a) => a.unit !== "SkyLink" && ["Prime", "Core"].includes(a.plan)).map((row) => row.unit))];
  defaultRange = { start: data.months.at(-3) + "-01", end: data.asOf };
  state = readState();
  render();
} catch (error) {
  console.error(error);
  results.setAttribute("aria-busy", "false");
  results.innerHTML = empty("Sample data could not be loaded. Reload this page to try again.");
}
