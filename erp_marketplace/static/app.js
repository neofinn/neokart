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

function setupMarketplaceSearch() {
  const searchInput = document.querySelector("#marketplace-store-search");
  const cards = document.querySelectorAll(".storefront-discovery-card");
  if (!searchInput || cards.length === 0) {
    return;
  }

  const applyFilter = () => {
    const query = searchInput.value.trim().toLowerCase();
    cards.forEach((card) => {
      const haystack = String(card.dataset.search || "").toLowerCase();
      card.hidden = Boolean(query) && !haystack.includes(query);
    });
  };

  searchInput.addEventListener("input", applyFilter);
}

function setupMarketplaceCart() {
  const form = document.querySelector("#marketplace-cart-form");
  if (!form) {
    return;
  }

  const cart = new Map();
  const linesNode = document.querySelector("#marketplace-cart-lines");
  const emptyNode = document.querySelector("#marketplace-cart-empty");
  const hiddenFieldsNode = document.querySelector("#marketplace-cart-hidden-fields");
  const countNode = document.querySelector("#marketplace-cart-count");
  const subtotalNode = document.querySelector("#marketplace-cart-subtotal");
  const taxNode = document.querySelector("#marketplace-cart-tax");
  const totalNode = document.querySelector("#marketplace-cart-total");
  const submitButton = document.querySelector("#marketplace-token-button");
  const taxRate = Number(form.dataset.taxRate || "0.08");

  if (!linesNode || !hiddenFieldsNode || !countNode || !subtotalNode || !taxNode || !totalNode || !submitButton) {
    return;
  }

  const totals = () => {
    let itemCount = 0;
    let subtotalCents = 0;
    cart.forEach((item) => {
      itemCount += item.quantity;
      subtotalCents += item.priceCents * item.quantity;
    });
    const taxCents = Math.round(subtotalCents * taxRate);
    return { itemCount, subtotalCents, taxCents, totalCents: subtotalCents + taxCents };
  };

  const setButtonState = () => {
    submitButton.disabled = cart.size === 0;
  };

  const renderHiddenFields = () => {
    hiddenFieldsNode.textContent = "";
    cart.forEach((item) => {
      const productInput = document.createElement("input");
      productInput.type = "hidden";
      productInput.name = "product_id";
      productInput.value = item.id;

      const quantityInput = document.createElement("input");
      quantityInput.type = "hidden";
      quantityInput.name = "quantity";
      quantityInput.value = String(item.quantity);

      hiddenFieldsNode.append(productInput, quantityInput);
    });
  };

  const renderCart = () => {
    linesNode.textContent = "";
    cart.forEach((item) => {
      const row = document.createElement("article");
      row.className = "marketplace-cart-line";

      const copy = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = item.name;
      const meta = document.createElement("span");
      meta.textContent = `${item.sku} - ${centsToCurrency(item.priceCents)} each`;
      copy.append(title, meta);

      const controls = document.createElement("div");
      controls.className = "quantity-stepper";

      const decrement = document.createElement("button");
      decrement.type = "button";
      decrement.textContent = "-";
      decrement.setAttribute("aria-label", `Remove one ${item.name}`);
      decrement.addEventListener("click", () => {
        item.quantity -= 1;
        if (item.quantity <= 0) {
          cart.delete(item.id);
        }
        renderCart();
      });

      const quantity = document.createElement("span");
      quantity.textContent = String(item.quantity);

      const increment = document.createElement("button");
      increment.type = "button";
      increment.textContent = "+";
      increment.setAttribute("aria-label", `Add one ${item.name}`);
      increment.disabled = item.quantity >= item.stock;
      increment.addEventListener("click", () => {
        if (item.quantity < item.stock) {
          item.quantity += 1;
          renderCart();
        }
      });

      controls.append(decrement, quantity, increment);
      row.append(copy, controls);
      linesNode.append(row);
    });

    const currentTotals = totals();
    countNode.textContent = String(currentTotals.itemCount);
    subtotalNode.textContent = centsToCurrency(currentTotals.subtotalCents);
    taxNode.textContent = centsToCurrency(currentTotals.taxCents);
    totalNode.textContent = centsToCurrency(currentTotals.totalCents);
    if (emptyNode) {
      emptyNode.hidden = cart.size > 0;
    }
    renderHiddenFields();
    setButtonState();
  };

  document.querySelectorAll(".marketplace-add-to-cart").forEach((button) => {
    button.addEventListener("click", () => {
      const id = button.dataset.productId;
      const stock = Number(button.dataset.stock || 0);
      const existing = cart.get(id);

      if (existing) {
        if (existing.quantity < existing.stock) {
          existing.quantity += 1;
        }
        renderCart();
        return;
      }

      if (stock <= 0) {
        return;
      }

      cart.set(id, {
        id,
        name: button.dataset.name || "Product",
        sku: button.dataset.sku || "",
        priceCents: Number(button.dataset.priceCents || 0),
        stock,
        quantity: 1,
      });
      renderCart();
    });
  });

  form.addEventListener("submit", (event) => {
    renderHiddenFields();
    if (cart.size === 0) {
      event.preventDefault();
    }
  });

  renderCart();
}

function registerMarketplaceShell() {
  if (!("serviceWorker" in navigator)) {
    return;
  }

  navigator.serviceWorker.register("/service-worker.js").catch(() => {
    // The app remains usable without offline support.
  });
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
  setupMarketplaceSearch();
  setupMarketplaceCart();
  registerMarketplaceShell();
});
