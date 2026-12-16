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

  function scaled(value, places) {
    const match = /^(-?)(\d+)(?:\.(\d+))?$/.exec(value.replaceAll(",", "").trim());
    if (!match || (match[3] || "").length > places) return null;
    const units = BigInt(match[2]) * 10n ** BigInt(places);
    const fraction = BigInt((match[3] || "").padEnd(places, "0") || "0");
    return (match[1] ? -1n : 1n) * (units + fraction);
  }

  function money(cents) {
    const absolute = cents < 0n ? -cents : cents;
    return `${cents < 0n ? "-" : ""}${absolute / 100n}.${String(absolute % 100n).padStart(2, "0")}`;
  }

  function refresh() {
    let amount = 0n;
    let freight = 0n;
    let hasAmount = false;
    let hasFreight = false;
    for (const row of table.querySelectorAll("tbody tr.form-row")) {
      if (row.classList.contains("empty-form") || row.querySelector('input[name$="-DELETE"]')?.checked) continue;
      const lineInput = row.querySelector('input[name$="-line_amount"]');
      if (!lineInput) continue;
      const quantity = scaled(row.querySelector('input[name$="-quantity"]')?.value || "", 3);
      const price = scaled(row.querySelector('input[name$="-sale_price"]')?.value || "", 2);
      if (quantity !== null && price !== null) {
        const product = quantity * price;
        const rounded = (product < 0n ? -((-product + 500n) / 1000n) : (product + 500n) / 1000n);
        lineInput.value = money(rounded);
      }
      const value = scaled(lineInput.value, 2);
      if (value === null) continue;
      amount += value;
      hasAmount = true;
      const name = row.querySelector('input[name$="-product_name"]')?.value || "";
      if (name.includes("运费")) {
        freight += value;
        hasFreight = true;
      }
    }
    subtotal.textContent = hasAmount ? money(amount) : "0.00";
    if (amountInput) amountInput.value = hasAmount ? money(amount) : "";
    if (freightInput) freightInput.value = hasFreight ? money(freight) : "";
  }

  if (amountColumn >= 0) {
    group.addEventListener("input", refresh);
    group.addEventListener("change", refresh);
    new MutationObserver(refresh).observe(table.tBodies[0], { childList: true });
    refresh();
  }
});
