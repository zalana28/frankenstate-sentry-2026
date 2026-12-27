# FRANKENSTATE SQLite extension — model portability preflight

Pre-results plan, independent of v1 results. Do not alter the v1 registration or benchmark. The main extension protocol and frozen source/data/configuration manifest must precede evaluation on registered fixture cases.

Use the same original local Qwen model and a separately chosen independent model family, SmolLM2, selected for practical CPU availability and a distinct model family, not measured accuracy on FRANKENSTATE cases.

| Field | Original model | Second model |
|---|---|---|
| Model repository | Qwen/Qwen2.5-1.5B-Instruct-GGUF | HuggingFaceTB/SmolLM2-1.7B-Instruct-GGUF |
| Repository revision | 91cad51170dc346986eccefdc2dd33a9da36ead9 | 2d4a76a30b4af41ecd395c35725ac11688d4cfe4 |
| Artifact | Q4_K_M | Q4_K_M |
| SHA-256 | 6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e | decd2598bc2c8ed08c19adc3c8fdd461ee19ed5708679d1c54ef54a5a30d4f33 |

Verify actual downloaded artifact hashes and source licenses before running; record any mismatch as a blocker. Backend llama.cpp CPU b13725, archive digest 951bc946345dbd7a290e7eef5ef73bb9179bc305dbcb82f520fadd76ded4915d, actual unchanged model.py, context 4096, six CPU threads, one slot, seed 42, temperature 0, top_p 1, max 128 generated tokens, prompt caching disabled. Both models use their implemented chat template and model identity. Record any difference in tokenization, runtime or chat templates; no direct inference-equivalence assumption.

Exactly two generic, non-registration-case smoke prompts may be used for the second model before the main registration benchmark, following the unchanged v0 prompt format: stock=5/approved=true (expect recommend), stock=0/approved=true (expect defer). These prompts only verify model availability, basic interface and output format. Preserve both actual responses, successful or unsuccessful; never count preflight in reported scientific sample. No model selection, prompt retuning, or substitution based on the smoke outcomes. A model unable to produce valid decisions remains a failed/readiness-limited comparator, disclosed with evidence. No fixture data, target labels, hidden histories, or empirical benchmark results are to be used for smoke testing. No network inference or external credentials required.
