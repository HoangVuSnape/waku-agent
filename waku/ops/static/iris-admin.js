const statusLine = document.getElementById("status");
const createEvent = document.getElementById("create-event");
const saveButton = document.getElementById("save");

async function loadPermissions() {
  try {
    const response = await fetch("/api/iris/permissions");
    const data = await response.json();
    createEvent.checked = data.enabled.includes("create_event");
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
        enabled: {create_event: createEvent.checked}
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
