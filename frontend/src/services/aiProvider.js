import { createFastApiResponse } from "./fastApi.js";

export async function createAiResponse(
  prompt,
  regenerated = false,
  onToken,
  history = [],
  signal,
  onSources
) {
  return createFastApiResponse(
    prompt,
    regenerated,
    onToken,
    history,
    signal,
    onSources
  );
}
