import { dayIn, type Month, weeksOf } from "../lib/calendar";

const WEEKDAYS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];

export function MonthGrid({ month, timeZone, large = false }: { month: Month; timeZone: string; large?: boolean }) {
  const today = dayIn(timeZone, new Date());
  const isCurrent = today.year === month.year && today.month === month.month;
  return (
    <table className="w-full table-fixed border-separate border-spacing-1">
      <thead>
        <tr>
          {WEEKDAYS.map((name) => (
            <th key={name} scope="col" className="pb-1 text-xs font-normal text-muted">
              {name}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {weeksOf(month).map((week, index) => (
          <tr key={index}>
            {week.map((day, weekday) => {
              const isToday = isCurrent && day === today.day;
              return (
                <td
                  key={weekday}
                  aria-current={isToday ? "date" : undefined}
                  className={`rounded-md align-top ${large ? "h-24 p-2" : "h-9 p-1.5 text-xs"} ${
                    day ? "bg-raised text-muted" : ""
                  } ${isToday ? "font-semibold text-ink outline outline-accent" : ""}`}
                >
                  {day}
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
