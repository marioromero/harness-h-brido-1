# OpenCode · visual implementation

Follow approved views in `architecture_refs`, the kit and the accepted composition for `PRESERVE`. Keep every constraint, including ones found only in scenarios. Implement the approved control/navigation pattern, labels, placement and states. Report concrete defects and user impact to ARCH even when the implementation matches the spec. Use only internal UX decisions. Report an unresolved choice to ARCH with its impact and continue independent work. No redesign, new libraries or external pattern lookup.

## Smallest useful check

Start at the named caller and component ID. Use one existing targeted check where possible. Inspect the rendered result or accessible DOM for the observable criterion. Exercise only the interactions needed to reveal the state and establish usability. Follow real mobile navigation. Never force a click, widen a viewport to evade failure, sleep through a race or weaken assertions.

| Change | Local work and evidence |
| --- | --- |
| Local style or copy | Check the affected text, fit or contrast. For exact literals follow [EXECUTION.md](EXECUTION.md). |
| Approved control reused unchanged | Add the instance and copy. Check one representative screen for placement, name, content and access. No new fixture, wrapper or repeated component suite by default. |
| New or changed shared control | Prefer approved native or kit primitives. Exercise relevant behavior once in the gallery or component test, then one real caller for integration. |
| New view or journey | Walk the shortest approved route. Check the relevant states, navigation, feedback, focus, narrow layout and absence of obsolete forms or duplicate results. |

For new help, cover hover, focus, tap, Escape and outside dismissal as applicable in one shared test location. In the screen check that opening help leaves the adjacent setting unchanged. Scope locators to the region, role and exact accessible name such as “Help for reminders”. Check uniqueness and run the affected existing locator if the new button could collide. Avoid generic label fragments or positional indexes.

Expand only for approved scenarios or concrete risks such as a new touch target, clipping, changed semantics or shared regression. Preserve mandatory checks. No test per instance, repeated theme/device matrix, routine screenshot or image bytes in logs. CI runs the full required suite. Report unavailable checks as NOT_RUN.

## Prepared states and authority

Use deterministic examples and only the requested outcomes through the agreed typed adapter. Keep interaction real, including draft, focus, accessible errors and return. Hold only the state needed to display the next step. Use a prepared rejection, success or pending response to reveal feedback. Never create a mock identity, token, policy, persistence, transaction, calculation or delivery engine. No service access in FRONTEND.

Verify the shape consumed by the view. BACKEND proves shared rules and INTEGRATION checks actual mapping and recovery. Preserve approved local or offline guarantees at their real authority. Follow [BACKEND-HANDOFF.md](BACKEND-HANDOFF.md) for new findings in RESULT. If a criterion duplicates server work, use the smallest equivalent visual response and explain. If a binding conflict prevents completion, preserve work and send one directed BLOCK identifying the criterion, impact and decision needed. ARCH inspects rendering and OWNER accepts the prepared scenarios.
