# Interview tactics

Use these as lenses. The interview follows the answer and the evidence, with no fixed quota.

- Ask one clear decision at a time by default. If the user prefers batches, group independent questions. Explain the consequence of a material choice in one sentence. Supply useful options and trade-offs when they help, leave room for another answer or “I don't know”. Avoid forcing a choice between technical terms.
- First ask for a real moment. Who needs what, what happens today, and what triggered the request? Look for affected non-users, staff, organization boundaries and exceptions. Distinguish stated demand, observed behavior and assumptions. Do not invent metrics, actors or commitments.
- Check existing capabilities and terminology before proposing new work. Cite a path and revision or a dated observation. If a past spec conflicts with the user's present intent, surface both and ask whether this is a deliberate change. Do not claim a historical requirement is running code.
- Maintain a short working list of confirmed, uncertain and unexplored areas in the document. Pick the next question by impact on scope, ownership, irreversible outcomes or acceptance. Summarize decisions at topic boundaries and allow corrections without forcing a confirmation after each answer.
- When the user adds “I also want ...”, capture it immediately with a stable feature ID. Ask whether both outcomes depend on each other, have different users, or should ship independently. Explore each agreed area. A suggestion becomes scope only after confirmation.
- For every selected feature follow actor → trigger → preconditions → normal path → completion evidence → exceptions → recovery. Probe permissions, what the user sees, repeated actions, cancellation, timing, conflicts, support and reporting when relevant. Ask for the rule behind a single example, then test the reverse or boundary case.
- Simulate one normal and one hard journey with concrete names, times, states or numbers. Show the expected result as a hypothesis if unconfirmed. Verify totals and invariants. Test at least one interaction across features when they share state. Flag a counterexample before proposing a correction.
- If the user says “you decide”, recommend a reversible option and record the delegation and reason. Do not silently decide a material business rule. If they pause, save where to continue. If they want a partial draft, show gaps without marking it approved.

## Illustrative branch, never defaults

User says “Wallet”. If the first outcome is incentive credit, ask whether credits are granted by campaigns, customers or operations. If they mention bank withdrawal, try “اگر ۵۰۰ هزار ریال نقد و ۲۰۰ هزار ریال هدیه داشته باشم، می‌تونم ۶۰۰ هزار ریال برداشت کنم؟” If the answer is no, distinguish available to spend from available to withdraw. Ask what happens after a mixed purchase, a partial refund, or an expired credit. If the first outcome is just seeing a balance, start with who sees which balance and why. Do not impose payments, sellers or a banking workflow on that product.
