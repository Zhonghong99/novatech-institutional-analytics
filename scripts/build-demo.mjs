import { readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const root = new URL("../", import.meta.url);
const dayMs = 86_400_000;

export function csv(text) {
  const lines = text.trimEnd().split(/\r?\n/);
  const headers = lines.shift().split(",");
  return lines.map((line) => {
    const values = [...line.matchAll(/(?:^|,)(?:"((?:""|[^"])*)"|([^",]*))/g)]
      .map((match) => match[1]?.replaceAll('""', '"') ?? match[2]);
    if (values.length !== headers.length) throw new Error(`Unexpected CSV row: ${line}`);
    return Object.fromEntries(headers.map((key, index) => [key, values[index]]));
  });
}
const read = (file) => csv(readFileSync(new URL(`data/${file}.csv`, root), "utf8"));
const cents = (usd) => {
  if (!/^-?\d+\.\d{2}$/.test(usd)) throw new Error(`Invalid dollar amount: ${usd}`);
  return Number(usd.replace(".", ""));
};
const add = (map, key, values) => {
  const row = map.get(key) ?? Array(values.length).fill(0);
  values.forEach((value, index) => { row[index] += value; });
  map.set(key, row);
};

export function buildDataset() {
  const customers = read("customers").map((r) => ({
    id: r.customer_id, name: r.customer_name, since: r.customer_since,
  }));
  const accounts = read("accounts").map((r) => ({
    id: r.account_id, name: r.account_name, customer: r.customer_id, unit: r.business_unit,
    plan: r.pricing_plan, service: r.service_option, team: r.support_team,
    opened: r.opening_date, closed: r.closing_date,
  }));
  const products = read("products").map((r) => ({
    id: r.product_id, name: r.product_name, category: r.product_category,
  }));
  const company = new Set(accounts.filter((a) => a.unit !== "SkyLink" && ["Prime", "Core"].includes(a.plan)).map((a) => a.id));
  const managed = new Set(accounts.filter((a) => a.service === "Managed").map((a) => a.id));
  const customerFor = new Map(accounts.map((a) => [a.id, a.customer]));
  const companyCustomers = new Set(accounts.filter((a) => company.has(a.id)).map((a) => a.customer));
  const productTotals = new Map();
  const dateTotals = new Map();
  const tradingDates = new Map();
  const allDates = new Set(read("risk_book_by_day").map((r) => r.date));
  const monthEnd = new Map([...allDates].sort().map((date) => [date.slice(0, 7), date]));
  const asOf = [...monthEnd.values()].at(-1);

  for (const row of read("product_trading_by_day")) {
    if (!company.has(row.account_id)) continue;
    const profit = cents(row.operating_profit_usd);
    const volume = Number(row.trading_amount_usd);
    const month = row.date.slice(0, 7);
    add(productTotals, [month, row.account_id, row.product_id].join("|"),
      [profit, volume, cents(row.commission_earned_usd), cents(row.price_difference_earned_usd), cents(row.service_cost_usd)]);
    add(dateTotals, row.date, [profit, volume, managed.has(row.account_id) ? profit : 0, managed.has(row.account_id) ? volume : 0]);
    const dates = tradingDates.get(row.account_id) ?? new Set();
    if (volume > 0) dates.add(row.date);
    tradingDates.set(row.account_id, dates);
  }

  const eligibleActivity = new Map(tradingDates);
  const accountSnapshots = new Map();
  for (const row of read("account_balances_by_day")) {
    if (!company.has(row.account_id)) continue;
    if (cents(row.deposits_usd) > 0 || cents(row.withdrawals_usd) > 0) {
      const dates = eligibleActivity.get(row.account_id) ?? new Set();
      dates.add(row.date);
      eligibleActivity.set(row.account_id, dates);
    }
    if (monthEnd.get(row.date.slice(0, 7)) === row.date) {
      accountSnapshots.set(`${row.date}|${row.account_id}`, cents(row.closing_balance_usd));
    }
  }
  const snapshots = [...accountSnapshots].map(([key, balance]) => {
    const [date, account] = key.split("|");
    const start = new Date(Date.parse(date) - 27 * dayMs).toISOString().slice(0, 10);
    const active = balance > 0 && [...(eligibleActivity.get(account) ?? [])].some((value) => value >= start && value <= date);
    return [date.slice(0, 7), account, balance, Number(active)];
  });
  const bills = read("monthly_billing").map((r) => [
    r.billing_month.slice(0, 7), r.account_id, cents(r.profit_before_adjustments_usd), cents(r.extra_fee_charged_usd),
    cents(r.trading_rebate_usd), cents(r.partner_credit_usd), cents(r.profit_after_adjustments_usd),
    Number(r.trading_amount_usd), cents(r.commission_earned_usd),
  ]);
  const exceptions = read("billing_exceptions").map((r) => [
    r.billing_month.slice(0, 7), r.account_id, r.exception_type, cents(r.replacement_fee_threshold_usd),
  ]);
  const risk = read("risk_book_by_day");
  const scores = read("performance_targets").map((row) => {
    const dates = [...dateTotals.entries()].filter(([date]) => date >= row.start_date && date <= row.end_date);
    const total = dates.reduce((s, [, nums]) => s.map((n, i) => n + nums[i]), [0, 0, 0, 0]);
    const month = row.end_date.slice(0, 7);
    const active = new Set(snapshots.filter(([m, , , yes]) => m === month && yes).map(([, id]) => customerFor.get(id)));
    const [riskProfit, riskVolume] = risk.filter((r) => r.date >= row.start_date && r.date <= row.end_date)
      .reduce(([p, v], r) => [p + cents(r.profit_or_loss_usd), v + Number(r.trading_amount_usd)], [0, 0]);
    const ratio = (profit, volume) => volume ? profit * 10_000 / volume : null;
    const actual = {
      "Net Company PnL": total[0] / 100,
      "Average Daily Volume": total[1] / dates.filter(([, nums]) => nums[1] > 0).length,
      "Active Clients": active.size,
      "Managed DPM": ratio(total[2], total[3]),
      "Risk Book DPM": ratio(riskProfit, riskVolume),
      "All-Time Onboarded": customers.filter((c) => companyCustomers.has(c.id) && c.since <= row.end_date).length,
    }[row.what_we_measure];
    return {
      period: row.target_period, start: row.start_date, end: row.end_date, metric: row.what_we_measure,
      target: row.target_value === "" ? null : Number(row.target_value),
      actual: Number.isFinite(actual) ? actual : null,
    };
  });

  return {
    asOf, months: [...monthEnd.keys()], customers, accounts, products, bills, exceptions, snapshots, scores,
    trades: [...productTotals].map(([key, values]) => [...key.split("|"), ...values]),
  };
}

