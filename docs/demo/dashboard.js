const overview = document.querySelector("#dashboard");
const filters = document.querySelector("#filters");
const intro = document.querySelector("#page-title");
const description = document.querySelector("#page-description");
const breadcrumb = document.querySelector("#breadcrumb");
const announcement = document.querySelector("#announcement");
const pages = {
  overview: ["Overview", "Which customers make money?", "See what customers earned for NovaTech before and after monthly fees and credits."],
  products: ["Products", "What did each product earn?", "Compare trading amounts and company profit across products."],
  targets: ["Targets", "Did we reach our goals?", "Compare the company’s results with its targets over each reporting period."],
  billing: ["Monthly billing", "What changed at month-end?", "Follow the money from operating profit through fees, rebates and credits."],
  accounts: ["Accounts", "Which accounts are open?", "See when each account opened or closed and which pricing plan it uses."],
};
const metricNames = {
  "Net Company PnL": "Operating profit",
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
const monthShort = new Intl.DateTimeFormat("en-US", { month: "short", timeZone: "UTC" });
const fullDate = new Intl.DateTimeFormat("en-US", { day: "numeric", year: "numeric", month: "short", timeZone: "UTC" });
const escape = (input) => String(input ?? "").replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
const fmtMonth = (month) => monthDate.format(new Date(`${month}-01T00:00:00Z`));
const fmtDate = (date) => date ? fullDate.format(new Date(`${date}T00:00:00Z`)) : "—";
const money = (cents) => dollar.format(cents / 100);
const compact = (cents) => compactDollar.format(cents / 100);
const empty = (label) => `<p class="empty">${escape(label)}</p>`;
const value = (amount, formatted = money(amount)) => `<span class="number ${amount < 0 ? "loss" : ""}">${escape(formatted)}</span>`;

let data;
let state;
let accountById;
let customerById;
let productById;
let periods;
let sort = { view: "", key: "", direction: -1 };

function readState() {
  const query = new URLSearchParams(location.search);
  const view = query.get("view");
  return {
    view: Object.hasOwn(pages, view) ? view : "overview",
    month: data.months.includes(query.get("month")) ? query.get("month") : "2026-05",
    customer: customerById.has(query.get("customer")) ? query.get("customer") : "",
    period: periods.includes(query.get("period")) ? query.get("period") : periods.at(-1),
    status: ["open", "closed"].includes(query.get("status")) ? query.get("status") : "",
  };
}

function urlFor(next) {
  const search = new URLSearchParams({ view: next.view, month: next.month });
  if (next.customer) search.set("customer", next.customer);
  if (next.view === "accounts" && next.status) search.set("status", next.status);
  if (next.view === "targets") search.set("period", next.period);
  return "?" + search.toString();
}

function apply(changes, { focus, announcementText } = {}) {
  state = { ...state, ...changes };
  history.pushState(null, "", urlFor(state));
  render();
  if (focus) document.querySelector(focus)?.focus();
  if (announcementText) announcement.textContent = announcementText;
}

function control(id, title, options, selected) {
  return `<label class="field" for="${id}">${title}<select id="${id}" data-filter="${id}">
    ${options.map(([key, label]) => `<option value="${escape(key)}"${key === selected ? " selected" : ""}>${escape(label)}</option>`).join("")}
  </select></label>`;
}

function renderControls() {
  document.querySelectorAll("[data-view]").forEach((link) => {
    const view = link.dataset.view;
    link.href = urlFor({ ...state, view });
    if (view === state.view) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });

  const [label, heading, subheading] = pages[state.view];
  breadcrumb.innerHTML = `Dashboard <span>/</span> ${escape(label)}`;
  intro.textContent = heading;
  description.textContent = subheading;

  if (state.view === "targets") {
    filters.innerHTML = control("period", "Target period", periods.map((p) => [p, p]), state.period);
    return;
  }
  const customers = [["", "All customers"], ...data.customers.map((c) => [c.id, c.name])];
  const customer = control("customer", "Customer", customers, state.customer);
  if (state.view === "accounts") {
    filters.innerHTML = customer + control("status", "Account status", [["", "All accounts"], ["open", "Open"], ["closed", "Closed"]], state.status);
    return;
  }
  const months = [...data.months].reverse().map((m) => [m, fmtMonth(m)]);
  filters.innerHTML = control("month", "Month", months, state.month) + customer;
}

function selected(id) {
  return !state.customer || accountById.get(id)?.customer === state.customer;
}

function billingRow(row) {
  const [month, account, before, fee, rebate, credit, after, trading, commission] = row;
  return { month, account, before, fee, rebate, credit, after, trading, commission, adjustment: fee - rebate - credit };
}
function billsFor(month) {
  return data.bills.filter(([m, id]) => month === m && selected(id)).map(billingRow);
}
const total = (rows, key) => rows.reduce((sum, row) => sum + row[key], 0);

function customersFor(rows) {
  const groups = new Map();
  for (const row of rows) {
    const customer = accountById.get(row.account).customer;
    const record = groups.get(customer) ?? {
      id: customer, name: customerById.get(customer).name, before: 0, fee: 0, rebate: 0, credit: 0, after: 0,
      adjustment: 0, count: 0,
    };
    for (const key of ["before", "fee", "rebate", "credit", "after", "adjustment"]) record[key] += row[key];
    record.count += 1;
    groups.set(customer, record);
  }
  return [...groups.values()];
}

function panel(title, note, body, extra = "") {
  return `<section class="panel ${extra}"><header class="panel-head"><div><h2>${escape(title)}</h2>
    ${note ? `<p>${escape(note)}</p>` : ""}</div></header>${body}</section>`;
}
function kpis(list) {
  return `<div class="kpis">${list.map(([label, display, note, extra]) =>
    `<article class="kpi ${extra ?? ""}"><p class="kpi-label">${label}</p><p class="kpi-value">${display}</p><p class="kpi-note">${escape(note)}</p></article>`
  ).join("")}</div>`;
}

function dataTable(rows, columns, label, { defaultKey = "", id = "" } = {}) {
  if (!rows.length) return empty("No records match these filters.");
  let key = defaultKey;
  let direction = -1;
  if (sort.view === id) ({ key, direction } = sort);
  const ordered = [...rows];
  if (key) ordered.sort((a, b) => {
    const x = a[key];
    const y = b[key];
    return direction * (typeof x === "number" ? x - y : String(x).localeCompare(String(y)));
  });
  return `<div class="table-scroll" role="region" aria-label="${escape(label)}" tabindex="0"><table aria-label="${escape(label)}">
    <thead><tr>${columns.map(([field, title, render, number]) => {
      const ordering = field === key ? ` aria-sort="${direction === 1 ? "ascending" : "descending"}"` : "";
      const content = id && field ? `<button class="table-heading" type="button" data-sort="${field}" data-table="${id}" title="Sort by ${escape(title)}">${escape(title)}${field === key ? (direction === 1 ? " ▴" : " ▾") : ""}</button>` : escape(title);
      return `<th scope="col"${number ? ' class="num"' : ""}${ordering}>${content}</th>`;
    }).join("")}</tr></thead><tbody>${ordered.map((row) => `<tr>${columns.map(([field, title, render, number]) =>
      `<td${number ? ' class="num"' : ""}>${render ? render(row[field], row) : escape(row[field])}</td>`
    ).join("")}</tr>`).join("")}</tbody></table></div>`;
}
const moneyColumn = (key, title) => [key, title, (amount) => value(amount), true];

function historyChart() {
  const through = data.months.indexOf(state.month);
  const months = data.months.slice(Math.max(0, through - 5), Math.max(6, through + 1));
  const series = months.map((month) => {
    const rows = billsFor(month);
    return { month, before: total(rows, "before"), after: total(rows, "after"), exists: rows.length > 0 };
  });
  if (!series.some(({ exists }) => exists)) return empty("No billed activity to chart for this selection.");
  const max = Math.max(100, ...series.flatMap((r) => [r.before, r.after]));
  const min = Math.min(0, ...series.flatMap((r) => [r.before, r.after]));
  const numberAt = (amount) => 100 * (max - amount) / (max - min);
  const ticks = [...new Set([max, (max + min) / 2, min, 0])].sort((a, b) => b - a);
  const displayBar = (amount, extra) => `<span class="bar ${extra}" style="top:${Math.min(numberAt(0), numberAt(amount))}%;height:${100 * Math.abs(amount) / (max - min)}%"></span>`;
  return `<div class="chart"><ul class="legend"><li><i class="swatch"></i>Before adjustments</li><li><i class="swatch after"></i>After adjustments</li></ul>
    <div class="chart-body"><div class="axis" aria-hidden="true">${ticks.map((amount) =>
      `<span style="top:${numberAt(amount)}%">${compact(amount)}</span>`).join("")}</div><div class="bars">
      ${ticks.map((amount) => `<span class="gridline ${amount === 0 ? "zero" : ""}" style="top:${numberAt(amount) * 1.43}px" aria-hidden="true"></span>`).join("")}
      ${series.map((row) => {
        const label = row.exists
          ? `${fmtMonth(row.month)} · before ${money(row.before)}, after ${money(row.after)}`
          : `${fmtMonth(row.month)} · no billed activity`;
        return `<button type="button" class="bar-column ${row.month === state.month ? "selected" : ""}" data-month="${row.month}"
          aria-pressed="${row.month === state.month}" aria-label="${escape(label)}" title="${escape(label)}">
          <span class="plot" aria-hidden="true">${displayBar(row.before, "")}${displayBar(row.after, "after")}</span>
          <span class="month-label" aria-hidden="true">${monthShort.format(new Date(row.month + "-01T00:00:00Z"))}</span>
        </button>`;
      }).join("")}</div></div></div>`;
}

function customerExample() {
  const example = data.bills.filter(([month, id]) => month === "2026-05" && accountById.get(id).customer === "CL-015").map(billingRow);
  const before = total(example, "before");
  const after = total(example, "after");
  return `<aside class="story" aria-labelledby="example-title">
    <p class="story-context">Customer 15 · May 2026</p>
    <h2 id="example-title">How a profit turned into a loss</h2>
    <p>Two accounts earned money during the month. A credit on the bill changed the result.</p>
    <dl><div><dt>Before adjustments</dt><dd>${money(before)}</dd></div>
        <div><dt>Credit on the bill</dt><dd>${money(total(example, "adjustment"))}</dd></div>
        <div><dt>Final profit</dt><dd>${money(after)}</dd></div></dl>
    <button class="primary" type="button" data-example>Explore Customer 15</button>
  </aside>`;
}

function overviewPage() {
  const bills = billsFor(state.month);
  const accounts = data.snapshots.filter(([month, id]) => month === state.month && selected(id));
  const active = new Set(accounts.filter((row) => row[3]).map((row) => accountById.get(row[1]).customer)).size;
  const balance = accounts.reduce((sum, row) => sum + row[2], 0);
  const profit = (key) => bills.length ? value(total(bills, key)) : "—";
  const rows = customersFor(bills);
  const table = dataTable(rows, [
    ["name", "Customer", (name, row) => `<button type="button" class="table-button" data-customer="${row.id}">${escape(name)}</button>`],
    ["count", "Accounts", null, true], moneyColumn("before", "Operating profit"),
    moneyColumn("adjustment", "Monthly changes"), moneyColumn("after", "Final profit"),
  ], "Customer profits", { defaultKey: "after", id: "customers" });
  return `${kpis([
    ["Operating profit", profit("before"), "Before monthly fees and credits"],
    ["Final profit", profit("after"), "After monthly fees and credits", "emphasis"],
    ["Active customers", integer.format(active), "Funded accounts with recent activity"],
    ["Closing balance", accounts.length ? value(balance, compact(balance)) : "—", "Money in accounts at month-end"],
  ])}<div class="overview-grid">
  ${panel("How profit changed over time", "Select a month in the chart to see its results.", historyChart())}${customerExample()}
  </div>${panel("Profit by customer", `${fmtMonth(state.month)} · Select a customer to see its accounts.`, table)}`;
}

function productsPage() {
  const products = new Map();
  for (const [month, account, product, profit, trading, commission, spread, cost] of data.trades) {
    if (month !== state.month || !selected(account)) continue;
    const match = productById.get(product);
    const row = products.get(product) ?? { ...match, trading: 0, commission: 0, spread: 0, cost: 0, profit: 0 };
    row.trading += trading;
    row.commission += commission;
    row.spread += spread;
    row.cost += cost;
    row.profit += profit;
    products.set(product, row);
  }
  const rows = [...products.values()];
  const table = dataTable(rows, [
    ["name", "Product"], ["category", "Category"],
    ["trading", "Trading amount", (n) => value(n, compactDollar.format(n)), true],
    moneyColumn("commission", "Commission"), moneyColumn("spread", "Price difference earned"),
    moneyColumn("cost", "Service cost"), moneyColumn("profit", "Operating profit"),
  ], "Product performance", { defaultKey: "profit", id: "products" });
  return `${kpis([
    ["Operating profit", rows.length ? value(total(rows, "profit")) : "—", "What the company earned", "emphasis"],
    ["Trading amount", rows.length ? compactDollar.format(total(rows, "trading")) : "—", "Face value of all trades"],
    ["Products traded", integer.format(rows.length), "With activity this month"],
  ])}${panel("Profit by product", `${fmtMonth(state.month)} · Select a column heading to sort.`, table)}`;
}

function billingPage() {
  const bills = billsFor(state.month);
  const rows = customersFor(bills);
  const display = (key) => bills.length ? value(total(bills, key)) : "—";
  const table = dataTable(rows.map((row) => ({ ...row, credits: row.rebate + row.credit })), [
    ["name", "Customer", (name, row) => `<button type="button" class="table-button" data-customer="${row.id}">${escape(name)}</button>`],
    moneyColumn("before", "Before adjustments"), moneyColumn("fee", "Extra fees"),
    moneyColumn("credits", "Rebates and credits"), moneyColumn("after", "Final profit"),
  ], "Monthly profit by customer", { defaultKey: "after", id: "bills" });
  const exceptions = data.exceptions.filter(([month, id]) => month === state.month && selected(id));
  let detail = "";
  if (state.customer) {
    const customer = customerById.get(state.customer);
    const accounts = bills.map((row) => ({ ...row, name: accountById.get(row.account).name }));
    const breakdown = dataTable(accounts, [
      ["name", "Account"], moneyColumn("before", "Operating profit"), moneyColumn("fee", "Extra fee"),
      moneyColumn("rebate", "Trading rebate"), moneyColumn("credit", "Partner credit"), moneyColumn("after", "Final profit"),
    ], `${customer.name} account breakdown`, { defaultKey: "name", id: "account-bills" });
    detail = `<section class="panel detail" id="customer-detail" tabindex="-1"><header class="panel-head"><div>
      <h2>${escape(customer.name)}’s accounts</h2><p>Each row shows how a single account’s profit changed.</p></div>
      <button type="button" class="subtle" data-clear>Show all customers</button></header>${breakdown}</section>`;
  }
  const exceptionsPanel = exceptions.length ? panel("Special billing terms", "", dataTable(exceptions.map(([, id, type, floor]) => ({
    name: accountById.get(id).name, type, floor,
  })), [["name", "Account"], ["type", "Exception"], moneyColumn("floor", "Replacement threshold")], "Special billing terms")) : "";
  return `${kpis([
    ["Operating profit", display("before"), "Before monthly adjustments"],
    ["Extra fees", display("fee"), "Added where commissions fell short"],
    ["Rebates and credits", bills.length ? money(total(bills, "rebate") + total(bills, "credit")) : "—", "Subtracted from profit"],
    ["Final profit", display("after"), "After all adjustments", "emphasis"],
  ])}${detail}<div class="page-stack">${panel("Bills by customer", `${fmtMonth(state.month)} · Select a customer to open the account breakdown.`, table)}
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

function render() {
  renderControls();
  const views = { overview: overviewPage, products: productsPage, billing: billingPage, targets: targetsPage, accounts: accountsPage };
  overview.innerHTML = views[state.view]();
  overview.setAttribute("aria-busy", "false");
}

document.querySelector(".navigation").addEventListener("click", (event) => {
  const link = event.target.closest("[data-view]");
  if (!link || !data || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button !== 0) return;
  event.preventDefault();
  apply({ view: link.dataset.view }, { announcementText: `${pages[link.dataset.view][0]} loaded` });
});
filters.addEventListener("change", (event) => {
  const control = event.target.closest("[data-filter]");
  if (control) apply({ [control.dataset.filter]: control.value }, { focus: "#" + control.id, announcementText: "Filters updated" });
});
overview.addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  if (button.hasAttribute("data-example")) {
    apply({ view: "billing", month: "2026-05", customer: "CL-015" }, { focus: "#customer-detail" });
  } else if (button.hasAttribute("data-clear")) {
    apply({ customer: "" }, { focus: "#customer", announcementText: "Showing all customers" });
  } else if (button.dataset.customer) {
    apply({ view: "billing", customer: button.dataset.customer }, { focus: "#customer-detail" });
  } else if (button.dataset.month) {
    apply({ month: button.dataset.month }, { focus: `[data-month="${button.dataset.month}"]`, announcementText: `${fmtMonth(button.dataset.month)} selected` });
  } else if (button.dataset.sort) {
    const { table, sort: key } = button.dataset;
    const previous = button.closest("th").getAttribute("aria-sort");
    sort = { view: table, key, direction: previous === "descending" ? 1 : -1 };
    render();
    overview.querySelector(`[data-table="${table}"][data-sort="${key}"]`)?.focus();
  }
});

window.addEventListener("popstate", () => {
  if (!data) return;
  state = readState();
  render();
});

try {
  const response = await fetch(new URL("./data.json", import.meta.url));
  if (!response.ok) throw new Error(`Data request returned ${response.status}`);
  data = await response.json();
  accountById = new Map(data.accounts.map((row) => [row.id, row]));
  customerById = new Map(data.customers.map((row) => [row.id, row]));
  productById = new Map(data.products.map((row) => [row.id, row]));
  periods = [...new Set(data.scores.map((row) => row.period))];
  state = readState();
  render();
} catch (error) {
  console.error(error);
  overview.setAttribute("aria-busy", "false");
  overview.innerHTML = empty("Sample data could not be loaded. Reload this page to try again.");
}
