document.addEventListener("DOMContentLoaded", () => {
  const name = document.getElementById("id_customer_name");
  if (!name?.dataset.defaultsUrl) return;
  const fields = ["customer_category", "inquiry_source", "country", "industry"];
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
  const message = document.createElement("span");
  message.className = "customer-defaults-message";
  name.insertAdjacentElement("afterend", button);
  button.insertAdjacentElement("afterend", message);
  let lastName = name.value.trim();

  async function load() {
    const value = name.value.trim();
    if (!value || value === lastName) return;
    lastName = value;
    const response = await fetch(`${name.dataset.defaultsUrl}?customer_name=${encodeURIComponent(value)}`, { credentials: "same-origin" });
    if (!response.ok) return;
    const result = await response.json();
    if (name.value.trim() !== value) return;
    if (!result.found) { message.textContent = "新客户，可填写后保存默认资料"; return; }
    applyingDefaults = true;
    try {
      for (const field of fields) {
        if (touched.has(field) || !inputs[field] || !result.values[field]) continue;
        inputs[field].value = result.values[field];
        if (field === "country") inputs[field].dispatchEvent(new Event("blur"));
      }
    } finally {
      applyingDefaults = false;
    }
    message.textContent = `已带出${result.source}，请核对`;
  }
  name.addEventListener("change", () => { load().catch(() => { message.textContent = "客户资料查询失败，可继续手动填写"; }); });
  name.addEventListener("blur", () => { load().catch(() => { message.textContent = "客户资料查询失败，可继续手动填写"; }); });

  button.addEventListener("click", async () => {
    const value = name.value.trim();
    if (!value || fields.some((field) => !inputs[field]?.value.trim())) {
      message.textContent = "请先填写客户名称及四项默认资料";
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
