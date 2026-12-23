document.addEventListener("DOMContentLoaded", () => {
  const main = document.getElementById("content-main");
  const note = main?.querySelector(".errornote");
  if (!note) return;

  const errors = Array.from(main.querySelectorAll("ul.errorlist"))
    .filter((list) => list.querySelector("li") && !list.closest("#contract-error-summary"));
  if (!errors.length) return;

  function describe(list) {
    const group = list.closest(".inline-group");
    if (group) {
      const section = group.querySelector("h2")?.textContent.trim() || group.id.replace(/-group$/, "");
      const row = list.closest("tr.form-row");
      const rows = row ? Array.from(row.parentElement.querySelectorAll("tr.form-row:not(.empty-form)")) : [];
      const position = row?.querySelector('input[name$="-position"]')?.value;
      const rowLabel = row ? `第 ${position || rows.indexOf(row) + 1} 行` : "";
      const cell = list.closest("td, th");
      const field = Array.from(cell?.classList || []).find((name) => name.startsWith("field-"))?.slice(6);
      const heading = field ? group.querySelector(`th.column-${field}`)?.textContent.trim() : "";
      return [section, rowLabel, heading].filter(Boolean).join(" · ");
    }
    const fieldset = list.closest("fieldset");
    const section = fieldset?.querySelector("h2, summary")?.textContent.trim() || "合同信息";
    const label = list.closest(".form-row")?.querySelector("label")?.textContent.trim().replace(/\s*\*$/, "");
    return [section, label].filter(Boolean).join(" · ");
  }

  const summary = document.createElement("div");
  summary.id = "contract-error-summary";
  summary.setAttribute("role", "alert");
  const title = document.createElement("strong");
  title.textContent = "请修改以下错误后再保存：";
  const entries = document.createElement("ol");
  summary.append(title, entries);

  for (const list of errors) {
    const details = list.closest("details");
    if (details) details.open = true;
    list.classList.add("contract-error-target");
    const message = Array.from(list.children).filter((item) => item.tagName === "LI")
      .map((item) => item.textContent.trim()).join("；");
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = "#";
    link.textContent = `${describe(list)}：${message}`;
    link.addEventListener("click", (event) => {
      event.preventDefault();
      list.closest("details")?.setAttribute("open", "");
      list.scrollIntoView({ behavior: "smooth", block: "center", inline: "center" });
      list.closest("td, .form-row")?.querySelector("input:not([type=hidden]), select, textarea")?.focus({ preventScroll: true });
    });
    item.append(link);
    entries.append(item);
  }
  note.insertAdjacentElement("afterend", summary);
});
