document.addEventListener("DOMContentLoaded", () => {
  const group = document.getElementById("items-group");
  const table = group?.querySelector("table");
  if (!table) return;

  const amountInput = document.getElementById("id_amount");
  const freightInput = document.getElementById("id_freight");
  const headings = Array.from(table.querySelectorAll("thead th"));
  const amountColumn = headings.findIndex((heading) => heading.textContent.includes("行金额(原币)"));
  const subtotalRow = document.createElement("tr");
  subtotalRow.className = "line-items-subtotal";
  if (amountColumn > 0) {
    const label = document.createElement("td");
    label.colSpan = amountColumn;
    label.className = "line-items-subtotal-label";
    label.textContent = "行金额(原币)小计";
    subtotalRow.appendChild(label);
  }
  const subtotalCell = document.createElement("td");
  subtotalCell.innerHTML = '<output id="line-items-subtotal-value">0.00</output>';
  subtotalRow.appendChild(subtotalCell);
  if (amountColumn < headings.length - 1) {
    const remaining = document.createElement("td");
    remaining.colSpan = headings.length - amountColumn - 1;
    subtotalRow.appendChild(remaining);
  }
  table.createTFoot().appendChild(subtotalRow);
  const subtotal = document.getElementById("line-items-subtotal-value");

  function refresh() {
    let amount = 0;
    let freight = 0;
    let hasAmount = false;
    let hasFreight = false;
    for (const row of table.querySelectorAll("tbody tr.form-row")) {
      if (row.classList.contains("empty-form") || row.querySelector('input[name$="-DELETE"]')?.checked) continue;
      const lineInput = row.querySelector('input[name$="-line_amount"]');
      const raw = lineInput?.value.replaceAll(",", "").trim();
      if (!raw || !Number.isFinite(Number(raw))) continue;
      const value = Number(raw);
      amount += value;
      hasAmount = true;
      const name = row.querySelector('input[name$="-product_name"]')?.value || "";
      if (name.includes("运费")) {
        freight += value;
        hasFreight = true;
      }
    }
    subtotal.textContent = hasAmount ? amount.toFixed(2) : "0.00";
    if (amountInput) amountInput.value = hasAmount ? amount.toFixed(2) : "";
    if (freightInput) freightInput.value = hasFreight ? freight.toFixed(2) : "";
  }

  if (amountColumn >= 0) {
    group.addEventListener("input", refresh);
    group.addEventListener("change", refresh);
    new MutationObserver(refresh).observe(table.tBodies[0], { childList: true });
    refresh();
  }
});
