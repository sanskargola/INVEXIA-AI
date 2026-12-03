export function formatINR(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "—";
  }
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Number(value));
}

export function formatNum(value, decimals = 2) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "—";
  }
  return Number(value).toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function toUtcEpochSeconds(isoStr) {
  if (!isoStr) return 0;
  const normalized =
    isoStr.endsWith("Z") || /[+-]\d{2}:\d{2}$/.test(isoStr)
      ? isoStr
      : `${isoStr}Z`;
  return Math.floor(new Date(normalized).getTime() / 1000);
}

export function formatISTTime(isoStr) {
  if (!isoStr) return "—";
  const normalized =
    isoStr.endsWith("Z") || /[+-]\d{2}:\d{2}$/.test(isoStr)
      ? isoStr
      : `${isoStr}Z`;
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(new Date(normalized));
}

