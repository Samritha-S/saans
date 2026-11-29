# AirWise UI Components (Phase U1)

Reusable, token-driven primitives under `apps/web/src/components/ui/` (zero purple, zero pills/badges, zero gradients, zero shadows):

| Component | Purpose |
|---|---|
| `Hero` | Full-bleed flat CPCB AQI field, giant tabular numeral, category name + marker shape, verdict sentence |
| `AirDayRibbon` | 24-hour flat color strip with *now* marker, outlined best window, hatched worst window, tap-for-detail sheet |
| `StackedRibbons` | Stacked `AirDayRibbon` comparison rows (e.g., usual day vs. plan) |
| `GlanceRow` | Hairline-separated action summary row with chevron (`>= 56 px` touch target) |
| `LineChart` | Hand-written SVG 48-hour PM2.5 chart with CPCB bands, IST X-axis, peak label, and text summary |
| `Expander` | Inline disclosure control with chevron rotation |
| `Sheet` | Accessible bottom/modal dialog (`Escape` + `48x48 px` close button) for hour details and citations |
| `ConfidenceText` | Plain words (`measured`, `good estimate`, `rough estimate`) without pill styling |
| `OfflineLine` | Single quiet status line showing cached data time |
| `EmergencyInterrupt` | Calm full-screen `112` interrupt with 5-second dismissal lock |
| `SourceRef` | Numbered citation link opening a source `Sheet` |
