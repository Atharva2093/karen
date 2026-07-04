# J.A.R.V.I.S. Phase 11 — Browser & Task Automation Agent

**Scope note:** This is the biggest single feature added to Jarvis so far. It turns Jarvis from
"executes known commands" into "can navigate and operate a real browser to complete multi-step
tasks for you." The core design rule, non-negotiable throughout every phase below:

> **Jarvis can look, navigate, read, and fill. Jarvis NEVER submits, sends, pays, deletes, or
> confirms anything irreversible without you explicitly approving that specific action first,
> every single time.**

This one rule is what makes "maximal capability" safe. Read it once, keep it in mind for every
phase — it is the answer to almost every "but what if it does X wrong" question below.

**Explicitly excluded, permanently:** Automating Instagram, WhatsApp, or any social platform's
own UI to send messages/DMs on your behalf. This violates those platforms' Terms of Service and
risks your account being suspended or banned — not a risk worth taking for convenience. If you
want programmatic messaging later, that requires an official API (e.g. WhatsApp Business API),
which is a completely different, ToS-compliant integration — not in scope here.

---

## Architecture Overview

```
Voice/Text command
      |
      v
Gemini (decides: is this a browser-task request?)
      |
      v
Browser Agent Loop:
  1. Screenshot / read current page state (Playwright)
  2. Send state + goal to Gemini ("what's the next action?")
  3. Gemini returns a single next action (click X, type Y, scroll, navigate)
  4. Agent checks: is this action classified as SAFE or GATED?
       - SAFE (navigate, click a link, type into a field, scroll): execute immediately
       - GATED (submit, send, pay, delete, confirm-order, agree-to-terms): STOP, tell you
         exactly what it's about to do, wait for explicit "yes"
  5. Repeat until task complete or you stop it
```

Every loop iteration is a Gemini API call — a multi-step form fill could be 10-20+ calls.
This has a real cost; more on this in Phase 11.5.

---

## Phase 11.1 — Foundation: Browser Control Layer

- [ ] Install Playwright (Python) in the existing venv: `pip install playwright && playwright install chromium`.
- [ ] Build a `browser_agent.py` module with core primitives: `open_url()`, `read_page_state()` (returns visible text + interactive elements: buttons, links, inputs, their labels/positions), `click_element()`, `type_into_field()`, `scroll()`.
- [ ] **Critical security decision**: launch Playwright using **your existing logged-in Chromium profile** (via `--user-data-dir` pointing at your real profile, or a persistent context), rather than Jarvis ever handling your usernames/passwords directly. This means:
  - Jarvis never sees, stores, or transmits any of your account passwords.
  - Any site you're already logged into in your normal Chromium stays logged in for the agent too.
  - You never have to give Jarvis credentials for anything — it just reuses your existing sessions.
- [ ] Add a visible indicator when the agent is controlling the browser (e.g. a distinct browser window title or a small overlay banner) so you always know when it's Jarvis driving vs. you.
- [ ] Every action taken (click, type, navigate) gets written to jarvis.log with a timestamp and description, same pattern as existing system controls.

---

## Phase 11.2 — The Confirmation Gate (build this before anything else works end-to-end)

