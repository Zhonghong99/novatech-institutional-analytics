const sumFields = ["profit", "volume", "commission", "cost", "deposits", "withdrawals", "equity"];
const blank = () => ({ profit: 0, volume: 0, commission: 0, cost: 0, deposits: 0, withdrawals: 0, equity: 0, hasEquity: false });
const get = (map, key) => {
  if (!map.has(key)) map.set(key, blank());
  return map.get(key);
};
const merge = (into, row) => {
  for (const field of sumFields) into[field] += row[field];
  into.hasEquity ||= row.hasEquity;
  return into;
};
const markSnapshot = (row, equity) => {
  row.hasEquity = true;
  row.equity = equity;
};

export function selectPerformance(data, activity, filters) {
  const { dates, trading, balances } = activity;
  const first = dates.indexOf(filters.start);
  const last = dates.indexOf(filters.end);
  const summary = blank();
  if (first < 0 || last < first) return { summary, customers: [], products: [], daily: [], months: [], active: 0 };

  const accounts = new Map();
  const products = new Map();
  const daily = new Map();
  const months = new Map();
  const recent = new Set();
  const active = new Set();
  const closing = new Map();
  const isIncluded = data.accounts.map((account) =>
    (!filters.customer || account.customer === filters.customer)
    && (!filters.account || account.id === filters.account)
    && (!filters.unit || account.unit === filters.unit));
  const monthEnd = new Map();
  for (let day = first; day <= last; day += 1) {
    daily.set(day, blank());
    monthEnd.set(dates[day].slice(0, 7), day);
  }
  for (const month of monthEnd.keys()) months.set(month, blank());

  for (const [day, account, product, profit, volume, commission, cost] of trading) {
    if (!isIncluded[account] || day > last) continue;
    if (day >= last - 27 && volume > 0) recent.add(account);
    if (day < first) continue;
    const targets = [get(accounts, account), get(products, product), daily.get(day), months.get(dates[day].slice(0, 7))];
    for (const target of targets) {
      target.profit += profit;
      target.volume += volume;
      target.commission += commission;
      target.cost += cost;
    }
  }

  for (const [day, account, equity, deposits, withdrawals] of balances) {
    if (!isIncluded[account] || day > last) continue;
    if (day >= last - 27 && (deposits > 0 || withdrawals > 0)) recent.add(account);
    if (day < first) continue;
    const month = dates[day].slice(0, 7);
    const accountTotal = get(accounts, account);
    const monthTotal = months.get(month);
    for (const target of [accountTotal, daily.get(day), monthTotal]) {
      target.deposits += deposits;
      target.withdrawals += withdrawals;
    }
    if (day === monthEnd.get(month)) {
      monthTotal.equity += equity;
      monthTotal.hasEquity = true;
    }
    if (day === last) {
      markSnapshot(accountTotal, equity);
      closing.set(account, equity);
    }
  }
  for (const [account, equity] of closing) {
    if (equity > 0 && recent.has(account)) active.add(data.accounts[account].customer);
  }
  const customerMap = new Map();
  for (const [account, totals] of accounts) {
    merge(summary, totals);
    const info = data.accounts[account];
    const customer = get(customerMap, info.customer);
    customer.accounts ??= [];
    customer.accounts.push({ ...info, ...totals });
    merge(customer, totals);
  }
  const names = new Map(data.customers.map((customer) => [customer.id, customer.name]));
  const rows = [...customerMap].map(([id, row]) => ({ id, name: names.get(id), ...row,
    accounts: row.accounts.sort((a, b) => b.profit - a.profit) }));
  const periodRows = [...months].map(([date, row]) => ({
    date, first: date === filters.start.slice(0, 7) ? filters.start : `${date}-01`, last: dates[monthEnd.get(date)], ...row,
  }));
  return {
    summary, customers: rows, active: active.size, months: periodRows,
    daily: [...daily].map(([day, totals]) => ({ date: dates[day], ...totals })),
    products: [...products].map(([product, totals]) => ({ ...data.products[product], ...totals })),
  };
}

export function trendSeries(performance, field, cumulative = false) {
  const days = performance.daily;
  const monthly = days.length > 100;
  const points = monthly ? performance.months.map((row) => ({ ...row, date: row.last })) : days;
  let total = 0;
  return points.map((row) => {
    total += row[field];
    return { date: row.date, value: cumulative ? total : row[field] };
  });
}
