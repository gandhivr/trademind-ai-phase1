/**
 * Indian Rupee & Financial Data Formatters
 * Robust against number, string, null, and undefined values.
 */

export function formatINR(
  amount: number | string | null | undefined,
  options?: { showSign?: boolean; decimals?: number }
): string {
  const num = typeof amount === "number" ? amount : Number(amount) || 0;
  const decimals = options?.decimals ?? 2;
  const showSign = options?.showSign ?? false;
  const isNegative = num < 0;
  const absAmount = Math.abs(num);

  const formatted = absAmount.toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });

  const sign = showSign ? (num > 0 ? "+" : isNegative ? "-" : "") : isNegative ? "-" : "";
  return `${sign}₹${formatted}`;
}

/**
 * Formats a market PRICE. A missing / zero / non-finite price means "no genuine quote
 * available" and is shown as "N/A" - never as ₹0.00 or a guessed value.
 */
export function formatPrice(price: number | string | null | undefined, decimals = 2): string {
  const num = typeof price === "number" ? price : Number(price);
  if (!Number.isFinite(num) || num <= 0) return "N/A";
  return formatINR(num, { decimals });
}

export function hasPrice(price: number | string | null | undefined): boolean {
  const num = typeof price === "number" ? price : Number(price);
  return Number.isFinite(num) && num > 0;
}

export function formatPercent(
  percent: number | string | null | undefined,
  showSign = true
): string {
  if (percent === null || percent === undefined || percent === "") {
    return "0.00%";
  }
  const num = typeof percent === "number" ? percent : Number(percent);
  if (isNaN(num)) {
    return "0.00%";
  }

  const sign = showSign ? (num > 0 ? "+" : num < 0 ? "-" : "") : num < 0 ? "-" : "";
  return `${sign}${Math.abs(num).toFixed(2)}%`;
}

export function formatCompactINR(amount: number | string | null | undefined): string {
  const num = typeof amount === "number" ? amount : Number(amount) || 0;
  const abs = Math.abs(num);
  const sign = num < 0 ? "-" : "";

  if (abs >= 10000000) {
    // 1 Crore = 10,000,000
    return `${sign}₹${(abs / 10000000).toFixed(2)} Cr`;
  }
  if (abs >= 100000) {
    // 1 Lakh = 100,000
    return `${sign}₹${(abs / 100000).toFixed(2)} L`;
  }
  if (abs >= 1000) {
    return `${sign}₹${(abs / 1000).toFixed(2)} K`;
  }
  return `${sign}₹${abs.toFixed(2)}`;
}

export function formatCompactNumber(num: number | string | null | undefined): string {
  const val = typeof num === "number" ? num : Number(num) || 0;
  const abs = Math.abs(val);
  const sign = val < 0 ? "-" : "";

  if (abs >= 10000000) {
    return `${sign}${(abs / 10000000).toFixed(2)} Cr`;
  }
  if (abs >= 100000) {
    return `${sign}${(abs / 100000).toFixed(2)} L`;
  }
  if (abs >= 1000) {
    return `${sign}${(abs / 1000).toFixed(2)} K`;
  }
  return `${sign}${abs}`;
}
