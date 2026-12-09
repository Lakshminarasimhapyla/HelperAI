import { memo, useState } from "react";
import ReactMarkdown from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import remarkGfm from "remark-gfm";
import { Bot, Copy, Flag, Globe2, RefreshCw, ThumbsDown, ThumbsUp, UserRound } from "lucide-react";
import { useChat } from "../context/ChatContext.jsx";
import { formatTime } from "../utils/date.js";
import { normalizeWebSources, remarkSourceCitations } from "../utils/webSources.js";

function ChatMessage({ message }) {
  const [reportOpen, setReportOpen] = useState(false);
  const [reportReason, setReportReason] = useState("inaccurate");
  const [reportDetails, setReportDetails] = useState("");
  const isUser = message.role === "user";
  const sources = message.webSearchUsed
    ? normalizeWebSources(message.sources)
    : [];
  const retrievedAt = message.retrievedAt && Number.isFinite(Date.parse(message.retrievedAt))
    ? new Date(message.retrievedAt).toLocaleString(undefined, {
      timeZone: "UTC",
      timeZoneName: "short"
    })
    : null;
  const sourceIdPrefix = `answer-source-${message.id}-`;
  const feedback = message.feedback;
  const { copyMessage, regenerateLastResponse, saveAnswerFeedback } = useChat();

  async function submitReport(event) {
    event.preventDefault();
    const saved = await saveAnswerFeedback(message.id, {
      rating: "not_helpful",
      reason: reportReason,
      details: reportDetails.trim()
    });
    if (saved) {
      setReportOpen(false);
    }
  }

  return (
    <article className={`group flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}>
      {!isUser ? (
        <div className="mt-1 grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-gradient-to-br from-cyan-400 to-violet-500 text-white shadow-glow">
          <Bot size={18} />
        </div>
      ) : null}

      <div className={`max-w-[86%] sm:max-w-[78%] ${isUser ? "order-first" : ""}`}>
        <div className={`rounded-2xl border px-4 py-3 shadow-lg backdrop-blur-xl ${isUser ? "rounded-tr-md border-blue-400/30 bg-blue-600 text-white" : "rounded-tl-md border-slate-200/70 bg-white/82 text-slate-800 dark:border-white/10 dark:bg-white/[0.07] dark:text-slate-100"}`}>
          <div className={`prose prose-sm max-w-none ${isUser ? "prose-invert" : "dark:prose-invert"} prose-pre:rounded-lg prose-pre:border prose-pre:border-white/10 prose-pre:bg-slate-950`}>
            <ReactMarkdown
              remarkPlugins={[remarkGfm, [remarkSourceCitations, { sourceCount: sources.length, sourceIdPrefix }]]}
              rehypePlugins={[rehypeHighlight]}
              components={{
                a: ({ href = "", children, ...props }) => (
                  <a
                    {...props}
                    href={href}
                    className={href.startsWith("#")
                      ? "font-semibold text-cyan-700 underline underline-offset-2 dark:text-cyan-300"
                      : undefined}
                    target={href.startsWith("#") ? undefined : "_blank"}
                    rel={href.startsWith("#") ? undefined : "noopener noreferrer"}
                  >
                    {children}
                  </a>
                )
              }}
            >
              {message.content || " "}
            </ReactMarkdown>
          </div>
        </div>

        {message.webSearchUsed ? (
          <section className="mt-3 rounded-xl border border-cyan-500/20 bg-cyan-500/5 p-3" aria-label="Web search sources">
            <p className="mb-1 flex items-center gap-2 text-xs font-semibold text-cyan-700 dark:text-cyan-300">
              <Globe2 size={14} />
              Web search{retrievedAt ? ` · Retrieved ${retrievedAt}` : ""}
            </p>
            {sources.length > 0 ? (
              <>
                <p className="mb-2 text-xs text-slate-500 dark:text-slate-400">
                  Sources used · citation numbers in the answer link here
                </p>
                <ol className="space-y-2">
                  {sources.map((source, index) => {
                    const sourceNumber = index + 1;
                    return (
                      <li
                        className="flex scroll-mt-24 gap-2"
                        id={`${sourceIdPrefix}${sourceNumber}`}
                        key={source.url}
                      >
                        <span className="grid h-5 w-5 shrink-0 place-items-center rounded-full bg-cyan-500/10 text-[11px] font-bold text-cyan-800 dark:text-cyan-200">
                          {sourceNumber}
                        </span>
                        <div className="min-w-0">
                          <a
                            className="text-sm font-medium text-cyan-700 underline decoration-cyan-500/40 underline-offset-2 hover:text-cyan-900 dark:text-cyan-300 dark:hover:text-cyan-100"
                            href={source.url}
                            target="_blank"
                            rel="noopener noreferrer"
                          >
                            {source.title}
                          </a>
                          {source.sourceName || source.publishedAt ? (
                            <p className="text-xs text-slate-500 dark:text-slate-400">
                              {source.sourceName}{source.sourceName && source.publishedAt ? " · " : ""}
                              {source.publishedAt ? `Published ${source.publishedAt}` : ""}
                            </p>
                          ) : null}
                          {source.snippet ? (
                            <p className="mt-0.5 line-clamp-2 text-xs text-slate-500 dark:text-slate-400">
                              {source.snippet}
                            </p>
                          ) : null}
                        </div>
                      </li>
                    );
                  })}
                </ol>
              </>
            ) : <p className="text-xs text-slate-500 dark:text-slate-400">No usable source links were returned.</p>}
          </section>
        ) : null}

        <div className={`mt-2 flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400 ${isUser ? "justify-end" : "justify-start"}`}>
          <span>{formatTime(message.createdAt)}</span>
          {message.isStreaming ? <span className="text-cyan-500">streaming</span> : null}
          <button className="rounded-md p-1 opacity-0 transition hover:bg-slate-900/5 group-hover:opacity-100 dark:hover:bg-white/10" type="button" onClick={() => copyMessage(message.content)} aria-label="Copy message">
            <Copy size={14} />
          </button>
          {!isUser && !message.isStreaming ? (
            <>
              <button
                className={`rounded-md p-1 transition hover:bg-slate-900/5 dark:hover:bg-white/10 ${feedback?.rating === "helpful" ? "text-emerald-600 dark:text-emerald-400" : "opacity-70 sm:opacity-0 sm:group-hover:opacity-100 focus-visible:opacity-100"}`}
                type="button"
                onClick={() => saveAnswerFeedback(message.id, { rating: "helpful" })}
                aria-label="Mark answer helpful"
                aria-pressed={feedback?.rating === "helpful"}
                title="Helpful"
              >
                <ThumbsUp size={14} />
              </button>
              <button
                className={`rounded-md p-1 transition hover:bg-slate-900/5 dark:hover:bg-white/10 ${feedback?.rating === "not_helpful" ? "text-amber-600 dark:text-amber-400" : "opacity-70 sm:opacity-0 sm:group-hover:opacity-100 focus-visible:opacity-100"}`}
                type="button"
                onClick={() => setReportOpen((open) => !open)}
                aria-label="Give feedback about answer"
                aria-expanded={reportOpen}
                title="Answer feedback"
              >
                <ThumbsDown size={14} />
              </button>
              <button className="rounded-md p-1 opacity-0 transition hover:bg-slate-900/5 group-hover:opacity-100 dark:hover:bg-white/10" type="button" onClick={regenerateLastResponse} aria-label="Regenerate response">
                <RefreshCw size={14} />
              </button>
            </>
          ) : null}
        </div>

        {!isUser && !message.isStreaming && reportOpen ? (
          <form onSubmit={submitReport} className="mt-2 space-y-2 rounded-xl border border-slate-200 bg-white p-3 text-slate-700 shadow-sm dark:border-white/10 dark:bg-slate-900 dark:text-slate-200">
            <label className="block text-xs font-semibold" htmlFor={`feedback-reason-${message.id}`}>
              What should HelperAI improve?
            </label>
            <select
              id={`feedback-reason-${message.id}`}
              className="w-full rounded-lg border border-slate-200 bg-transparent px-3 py-2 text-sm dark:border-white/10"
              value={reportReason}
              onChange={(event) => setReportReason(event.target.value)}
            >
              <option value="inaccurate">The answer seems inaccurate</option>
              <option value="outdated">The information may be outdated</option>
              <option value="poor_sources">The sources do not support the answer</option>
              <option value="other">Something else</option>
            </select>
            <textarea
              className="w-full resize-y rounded-lg border border-slate-200 bg-transparent px-3 py-2 text-sm dark:border-white/10"
              rows={2}
              maxLength={1000}
              placeholder="Add details (optional)"
              value={reportDetails}
              onChange={(event) => setReportDetails(event.target.value)}
            />
            <div className="flex items-center justify-between gap-3">
              <span className="text-[11px] text-slate-500 dark:text-slate-400">Saved with this conversation</span>
              <button className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white dark:bg-white dark:text-slate-950" type="submit">
                <Flag size={12} /> Save feedback
              </button>
            </div>
          </form>
        ) : null}
        {!isUser && !message.isStreaming && feedback ? (
          <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400" role="status">
            {feedback.reason ? "Feedback saved with this conversation." : feedback.rating === "helpful" ? "Marked helpful." : "Marked for review in this conversation."}
          </p>
        ) : null}
      </div>

      {isUser ? (
        <div className="mt-1 grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-slate-900 text-white dark:bg-white dark:text-slate-950">
          <UserRound size={18} />
        </div>
      ) : null}
    </article>
  );
}

export default memo(ChatMessage);
