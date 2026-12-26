# Macro now: which way each macro factor is moving

Run date: 2026-12-26. Code: `scripts/macro_now.py`. Write-up: `docs/macro-now.md`.

Each reading ranks the factor's move over the last 6 months against the last 20 years: top fifth = +1 (moving up unusually), bottom fifth = −1 (moving down unusually), else 0. The 3-month move is the cross-check. A group's effect is its exposure × the reading.

| Factor | Reading now | Range | Confidence | Move over 6 months | Percentile | 3-month cross-check | Context |
|---|---|---|---|---|---|---|---|
| Interest rates | +1 (rising) | +0 to +1 | Medium | +68 bp (2026-12) | 89 | +14 bp, percentile 73 | 2-year yield 4.79% in 2026-12 |
| Inflation | +0 (on its trend) | +0 to +1 | Medium | -0.01 pt (2026-11) | 44 | +0.06 pt, percentile 83 | all-items CPI up 3.7% over the year to 2026-11 |
| Consumer spending | +0 (on its trend) | +0 | High | -0.20 pt (2026-11) | 28 | -0.19 pt, percentile 35 | real consumer spending up 2.5% over the year to 2026-11 |
| US dollar | +1 (strengthening) | +0 to +1 | Medium | +4.2% (2026-12) | 82 | +4.9%, percentile 95 | dollar +4.1% over the year to 2026-12 |

## Measures

- **Interest rates:** 2-year Treasury yield, change over 6 months (monthly average); cross-check same over 3 months. Latest data 2026-12-22.
- **Inflation:** core CPI first-print surprise, average of the last 6 months; cross-check same over 3 months. Latest data 2026-12-10.
- **Consumer spending:** retail sales first-print surprise, average of the last 6 months; cross-check same over 3 months. Latest data 2026-12-16.
- **US dollar:** broad trade-weighted dollar, change over 6 months (monthly average); cross-check same over 3 months. Latest data 2026-12-18.
