# AC to test map (backend)

All tests under `tests/` in `be/veri-phase1`. Run: `uv run pytest`.

| AC | Test |
|---|---|
| AC-1 | `tests/docs/test_taxonomy.py::test_ac1_columns_and_every_type`, `::test_ac1_actions_match_the_profile_tables` |
| AC-2 | `tests/eval/test_benchmark.py::test_ac2_500_valid_lines_unverified_offsets_match`, `::test_loader_rejects`, `::test_loader_rejects_missing_field_duplicate_and_missing_file`, `::test_generator_is_deterministic` |
| AC-3 | `tests/eval/test_benchmark.py::test_ac3_composition_floors`, `::test_ac3_messy_and_hard_negatives_present`, `::test_ac3_no_real_pii_markers` |
| AC-4 | `tests/detectors/test_thai_id.py` (all) |
| AC-5 | `tests/detectors/test_phone.py` (all) |
| AC-6 | `tests/detectors/test_email.py` (all) |
| AC-7 | `tests/detectors/test_credit_card.py` (all) |
| AC-8 | `tests/detectors/test_bank_account.py` (all) |
| AC-9 | `tests/detectors/test_secrets.py` (all) |
| AC-10 | `tests/detectors/test_redos.py` (20 adversarial inputs x 6 detectors, each under 100 ms) |
| AC-11 | `tests/api/test_guard_input.py::test_ac11_response_shape`, `::test_profile_defaults_to_strict_pdpa` |
| AC-12 | `tests/guard/test_service.py::test_strict_masks_pii_and_restores`, `::test_strict_blocks_card_and_secret`, `::test_block_wins_over_mask_and_lists_every_detection`, `::test_placeholders_count_per_type_in_order`, `::test_existing_placeholder_index_is_skipped_and_restore_exact`; HTTP: `test_guard_input.py::test_ac12_card_blocks_over_http` |
| AC-13 | `tests/guard/test_service.py::test_monitor_never_changes_text_and_reports_strict_action`; HTTP: `test_guard_input.py::test_ac13_monitor_over_http` |
| AC-14 | `tests/guard/test_service.py::test_no_detections_is_allow_in_both_profiles`; HTTP: `test_guard_input.py::test_ac14_allow`, `::test_ac14_empty_text_allowed` |
| AC-15 | `tests/api/test_guard_input.py::test_ac15_*` (missing text, wrong type, unknown profile, invalid JSON, no input echo, text 413, body 413), `::test_unknown_route_and_method_use_error_shape`, `::test_unexpected_failure_is_generic_500` |
| AC-16 | `tests/api/test_guard_input.py::test_ac16_healthz`, `::test_healthz_503_when_audit_unwritable` |
| AC-17 | `tests/api/test_guard_input.py::test_ac17_one_line_per_request_without_raw_values`, `::test_privacy_mode_off_adds_spans_only`, `::test_rejections_and_health_are_not_audited`, `::test_audit_failure_fails_open` |
| AC-18 | `tests/eval/test_run.py::test_ac18_*` (table, threshold exit 1, no-label type, invalid exit 2, require-verified exit 3) |
| AC-19 | `tests/eval/test_run.py::test_ac19_hard_negative_fpr_counts_rows`, `::test_ac19_fpr_over_max_exits_1`, `::test_real_benchmark_scores_pass_unverified` |
| AC-20 | `tests/eval/test_latency_verify.py::test_ac20_latency_p95_under_25ms_in_process`, `::test_ac20_latency_fails_over_budget`, `::test_ac20_payloads_are_about_2000_chars_with_pii`. In-process only; the Docker measurement is devops (`veri-latency --url`) |
| AC-21 | Devops (Dockerfile). No BE test |
| AC-22 | `tests/eval/test_latency_verify.py::test_ac22_verify_runs_pytest_eval_and_latency`, `::test_ac22_verify_fails_if_any_step_fails`, `::test_ac22_console_scripts_declared`; real run: `uv run veri-verify` |

Result: 308 passed. `uv run veri-verify` exit 0 (eval PASS on 500 unverified rows, in-process p95 3.4 ms).

Holdout tooling (r5): tests/scripts/test_build_holdout.py covers the converter, extended loader schema, slice reports and holdout floors; tests/eval/test_latency_verify.py::test_verify_reports_holdout_without_failing_on_it covers veri-verify. Dataset renamed to data/regression_unit.jsonl.
