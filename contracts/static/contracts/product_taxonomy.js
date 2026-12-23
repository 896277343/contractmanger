document.addEventListener("DOMContentLoaded", () => {
  const group = document.getElementById("items-group");
  if (!group) return;
  const categories = {
    "自营仪表": ["便携仪表", "固定仪表"],
    "自营分析仪": ["便携分析仪", "固定分析仪"],
    "回收车": ["小型回收车", "中型回收车", "大型回收车", "新型绝缘气体设备", "气体再生回收车"],
    "传感器": ["氢气传感器", "六氟化硫传感器"],
    "配件/辅助设备": ["管子与接头", "抽真空装置", "小型充气/抽真空推车", "储罐"],
    "氢气设备": ["氢气设备"],
    "外购": ["便携仪表", "固定仪表", "便携分析仪", "固定分析仪"],
    "其他": ["其他"]
  };
  const keywords = {
    "便携仪表": ["PGAS"], "固定仪表": ["TGAS"], "便携分析仪": ["RA", "ZA"],
    "小型回收车": ["051"], "中型回收车": ["151"],
    "大型回收车": ["391"], "气体再生回收车": ["300"]
  };

  function fields(row) {
    return {
      category: row.querySelector('select[name$="-product_category"]'),
      subcategory: row.querySelector('select[name$="-product_subcategory"]'),
      model: row.querySelector('input[name$="-model"]')
    };
  }

  function filter(row, clearInvalid = false) {
    const { category, subcategory } = fields(row);
    if (!category || !subcategory) return;
    const allowed = categories[category.value];
    for (const option of subcategory.options) {
      // Keep the submitted selection visible after a failed save, so it can
      // be corrected without asking the user to fill the row again.
      option.hidden = !!allowed && !!option.value && !allowed.includes(option.value)
        && (clearInvalid || !option.selected);
      option.disabled = option.hidden;
    }
    if (clearInvalid && subcategory.selectedOptions[0]?.disabled) subcategory.value = "";
  }

  function match(model) {
    const text = model.toUpperCase();
    const matches = Object.entries(keywords).filter(([, patterns]) => patterns.some((word) => {
      const escaped = word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      const expression = /^[A-Z]{1,2}$/.test(word) ? `(?<![A-Z])${escaped}` : escaped;
      return new RegExp(expression).test(text);
    }));
    return matches.length === 1 ? matches[0][0] : null;
  }

  group.addEventListener("change", (event) => {
    const row = event.target.closest("tr.form-row");
    if (!row) return;
    const { category, subcategory, model } = fields(row);
    if (event.target === category) filter(row, true);
    if (event.target !== model || !subcategory) return;
    const matched = match(model.value);
    if (!matched) return;
    const owners = Object.keys(categories).filter((name) => categories[name].includes(matched));
    if (!owners.includes(category.value)) category.value = owners.length === 1 ? owners[0] : "";
    filter(row);
    subcategory.value = matched;
    subcategory.dispatchEvent(new Event("change", { bubbles: true }));
  });

  group.addEventListener("input", (event) => {
    if (event.target.matches('input[name$="-model"]')) event.target.dispatchEvent(new Event("change", { bubbles: true }));
  });
  const tbody = group.querySelector("table tbody");
  if (tbody) {
    new MutationObserver(() => tbody.querySelectorAll("tr.form-row").forEach(filter)).observe(tbody, { childList: true });
    tbody.querySelectorAll("tr.form-row").forEach(filter);
  }
});
