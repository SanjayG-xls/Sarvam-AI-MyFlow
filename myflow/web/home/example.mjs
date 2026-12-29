const numbers = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

export function limitFor(scenario, input) {
  const value = Number(input);
  if (!Number.isFinite(value)) return scenario.limit;
  const rounded = scenario.min + Math.round((value - scenario.min) / scenario.step) * scenario.step;
  return Math.max(scenario.min, Math.min(scenario.max, rounded));
}

export function evaluate(scenario, limit) {
  const yes = scenario.op === "gte" ? scenario.value >= limit : scenario.value > limit;
  return { yes, id: yes ? scenario.yesId : scenario.noId };
}

export function exampleText(data, scenario, locale, limit) {
  const copy = scenario.copy[locale];
  const ui = data.ui[locale];
  const outcome = evaluate(scenario, limit);
  const days = data.dayForms[locale];
  const tokens = {
    limit: numbers.format(limit), value: numbers.format(scenario.value),
    limitUnit: days.limitUnit[limit === 1 ? 0 : 1],
    valueUnit: days.valueUnit[scenario.value === 1 ? 0 : 1],
  };
  const format = (template) => template.replace(/\{(limit|value|limitUnit|valueUnit)\}/g, (_, key) => tokens[key]);
  const unit = (value) => scenario.unit === "inr" ? "₹" + numbers.format(value)
    : scenario.unit === "percent" ? numbers.format(value) + "%"
    : numbers.format(value) + " " + days.valueUnit[value === 1 ? 0 : 1];
  return { copy, ui, ...outcome, format, unit, reason: format(outcome.yes ? copy.yesWhy : copy.noWhy) };
}
