"use strict";

const SVG_NS = "http://www.w3.org/2000/svg";
const CHART_COLORS = ["#22c55e", "#38bdf8", "#d946ef", "#f59e0b", "#a78bfa", "#fb7185"];

const currencyFmt = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  maximumFractionDigits: 2,
});

const compactCurrencyFmt = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  notation: "compact",
  maximumFractionDigits: 2,
});

const numberFmt = new Intl.NumberFormat("en-US");

let activeContinent = "";

function createCell(tag, text, className = "") {
  const el = document.createElement(tag);
  el.textContent = text;
  if (className) {
    el.className = className;
  }
  return el;
}

function svgEl(tag, attrs = {}, text = "") {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [k, v] of Object.entries(attrs)) {
    el.setAttribute(k, String(v));
  }
  if (text) {
    el.textContent = text;
  }
  return el;
}

function renderEmptyChart(hostId, noteId, title, message) {
  const host = document.getElementById(hostId);
  host.replaceChildren();
  const p = document.createElement("p");
  p.className = "chart-note";
  p.textContent = message;
  host.appendChild(p);
  if (noteId) {
    document.getElementById(noteId).textContent = `${title}: no matching records.`;
  }
}

function renderDonutChart(hostId, legendId, noteId, title, items, labelKey, valueKey, isHollow = true) {
  const host = document.getElementById(hostId);
  const legend = document.getElementById(legendId);
  host.replaceChildren();
  legend.replaceChildren();

  const total = (items || []).reduce((acc, row) => acc + Number(row[valueKey] || 0), 0);
  if (!items || items.length === 0 || total <= 0) {
    renderEmptyChart(hostId, noteId, title, "No records for current filters.");
    return;
  }

  const size = 180;
  const cx = 90;
  const cy = 90;
  const radius = isHollow ? 62 : 42;
  const strokeWidth = isHollow ? 28 : 84;
  const circumference = 2 * Math.PI * radius;

  const svg = svgEl("svg", {
    viewBox: `0 0 ${size} ${size}`,
    class: "chart-svg",
    role: "img",
    "aria-label": `${title} chart`,
  });
  svg.appendChild(svgEl("title", {}, `${title}: total ${numberFmt.format(total)}`));

  let offset = 0;
  const summaryParts = [];
  items.forEach((item, idx) => {
    const val = Number(item[valueKey] || 0);
    const pct = (val / total) * 100;
    const segLen = (val / total) * circumference;
    const color = CHART_COLORS[idx % CHART_COLORS.length];

    svg.appendChild(
      svgEl("circle", {
        cx,
        cy,
        r: radius,
        fill: "none",
        stroke: color,
        "stroke-width": strokeWidth,
        "stroke-dasharray": `${segLen} ${circumference}`,
        "stroke-dashoffset": -offset,
        transform: `rotate(-90 ${cx} ${cy})`,
      })
    );
    offset += segLen;

    const li = document.createElement("li");
    li.className = "legend-item";
    const left = document.createElement("span");
    left.className = "legend-label";
    const swatch = document.createElement("span");
    swatch.className = `legend-swatch swatch-${idx % CHART_COLORS.length}`;
    left.appendChild(swatch);
    left.appendChild(document.createTextNode(String(item[labelKey])));

    const right = document.createElement("span");
    right.textContent = `${numberFmt.format(val)} (${pct.toFixed(1)}%)`;
    li.appendChild(left);
    li.appendChild(right);
    legend.appendChild(li);

    summaryParts.push(`${item[labelKey]} ${numberFmt.format(val)}`);
  });

  if (isHollow) {
    svg.appendChild(
      svgEl("text", { x: cx, y: cy + 5, "text-anchor": "middle", class: "chart-value-text" }, numberFmt.format(total))
    );
  }
  host.appendChild(svg);
  document.getElementById(noteId).textContent = summaryParts.join(" • ");
}

