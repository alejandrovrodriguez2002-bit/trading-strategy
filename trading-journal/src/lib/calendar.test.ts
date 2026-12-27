import { describe, expect, it } from "vitest";
import { dayIn, monthName, shiftMonth, weeksOf } from "./calendar";

describe("calendario", () => {
  it("asigna el día según la zona horaria", () => {
    const instant = new Date("2026-01-01T03:00:00Z");
    expect(dayIn("America/Mexico_City", instant)).toEqual({ year: 2025, month: 12, day: 31 });
    expect(dayIn("Europe/London", instant)).toEqual({ year: 2026, month: 1, day: 1 });
  });

  it("cruza el cambio de año en ambos sentidos", () => {
    expect(shiftMonth({ year: 2026, month: 1 }, -1)).toEqual({ year: 2025, month: 12 });
    expect(shiftMonth({ year: 2025, month: 12 }, 1)).toEqual({ year: 2026, month: 1 });
  });

  it("empieza la semana en lunes y respeta los bisiestos", () => {
    const february = weeksOf({ year: 2024, month: 2 });
    expect(february[0]).toEqual([null, null, null, 1, 2, 3, 4]);
    expect(february.flat().filter(Boolean)).toHaveLength(29);
    expect(february.every((week) => week.length === 7)).toBe(true);
  });

  it("nombra el mes en español", () => {
    expect(monthName({ year: 2026, month: 12 })).toBe("Diciembre de 2026");
  });
});
