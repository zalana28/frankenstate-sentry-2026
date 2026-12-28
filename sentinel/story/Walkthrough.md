# Three in stock. Why did my agent say no?

This silent walkthrough combines native Sentry captures, a recorded local Qwen run with shorter waits and offline case replays. All orders and bookings are synthetic.

**00:00** Zero unsafe recommendations. I was still losing good orders.

**00:05** Qwen saw zero stock and deferred. The call took 3.52 seconds.

**00:09** The refresh found three in 0.41 ms. Qwen had already answered.

**00:13** Stock was older than the approval. I checked the zero before asking Qwen.

**00:17** Now the prompt includes the restock. Qwen recommends fulfillment.

**00:21** The tool returned three at revision 2. SQLite accepted the same revision.

**00:26** Three seats opened up. A fresh read put them in the prompt.

**00:31** Compare the two runs. Only two of the 24 prompts changed.

**00:36** In a different order, someone took the last unit after verification.

**00:40** The write rejected stale proof. My guard allowed one fresh check.

**00:44** The last unit was still gone. The retry kept the order blocked.

**00:48** Here permission returned before the retry. The new proof passed.

**00:52** The verifier blocked eight unsafe proposals. The transaction stopped four more.

**00:58** I reran the same 12 synthetic schedules in two domains.

**01:02** These are known cases. I designed the fix after seeing the misses.

**01:06** The opposite mistake started this project. Qwen recommended both orders.

**01:14** In B, the agent read five units at revision 1004.

**01:17** It read approval at 1005. No row ever had both facts.

**01:21** Eighteen identical prompt pairs required opposite answers.

**01:27** Seven traces lacked their first two reads. I reproduced an empty trace header.

**01:31** I initialized sampling context before the first read. All 14 new IDs arrived.

**01:36** I joined each exported span and decision log back to its local record.

**01:41** I replayed one proposal across 32 local schedules without calling Qwen.

**01:45** Change the row after the retry reads it and all four good orders are lost.

**01:50** Open S-036 in the inspector. Follow the tool span to the decision.

**01:54** Load the sample or drop in a compatible Sentry export. It stays in your tab.
