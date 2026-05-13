import Big from "big.js";

export type Money = string;

export function money(value: Money | number | Big): Big {
  return new Big(value);
}

export function formatMoney(value: Money | number | Big, currency = "RUB"): string {
  const n = money(value).toNumber();
  return new Intl.NumberFormat("ru-RU", {
    style: "currency",
    currency,
    maximumFractionDigits: 2,
  }).format(n);
}
