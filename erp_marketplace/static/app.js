function centsToCurrency(cents) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
  }).format((cents || 0) / 100);
}

function setupLineBuilder(config) {
  const builder = document.querySelector(config.builderSelector);
  if (!builder) {
    return;
  }

  const linesContainer = document.querySelector(config.linesSelector);
  const template = document.querySelector(config.templateSelector);
  const addLineButton = document.querySelector(config.addButtonSelector);
  const subtotalNode = document.querySelector(config.subtotalSelector);
  const taxNode = document.querySelector(config.taxSelector);
  const totalNode = document.querySelector(config.totalSelector);
  const scannerInput = config.scannerSelector ? document.querySelector(config.scannerSelector) : null;
  const scannerMessage = config.scannerMessageSelector ? document.querySelector(config.scannerMessageSelector) : null;
  const taxRate = Number(builder.dataset.taxRate || "0.08");

  if (!linesContainer || !template || !addLineButton || !subtotalNode || !taxNode || !totalNode) {
    return;
  }

  const updateSummary = () => {
    let subtotalCents = 0;
    linesContainer.querySelectorAll(".invoice-row").forEach((row) => {
      const select = row.querySelector(".product-select");
      const quantity = Number(row.querySelector(".quantity-input").value || 0);
      const priceCents = Number(select.selectedOptions[0]?.dataset.priceCents || 0);
      subtotalCents += priceCents * quantity;
    });

    const taxCents = Math.round(subtotalCents * taxRate);
    subtotalNode.textContent = centsToCurrency(subtotalCents);
    taxNode.textContent = centsToCurrency(taxCents);
    totalNode.textContent = centsToCurrency(subtotalCents + taxCents);
  };

  const syncRow = (row) => {
    const select = row.querySelector(".product-select");
    const quantityInput = row.querySelector(".quantity-input");
    const stockHint = row.querySelector(".stock-hint");
    const lineTotalNode = row.querySelector(".line-total");
    const selected = select.selectedOptions[0];
    const priceCents = Number(selected?.dataset.priceCents || 0);
    const stock = Number(selected?.dataset.stock || 0);

    let quantity = Number(quantityInput.value || 0);
    if (stock > 0 && quantity > stock) {
      quantity = stock;
      quantityInput.value = String(stock);
    }

    stockHint.textContent = `Stock: ${stock}`;
    lineTotalNode.textContent = centsToCurrency(priceCents * quantity);
    updateSummary();
  };

  const bindRow = (row) => {
    row.querySelector(".product-select").addEventListener("change", () => syncRow(row));
    row.querySelector(".quantity-input").addEventListener("input", () => syncRow(row));
    row.querySelector(".remove-line").addEventListener("click", () => {
      if (linesContainer.children.length === 1) {
        row.querySelector(".product-select").value = "";
        row.querySelector(".quantity-input").value = "1";
        syncRow(row);
        return;
      }
      row.remove();
      updateSummary();
    });
    syncRow(row);
  };

  const addRow = () => {
    const fragment = template.content.cloneNode(true);
    linesContainer.appendChild(fragment);
    bindRow(linesContainer.lastElementChild);
  };

  const findOptionBySku = (skuCode) => {
    const options = linesContainer.querySelectorAll(".product-select option");
    for (const option of options) {
      if ((option.dataset.sku || "").toUpperCase() === skuCode) {
        return option;
      }
    }
    return null;
  };

  const scannerNotice = (message, isError) => {
    if (!scannerMessage) {
      return;
    }
    scannerMessage.textContent = message;
    scannerMessage.classList.toggle("scan-error", Boolean(isError));
  };

  if (scannerInput) {
    scannerInput.addEventListener("keydown", (event) => {
      if (event.key !== "Enter") {
        return;
      }
      event.preventDefault();
      const sku = scannerInput.value.trim().toUpperCase();
      if (!sku) {
        return;
      }

      let updated = false;
      linesContainer.querySelectorAll(".invoice-row").forEach((row) => {
        if (updated) {
          return;
        }
        const select = row.querySelector(".product-select");
        const selected = select.selectedOptions[0];
        if ((selected?.dataset.sku || "").toUpperCase() === sku) {
          const quantityInput = row.querySelector(".quantity-input");
          quantityInput.value = String(Number(quantityInput.value || 0) + 1);
          syncRow(row);
          scannerNotice(`Added one more ${sku} to cart.`, false);
          updated = true;
        }
      });

      if (!updated) {
        const option = findOptionBySku(sku);
        if (option) {
          addRow();
          const row = linesContainer.lastElementChild;
          const select = row.querySelector(".product-select");
          select.value = option.value;
          row.querySelector(".quantity-input").value = "1";
          syncRow(row);
          scannerNotice(`Added ${sku} to cart.`, false);
          updated = true;
        }
      }

      if (!updated) {
        scannerNotice(`SKU ${sku} is not available right now.`, true);
      }

      scannerInput.value = "";
    });
  }

  addLineButton.addEventListener("click", addRow);
  addRow();
}

function setupTokenStatusPolling() {
  const panel = document.querySelector("#token-live-panel");
  if (!panel) {
    return;
  }

  const token = panel.dataset.token;
  const statusBadge = document.querySelector("#token-status-badge");
  const messageNode = document.querySelector("#token-live-message");
  if (!token || !statusBadge || !messageNode) {
    return;
  }

  const applyStatus = (status, invoiceId) => {
    statusBadge.textContent = String(status || "queued").toUpperCase();
    statusBadge.classList.toggle("success", status === "paid");

    if (status === "paid") {
      messageNode.textContent = invoiceId
        ? `Payment completed. Invoice #${invoiceId} is generated by cashier.`
        : "Payment completed. Thank you.";
      return;
    }

    messageNode.textContent = "Waiting for cashier payment confirmation.";
  };

  applyStatus(statusBadge.dataset.status, null);
  if ((statusBadge.dataset.status || "").toLowerCase() === "paid") {
    return;
  }

  const timer = window.setInterval(async () => {
    try {
      const response = await fetch(`/self-checkout/token/${encodeURIComponent(token)}/status`, {
        cache: "no-store",
      });
      if (!response.ok) {
        return;
      }

      const payload = await response.json();
      applyStatus(payload.status, payload.invoice_id);
      if (payload.status === "paid") {
        window.clearInterval(timer);
      }
    } catch (_error) {
      // Best-effort polling only.
    }
  }, 5000);
}

document.addEventListener("DOMContentLoaded", () => {
  setupLineBuilder({
    builderSelector: "#invoice-builder",
    linesSelector: "#invoice-lines",
    templateSelector: "#invoice-row-template",
    addButtonSelector: "#add-line-item",
    subtotalSelector: "#preview-subtotal",
    taxSelector: "#preview-tax",
    totalSelector: "#preview-total",
  });

  setupLineBuilder({
    builderSelector: "#customer-checkout-builder",
    linesSelector: "#customer-lines",
    templateSelector: "#customer-row-template",
    addButtonSelector: "#add-customer-line-item",
    subtotalSelector: "#customer-subtotal",
    taxSelector: "#customer-tax",
    totalSelector: "#customer-total",
    scannerSelector: "#sku-scanner",
    scannerMessageSelector: "#scanner-message",
  });

  setupTokenStatusPolling();
});
