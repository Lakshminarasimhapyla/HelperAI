import assert from "node:assert/strict";
import test from "node:test";

import { readSseResponse } from "../services/fastApi.js";
import { normalizeWebSources } from "./webSources.js";

test("keeps safe web source links and drops unsafe URLs", () => {
  const sources = normalizeWebSources([
    {
      title: "Current release",
      url: "https://example.com/releases",
      snippet: "Version details",
      sourceName: "example.com",
      publishedAt: "2026-12-05"
    },
    { title: "Unsafe", url: "javascript:alert(1)" },
    { title: "Credential URL", url: "https://user:pass@example.com/" },
    { title: "Missing URL" }
  ]);

  assert.deepEqual(sources, [
    {
      title: "Current release",
      url: "https://example.com/releases",
      snippet: "Version details",
      sourceName: "example.com",
      publishedAt: "2026-12-05"
    }
  ]);
});

test("forwards search sources from the chat SSE stream", async () => {
  const source = {
    title: "Current release",
    url: "https://example.com/releases",
    snippet: "Version details",
    sourceName: "example.com",
    publishedAt: "2026-12-05"
  };
  const retrievedAt = "2026-12-06T07:40:00+00:00";
  const response = new Response(
    `data: ${JSON.stringify({ webSearchUsed: true, sources: [source], retrievedAt })}\n\n` +
    `data: ${JSON.stringify({ token: "Answer" })}\n\n`,
    { headers: { "Content-Type": "text/event-stream" } }
  );
  const receivedSources = [];
  let receivedAt;

  const answer = await readSseResponse(
    response,
    () => {},
    (sources, timestamp) => {
      receivedSources.push(...normalizeWebSources(sources));
      receivedAt = timestamp;
    }
  );

  assert.equal(answer, "Answer");
  assert.deepEqual(receivedSources, [source]);
  assert.equal(receivedAt, retrievedAt);
});

test("surfaces search errors received from the chat SSE stream", async () => {
  const response = new Response(
    `data: ${JSON.stringify({ error: "Daily web-search limit reached" })}\n\n`,
    { headers: { "Content-Type": "text/event-stream" } }
  );

  await assert.rejects(
    readSseResponse(response),
    { message: "Daily web-search limit reached" }
  );
});
