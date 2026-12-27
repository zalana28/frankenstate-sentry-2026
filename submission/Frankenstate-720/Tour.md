# Two orders in 30 seconds

Silent walkthrough of the offline demo. These are recorded calls and synthetic orders. The last four scenes use a separate SQLite experiment.

**0 s** · Two tools report five units and approval for both orders. Would you ship?

**3 s** · A qualified. B had five units before approval. By the time approval arrived, B had sold out.

**7 s** · Four Sentry read spans for B. The original stock came from revision 1004. Approval came from 1005.

**11 s** · Hide one read. The checker withholds the diagnosis.

**13.5 s** · Read both at revision 1005. One digit in the prompt changes. The agent now defers B.

**17 s** · A separate SQLite experiment on 128 orders. Qwen alone made twelve unsafe recommendations.

**20 s** · In the same transaction the guard checks the current row and writes a harmless receipt. All twelve are blocked.

**23.5 s** · All 63 valid recommendations pass. This order is approved and still has stock.

**26.5 s** · One eligible order is still missed. A veto cannot rescue a defer.

