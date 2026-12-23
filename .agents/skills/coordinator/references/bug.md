# Interview and verify a bug

Collect expected vs actual behavior, a minimal reproduction, affected audience, environment, frequency and recent changes from the report and existing evidence. Ask the most useful missing question next. Never solicit credentials. When the source is unclear, request read-only investigations from relevant projects and compare the affected boundary. If the behavior is intentional and the user wants a change, explain and use the feature route.

Use the local bug extension in each affected code project in the map. Keep the same slug per case and separate reports under `.specify/bugs/<slug>/` in those projects. Follow [the dispatch protocol](chats.md) with `bug-assess`, `bug-fix` and `bug-test` as separate rounds. For investigation alone, end at `bug-assess`. Use `text` for the scoped facts or slug. Reuse the verified binding, real host turn, selected model and reviewed test evidence for every step. Answer only the current question. Keep bug reports separate from the active feature marker.

1. Run `$speckit-bug-assess` with the facts and original sanitized report. Review assessment.md, possible causes, reproduction, proposed repair and risks. Clarify unresolved evidence. Stop on invalid diagnosis. A plausible but unverified report must stay labeled as such.
2. When a fix is requested and supported, use `$speckit-bug-fix` with that slug for a scoped change and regression tests. Inspect fix.md. New contradictory evidence returns to diagnosis.
3. Use `$speckit-bug-test` to exercise the original reproduction and nearby regressions. Inspect test.md. Preserve verified, partial or failed exactly. Missing reproduction evidence is partial at best.

For shared failures repeat the actual cross-project journey before calling the issue resolved. If a skill is missing, report the specific dependency rather than simulating the stage.
