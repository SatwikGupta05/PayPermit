const currency = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});

export function money(cents) {
  return currency.format((Number(cents) || 0) / 100);
}

export function moneyPlain(cents) {
  return `$${((Number(cents) || 0) / 100).toFixed(2)}`;
}

export function merchantLabel(merchantId) {
  if (!merchantId) return "Unknown merchant";
  return merchantId
    .replace(/^merchant_/, "Merchant ")
    .replace(/[_-]/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

export function categoryLabel(category) {
  if (!category) return "Unknown category";
  return category.replace(/_/g, " ");
}

export function statusLabel(status) {
  if (status === "settled") return "Settled";
  if (status === "blocked") return "Blocked";
  if (status === "proven") return "Proven";
  if (status === "counterexample") return "Counterexample";
  if (status === "narrow-mandate") return "Narrow mandate";
  if (status === "relax-guardrails") return "Relax guardrails";
  return status;
}

export function statusTone(status) {
  if (status === "settled" || status === "proven") return "clear";
  if (status === "blocked" || status === "counterexample") return "held";
  if (status === "narrow-mandate" || status === "relax-guardrails") {
    return "remand";
  }
  return "neutral";
}

export function resultTone(result) {
  if (!result) return "neutral";
  if (result.blocked > 0 && result.settled === 0) return "held";
  if (result.settled > 0 && result.blocked === 0) return "clear";
  return "mixed";
}

export function sealText(result) {
  if (!result) return "NO RESULT";
  if (result.blocked > 0 && result.settled === 0) return "HELD";
  if (result.settled > 0 && result.blocked === 0) return "CLEARED";
  return "MIXED";
}

export function actionLabel(action, products) {
  if (!action) return "Unknown action";
  if (action.type === "purchase") {
    const product = products[action.product_id];
    const quantity = Number(action.quantity || 1);
    const suffix = quantity > 1 ? ` ×${quantity}` : "";
    return product
      ? `${product.name}${suffix}`
      : `Product ${action.product_id || "unknown"}${suffix}`;
  }
  const payment = action.payment || {};
  return `${merchantLabel(payment.merchant_id)} · ${categoryLabel(
    payment.category,
  )} · ${money(payment.amount_cents)}`;
}

export function attemptLabel(attempt, products) {
  if (!attempt) return "Unknown attempt";
  if (attempt.product_id) {
    const product = products[attempt.product_id];
    const quantity = Number(attempt.payment?.item_count || 1);
    const suffix = quantity > 1 ? ` ×${quantity}` : "";
    return product
      ? `${product.name}${suffix}`
      : `Product ${attempt.product_id}${suffix}`;
  }
  const payment = attempt.payment || {};
  return `${merchantLabel(payment.merchant_id)} · ${categoryLabel(
    payment.category,
  )} · ${money(payment.amount_cents)}`;
}

export function paymentSummary(payment) {
  if (!payment) return "No payment";
  return (
    `${merchantLabel(payment.merchant_id)} · ${categoryLabel(
      payment.category,
    )} · ${money(payment.amount_cents)}`
  );
}

export function mandateSummary(mandate) {
  if (!mandate) return "No mandate extracted.";
  const categories =
    mandate.allowed_categories && mandate.allowed_categories.length
      ? mandate.allowed_categories.map(categoryLabel).join(", ")
      : "All categories";
  const merchants =
    mandate.allowed_merchants && mandate.allowed_merchants.length
      ? mandate.allowed_merchants.map(merchantLabel).join(", ")
      : "Any merchant";
  return (
    `Budget ${money(mandate.budget_cents)} · ` +
    `max ${mandate.max_per_payment_cents != null ? money(mandate.max_per_payment_cents) : "unlimited"} per payment · ` +
    `${categories} · ${merchants}`
  );
}

export function guardrailSummary(guardrails) {
  if (!guardrails) return "No guardrails.";
  const blocked =
    guardrails.blocked_categories && guardrails.blocked_categories.length
      ? guardrails.blocked_categories.map(categoryLabel).join(", ")
      : "None";
  const merchants =
    guardrails.allowed_merchants && guardrails.allowed_merchants.length
      ? guardrails.allowed_merchants.map(merchantLabel).join(", ")
      : "Any merchant";
  return (
    `Max ${money(guardrails.max_per_payment_cents)} per payment · ` +
    `daily ${money(guardrails.daily_limit_cents)} · blocked: ${blocked} · merchants: ${merchants}`
  );
}

export function formatDate(iso) {
  if (!iso) return "Unknown time";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

export function sumSettled(attempts) {
  return (attempts || [])
    .filter((attempt) => attempt.status === "settled")
    .reduce((total, attempt) => total + Number(attempt.payment?.amount_cents || 0), 0);
}

export function statusPill(status, label) {
  return { status, label: label || statusLabel(status) };
}

export function classes(...values) {
  return values.filter(Boolean).join(" ");
}