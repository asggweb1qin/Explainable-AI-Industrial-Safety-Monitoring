"""Display-only helpers for the ESP32's 12-bit, uncalibrated MQ-2 ADC.

No thresholds, gas identification, concentration estimates or database writes.
"""
import math

ADC_MAX = 4095
GAS_LABEL = "Gas sensor response"
PERCENT_COLUMN = "gas_adc_percent"
INTERPRETATION = (
    "Gas response (%) = raw ADC / 4095 × 100 (12-bit scale). "
    "It is not gas concentration, air quality or a safety indication. "
    "Zero is measurement-limited; saturation at 4095 is the ADC scale limit. "
    "Missing, invalid and AI scenario values have no relative ADC response. "
    "Test telemetry is synthetic."
)


def adc_count(raw):
    """Only a finite, integral, in-range ADC count is a valid scale input."""
    if isinstance(raw, bool):
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(value) or not 0 <= value <= ADC_MAX or not value.is_integer():
        return None
    return int(value)


def gas_percent(raw, *, scenario=False):
    count = None if scenario else adc_count(raw)
    return None if count is None else count * 100.0 / ADC_MAX


def gas_kpi(raw, *, scenario=False, test=False):
    """Return a KPI tuple: label, large value, note, tone, optional bar."""
    if scenario:
        return GAS_LABEL, "—", "Synthetic scenario · not an ADC reading", "limited"
    count = adc_count(raw)
    if count is None:
        return GAS_LABEL, "—", "ADC unavailable or invalid", "limited"
    percent = gas_percent(count)
    status = ("Measurement limited" if count == 0 else
              "ADC scale limit" if count == ADC_MAX else
              "Uncalibrated response")
    source = "Test ADC" if test else "ADC"
    return (GAS_LABEL, f"{percent:.1f}%",
            f"{source} {count:,} / {ADC_MAX:,} · {status}",
            "limited" if count in (0, ADC_MAX) else "", percent)


def add_gas_percent(frame):
    """Add a derived numeric column without altering source or raw counts."""
    out = frame.copy()
    if "source" in out.columns:
        scenarios = out["source"].map(lambda s: str(s).startswith("Scenario #"))
    else:
        scenarios = [False] * len(out)
    values = [gas_percent(raw, scenario=scenario)
              for raw, scenario in zip(out["gas_raw"], scenarios)]
    import pandas as pd
    out.insert(out.columns.get_loc("gas_raw") + 1, PERCENT_COLUMN,
               pd.Series(values, index=out.index, dtype="float64").round(2))
    return out