function renderHorizontalBars(hostId, noteId, title, items, labelKey, valueKey, barColor, valueFormatter) {
  const host = document.getElementById(hostId);
  host.replaceChildren();
  if (!items || items.length === 0) {
    renderEmptyChart(hostId, noteId, title, "No records for current filters.");
    return;
  }

  const maxVal = Math.max(...items.map((r) => Number(r[valueKey] || 0)), 1);
  const rowHeight = 34;
  const labelWidth = 140;
  const barMaxWidth = 270;
  const width = 490;
  const height = items.length * rowHeight + 12;

  const svg = svgEl("svg", {
    viewBox: `0 0 ${width} ${height}`,
    class: "chart-svg",
    role: "img",
    "aria-label": `${title} bar chart`,
  });
  svg.appendChild(svgEl("title", {}, title));

  const summaryParts = [];
  items.forEach((item, idx) => {
    const val = Number(item[valueKey] || 0);
    const barW = Math.max((val / maxVal) * barMaxWidth, 3);
    const y = idx * rowHeight + 8;
    const rawLabel = String(item[labelKey] || "");
    const shortLabel = rawLabel.length > 20 ? `${rawLabel.slice(0, 18)}…` : rawLabel;

    svg.appendChild(svgEl("text", { x: 0, y: y + 16, class: "chart-axis-text" }, shortLabel));
    svg.appendChild(svgEl("rect", { x: labelWidth, y: y + 3, width: barW, height: 19, rx: 3, fill: barColor }));
    svg.appendChild(
      svgEl("text", { x: labelWidth + barW + 6, y: y + 16, class: "chart-value-text" }, valueFormatter(val))
    );
    summaryParts.push(`${rawLabel}: ${valueFormatter(val)}`);
  });

  host.appendChild(svg);
  document.getElementById(noteId).textContent = summaryParts.join(" • ");
}

function renderGroupedYearBars(hostId, noteId, items) {
  const host = document.getElementById(hostId);
  host.replaceChildren();
  if (!items || items.length === 0) {
    renderEmptyChart(hostId, noteId, "Sales & Profit by Year", "No yearly records.");
    return;
  }

  const width = 460;
  const height = 210;
  const padBottom = 28;
  const padTop = 26;
  const plotH = height - padBottom - padTop;
  const maxVal = Math.max(...items.map((r) => Number(r.total_sales || 0)), 1);

  const svg = svgEl("svg", {
    viewBox: `0 0 ${width} ${height}`,
    class: "chart-svg",
    role: "img",
    "aria-label": "Sales and Profit by Year grouped bar chart",
  });
  svg.appendChild(svgEl("title", {}, "Sales and Profit by Year"));

  svg.appendChild(svgEl("line", { x1: 20, y1: height - padBottom, x2: width - 10, y2: height - padBottom, class: "chart-gridline" }));

  const slotW = (width - 40) / items.length;
  const barW = Math.min(36, slotW * 0.28);
  const summaryParts = [];

  items.forEach((item, idx) => {
    const sales = Number(item.total_sales || 0);
    const profit = Number(item.total_profit || 0);
    const sH = Math.max((sales / maxVal) * plotH, 2);
    const pH = Math.max((profit / maxVal) * plotH, 2);
    const cx = 20 + idx * slotW + slotW / 2;

    svg.appendChild(svgEl("rect", { x: cx - barW - 3, y: height - padBottom - sH, width: barW, height: sH, rx: 3, fill: "#22c55e" }));
    svg.appendChild(svgEl("text", { x: cx - barW / 2 - 3, y: height - padBottom - sH - 6, "text-anchor": "middle", class: "chart-value-text" }, compactCurrencyFmt.format(sales)));

    svg.appendChild(svgEl("rect", { x: cx + 3, y: height - padBottom - pH, width: barW, height: pH, rx: 3, fill: "#86efac" }));
    svg.appendChild(svgEl("text", { x: cx + barW / 2 + 3, y: height - padBottom - pH - 6, "text-anchor": "middle", class: "chart-value-text" }, compactCurrencyFmt.format(profit)));

    svg.appendChild(svgEl("text", { x: cx, y: height - 8, "text-anchor": "middle", class: "chart-axis-text" }, String(item.year)));
    summaryParts.push(`${item.year}: Sales ${compactCurrencyFmt.format(sales)}, Profit ${compactCurrencyFmt.format(profit)}`);
  });

  host.appendChild(svg);
  document.getElementById(noteId).textContent = summaryParts.join(" • ");
}

