document.addEventListener("DOMContentLoaded", () => {
  const name = document.getElementById("id_customer_name");
  if (!name?.dataset.defaultsUrl) return;
  const fields = ["customer_category", "inquiry_source", "country", "industry", "business_type", "customs_declared"];
  const labels = { customer_category: "客户类别", inquiry_source: "询盘来源", country: "国家", industry: "行业", business_type: "业务类型", customs_declared: "是否报关" };
  const inputs = Object.fromEntries(fields.map((field) => [field, document.getElementById(`id_${field}`)]));
  const touched = new Set();
  let applyingDefaults = false;
  for (const [field, input] of Object.entries(inputs)) {
    input?.addEventListener("input", () => { if (!applyingDefaults) touched.add(field); });
    input?.addEventListener("change", () => { if (!applyingDefaults) touched.add(field); });
  }
  const button = document.createElement("button");
  button.type = "button";
  button.className = "button customer-defaults-save";
  button.textContent = "保存为客户默认资料";
  const readButton = document.createElement("button");
  readButton.type = "button";
  readButton.className = "button customer-defaults-save";
  readButton.textContent = "读取客户默认资料";
  const message = document.createElement("span");
  message.className = "customer-defaults-message";
  name.insertAdjacentElement("afterend", button);
  name.insertAdjacentElement("afterend", readButton);
  button.insertAdjacentElement("afterend", message);
  let lastName = name.value.trim();

  async function load(force = false) {
    const value = name.value.trim();
    if (!value) { message.textContent = "请先填写客户公司名称"; return; }
    if (!force && value === lastName) return;
    const params = new URLSearchParams({ customer_name: value });
    const contractId = /\/contract\/(\d+)\/change\//.exec(window.location.pathname)?.[1];
    if (contractId) params.set("contract_id", contractId);
    const response = await fetch(`${name.dataset.defaultsUrl}?${params}`, { credentials: "same-origin", cache: "no-store" });
    if (!response.ok) throw new Error("客户资料查询失败，可继续手动填写");
    const result = await response.json();
    if (name.value.trim() !== value) return;
    lastName = value;
    if (!result.found) { message.textContent = "新客户，可填写后保存默认资料"; return; }
    applyingDefaults = true;
    try {
      for (const field of fields) {
        const saved = result.values[field];
        if ((!force && touched.has(field)) || !inputs[field] || saved === null || saved === undefined || saved === "") continue;
        const value = typeof saved === "boolean" ? String(saved) : saved;
        if (inputs[field].tagName === "SELECT" && !Array.from(inputs[field].options).some(option => option.value === value)) {
          inputs[field].add(new Option(value, value));
        }
        inputs[field].value = value;
        if (field === "country") inputs[field].dispatchEvent(new Event("blur"));
      }
    } finally {
      applyingDefaults = false;
    }
    message.textContent = `已读取${result.source}，请核对后保存合同`;
  }
  readButton.addEventListener("click", async () => {
    readButton.disabled = true;
    try { await load(true); }
    catch (error) { message.textContent = error.message; }
    finally { readButton.disabled = false; }
  });
  name.addEventListener("change", () => { load().catch(() => { message.textContent = "客户资料查询失败，可继续手动填写"; }); });
  name.addEventListener("blur", () => { load().catch(() => { message.textContent = "客户资料查询失败，可继续手动填写"; }); });

  button.addEventListener("click", async () => {
    const value = name.value.trim();
    const missing = fields.filter((field) => !inputs[field]?.value.trim()).map((field) => labels[field]);
    if (!value || missing.length) {
      message.textContent = "请填写：" + [!value ? "客户公司名称" : "", ...missing].filter(Boolean).join("、");
      return;
    }
    const body = new URLSearchParams({ customer_name: value });
    for (const field of fields) body.set(field, inputs[field].value);
    button.disabled = true;
    try {
      const response = await fetch(name.dataset.defaultsUrl, {
        method: "POST", credentials: "same-origin",
        headers: { "X-CSRFToken": document.querySelector('input[name="csrfmiddlewaretoken"]')?.value || "" },
        body,
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "保存失败");
      message.textContent = "已保存为该客户的默认资料";
    } catch (error) {
      message.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
});
