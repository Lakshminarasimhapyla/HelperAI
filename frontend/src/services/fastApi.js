export async function readSseResponse(response, onToken, onSources) {
  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || `FastAPI request failed with status ${response.status}.`);
  }

  const reader = response.body?.getReader();

  if (!reader) {
    throw new Error("This browser could not read the streaming response.");
  }

  const decoder = new TextDecoder();
  let buffer = "";
  let fullText = "";

  while (true) {
    const { done, value } = await reader.read();

    if (done) {
      break;
    }

    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() || "";

    for (const part of parts) {
      const line = part
        .split("\n")
        .find((item) => item.startsWith("data: "));

      if (!line) {
        continue;
      }

      const payload = JSON.parse(line.slice(6));
      if (payload.error) {
        throw new Error(payload.error);
      }
      if (payload.webSearchUsed && Array.isArray(payload.sources)) {
        onSources?.(payload.sources, payload.retrievedAt);
      }
      const token = payload.token || "";

      if (token) {
        fullText += token;
        onToken?.(token, fullText);
      }
    }
  }

  if (!fullText.trim()) {
    throw new Error("The AI provider returned an empty response.");
  }

  return fullText.trim();
}

export async function createFastApiResponse(
  prompt,
  regenerated = false,
  onToken,
  history = [],
  signal,
  onSources
) {
  const response = await fetch("/api/chat", {
    method: "POST",
    credentials: "include",
    signal,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message: prompt,
      regenerated,
      history
    })
  });

  return readSseResponse(response, onToken, onSources);
}
