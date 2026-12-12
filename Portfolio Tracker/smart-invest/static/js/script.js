/**
 * SmartInvest – Client-side interactions, sample price helpers, and Chart.js visualizations
 */

(function () {
  "use strict";

  const INR_FORMATTER = new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

  function formatINR(value, showSign = false) {
    const num = Number.isFinite(value) ? value : 0;
    const absText = "₹" + INR_FORMATTER.format(Math.abs(num));
    if (num < -0.004) return "-" + absText;
    if (showSign && num > 0.004) return "+" + absText;
    return absText;
  }

  /* -------------------------------------------------------------------------
     1. Mobile Sidebar Drawer
     ------------------------------------------------------------------------- */
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  const mobileMenuBtn = document.getElementById("mobileMenuBtn");
  const sidebarCloseBtn = document.getElementById("sidebarCloseBtn");

  function setSidebarOpen(isOpen) {
    if (!sidebar || !backdrop) return;
    sidebar.classList.toggle("open", isOpen);
    backdrop.classList.toggle("open", isOpen);
    if (mobileMenuBtn) {
      mobileMenuBtn.setAttribute("aria-expanded", String(isOpen));
    }
  }

  if (mobileMenuBtn) {
    mobileMenuBtn.addEventListener("click", () => setSidebarOpen(true));
  }
  if (sidebarCloseBtn) {
    sidebarCloseBtn.addEventListener("click", () => setSidebarOpen(false));
  }
  if (backdrop) {
    backdrop.addEventListener("click", () => setSidebarOpen(false));
  }

  /* -------------------------------------------------------------------------
     2. Dismissible Flash Alerts
     ------------------------------------------------------------------------- */
  document.querySelectorAll(".flash-dismiss").forEach((btn) => {
    btn.addEventListener("click", () => {
      const alertEl = btn.closest(".flash-alert");
      if (alertEl) alertEl.remove();
    });
  });

  /* -------------------------------------------------------------------------
     3. Delete Holding Confirmation
     ------------------------------------------------------------------------- */
  document.querySelectorAll(".delete-stock-form").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const symbol = form.getAttribute("data-symbol") || "this stock";
      const confirmed = window.confirm(
        `Remove ${symbol} from your active portfolio? This action cannot be undone.`
      );
      if (!confirmed) {
        event.preventDefault();
      }
    });
  });

  /* -------------------------------------------------------------------------
     4. Add Stock Form: Sample Price Auto-Fill & Live P&L Estimate
     ------------------------------------------------------------------------- */
  const addStockForm = document.getElementById("addStockForm");
  if (addStockForm) {
    const sampleSelect = document.getElementById("sampleStockSelect");
    const symbolInput = document.getElementById("stock_symbol");
    const nameInput = document.getElementById("stock_name");
    const qtyInput = document.getElementById("quantity");
    const buyInput = document.getElementById("purchase_price");
    const currentInput = document.getElementById("current_price");

    const sampleNotice = document.getElementById("samplePriceNotice");
    const samplePriceText = document.getElementById("samplePriceText");

    const previewInvestment = document.getElementById("previewInvestment");
    const previewCurrentValue = document.getElementById("previewCurrentValue");
    const previewPnL = document.getElementById("previewPnL");

    let samplePrices = {};
    let sampleNames = {};
    try {
      samplePrices = JSON.parse(
        document.getElementById("sample-prices-json")?.textContent || "{}"
      );
      sampleNames = JSON.parse(
        document.getElementById("sample-names-json")?.textContent || "{}"
      );
    } catch (_err) {
      samplePrices = {};
      sampleNames = {};
    }

    function showSamplePriceHint(symbol) {
      if (!sampleNotice || !samplePriceText) return;
      const upper = (symbol || "").trim().toUpperCase();
      if (upper && Object.prototype.hasOwnProperty.call(samplePrices, upper)) {
        const price = Number(samplePrices[upper]);
        samplePriceText.textContent = `Sample reference price for ${upper}: ${formatINR(
          price
        )} (Demo only — editable)`;
        sampleNotice.hidden = false;
      } else {
        sampleNotice.hidden = true;
      }
    }

    function updateLiveEstimate() {
      if (!previewInvestment || !previewCurrentValue || !previewPnL) return;
      const qty = parseFloat(qtyInput?.value || "0");
      const buy = parseFloat(buyInput?.value || "0");
      const cur = parseFloat(currentInput?.value || "0");

      const validQty = Number.isFinite(qty) && qty > 0 ? qty : 0;
      const validBuy = Number.isFinite(buy) && buy > 0 ? buy : 0;
      const validCur = Number.isFinite(cur) && cur >= 0 ? cur : 0;

      const totalInv = validQty * validBuy;
      const curVal = validQty * validCur;
      const pnl = curVal - totalInv;
      const pct = totalInv > 0 ? (pnl / totalInv) * 100 : 0;

      previewInvestment.textContent = formatINR(totalInv);
      previewCurrentValue.textContent = formatINR(curVal);
      const sign = pct > 0.004 ? "+" : pct < -0.004 ? "-" : "";
      previewPnL.textContent = `${formatINR(pnl, true)} (${sign}${Math.abs(pct).toFixed(2)}%)`;

      previewPnL.classList.remove("text-positive", "text-negative");
      if (pnl > 0.004) {
        previewPnL.classList.add("text-positive");
      } else if (pnl < -0.004) {
        previewPnL.classList.add("text-negative");
      }
    }

    function applySampleSelection(symbol, name, price) {
      if (symbolInput) symbolInput.value = symbol;
      if (nameInput) nameInput.value = name;
      if (currentInput) currentInput.value = Number(price).toFixed(2);
      if (sampleSelect) sampleSelect.value = symbol;
      showSamplePriceHint(symbol);
      updateLiveEstimate();
    }

    if (sampleSelect) {
      sampleSelect.addEventListener("change", () => {
        const sym = sampleSelect.value;
        if (!sym) {
          showSamplePriceHint("");
          return;
        }
        const opt = sampleSelect.options[sampleSelect.selectedIndex];
        applySampleSelection(
          sym,
          opt?.getAttribute("data-name") || sampleNames[sym] || sym,
          opt?.getAttribute("data-price") || samplePrices[sym] || 0
        );
      });
    }

    document.querySelectorAll(".sample-row-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        applySampleSelection(
          btn.getAttribute("data-symbol") || "",
          btn.getAttribute("data-name") || "",
          btn.getAttribute("data-price") || "0"
        );
      });
    });

    if (symbolInput) {
      symbolInput.addEventListener("input", () => {
        const upper = symbolInput.value.toUpperCase();
        if (symbolInput.value !== upper) {
          symbolInput.value = upper;
        }
        const trimmed = upper.trim();
        if (Object.prototype.hasOwnProperty.call(samplePrices, trimmed)) {
          if (nameInput && !nameInput.value.trim()) {
            nameInput.value = sampleNames[trimmed] || trimmed;
          }
          if (currentInput && !currentInput.value.trim()) {
            currentInput.value = Number(samplePrices[trimmed]).toFixed(2);
          }
        }
        showSamplePriceHint(trimmed);
        updateLiveEstimate();
      });
    }

    [qtyInput, buyInput, currentInput].forEach((inputEl) => {
      if (inputEl) {
        inputEl.addEventListener("input", updateLiveEstimate);
      }
    });

    showSamplePriceHint(symbolInput?.value || "");
    updateLiveEstimate();
  }

  /* -------------------------------------------------------------------------
     5. Stock Details: Quick Apply Sample Price
     ------------------------------------------------------------------------- */
  const applySampleBtn = document.getElementById("applySampleBtn");
  if (applySampleBtn) {
    applySampleBtn.addEventListener("click", () => {
      const targetId = applySampleBtn.getAttribute("data-target");
      const sampleVal = applySampleBtn.getAttribute("data-price");
      const targetInput = targetId ? document.getElementById(targetId) : null;
      if (targetInput && sampleVal !== null) {
        targetInput.value = Number(sampleVal).toFixed(2);
        targetInput.focus();
      }
    });
  }

  /* -------------------------------------------------------------------------
     6. Dashboard Chart.js Visualizations
     ------------------------------------------------------------------------- */
  const chartDataEl = document.getElementById("portfolio-chart-data");
  if (chartDataEl && typeof window.Chart !== "undefined") {
    let chartData = null;
    try {
      chartData = JSON.parse(chartDataEl.textContent || "{}");
    } catch (_err) {
      chartData = null;
    }

    if (chartData && Array.isArray(chartData.labels) && chartData.labels.length > 0) {
      Chart.defaults.font.family =
        "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif";
      Chart.defaults.color = "#475569";

      const palette = [
        "#1E3A8A",
        "#0F766E",
        "#2563EB",
        "#059669",
        "#D97706",
        "#4F46E5",
        "#0284C7",
        "#64748B",
      ];

      // 1) Investment vs Current Value Bar Chart
      const perfCanvas = document.getElementById("performanceBarChart");
      if (perfCanvas) {
        new Chart(perfCanvas, {
          type: "bar",
          data: {
            labels: chartData.labels,
            datasets: [
              {
                label: "Total Investment (₹)",
                data: chartData.investment_values,
                backgroundColor: "#94A3B8",
                borderRadius: 5,
                maxBarThickness: 32,
              },
              {
                label: "Current Value (₹)",
                data: chartData.current_values,
                backgroundColor: "#1D4ED8",
                borderRadius: 5,
                maxBarThickness: 32,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            plugins: {
              legend: {
                position: "top",
                align: "end",
                labels: { boxWidth: 12, usePointStyle: true, pointStyle: "circle" },
              },
              tooltip: {
                callbacks: {
                  label: (ctx) => `${ctx.dataset.label}: ${formatINR(ctx.parsed.y)}`,
                },
              },
            },
            scales: {
              x: { grid: { display: false } },
              y: {
                beginAtZero: true,
                grid: { color: "#E2E8F0" },
                ticks: {
                  callback: (val) => "₹" + Number(val).toLocaleString("en-IN"),
                },
              },
            },
          },
        });
      }

      // 2) Portfolio Distribution Doughnut Chart
      const pieCanvas = document.getElementById("distributionPieChart");
      if (pieCanvas) {
        new Chart(pieCanvas, {
          type: "doughnut",
          data: {
            labels: chartData.labels,
            datasets: [
              {
                data: chartData.distribution_values,
                backgroundColor: chartData.labels.map(
                  (_lbl, idx) => palette[idx % palette.length]
                ),
                borderColor: "#FFFFFF",
                borderWidth: 2,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "62%",
            plugins: {
              legend: {
                position: "right",
                labels: { boxWidth: 12, padding: 14, usePointStyle: true },
              },
              tooltip: {
                callbacks: {
                  label: (ctx) => {
                    const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
                    const pct = total > 0 ? ((ctx.parsed / total) * 100).toFixed(1) : "0.0";
                    return `${ctx.label}: ${formatINR(ctx.parsed)} (${pct}%)`;
                  },
                },
              },
            },
          },
        });
      }

      // 3) Profit / Loss Bar Chart
      const pnlCanvas = document.getElementById("profitLossBarChart");
      if (pnlCanvas) {
        new Chart(pnlCanvas, {
          type: "bar",
          data: {
            labels: chartData.labels,
            datasets: [
              {
                label: "Profit / Loss (₹)",
                data: chartData.profit_loss_values,
                backgroundColor: chartData.profit_loss_values.map((v) =>
                  v >= 0 ? "#059669" : "#DC2626"
                ),
                borderRadius: 5,
                maxBarThickness: 40,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: { display: false },
              tooltip: {
                callbacks: {
                  label: (ctx) => `Net P&L: ${formatINR(ctx.parsed.y, true)}`,
                },
              },
            },
            scales: {
              x: { grid: { display: false } },
              y: {
                grid: { color: "#E2E8F0" },
                ticks: {
                  callback: (val) => formatINR(Number(val), true),
                },
              },
            },
          },
        });
      }
    }
  }
})();
