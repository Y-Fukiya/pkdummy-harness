# Minimal Albuterol IV Example

This fixed CSV example uses **0.5 mg** to test file structure and conversions. The current simulation spec uses **0.4 mg** per administration. To generate concentrations with the current regimen, follow the [run guide](../../docs/RUN_GUIDE.md#cli). See the [drug-specific dose ledger](../../docs/SOURCE_REFERENCED_DOSES.md).

The stored `POPPK_INPUT.csv` uses the export defaults of dose CMT 1 and observation CMT 2. For an IV model with only central compartment 1, regenerate with both CMTs set to 1. For a model with depot 1 and central 2, an IV dose and its observation both use 2. [Runnable conversion example and compartment mappings](../../docs/en/schema.md#poppk-cmt)

This is a tiny versioned IV fixture for checking the shape of downstream PK workflow outputs.

It is intentionally small:

- 2 subjects
- IV dosing
- 2 concentration time points per subject
- DM / VS / LB / EX / PC source CSVs under `sdtm_like/`
- regenerated analysis outputs under `workflow/analysis_inputs/`

Use it to understand output columns and to run `make examples-check`. It is not a clinical validation dataset.
