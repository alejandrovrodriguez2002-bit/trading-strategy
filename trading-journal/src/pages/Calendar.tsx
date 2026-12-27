import { ChevronLeft, ChevronRight } from "lucide-react";
import { useState } from "react";
import { MonthGrid } from "../components/MonthGrid";
import { Button, Page } from "../components/ui";
import { dayIn, type Month, monthName, shiftMonth } from "../lib/calendar";
import { useTimeZone } from "../lib/queries";

export function Calendar() {
  const timeZone = useTimeZone();
  const current = dayIn(timeZone, new Date());
  const [chosen, setChosen] = useState<Month>();
  const month = chosen ?? current;

  return (
    <Page
      title={monthName(month)}
      actions={
        <div className="flex gap-2">
          <Button aria-label="Mes anterior" className="px-2" onClick={() => setChosen(shiftMonth(month, -1))}>
            <ChevronLeft aria-hidden className="size-5" />
          </Button>
          <Button onClick={() => setChosen(undefined)}>Hoy</Button>
          <Button aria-label="Mes siguiente" className="px-2" onClick={() => setChosen(shiftMonth(month, 1))}>
            <ChevronRight aria-hidden className="size-5" />
          </Button>
        </div>
      }
    >
      <p className="text-muted">
        Sin operaciones registradas. Cada día mostrará su resultado y su número de trades. Zona horaria: {timeZone}.
      </p>
      <MonthGrid month={month} timeZone={timeZone} large />
    </Page>
  );
}
