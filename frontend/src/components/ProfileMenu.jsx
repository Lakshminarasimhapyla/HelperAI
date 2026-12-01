import React from "react";
import { Crown, LogOut } from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";

export default function ProfileMenu({ isCollapsed }) {
  const { user, logout } = useAuth();

  if (isCollapsed) {
    return (
      <button className="flex w-full justify-center rounded-lg p-2 hover:bg-white/10" type="button" onClick={logout} aria-label="Sign out">
        <LogOut size={18} />
      </button>
    );
  }

  return (
    <div className="flex items-center gap-2 rounded-lg border border-slate-200/70 bg-white/60 p-2 dark:border-white/10 dark:bg-white/5">
      <div className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-gradient-to-br from-amber-300 to-rose-400 text-slate-950">
        <Crown size={17} />
      </div>
      <span className="min-w-0 flex-1">
        <span className="block truncate text-sm font-semibold">{user?.email || "Account"}</span>
        <span className="block text-xs text-slate-500 dark:text-slate-400">Signed-in workspace</span>
      </span>
      <button className="grid h-8 w-8 place-items-center rounded-md text-slate-400 hover:bg-white/10" type="button" onClick={logout} aria-label="Sign out">
        <LogOut size={15} />
      </button>
    </div>
  );
}
