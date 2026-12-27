import { useState } from "react";
import { backend, errorMessage } from "../lib/backend";
import { Button, ErrorNote } from "./ui";

/** Muestra el código solo cuando el trader lo pide. */
export function RecoveryCode() {
  const [code, setCode] = useState<string>();
  const [error, setError] = useState<string>();
  const [copied, setCopied] = useState(false);

  async function reveal() {
    setError(undefined);
    try {
      setCode(await backend.recoveryCode());
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }

  if (error) return <ErrorNote>{error}</ErrorNote>;
  if (!code) {
    return (
      <Button className="self-start" onClick={reveal}>
        Mostrar código de recuperación
      </Button>
    );
  }
  return (
    <div className="flex flex-col gap-3">
      <code
        aria-label="Código de recuperación"
        className="rounded-lg border border-line bg-page p-4 text-center font-mono text-base leading-7 select-all"
      >
        {code}
      </code>
      <div className="flex gap-3">
        <Button
          onClick={async () => {
            await navigator.clipboard.writeText(code);
            setCopied(true);
          }}
        >
          {copied ? "Copiado" : "Copiar"}
        </Button>
        <Button onClick={() => setCode(undefined)}>Ocultar</Button>
      </div>
    </div>
  );
}
