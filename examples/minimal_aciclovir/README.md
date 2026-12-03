# Minimal Aciclovir Example

This fixed CSV example uses **100 mg** to test file structure and conversions. The current simulation spec uses **200 mg** per administration. To generate concentrations with the current regimen, follow the [run guide](../../docs/RUN_GUIDE.md#cli). See the [drug-specific dose ledger](../../docs/SOURCE_REFERENCED_DOSES.md).

This directory contains tiny versioned example artifacts for explaining the
fixture harness without committing full `outputs/` runs.

The example is intentionally small:

- 2 subjects
- 2 concentration time points per subject
- ADPC-like, NCA, and PopPK smoke-test CSVs
- one lightweight Markdown report

These files are educational fixtures only. They are not clinical validation
outputs and are not submission-ready SDTM or ADaM datasets.

To generate real demo outputs, run:

```bash
python3 tools/run_harness.py harness_examples/demo_set.yml
```
