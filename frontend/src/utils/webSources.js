export function normalizeWebSources(sources) {
  if (!Array.isArray(sources)) {
    return [];
  }

  return sources.flatMap((source) => {
    if (!source || typeof source.url !== "string") {
      return [];
    }

    try {
      const url = new URL(source.url);
      if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) {
        return [];
      }

      return [{
        title: typeof source.title === "string" && source.title.trim()
          ? source.title.trim()
          : url.hostname,
        url: url.href,
        snippet: typeof source.snippet === "string" ? source.snippet.trim() : "",
        sourceName: typeof source.sourceName === "string" ? source.sourceName.trim() : "",
        publishedAt: typeof source.publishedAt === "string" ? source.publishedAt.trim() : ""
      }];
    } catch (error) {
      if (error instanceof TypeError) {
        return [];
      }
      throw error;
    }
  });
}

export function remarkSourceCitations({ sourceCount, sourceIdPrefix }) {
  return (tree) => linkifyCitations(tree, sourceCount, sourceIdPrefix);
}

function linkifyCitations(node, sourceCount, sourceIdPrefix) {
  if (!Array.isArray(node.children)) {
    return;
  }

  const children = [];
  for (const child of node.children) {
    if (child.type !== "text" || typeof child.value !== "string") {
      if (child.type !== "link" && child.type !== "linkReference") {
        linkifyCitations(child, sourceCount, sourceIdPrefix);
      }
      children.push(child);
      continue;
    }

    const citationPattern = /\[(\d+)\]/g;
    let lastIndex = 0;
    let match;
    while ((match = citationPattern.exec(child.value))) {
      const sourceNumber = Number(match[1]);
      if (sourceNumber < 1 || sourceNumber > sourceCount) {
        continue;
      }

      if (match.index > lastIndex) {
        children.push({ type: "text", value: child.value.slice(lastIndex, match.index) });
      }
      children.push({
        type: "link",
        url: `#${sourceIdPrefix}${sourceNumber}`,
        children: [{ type: "text", value: match[0] }]
      });
      lastIndex = match.index + match[0].length;
    }

    if (lastIndex < child.value.length) {
      children.push({ type: "text", value: child.value.slice(lastIndex) });
    } else if (lastIndex === 0) {
      children.push(child);
    }
  }

  node.children = children;
}
