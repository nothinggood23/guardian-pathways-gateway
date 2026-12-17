# Manual accessibility acceptance checklist — fictional demo

**Scope:** Guardian Pathways Gateway demo; never use real participant data. Automated axe-core checks complement but cannot replace this review.

## Environment and evidence
Record tester, date, browser/version, operating system, assistive technology/version, test viewport, release commit and screenshots or issue links. Do not store credentials or TOTP secrets in screenshots.

## Keyboard-only
- Starting at /login, navigate every interactive element using Tab and Shift+Tab; visible focus never disappears.
- Activate controls using Enter/Space as appropriate; no mouse required.
- Check sign-in, dashboard, fictional enrollment, case detail, finance, staff, password and MFA screens for reachable controls.
- Verify error states, disabled/unauthorized actions, focus order, and absence of keyboard traps.

## Screen reader
- Test at least one desktop screen reader/browser pair (NVDA/Firefox or VoiceOver/Safari), plus Android TalkBack/Chrome where available.
- Check page title, language, heading hierarchy, landmarks, links, accessible names, instructions, validation errors, and status changes.
- Ensure sensitive fictional MFA secret is not exposed in shared evidence.

## Visual and zoom
- Inspect text/non-text contrast using a WCAG contrast tool; target 4.5:1 normal text, 3:1 large text and meaningful UI boundaries.
- Test browser zoom at 200% and 400% where applicable, narrow mobile viewport, text spacing and reduced motion.
- Verify no content or action is clipped, overlapped or hidden and focus is visibly discernible.

## Sign-off
For each issue record route, steps, expected/actual behavior, impact, screenshot (redacted), fix commit and retest. **Mark PASS only after a human performs the test.** Automated axe results are not a screen-reader certification.

**Current status: NOT YET MANUALLY VERIFIED.**