- [ ] Build a classifier step that runs before ANY action is executed: given the action Gemini wants to take, classify it as SAFE or GATED.
  - GATED keywords/patterns (non-exhaustive, err toward gating more, not less): "submit", "send", "pay", "checkout", "confirm order", "delete", "remove account", "agree" (to terms/subscriptions), "buy now", any button whose visible text implies a final/irreversible action.
  - When in doubt, GATE it. A false-positive gate (asking you to confirm something that was actually fine) costs you one extra "yes" — a false-negative (auto-submitting something it shouldn't have) could cost real money or an unwanted commitment. Bias hard toward caution.
- [ ] When a GATED action is hit: Jarvis stops, speaks/displays exactly what it's about to do ("I'm about to submit this Google Form with the answers: [list them]. Should I proceed?"), and waits for your explicit "yes"/"confirm" — same pattern as your existing lock/suspend confirmation flow.
- [ ] Add a global "stop/abort" voice command that immediately halts the agent mid-task, same as your existing barge-in pattern.
- [ ] Test this gate thoroughly BEFORE building out more capability in 11.3 — this is the safety foundation everything else depends on.

---

## Phase 11.3 — Personal Info Vault (for auto-filling forms)

- [ ] Create a local, gitignored `personal_profile.json` storing fields you choose to provide once: name, email, phone, address, etc. — whatever you're comfortable pre-filling into forms.
- [ ] **Important data-flow disclosure**: when Jarvis reads a form and decides what to fill, the page content and your profile fields get sent to the Gemini API as part of the decision-making prompt (same as any other Gemini query in this project). This is not "leaked" in an insecure sense, but it does mean this data leaves your machine to Google's API, same as every other Gemini-routed command already does. If there's specific info you don't want ever sent to Gemini (e.g. a specific ID number), simply don't put it in the profile — Jarvis can't fill what it doesn't have.
- [ ] Never store passwords, payment card numbers, or bank details in this file — the browser-profile-reuse approach in 11.1 means Jarvis should never need them. If a form asks for payment info, that's an automatic GATE — Jarvis fills what it safely can, then stops and hands control to you for anything payment-related, always.
- [ ] chmod 600 this file like config.json.

---

## Phase 11.4 — Task Capabilities (build and test in this order)

- [ ] **Google Forms fill (start here — most common structured use case)**: Jarvis opens the link, reads each question, fills answers from your profile or from what you tell it verbally ("fill the form, my answer for 'department' is Computer Engineering"), then GATES before the final submit.
- [ ] **General multi-step web navigation**: "go to X site and find Y" — search, click through results, read back what it found. No filling/submitting involved, so this is naturally lower-risk — good second target.
- [ ] **Registration link auto-fill (from your earlier request)**: open a link shared with you (e.g. from WhatsApp — you paste/say the link to Jarvis, Jarvis doesn't read your WhatsApp itself), read the registration form, fill known fields from your profile, GATE before submit. Treat every unfamiliar site's form layout as unpredictable — if Jarvis can't confidently identify a field, it should ask you rather than guess.
- [ ] Explicitly NOT in scope: anything requiring Jarvis to read your private messages/DMs itself (Instagram, WhatsApp, email inbox content beyond what you already approved in Phase 8's read-only Gmail summary). You bring it a link or a task; it doesn't autonomously browse your private accounts hunting for tasks to do.

---

## Phase 11.5 — Cost & Reliability Controls

- [ ] Add a max-steps limit per task (e.g. 25 loop iterations) so a confused agent can't loop forever burning API calls — if it hits the limit, it stops and reports what it managed to do, rather than continuing indefinitely.
- [ ] Log estimated API calls used per task so you can see the real cost of "have Jarvis fill this form" vs. a simple voice command.
- [ ] Add a visible "agent is working..." status in the HUD so you know a multi-step task is in progress, with a live log of each step it's taking (helps you catch a mistake early and hit stop, rather than finding out after 15 wrong steps).

---

## What Only You Need to Decide/Provide

- [ ] Confirm you're comfortable with Playwright reusing your real logged-in Chromium profile (this is what avoids Jarvis ever needing your passwords — recommended, but it's your call).
- [ ] Decide what goes in your personal_profile.json — only what you're comfortable having sent to Gemini as part of form-filling context.
- [ ] Review and expand the GATED keyword list in 11.2 with anything specific to sites you actually use often, so the safety net matches your real usage.
- [ ] Accept the API cost tradeoff — multi-step agent tasks cost meaningfully more per use than a simple voice command; decide if that's worth it for your usage patterns.

---

## How to Instruct Your Agent

> Follow JARVIS_PHASE_11_AGENT_PLAN.md in order: 11.1 → 11.2 → 11.3 → 11.4 → 11.5. Do not
> proceed to 11.3 until 11.2's confirmation gate is built and tested — this is the safety
> foundation and must exist before any real task capability is added. For every GATED action
> definition, err toward gating more actions rather than fewer. Show me a summary and wait for
> my confirmation after each sub-phase, since this is higher-risk functionality than previous
> phases.
