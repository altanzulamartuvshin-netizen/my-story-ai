# Qwen → FLUX: isolated one-page experiment

This is a backend experiment, not integrated into the customer flow. Use only
fictional character references. A fictional-content flag is an operator
attestation, not automated verification. Do not use child photos.

The caller supplies real provider adapters that implement
`edit(reference_paths, prompt) -> bytes`. Before creating adapters, independently
verify each provider is configured and accessible, has explicit authority to run,
and has sufficient confirmed free quota; enforce the existing per-order and
global reservations and record actual usage. The module does not provide
billing guards and must not bypass the existing provider/privacy gates.

1. Call `create_page(new_directory, [character1, character2], scene, qwen,
   synthetic_confirmed=True)`. It preserves copies of both references and the
   Qwen image, and records their hashes. The directory must not already exist.
2. Visually review the Qwen output. For an optional FLUX pass call
   `refine_page(directory, flux, expected_qwen_sha256=receipt["qwen_sha256"],
   confirmed=True)`. The original Qwen output remains unchanged.
3. Visually compare both characters' faces, hair, clothes, age, number of
   characters and scene. After review, call `record_selection(directory,
   "qwen" or "flux", chosen_sha256, operator_reviewed=True)`.

The code does not detect likeness and cannot claim visual QA. A failed call may
leave an incomplete experiment directory; preserve it for cost reconciliation
and start a fresh directory only after checking provider usage. The selection
is an operator attestation, not proof of model quality. Real integration requires
privacy gates, authorization, asset serving, UI and persistent budgets.

Run offline checks with `python -m unittest -v test_hybrid_page`. Tests use
generated coloured fixtures and fake providers; they do not exercise AI models.
