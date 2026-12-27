import type { LucideIcon } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";

export function Page({ title, actions, children }: { title: string; actions?: ReactNode; children: ReactNode }) {
  return (
    <main className="mx-auto flex w-full max-w-7xl flex-col gap-5 p-8">
      <header className="flex min-h-9 items-center justify-between gap-4">
        <h1 className="text-xl font-semibold">{title}</h1>
        {actions}
      </header>
      {children}
    </main>
  );
}

export function Panel({ title, className = "", children }: { title: string; className?: string; children: ReactNode }) {
  return (
    <section aria-label={title} className={`flex flex-col gap-4 rounded-xl border border-line bg-surface p-5 ${className}`}>
      <h2 className="font-medium">{title}</h2>
      {children}
    </section>
  );
}

export function EmptyState({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children: ReactNode }) {
  return (
    <div className="flex flex-1 flex-col items-center justify-center gap-2 px-4 py-10 text-center">
      <Icon aria-hidden className="mb-1 size-7 text-muted" strokeWidth={1.5} />
      <p className="font-medium">{title}</p>
      <p className="max-w-md text-muted">{children}</p>
    </div>
  );
}

export function Button({ primary = false, className = "", ...props }: ComponentProps<"button"> & { primary?: boolean }) {
  const look = primary
    ? "bg-accent text-black hover:brightness-110"
    : "border border-line bg-raised hover:border-muted";
  return (
    <button
      type="button"
      className={`rounded-lg px-4 py-2 font-medium transition disabled:opacity-50 ${look} ${className}`}
      {...props}
    />
  );
}

export function ErrorNote({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="rounded-lg border border-critical/50 bg-critical/10 px-4 py-3">
      {children}
    </p>
  );
}
