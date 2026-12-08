const WEIGHT_UNIT_TO_KG = {
  kg: 1,
  quintal: 100,
  ton: 1000,
};

export function isWeightUnit(unit) {
  return Object.prototype.hasOwnProperty.call(WEIGHT_UNIT_TO_KG, unit);
}

export function minimumQuantity(unit) {
  return isWeightUnit(unit) ? 20 / WEIGHT_UNIT_TO_KG[unit] : 1;
}

export function quantityStep(unit) {
  if (unit === "ton") return 0.001;
  if (unit === "quintal") return 0.01;
  return 1;
}

function formatNumber(value, maximumFractionDigits = 3) {
  return new Intl.NumberFormat(undefined, {
    maximumFractionDigits,
    useGrouping: false,
  }).format(value);
}

export function formatQuantity(quantity, unit) {
  if (quantity === null || quantity === undefined || quantity === "") {
    return "";
  }

  const amount = Number(quantity);
  if (!Number.isFinite(amount)) return `${quantity}`;

  if (!isWeightUnit(unit)) {
    if (unit === "piece") {
      return `${formatNumber(amount, 2)} ${amount === 1 ? "piece" : "pieces"}`;
    }
    return unit ? `${formatNumber(amount, 2)} ${unit}` : `${quantity}`;
  }

  const kilograms = amount * WEIGHT_UNIT_TO_KG[unit];
  if (kilograms >= 100) {
    const quintals = kilograms / 100;
    return `${formatNumber(quintals)} ${quintals === 1 ? "quintal" : "quintals"}`;
  }
  return `${formatNumber(kilograms, 2)} kg`;
}

export function minimumQuantityMessage(unit) {
  return isWeightUnit(unit)
    ? "Minimum order quantity is 20 kg."
    : "";
}

export function isQuantityValid(quantity, unit, stock) {
  const amount = Number(quantity);
  const precision = unit === "piece" ? 2 : 3;
  return (
    Number.isFinite(amount) &&
    Math.abs(amount - Number(amount.toFixed(precision))) < 0.0000001 &&
    (unit !== "piece" || Number.isInteger(amount)) &&
    amount >= minimumQuantity(unit) &&
    amount <= Number(stock)
  );
}
