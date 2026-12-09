import { AnimatePresence, motion } from "framer-motion";
import { Bell, Database, KeyRound, ShieldCheck, X } from "lucide-react";
import { useTheme } from "../context/ThemeContext.jsx";

export default function SettingsModal({ isOpen, onClose }) {
  const { theme, toggleTheme } = useTheme();
  return (
    <AnimatePresence>
      {isOpen ? (
        <motion.div className="fixed inset-0 z-50 grid place-items-center p-4" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
          <button className="absolute inset-0 bg-slate-950/70 backdrop-blur-sm" type="button" onClick={onClose} aria-label="Close settings" />
          <motion.section
            className="glass-panel relative w-full max-w-lg rounded-2xl p-5"
            initial={{ opacity: 0, scale: 0.96, y: 20 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 20 }}
            role="dialog"
            aria-modal="true"
            aria-labelledby="settings-title"
          >
            <div className="flex items-center justify-between">
              <div>
                <h2 id="settings-title" className="text-lg font-bold">Settings</h2>
                <p className="text-sm text-slate-500 dark:text-slate-400">HelperAI preferences.</p>
              </div>
              <button className="icon-button" type="button" onClick={onClose} aria-label="Close settings">
                <X size={18} />
              </button>
            </div>

            <div className="mt-5 space-y-3">
              <SettingRow icon={ShieldCheck} title="AI provider" text="Gemini with Tavily search for current information." />
              <SettingRow icon={ShieldCheck} title="Theme" text={`Currently using ${theme} mode`}>
                <button className="rounded-lg bg-slate-900 px-3 py-2 text-sm font-semibold text-white dark:bg-white dark:text-slate-950" type="button" onClick={toggleTheme}>
                  Toggle
                </button>
              </SettingRow>
              <SettingRow icon={KeyRound} title="API keys" text="Gemini uses GEMINI_API_KEY on the FastAPI server. It is never placed in React code." />
              <SettingRow icon={Database} title="Memory" text="Chats and messages are persisted in MongoDB through FastAPI." />
              <SettingRow icon={Bell} title="Notifications" text="Badges and toast feedback are enabled." />
            </div>
          </motion.section>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}

function SettingRow({ icon: Icon, title, text, children }) {
  return (
    <div className="flex items-center gap-3 rounded-xl border border-slate-200/70 bg-white/60 p-3 dark:border-white/10 dark:bg-white/5">
      <div className="grid h-10 w-10 place-items-center rounded-lg bg-cyan-400/10 text-cyan-500">
        <Icon size={18} />
      </div>
      <div className="min-w-0 flex-1">
        <p className="font-semibold">{title}</p>
        <p className="text-sm text-slate-500 dark:text-slate-400">{text}</p>
      </div>
      {children}
    </div>
  );
}