export function buildActivity(data) {
  const accounts = new Map(data.accounts.map((a, i) => [a.id, i]));
  const products = new Map(data.products.map((p, i) => [p.id, i]));
  const company = new Set(data.accounts.filter((a) => a.unit !== "SkyLink" && ["Prime", "Core"].includes(a.plan)).map((a) => a.id));
  const dates = [...new Set(read("risk_book_by_day").map((r) => r.date))].sort();
  const dateIndex = new Map(dates.map((date, i) => [date, i]));
  const trading = read("product_trading_by_day").filter((r) => company.has(r.account_id)).map((r) => [
    dateIndex.get(r.date), accounts.get(r.account_id), products.get(r.product_id), cents(r.operating_profit_usd),
    Number(r.trading_amount_usd), cents(r.commission_earned_usd), cents(r.service_cost_usd),
  ]);
  const balances = read("account_balances_by_day").filter((r) => company.has(r.account_id)).map((r) => [
    dateIndex.get(r.date), accounts.get(r.account_id), cents(r.closing_balance_usd),
    cents(r.deposits_usd), cents(r.withdrawals_usd),
  ]);
  return { dates, trading, balances };
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  const data = buildDataset();
  writeFileSync(new URL("docs/demo/data.json", root), JSON.stringify(data) + "\n");
  writeFileSync(new URL("docs/demo/activity.json", root), JSON.stringify(buildActivity(data)) + "\n");
  console.log(`Prepared ${data.months.length} months, ${data.customers.length} customers, and ${data.bills.length} monthly bills.`);
}
