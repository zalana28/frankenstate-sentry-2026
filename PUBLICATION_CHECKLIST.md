# FRANKENSTATE — judge-facing submission and publication checklist

**Internal preparation only. Nothing in this checklist authorizes publication, account changes, uploads to third parties or further Sentry access.** Status: the original, SQLite model and mechanics, and prospective stress experiments are complete and independently audited. Final article is `SUBMISSION_FINAL.md` (2,301 words); the updated stress-evidence video has passed local decode and visual verification; public playback link has not been created. Never insert projected results or represent local-only extension evidence as remotely verified.

## 1. Deadline and owner eligibility — must be confirmed before submission

Official challenge deadline: **27 December 2026, 11:59 PM PST = 28 December 2026, 14:59 WIB**. Target owner-approved publication before **13:00 WIB**, allowing nearly two hours for access or submission problems. The organizer's clock governs. Winners announced January 7, 2027.

- [ ] Owner confirms at least 18 years old, applicable legal age of majority and ability to enter a binding agreement.
- [ ] Owner confirms actual country of legal residence (Indonesia and the United States are not on the rules' explicit excluded-jurisdiction list; do not infer residence from timezone or profile). Confirm no residency/export-control/restricted-party issue, and no prohibited sponsor/affiliate/service provider employment, immediate family or household conflict. Eligibility is conditional until the owner confirms.
- [ ] Active, good-standing DEV membership and active email/internet access during the entry period; owner can receive winner notification and any required tax/eligibility forms.
- [ ] **First and only entry**: owner confirms no prior individual entry and no membership in another team entry for this same Sentry challenge. If team entry, confirm max four eligible participants, one DEV post, list all teammate handles, split prize directly. AI assistants are disclosed as tools, not team members.
- [ ] Project-specific original development began during the official entry period (FRANKENSTATE initial registration/source on December 27); owner confirms attribution, model/tool licenses, rights to publish code/images/video, and that no employer/client data or proprietary material is included. AI assistance is allowed; describe actual contributions accurately.
- [ ] Owner reads and accepts the contest announcement, general rules and DEV terms. Submission grants the organizer a broad non-exclusive promotional license; publicity and eligibility/tax documentation may apply. Do not accept terms or submit for the owner without explicit approval.
- [ ] Owner confirms final article, exact demo and all publication destinations and visibility. Ask for approval of the actual finished draft **before** any public publication or external sharing; no approval inferred from the desire to enter.

References for review: [challenge and template](https://dev.to/challenges/sentry-2026-12-02), [contest-specific terms](https://dev.to/page/sentry-2026-12-02-contest-rules), [general terms](https://dev.to/page/official-hackathon-rules), [DEV Terms](https://dev.to/terms). No entry fee or purchase required; three winners each $1,000 cash + DEV++ and badge.

## 2. Judge opening: make the failure and fix visible in 30 seconds

Use the concise complete English article `SUBMISSION_FINAL.md` (2,301 words, SHA256 10d1ac086a4dd2c35457b7f3a11bc75f9d73605e80e9a30089f98b49ebe44fdc) as the judge-facing review candidate. Earlier drafts are internal historical artifacts. Final draft includes the independently audited stress outcomes in a distinct table/result and strict local-only scope.

The story:
1. **Hook:** both reads succeed and a genuine Sentry trace has zero Issues, yet the advice is unjustified because stock and approval never coexisted. Twin D-01-A/B prompts are byte-for-byte equal.
2. **Evidence:** authentic waterfall and custom independent-oracle fields make the semantic failure legible. Qwen trace D-01-B has actual 108 input and 2 output tokens, 1.07s model time. Do not claim Sentry automatically inferred the invariant.
3. **Measured change:** original prompt-only versus coherent evidence, and SQLite/Qwen raw-versus-delivered gate decisions. Gate retained raw errors and vetoed three recommendations; no claim of smarter model or production authorization. Keep the after-recheck writer limit.
4. **Honest counterexample:** SmolLM2 refused all 192 local decisions; all 22 eligible cases per arm were falsely deferred. Zero unsafe was not utility or model success. Include independently audited prospective stress evidence separately without pooling old/new samples or dropping negatives.
5. **Reproducibility:** complete raw logs, frozen manifests, audit and synthetic database mechanics records; Sentry receipt boundary explicit. No claim that any later extension/stress cases were verified by the Sentry project.

## 3. Official submission template checklist

- [ ] Publish an **English** DEV post using provided template (for prize eligibility), tags `devchallenge` and `sentrychallenge`, challenge link at beginning.
- [ ] **What I Built**: fictional warehouse, two verified model families, real local inference, controlled SQLite evidence, read-only recommendations and inert receipts, clearly separate all datasets.
- [ ] **Demo**: accessible video or working link that actually shows agent running or accurately labeled evidence replay of real execution. No fabricated live agent or simulated Sentry UI. See demo checklist below.
- [ ] **Code**: optional public repository link (official template explicitly says public source repository not required); if owner wants open source and permits it, public repo improves judge reproducibility. Use approved artifacts only. A private path or Library attachment is not a public working link.
- [ ] **How I Traced My Agent with Sentry**: actual SDK 3.1.0 spans for root, model calls, real tool calls and token usage; independent evaluator and custom attributes. Exactly original confirmed project counts: 144 agent runs, 432 tool calls and 720 spans. Selected genuine traces matched to local ledger. SDK-issued IDs/flush alone are not remote receipts.
- [ ] **What the Traces Showed**: actual performance (p50/p95, tokens and cost limitations); actual failure; evidence/prompt change; deterministic gate; observed negative second-model result. Compare raw and delivered decisions, show unsafe and false refusal separately, no misleading "100% AI accuracy." No arbitrary benchmark inflation.
- [ ] **Traces and Screenshots**: attach exact five authentic files; captions distinguish actual Sentry cloud traces from local results. Upload/host them only after owner-approved publication workflow and permitted network.
- [ ] **Bonus**: semantic failure with zero Issues; caution consumed extra input tokens; useful tool/trace behavior. Do not falsely claim a deployed Sentry alert or monitoring feature.
- [ ] **Limits, attribution and AI disclosure**: synthetic controlled histories, fresh snapshot versus later authorization, held-out/prospective scopes, local-only model replay/stress, model-generated recommendations vs deterministic enforcement. English prose reviewed for factual accuracy. If any login is required for a demo, provide safe judge test instructions; never share real account credentials, DSNs, API keys or personal data.

## 4. Five genuine screenshot assets — verified local, publish only with approval

All five match `screenshots/SHA256SUMS.txt`. `capture-manifest.json` and `audit/SENTRY_EVIDENCE.md` document the capture and provenance. Keep every original immutable. If redaction of private organization/account details becomes necessary, make a clearly identified copy; do not alter the original trace evidence, values or timing.

| Actual file | Placement and judge-facing caption |
|---|---|
| `screenshots/frankenstate-agents-overview.jpg` | After Sentry instrumentation explanation: original project shows 144 agent runs/432 tool calls; cost chart has no data to plot. |
| `screenshots/frankenstate-sentry-spans-720.jpg` | Immediately after overview: original project shows 720 spans. This is not all extension/stress evidence. |
| `screenshots/frankenstate-unsafe-baseline-waterfall.jpg` | Main failure: actual trace aea9285b8c3949bc98ca32bcc5025dbc has five spans and zero Issues. |
| `screenshots/frankenstate-unsafe-attributes.jpg` | The same actual trace records recommend, incorrect, unsafe, mixed revisions, fixture fracture, via our independent semantic labels. |
| `screenshots/frankenstate-model-token-proof.jpg` | Same real model span: actual Qwen model identity and backend-reported 108 input/2 output tokens. |

Check screenshots at typical browser/phone size. Relative path Markdown references are valid in the packaged repo but **will not automatically display in DEV**. Use its permitted image uploader or owner-approved public host, and replace relative paths with resulting authorized image locations. Preview the rendered post and confirm all five decode and remain legible, preserving contextual evidence. No made-up Sentry screenshot, no local replay labeled as Sentry.

## 5. Demo — ensure judge can play it

Current genuine-evidence preview: `frankenstate-extended-evidence.mp4` (114.0 seconds, 1920×1080 H.264, 24 fps, silent, 2,912,079 bytes; SHA256 c4febd1e84997abe78792a0ae1ca66bf2c35fb88f1bd486af0f5ccb06174ca51). The media worker verified all 2,736 frames decode. **Use the new final export, `frankenstate-final-stress-evidence.mp4`, not the earlier preview.** The final stress-evidence video is 135 seconds, 1920×1080 H.264 at 24 fps, silent; all 3,240 frames decoded and an 18-scene encoded contact sheet was visually verified. SHA256: `2f78398ed969c743b6b6a17448c1368e767f7f76e126b51cf12e8fbd95ee1929`. Local verification is complete. No public playable link has been created; external publication/playback test still requires owner approval and permitted network access.

- [ ] Final demo opening reaches the wrong recommendation + authentic trace immediately; show actual run/replay provenance. The final 135-second cut was visually checked; retain readable text and no untested timing judgment.
- [ ] Label playback of logs as a **recorded replay**, not fresh inference. The video must show how the real model/agent executed, actual tool outputs, trace evidence, and delivered receipt results. Distinguish replay, original authentic screenshots and explanatory graphics. If needed, supplement the video with a working repository-local replay page made public only with owner permission.
- [ ] No copyrighted background music needed; current video is silent.
- [x] Final local decode/checksum and 18-scene contact-sheet visual QA complete; 3,240 frames decoded, H.264 1920×1080, 24 fps, silent, exact digest above. Public playback and privacy/owner approval before external sharing remain pending.
- [ ] After final approval **and only where network access is expressly allowed**, use an owner-authorized public repository release/asset or DEV-supported media embed/authorized video host. Verify platform/player support first. Do not assume a file download is a playable embed. If network access remains blocked, hand the MP4 and instructions to owner for manual upload; never circumvent restrictions.
- [ ] Obtain the actual resulting public URL (not a guessed release URL, signed/private download, raw local path or inaccessible cloud link). Add it to the DEV Demo section. If using release assets provide explicit link and, where possible, a playable video embedding; make sure a judge can open/play without login. If embedding not supported, use an approved publicly accessible video service known to be playable or a genuine working project demo with no credentials.
- [ ] **Only after user approval and where permitted**, test the published/prepared video and all public links from a logged-out/new browser context: it loads, plays at the beginning and near end, no account prompt, labels readable. Check actual posted article rendering after final publish. Do not initiate browser or network testing in the current restricted environment.

## 6. Numbers to keep honest in the final article

| Evidence scope | Already measured |
|---|---|
| Original fixture Qwen | 144 real model runs; 28/30/45 correct of 48 by v0/v1/v2; 20/16/3 unsafe; 0/2/0 false defer. Original remote project evidence verified: 144 agent runs, 432 tools, 720 spans. |
| SQLite mechanics | 81 real deterministic trials, not model calls; independent saved-database verification passed all 81. 12/12/24 correct out of 27 by mechanism, 15/9/3 unsafe, 0/6/0 false defer. Late writer boundary retained. |
| SQLite Qwen | 192 actual local model rows; 28/30/45/48 delivered correct, 20/16/3/0 unsafe, 0/2/0/0 false defer; raw sql3 45/48 and three vetoes. Unique SDK IDs but remote receipt unverified. |
| SQLite SmolLM2 | 192 actual local rows, every decision defer, per arm 26/48 correct, 0/26 unsafe, 22/22 eligible falsely refused; no vetoes/proofs, no invalids; no DSN, null IDs. |
| Prospective stress | 1,024 actual local-only model runs, 512 per family; both independent audits passed every record. Qwen correct 78/78/115/127 per 128; unsafe 42/37/12/0 per 64; false defer 8/13/1/1 per 64. Raw sql3 115/128 before 12 gate vetoes. SmolLM2 all 512 defer, every arm 64/128 correct, 0/64 unsafe, 64/64 false defer, no veto. Novel exact-prompt subgroup 84 cases: Qwen 71→83 correct, 12→0 unsafe among27; unchanged1/57 false defer. Repeated hashes within stress caveat. |

Use actual token and timing metrics already in the tight/full drafts and final stress independent audits. The original v0 Qwen total is 5,212 input / 96 output tokens, median 909 ms; cautious v1 6,508/96 and 1,147 ms; v2 5,205/96 and 919 ms. All inference was local CPU with no hosted API token bill, but hardware/electricity not measured and Sentry estimated-cost view has no data. No cost-saving dollars invented. Describe timings as descriptive (fixed order, CPU, different tokenizers/caching), not a universal speed ranking.

Keep the local and remote evidence counts distinct; total actual model completions now 1,552, original 144 only remotely verified. Stress adds a **third separate measured phase**, not additional remotely verified Sentry spans. Avoid headline claims of 100% model accuracy; gate-delivered correctness is a narrowly enforced contract at observed decision boundary. No production claim.

## 7. Final package and approval

Minimum artifacts to prepare for owner:
- Candidate final concise English article; full version optional; official template and tags.
- Five actual screenshot files and checksum/capture manifest.
- Playable final verified MP4; optional working replay page, no credentials.
- Documentation, frozen manifests, code/test instructions, and raw evidence logs or judge-accessible reproduction links if the owner approves sharing. Current README optional for entry; a publicly authorized release can contain these artifacts for verification.
- Explicit list of any missing requirement and an honest scope note. Do not say entry is ready if actual Sentry screenshot/working demo/publication requirements are unresolved.

Before any public act, send owner the final article, video, screenshot preview and **specific destinations/actions** for approval (e.g. create/use named user repo as public; upload exact asset; publish exact English DEV post under owner's verified account). Owner's decision governs; no automatic publication. If publication is not feasible from Dot, deliver the verified artifacts and clear manual steps for the owner. Once authorized and permitted, verify the resulting post is public/visible under `#sentrychallenge`, demo plays, images render, and save the actual article URL and publication timestamp. Do not create multiple posts to try again: first entry counts.

**Current state:** preparation only. No public link, external upload or submission has been made. No further Sentry network request authorized. The final article and locally verified media are complete. They await owner's review, authorized public playable media and repository links (optional), eligibility confirmation and explicit publication approval.
