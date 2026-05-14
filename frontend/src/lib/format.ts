import Big from "big.js";
import dayjs from "dayjs";
import "dayjs/locale/ru";
import relativeTime from "dayjs/plugin/relativeTime";
import isToday from "dayjs/plugin/isToday";
import isYesterday from "dayjs/plugin/isYesterday";
import calendar from "dayjs/plugin/calendar";

dayjs.extend(relativeTime);
dayjs.extend(isToday);
dayjs.extend(isYesterday);
dayjs.extend(calendar);
dayjs.locale("ru");

export function formatMoney(value: string | number, currency = "RUB"): string {
  const n = new Big(value || 0).toNumber();
  return new Intl.NumberFormat("ru-RU", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(n);
}

export function formatSignedMoney(value: string | number, currency = "RUB"): string {
  const n = new Big(value || 0);
  const sign = n.gt(0) ? "+" : "";
  return sign + formatMoney(n.toString(), currency);
}

export function dayLabel(iso: string): string {
  const d = dayjs(iso);
  if (d.isToday()) return "Сегодня";
  if (d.isYesterday()) return "Вчера";
  return d.format("D MMMM");
}

export function dayKey(iso: string): string {
  return dayjs(iso).format("YYYY-MM-DD");
}

export function fmtTime(iso: string): string {
  return dayjs(iso).format("HH:mm");
}

export function todayIso(): string {
  return new Date().toISOString();
}
