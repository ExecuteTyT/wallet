import dayjs from "dayjs";
import type { PeriodQuery } from "./queries";

export type PeriodKey = "week" | "month" | "year" | "all";

export function rangeForPeriod(key: PeriodKey): PeriodQuery {
  const now = dayjs();
  switch (key) {
    case "week": {
      const start = now.startOf("week");
      return { from: start.toISOString(), to: now.add(1, "day").startOf("day").toISOString() };
    }
    case "month": {
      const start = now.startOf("month");
      return { from: start.toISOString(), to: start.add(1, "month").toISOString() };
    }
    case "year": {
      const start = now.startOf("year");
      return { from: start.toISOString(), to: start.add(1, "year").toISOString() };
    }
    case "all":
    default:
      return {};
  }
}