function renderVerticalColumns(hostId, noteId, title, items, labelKey, valueKey, barColor, formatter) {
  const host = document.getElementById(hostId);
  host.replaceChildren();
  if (!items || items.length === 0) {
    renderEmptyChart(hostId, noteId, title, "No records for current filters.");
    return;
  }

  const width = 480;
  const height = 210;
  const padBottom = 34;
  const padTop = 26;
  const plotH = height - padBottom - padTop;
  const maxVal = Math.max(...items.map((r) => Number(r[valueKey] || 0)), 1);

  const svg = svgEl("svg", {
    viewBox: `0 0 ${width} ${height}`,
    class: "chart-svg",
    role: "img",
    "aria-label": `${title} column chart`,
  });
  svg.appendChild(svgEl("title", {}, title));
  svg.appendChild(svgEl("line", { x1: 16, y1: height - padBottom, x2: width - 10, y2: height - padBottom, class: "chart-gridline" }));

  const slotW = (width - 26) / items.length;
  const barW = Math.min(34, slotW * 0.58);
  const summaryParts = [];

  items.forEach((item, idx) => {
    const val = Number(item[valueKey] || 0);
    const barH = Math.max((val / maxVal) * plotH, 2);
    const x = 16 + idx * slotW + (slotW - barW) / 2;
    const y = height - padBottom - barH;
    const label = String(item[labelKey] || "");
    const shortLabel = label.length > 10 ? `${label.slice(0, 9)}…` : label;

    svg.appendChild(svgEl("rect", { x, y, width: barW, height: barH, rx: 3, fill: barColor }));
    svg.appendChild(svgEl("text", { x: x + barW / 2, y: y - 6, "text-anchor": "middle", class: "chart-value-text" }, formatter(val)));
    svg.appendChild(svgEl("text", { x: x + barW / 2, y: height - 12, "text-anchor": "middle", class: "chart-axis-text" }, shortLabel));
    summaryParts.push(`${label}: ${formatter(val)}`);
  });

  host.appendChild(svg);
  document.getElementById(noteId).textContent = summaryParts.join(" • ");
}

