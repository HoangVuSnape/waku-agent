const statusLine = document.getElementById("status");
const actions = ["create_event", "edit_event", "delete_event"];
const saveButton = document.getElementById("save");
const pendingWarning = document.getElementById("pending-warning");

async function loadPermissions() {
  try {
    const response = await fetch("/api/iris/permissions");
    const data = await response.json();
    for (const action of actions) {
      document.getElementById(action).checked = data.enabled.includes(action);
    }
    pendingWarning.textContent = data.confirmation?.warning || "";
    pendingWarning.hidden = !data.confirmation?.warning;
    statusLine.textContent = "Đã tải quyền voice";
  } catch (error) {
    statusLine.textContent = "Không tải được quyền voice";
  }
}

saveButton.addEventListener("click", async () => {
  saveButton.disabled = true;
  statusLine.textContent = "Đang lưu";
  try {
    const response = await fetch("/api/iris/permissions", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        enabled: Object.fromEntries(actions.map(action =>
          [action, document.getElementById(action).checked]))
      })
    });
    const result = await response.json();
    if (!response.ok || result.error) throw new Error(result.error || "save failed");
    statusLine.textContent = "Đã lưu quyền voice";
  } catch (error) {
    statusLine.textContent = "Không lưu được quyền voice";
  } finally {
    saveButton.disabled = false;
  }
});

void loadPermissions();
