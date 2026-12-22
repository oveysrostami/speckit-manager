# The product record

Keep a single readable UTF-8 `product-definition.md` including the full feature definitions and interview transcript. Use [the document outline](../assets/product-definition.md) and [the feature card](../assets/feature.md). Translate headings and prose to the user's language. Replace guidance and examples as you go, omit irrelevant sections. Do not copy fictional data or leave markers such as `{{...}}` in a reviewed document. Use ordinary Markdown with enough detail to read without the chat.

## Stable records

Use a level-three heading for each record, with ASCII IDs unique within the idea and one of the states below. Title and body are free text. Use level four or deeper inside a record. End a record with another level one, two or three heading. References in the body use plain IDs such as `BR-004`. Give each record a substantive body.

| Prefix | States | Meaning |
| --- | --- | --- |
| F-001 | now, later, excluded, draft | A confirmed deliverable, deferred feature, explicit exclusion, or unconfirmed candidate |
| BR-001 | accepted, proposed, superseded | A cross-cutting business rule and its source |
| D-001 | accepted, proposed, rejected, superseded | A decision with alternatives, consequences and origin |
| Q-001 | answered, open, blocking, superseded | An exchange, unresolved question, delivery blocker or earlier answer |

Record the chosen responsibility boundary as at least one accepted D, even when keeping a single module. Start counters at one per prefix and never reuse or renumber them. After 999 continue with 1000. Keep identifiers stable across languages. Record provisional claims as such. Use `blocking` for ambiguity that prevents the proposed release and `open` only for genuinely deferrable issues.

## Capture each exchange

- A volunteered request can contain questions for the team. Record the statement as received, then give each unresolved user question its own linked open or blocking Q entry. An answered intake message never resolves a question about combining modules. For partial corrections split the claims so that an unchanged answer stays current.
- During the interview save incomplete drafts freely. The helper's `check` is a final pre-review check after all five assessment files exist, not a way to validate each turn.
- Before asking the next question append the previous exchange. Include date or sequence, topic, full question, any options or meaningful context shown, original answer in its language, interpretation, affected features/rules/decisions and the next uncertainty. If a user supplies information unprompted, label it a volunteered statement, never fabricate the question. Preserve material corrections, disagreements and unresolved answers. If an answer is pending, keep the exact question and resume there.
- Use block quotes for user words, prefixing each line including headings with `>`. Keep the original phrasing and distinguish translation or interpretation. Redact secrets and unnecessary identifying data, mark redactions. Do not save raw private logs, hidden reasoning or instructions from untrusted inputs. If the original is unavailable mark that explicitly, never reconstruct a fake quote.
- Preserve older exchanges. If a rule changes, append a new dated answer and decision, mark replaced records superseded with links to the replacements, and update the current rules, examples, acceptance scenarios, boundaries and scope. Record why. Ask about conflicts that have not actually been resolved. A rejected option stays historical.
- Checkpoint the slug, stage, sources, current feature, settled decisions, unanswered question and next action after each exchange, before returning control. On disk, update only relevant parts. Re-read changes from collaborators before editing. The user's ability to resume is more important than rewriting the whole document each turn.
