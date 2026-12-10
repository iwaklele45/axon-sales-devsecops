"use strict";

const currencyFmt = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 2,
});

const numberFmt = new Intl.NumberFormat("en-US");

function createCell(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}

function renderRows(tbodyId, rows, colCount, rowBuilder) {
  const tbody = document.getElementById(tbodyId);
  tbody.replaceChildren();
  if (!rows || rows.length === 0) {
    const tr = document.createElement("tr");
    const td = createCell("td", "No records available.");
    td.colSpan = colCount;
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }
  const fragment = document.createDocumentFragment();
  for (const row of rows) {
    fragment.appendChild(rowBuilder(row));
  }
  tbody.appendChild(fragment);
}

async function fetchJson(url) {
  const res = await fetch(url, { headers: { Accept: "application/json" } });
  if (!res.ok) {
    throw new Error(`Request failed (${res.status}) for ${url}`);
  }
  return res.json();
}

function showError(message) {
  const banner = document.getElementById("error-banner");
  if (!message) {
    banner.hidden = true;
    banner.textContent = "";
    return;
  }
  banner.textContent = message;
  banner.hidden = false;
}

async function refreshHealth() {
  const envBadge = document.getElementById("env-badge");
  const healthBadge = document.getElementById("health-badge");
  try {
    const health = await fetchJson("/health");
    envBadge.textContent = `env: ${health.env}`;
    healthBadge.textContent = `health: ${health.status}`;
    healthBadge.className = "badge badge-ok";
  } catch (err) {
    healthBadge.textContent = "health: degraded";
    healthBadge.className = "badge badge-err";
    showError(err.message);
  }
}

async function refreshDashboard() {
  showError("");
  const year = document.getElementById("year-select").value;
  const status = document.getElementById("status-select").value;

  const monthlyUrl = year ? `/api/v1/sales/monthly?year=${encodeURIComponent(year)}` : "/api/v1/sales/monthly";
  const ordersUrl = `/api/v1/orders?status=${encodeURIComponent(status)}`;

  try {
    const [summary, monthly, tiers, products, orders] = await Promise.all([
      fetchJson("/api/v1/summary"),
      fetchJson(monthlyUrl),
      fetchJson("/api/v1/customers/credit-tiers"),
      fetchJson("/api/v1/products/top?limit=10"),
      fetchJson(ordersUrl),
    ]);

    document.getElementById("kpi-customers").textContent = numberFmt.format(summary.total_customers ?? 0);
    document.getElementById("kpi-orders").textContent = numberFmt.format(summary.total_orders ?? 0);
    document.getElementById("kpi-shipped").textContent = numberFmt.format(summary.shipped_orders ?? 0);
    document.getElementById("kpi-payments").textContent = currencyFmt.format(summary.total_payments ?? 0);
    document.getElementById("kpi-products").textContent = numberFmt.format(summary.total_products ?? 0);
    document.getElementById("kpi-lines").textContent = numberFmt.format(summary.total_product_lines ?? 0);

    renderRows("monthly-tbody", monthly.items, 4, (r) => {
      const tr = document.createElement("tr");
      tr.appendChild(createCell("th", String(r.year)));
      tr.appendChild(createCell("td", String(r.month_name)));
      tr.appendChild(createCell("td", currencyFmt.format(r.total_amount)));
      tr.appendChild(createCell("td", numberFmt.format(r.payment_count)));
      return tr;
    });

    renderRows("tiers-tbody", tiers.items, 3, (r) => {
      const tr = document.createElement("tr");
      tr.appendChild(createCell("th", String(r.tier)));
      tr.appendChild(createCell("td", numberFmt.format(r.customer_count)));
      tr.appendChild(createCell("td", currencyFmt.format(r.avg_credit_limit)));
      return tr;
    });

    renderRows("products-tbody", products.items, 5, (r) => {
      const tr = document.createElement("tr");
      tr.appendChild(createCell("th", String(r.product_code)));
      tr.appendChild(createCell("td", String(r.product_name)));
      tr.appendChild(createCell("td", String(r.product_line)));
      tr.appendChild(createCell("td", numberFmt.format(r.total_quantity)));
      tr.appendChild(createCell("td", currencyFmt.format(r.total_revenue)));
      return tr;
    });

    renderRows("orders-tbody", orders.items, 6, (r) => {
      const tr = document.createElement("tr");
      tr.appendChild(createCell("th", String(r.order_number)));
      tr.appendChild(createCell("td", String(r.customer_name)));
      tr.appendChild(createCell("td", String(r.order_date)));
      tr.appendChild(createCell("td", String(r.status)));
      tr.appendChild(createCell("td", numberFmt.format(r.total_products)));
      tr.appendChild(createCell("td", currencyFmt.format(r.total_price)));
      return tr;
    });
  } catch (err) {
    showError(err.message);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("filter-form");
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    refreshDashboard();
  });
  refreshHealth();
  refreshDashboard();
});
