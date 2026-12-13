# G04 design-foundation acceptance and tracked follow-on work

On 2026-12-04, the owner approved the G04 design system and application shell after reviewing the implemented frontend and its [live visual evidence](../evidence/phase-04/refined-review/README.md). This decision does not grant final frontend acceptance. G05, G09 and G12 retain their own human visual decisions. The signed G04 decision, if supplied by the owner, covers the G04 foundation only.

| ID | Required outcome | Due gates | Current state |
| --- | --- | --- | --- |
| UI-03 | Operational lists use server-side pagination, sorting and filtering. Verify stable result counts, ordering, filters and URL state against changing real database rows. | G05, G12 | Not started; current controls operate on the fetched list in React. |
| UI-04 | Mobile data tables expose key fields and row actions with usable keyboard and touch navigation, then pass representative populated browser checks. | G05, G12 | Not started; current tables require horizontal scrolling at 390 px. |
| OPS-07 | Purchase and sales orders represent counterparties correctly in schema, API and UI. Sales customers must not be presented as suppliers. Include migration and regression evidence for existing data. | G05, G12 | Not started; current schema requires `vendor_id` for both order types. |
| UI-05 | Complete accessibility verification across workflows with screen-reader, keyboard, contrast and responsive evidence, and resolve substantive findings. | G12 | Not started; G04 has targeted checks only. |
| UI-06 | Predictive and research workspaces use the approved G04 visual identity in both themes and responsive layouts, with real content and visual review. | G09, G10, G12 | Not started; these workspaces belong to later phases. |

The requirement IDs are in `registry.json` and the listed gates require them. Their implementation, test and phase evidence references remain empty until real work exists. The gate engine will block those gates until substantive references and checks are committed. This record does not claim that the limitations have been resolved.
