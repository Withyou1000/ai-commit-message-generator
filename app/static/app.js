const diffInput = document.querySelector("#diffInput");
const scopeInput = document.querySelector("#scopeInput");
const output = document.querySelector("#output");
const statusText = document.querySelector("#status");
const buttons = [...document.querySelectorAll("button")];

function buildPayload() {
  return {
    diff: diffInput.value,
    scope_hint: scopeInput.value.trim() || null,
  };
}

function setBusy(isBusy, text) {
  statusText.textContent = text;
  buttons.forEach((button) => {
    button.disabled = isBusy;
  });
}

function requireDiff() {
  if (diffInput.value.trim()) {
    return true;
  }

  output.textContent = "请先粘贴 git diff。";
  statusText.textContent = "缺少输入";
  diffInput.focus();
  return false;
}

async function postJson(path) {
  const response = await fetch(path, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(buildPayload()),
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.detail || "请求失败");
  }

  return data;
}

document.querySelector("#textBtn").addEventListener("click", async () => {
  if (!requireDiff()) return;

  setBusy(true, "生成中");
  output.textContent = "";

  try {
    const data = await postJson("/commit/text");
    output.textContent = data.message;
    setBusy(false, data.truncated ? "已截断输入" : "生成完成");
  } catch (error) {
    output.textContent = String(error.message || error);
    setBusy(false, "出错了");
  }
});

document.querySelector("#jsonBtn").addEventListener("click", async () => {
  if (!requireDiff()) return;

  setBusy(true, "生成中");
  output.textContent = "";

  try {
    const data = await postJson("/commit/json");
    output.textContent = JSON.stringify(data, null, 2);
    setBusy(false, data.truncated ? "已截断输入" : "生成完成");
  } catch (error) {
    output.textContent = String(error.message || error);
    setBusy(false, "出错了");
  }
});

document.querySelector("#streamBtn").addEventListener("click", async () => {
  if (!requireDiff()) return;

  setBusy(true, "流式生成中");
  output.textContent = "";

  try {
    const response = await fetch("/commit/stream", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(buildPayload()),
    });

    if (!response.ok || !response.body) {
      throw new Error("流式请求失败");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split("\n\n");
      buffer = events.pop() || "";

      for (const event of events) {
        const lines = event.split("\n");
        const eventName = lines.find((line) => line.startsWith("event:"))?.replace("event:", "").trim();
        const data = lines
          .filter((line) => line.startsWith("data:"))
          .map((line) => line.replace("data:", "").trimStart())
          .join("\n");

        if (eventName === "error") {
          throw new Error(data);
        }

        if (eventName === "done" || data === "[DONE]") {
          setBusy(false, "生成完成");
          return;
        }

        output.textContent += data;
      }
    }

    setBusy(false, "生成完成");
  } catch (error) {
    output.textContent = String(error.message || error);
    setBusy(false, "出错了");
  }
});

