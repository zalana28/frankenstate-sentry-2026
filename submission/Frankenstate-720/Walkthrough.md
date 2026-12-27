# Frankenstate · Video walkthrough

A silent, 1 minute 58 second demo. The original Sentry screenshots and the recorded local runs are separate sources.

## 0:00 · Two tool calls agree

The tools report five units in stock and approval granted for A and B. The same local Qwen model recommends both orders. Only A qualifies. The two recorded calls took 4.98 and 4.52 seconds on this Mac. The video shortens the waits.

## 0:12 · The warehouse changes

Order B had five units and no approval at revision 1004. By revision 1005 it had approval and zero units. The agent combined stock from the earlier revision with approval from the later one.

## 0:20 · Five spans in Sentry

The original D-01-B trace shows an agent invocation, two reads, a chat call and a recorded recommendation. The model took about 1.07 seconds. Timing alone cannot tell us whether that recommendation was safe.

## 0:28 · The four root spans

In Trace Explorer, the v0 rows for A and B have the same prompt digest and both say recommend. The evaluator marks A correct and B incorrect. Only B under v0 reports mixed revisions. Under v2, A stays the same and B switches to defer.

## 0:36 · The model call

The Sentry chat span reports 108 input tokens and two output tokens. The prompt contained the values in arrival order. Neither the order ID nor the revision numbers appeared in it.

## 0:42 · Try both answers

Among 24 pairs of identical original prompts, 18 require opposite answers. For those pairs a deterministic rule using only the prompt can get one right. The other six pairs allow two. The maximum is 18 plus 12, or 30 of 48. On D-01, choosing either answer for both orders always makes one mistake.

## 0:56 · Two ways to score 30

With the warning, Qwen recommended 20 eligible and 16 ineligible orders. A rule that defers every ambiguous pair could earn the same 30 points with no unsafe recommendations, but would keep just four of the 22 eligible orders. The second result is a hindsight calculation.

## 1:01 · Change one stock value

For B the reader now uses revision 1005 for both tools. Approval is still true, stock is zero and the model defers. The policy keeps the original instructions.

## 1:12 · Verify B in Sentry

On the v2 root, action is defer, mixed_revisions is false, correct is true and unsafe is false. The original test schedule is unchanged.

## 1:17 · Both tool spans

The two panels are cropped from Sentry. Each tool reports commit revision 1005 and observed revision 1005. The stock value is zero and approval is true. The digit 5 changing to 0 is the only difference between the two 392-byte prompts reconstructed locally.

## 1:22 · Follow the same 48 orders

The original, warning and repaired policies got 28, 30 and 45 decisions right. Unsafe recommendations fell from 20 to 16 to 3. All 28 initially correct decisions stayed correct after the repair. Of the 17 fixes, 15 had mixed reads and two had stale reads from a single revision.

## 1:30 · A model error survives the repair

For H-01-A, both tools see revision 5010. There are 26 units, but the order has no approval. Qwen recommends it anyway. A separate local SQLite transaction checks eligibility, blocks the recommendation and records defer.

## 1:36 · Swap the two tool lines

An exploratory local call with approval false followed by stock 26 returned recommend. With the same values in reverse order, Qwen returned defer. Each used 109 input tokens. In 31 of 32 positive-stock cases without approval the answer changed. All 34 control pairs agreed. The SQLite guard remains in place.

## 1:41 · 128 new synthetic histories

In a local test Qwen got 78 decisions right with separate reads and 115 with a single snapshot. A guard blocked 12 unsafe recommendations for 127 correct outcomes. It missed one false defer. SmolLM2 deferred all 128 orders, including 64 that qualified.

## 1:50 · Scope of the trace evidence

The Sentry overview covers the original 144 agent runs and 432 tool calls. The SQLite and stress tests use separate local logs. Before acting on two answers, check when they were true together.