function renderMonthlyTrendChart(hostId, noteId, items) {
  const host = document.getElementById(hostId);
  host.replaceChildren();
  if (!items || items.length === 0) {
    renderEmptyChart(hostId, noteId, "Order by Month", "No monthly order records.");
    return;
  }

  const width = 500;
  const height = 210;
  const padX = 24;
  const padBottom = 28;
  const padTop = 26;
  const plotH = height - padBottom - padTop;
  const plotW = width - padX * 2;
  const maxVal = Math.max(...items.map((r) => Number(r.order_count || 0)), 1);

  const svg = svgEl("svg", {
    viewBox: `0 0 ${width} ${height}`,
    class: "chart-svg",
    role: "img",
    "aria-label": "Order by Month trend chart",
  });
  svg.appendChild(svgEl("title", {}, "Order by Month"));

  const pts = items.map((item, idx) => {
    const x = items.length === 1 ? width / 2 : padX + (idx / (items.length - 1)) * plotW;
    const y = height - padBottom - (Number(item.order_count || 0) / maxVal) * plotH;
    return { x, y, item };
  });

  if (pts.length > 1) {
    const linePts = pts.map((p) => `${p.x},${p.y}`).join(" ");
    const areaPts = `${pts[0].x},${height - padBottom} ${linePts} ${pts[pts.length - 1].x},${height - padBottom}`;
    svg.appendChild(svgEl("polygon", { points: areaPts, fill: "#d946ef", "fill-opacity": "0.22" }));
    svg.appendChild(svgEl("polyline", { points: linePts, fill: "none", stroke: "#d946ef", "stroke-width": 2.5 }));
  }

  const summaryParts = [];
  pts.forEach(({ x, y, item }) => {
    svg.appendChild(svgEl("circle", { cx: x, cy: y, r: 4, fill: "#f0abfc" }));
    svg.appendChild(svgEl("text", { x, y: y - 8, "text-anchor": "middle", class: "chart-value-text" }, String(item.order_count)));
    svg.appendChild(svgEl("text", { x, y: height - 8, "text-anchor": "middle", class: "chart-axis-text" }, String(item.month_short)));
    summaryParts.push(`${item.month_short}: ${item.order_count}`);
  });

  host.appendChild(svg);
  document.getElementById(noteId).textContent = `Orders — ${summaryParts.join(", ")}`;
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

function populateCountries(countries) {
  const select = document.getElementById("country-select");
  if (!countries || select.options.length > 1) {
    return;
  }
  for (const country of countries) {
    const opt = document.createElement("option");
    opt.value = country;
    opt.textContent = country;
    select.appendChild(opt);
  }
}

function buildFilterQuery(includeYear = true) {
  const params = new URLSearchParams();
  const year = document.getElementById("year-select").value;
  const country = document.getElementById("country-select").value;
  const productLine = document.getElementById("line-select").value;

  if (includeYear && year) {
    params.set("year", year);
  }
  if (activeContinent) {
    params.set("continent", activeContinent);
  }
  if (country) {
    params.set("country", country);
  }
  if (productLine) {
    params.set("product_line", productLine);
  }
  const qs = params.toString();
  return qs ? `?${qs}` : "";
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

function formatGrowthCell(pct) {
  if (pct === null || pct === undefined) {
    return createCell("td", "Baseline");
  }
  const arrow = pct >= 0 ? "▲" : "▼";
  const cls = pct >= 0 ? "growth-up" : "growth-down";
  return createCell("td", `${pct.toFixed(2)}% ${arrow}`, cls);
}

async function refreshDashboard() {
  showError("");
  const year = document.getElementById("year-select").value;
  const status = document.getElementById("status-select").value;
  const reportQs = buildFilterQuery(true);
  const growthQs = buildFilterQuery(false);
  const monthlyUrl = year ? `/api/v1/sales/monthly?year=${encodeURIComponent(year)}` : "/api/v1/sales/monthly";
  const ordersUrl = `/api/v1/orders?status=${encodeURIComponent(status)}`;

  try {
    const [summary, overview, productsReport, growthReport, monthly, tiers, orders] = await Promise.all([
      fetchJson("/api/v1/summary"),
      fetchJson(`/api/v1/report/overview${reportQs}`),
      fetchJson(`/api/v1/report/products${reportQs}`),
      fetchJson(`/api/v1/report/growth${growthQs}`),
      fetchJson(monthlyUrl),
      fetchJson("/api/v1/customers/credit-tiers"),
      fetchJson(ordersUrl),
    ]);

    const kpis = overview.kpis || {};
    document.getElementById("kpi-sales").textContent = compactCurrencyFmt.format(kpis.total_sales ?? 0);
    document.getElementById("kpi-profit").textContent = compactCurrencyFmt.format(kpis.total_profit ?? 0);
    document.getElementById("kpi-customers").textContent = numberFmt.format(kpis.total_customers ?? 0);
    document.getElementById("kpi-employees").textContent = numberFmt.format(kpis.total_employees ?? 0);
    document.getElementById("kpi-orders").textContent = numberFmt.format(kpis.total_orders ?? summary.total_orders ?? 0);
    document.getElementById("kpi-shipped").textContent = numberFmt.format(summary.shipped_orders ?? 0);
    document.getElementById("kpi-products").textContent = numberFmt.format(kpis.total_products ?? summary.total_products ?? 0);
    document.getElementById("kpi-payments").textContent = compactCurrencyFmt.format(summary.total_payments ?? 0);

    populateCountries(overview.countries);

    // Page 1: Overview & Geography
    renderDonutChart(
      "chart-continent-donut",
      "legend-continent",
      "caption-continent",
      "Customers by Continent",
      overview.customers_by_continent,
      "continent",
      "customer_count",
      true
    );
    renderHorizontalBars(
      "chart-top-countries",
      "caption-top-countries",
      "Top 5 Countries by Sale",
      overview.top_countries,
      "country",
      "total_sales",
      "#d946ef",
      (v) => compactCurrencyFmt.format(v)
    );
    renderGroupedYearBars("chart-sales-year", "caption-sales-year", overview.sales_by_year);
    renderDonutChart(
      "chart-country-donut",
      "legend-country",
      "caption-country",
      "Customers by Country",
      overview.customers_by_country,
      "country",
      "customer_count",
      false
    );

    // Page 2: Products, Orders & Vendors
    renderMonthlyTrendChart("chart-orders-month", "caption-orders-month", productsReport.orders_by_month);
    renderHorizontalBars(
      "chart-product-lines",
      "caption-product-lines",
      "Sales by Product Line",
      productsReport.sales_by_product_line,
      "product_line",
      "total_sales",
      "#22c55e",
      (v) => compactCurrencyFmt.format(v)
    );
    renderVerticalColumns(
      "chart-top-vendors",
      "caption-top-vendors",
      "Top 5 Vendors by Sale",
      productsReport.top_vendors,
      "vendor",
      "total_sales",
      "#38bdf8",
      (v) => compactCurrencyFmt.format(v)
    );
    renderRows("products-tbody", productsReport.top_products, 5, (r) => {
      const tr = document.createElement("tr");
      tr.appendChild(createCell("th", String(r.product_code)));
      tr.appendChild(createCell("td", String(r.product_name)));
      tr.appendChild(createCell("td", String(r.product_line)));
      tr.appendChild(createCell("td", numberFmt.format(r.total_quantity)));
      tr.appendChild(createCell("td", currencyFmt.format(r.total_sales)));
      return tr;
    });

    // Page 3: Growth & Operations
    renderRows("yoy-tbody", growthReport.yoy, 4, (r) => {
      const tr = document.createElement("tr");
      tr.appendChild(createCell("th", String(r.year)));
      tr.appendChild(createCell("td", currencyFmt.format(r.total_sales)));
      tr.appendChild(createCell("td", r.prev_year_sales !== null ? currencyFmt.format(r.prev_year_sales) : "-"));
      tr.appendChild(formatGrowthCell(r.yoy_growth_pct));
      return tr;
    });

    renderRows("mom-tbody", growthReport.mom, 5, (r) => {
      const tr = document.createElement("tr");
      tr.appendChild(createCell("th", String(r.year)));
      tr.appendChild(createCell("td", String(r.month_short)));
      tr.appendChild(createCell("td", currencyFmt.format(r.total_sales)));
      tr.appendChild(createCell("td", r.prev_month_sales !== null ? currencyFmt.format(r.prev_month_sales) : "-"));
      tr.appendChild(formatGrowthCell(r.mom_growth_pct));
      return tr;
    });

    renderRows("tiers-tbody", tiers.items, 3, (r) => {
      const tr = document.createElement("tr");
      tr.appendChild(createCell("th", String(r.tier)));
      tr.appendChild(createCell("td", numberFmt.format(r.customer_count)));
      tr.appendChild(createCell("td", currencyFmt.format(r.avg_credit_limit)));
      return tr;
    });

    renderRows("monthly-tbody", monthly.items, 4, (r) => {
      const tr = document.createElement("tr");
      tr.appendChild(createCell("th", String(r.year)));
      tr.appendChild(createCell("td", String(r.month_name)));
      tr.appendChild(createCell("td", currencyFmt.format(r.total_amount)));
      tr.appendChild(createCell("td", numberFmt.format(r.payment_count)));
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

function setupTabs() {
  const tabs = Array.from(document.querySelectorAll('[role="tab"]'));
  const panels = Array.from(document.querySelectorAll('[role="tabpanel"]'));

  function activateTab(selectedTab, moveFocus = false) {
    for (const tab of tabs) {
      const isSelected = tab === selectedTab;
      tab.setAttribute("aria-selected", String(isSelected));
      tab.tabIndex = isSelected ? 0 : -1;
    }
    const targetPanelId = selectedTab.getAttribute("data-panel");
    for (const panel of panels) {
      const isActive = panel.id === targetPanelId;
      panel.hidden = !isActive;
      if (isActive) {
        panel.tabIndex = 0;
      } else {
        panel.removeAttribute("tabindex");
      }
    }
    if (moveFocus) {
      selectedTab.focus();
      selectedTab.scrollIntoView({ block: "nearest", inline: "nearest" });
    }
  }

  for (const tab of tabs) {
    tab.addEventListener("click", () => activateTab(tab, false));
    tab.addEventListener("keydown", (event) => {
      const currentIdx = tabs.indexOf(tab);
      let nextIdx = -1;
      if (event.key === "ArrowRight") {
        nextIdx = (currentIdx + 1) % tabs.length;
      } else if (event.key === "ArrowLeft") {
        nextIdx = (currentIdx - 1 + tabs.length) % tabs.length;
      } else if (event.key === "Home") {
        nextIdx = 0;
      } else if (event.key === "End") {
        nextIdx = tabs.length - 1;
      }
      if (nextIdx >= 0) {
        event.preventDefault();
        activateTab(tabs[nextIdx], true);
      }
    });
  }
}

function setupFilters() {
  const form = document.getElementById("filter-form");
  const pillButtons = Array.from(document.querySelectorAll(".pill-btn[data-continent]"));
  const resetBtn = document.getElementById("reset-filters-btn");

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    refreshDashboard();
  });

  for (const selectId of ["year-select", "country-select", "line-select", "status-select"]) {
    document.getElementById(selectId).addEventListener("change", () => refreshDashboard());
  }

  for (const btn of pillButtons) {
    btn.addEventListener("click", () => {
      activeContinent = btn.getAttribute("data-continent") || "";
      for (const other of pillButtons) {
        other.setAttribute("aria-pressed", String(other === btn));
      }
      refreshDashboard();
    });
  }

  resetBtn.addEventListener("click", () => {
    activeContinent = "";
    for (const btn of pillButtons) {
      btn.setAttribute("aria-pressed", String((btn.getAttribute("data-continent") || "") === ""));
    }
    document.getElementById("year-select").value = "";
    document.getElementById("country-select").value = "";
    document.getElementById("line-select").value = "";
    document.getElementById("status-select").value = "On Hold";
    refreshDashboard();
  });
}

document.addEventListener("DOMContentLoaded", () => {
  setupTabs();
  setupFilters();
  refreshHealth();
  refreshDashboard();
});
