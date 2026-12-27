import { useMutation } from "@tanstack/react-query";
import { CandlestickChart } from "lucide-react";
import { type ReactNode, useId, useState } from "react";
import { RecoveryCode } from "../components/RecoveryCode";
import { Button, ErrorNote } from "../components/ui";
import { backend, errorMessage, type Settings } from "../lib/backend";
import { useSaveSettings } from "../lib/queries";

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <main className="flex min-h-full items-center justify-center p-8">
      <div className="flex w-full max-w-xl flex-col gap-5 rounded-2xl border border-line bg-surface p-8">
        <CandlestickChart aria-hidden className="size-8 text-accent" />
        <h1 className="text-xl font-semibold">{title}</h1>
        {children}
      </div>
    </main>
  );
}

export function Starting() {
  return (
    <Card title="Abriendo tu journal">
      <p role="status" className="text-muted">
        Descifrando la base local…
      </p>
    </Card>
  );
}

export function Setup({ previousKey }: { previousKey: boolean }) {
  const create = useMutation({ mutationFn: backend.createVault });
  return (
    <Card title={previousKey ? "No encuentro tu base de datos" : "Crea tu journal"}>
      {previousKey ? (
        <p className="text-muted">
          Este equipo conserva la clave de un journal, pero el archivo de datos no está en su carpeta. Si lo moviste,
          cierra la aplicación y devuélvelo a su sitio. Si continúas, se crea uno vacío con la misma clave.
        </p>
      ) : (
        <p className="text-muted">
          Se creará una base cifrada en este equipo. La clave se guarda en el Administrador de credenciales de Windows y
          nada se envía a internet.
        </p>
      )}
      {create.error && <ErrorNote>{errorMessage(create.error)}</ErrorNote>}
      <Button primary disabled={create.isPending} onClick={() => create.mutate()}>
        {create.isPending ? "Creando…" : previousKey ? "Crear un journal vacío" : "Crear journal"}
      </Button>
    </Card>
  );
}

export function SaveRecoveryCode({ settings }: { settings: Settings }) {
  const [confirmed, setConfirmed] = useState(false);
  const save = useSaveSettings();
  return (
    <Card title="Guarda tu código de recuperación">
      <p className="text-muted">
        Es la única forma de abrir tus datos si cambias de equipo o reinstalas Windows. Guárdalo fuera de este
        equipo; nadie puede recuperarlo por ti.
      </p>
      <RecoveryCode />
      <label className="flex items-center gap-3">
        <input
          type="checkbox"
          className="size-4 accent-accent"
          checked={confirmed}
          onChange={(event) => setConfirmed(event.target.checked)}
        />
        Ya lo guardé en un lugar seguro
      </label>
      {save.error && <ErrorNote>{errorMessage(save.error)}</ErrorNote>}
      <Button
        primary
        disabled={!confirmed || save.isPending}
        onClick={() => save.mutate({ ...settings, recovery_code_saved: true })}
      >
        Continuar
      </Button>
    </Card>
  );
}

export function Recover() {
  const id = useId();
  const [code, setCode] = useState("");
  const recover = useMutation({ mutationFn: backend.recoverVault });
  return (
    <Card title="Recupera tu journal">
      <p className="text-muted">
        Hay una base cifrada en este equipo, pero Windows no tiene su clave. Escribe tu código de recuperación. Tus datos
        siguen intactos.
      </p>
      <form
        className="flex flex-col gap-4"
        onSubmit={(event) => {
          event.preventDefault();
          recover.mutate(code);
        }}
      >
        <label htmlFor={id}>Código de recuperación</label>
        <textarea
          id={id}
          rows={3}
          spellCheck={false}
          autoComplete="off"
          className="rounded-lg border border-line bg-page p-3 font-mono"
          value={code}
          onChange={(event) => setCode(event.target.value)}
        />
        {recover.error && <ErrorNote>{errorMessage(recover.error)}</ErrorNote>}
        <Button primary type="submit" disabled={!code.trim() || recover.isPending}>
          {recover.isPending ? "Comprobando…" : "Abrir journal"}
        </Button>
      </form>
    </Card>
  );
}

export function Failed({ code }: { code: string }) {
  const retry = useMutation({ mutationFn: backend.retry });
  return (
    <Card title="No se pudo abrir el journal">
      <ErrorNote>{errorMessage(code)}</ErrorNote>
      <Button primary disabled={retry.isPending} onClick={() => retry.mutate()}>
        Reintentar
      </Button>
    </Card>
  );
}
