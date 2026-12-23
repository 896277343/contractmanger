document.addEventListener("click", async (event) => {
  const button = event.target.closest(".inline-delete-now");
  if (!button) return;
  event.preventDefault();
  const name = button.closest("tr")?.querySelector('input[name$="-product_name"], input[name$="-name"], input[name$="-number"]')?.value || "这条记录";
  if (!window.confirm(`确定立即删除“${name}”吗？未保存的页面修改会丢失；重新同步 OA 可以补回该行。`)) return;
  const csrf = document.querySelector('input[name="csrfmiddlewaretoken"]')?.value;
  button.disabled = true;
  try {
    const response = await fetch(button.dataset.url, {
      method: "POST", credentials: "same-origin", headers: { "X-CSRFToken": csrf || "" }
    });
    if (!response.ok) throw new Error(`删除失败（HTTP ${response.status}）`);
    window.location.reload();
  } catch (error) {
    button.disabled = false;
    window.alert(error.message);
  }
});
