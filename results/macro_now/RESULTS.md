# Macro now: which way each macro factor is moving

Run date: 2026-12-05. Code: `scripts/macro_now.py`. Write-up: `docs/macro-now.md`.

Each reading ranks the factor's move over the last 6 months against the last 20 years: top fifth = +1 (moving up unusually), bottom fifth = −1 (moving down unusually), else 0. The 3-month move is the cross-check. A group's effect is its exposure × the reading.

| Factor | Reading now | Range | Confidence | Move over 6 months | Percentile | 3-month cross-check | Context |
|---|---|---|---|---|---|---|---|
| Interest rates | +1 (rising) | +0 to +1 | Medium | +74 bp (2026-12) | 90 | +20 bp, percentile 76 | 2-year yield 4.85% in 2026-12 |
| Inflation | +0 (on its trend) | +0 to +1 | Medium | -0.02 pt (2026-10) | 35 | +0.08 pt, percentile 88 | all-items CPI up 4.1% over the year to 2026-10 |
| Consumer spending | +0 (on its trend) | +0 to +1 | Medium | -0.03 pt (2026-10) | 56 | +0.28 pt, percentile 82 | real consumer spending up 2.5% over the year to 2026-10 |
| US dollar | +0 (steady) | +0 to +1 | Low | +3.3% (2026-11) | 76 | +3.2%, percentile 86 | dollar +1.1% over the year to 2026-11 |

## Measures

- **Interest rates:** 2-year Treasury yield, change over 6 months (monthly average); cross-check same over 3 months. Latest data 2026-12-03.
- **Inflation:** core CPI first-print surprise, average of the last 6 months; cross-check same over 3 months. Latest data 2026-11-10.
- **Consumer spending:** retail sales first-print surprise, average of the last 6 months; cross-check same over 3 months. Latest data 2026-11-17.
- **US dollar:** broad trade-weighted dollar, change over 6 months (monthly average); cross-check same over 3 months. Latest data 2026-11-27.
