# AI Agent Development Guide

**For**: Future AI coding agents (Claude, Gemini, other LLM-based developers)

**Purpose**: Explicit rules, workflows, and constraints for working with the KAREN codebase

---

## 🚫 Before You Code: Read These Files First

**In this order**:

1. **PROJECT_STATE.md** — What currently works and what doesn't
2. **IMPLEMENTATION_PLAN.md** — What you're supposed to build
3. **BUGS.md** — What's currently broken
4. **ARCHITECTURE.md** — How the system is designed
5. **AI_AGENT_GUIDE.md** (this file) — Rules for working on this codebase
6. Relevant source files — Inspect actual code before modifying it

**Never assume documentation is correct.** Verify against actual implementation.

---

## 🎯 Core Rules

### Rule 1: Source of Truth Hierarchy

```
Actual Code > Test Results > Documentation Assumptions
```

When documentation contradicts code:
- Trust the code
- Update the documentation
- Record the contradiction in your work summary

### Rule 2: Scope Control

**Every change must be scoped and justified.**

Before coding:
- Identify the single feature you're implementing
- List which files you will modify
- Identify files you will NOT modify
- Explain why your changes don't affect unrelated code

Example:
```
FEATURE: Phase 11.5 Cost Tracking

FILES TO MODIFY:
- main.py (add cost tracking to browser task loop)
- static/app.js (display cost in HUD)

FILES NOT MODIFIED:
- system_control.py (no OS control changes)
- ai_agent.py (Gemini schema unchanged)
- browser_agent.py (automation logic unchanged)

REASON: Cost tracking is purely visibility/logging, 
not a functional change.
```

### Rule 3: Verification Before "Complete"

**Never claim work is "implemented" without testing.**

Status progression:
```
NOT STARTED
    ↓
IN PROGRESS (code written, untested)
    ↓
IMPLEMENTED (code written, basic validation passed)
    ↓
VERIFIED (code tested against requirements)
```

A task must reach VERIFIED before it can be marked complete in IMPLEMENTATION_PLAN.md. Status may be updated to IN PROGRESS while work is actively underway.

### Rule 4: No Duplicate Roadmaps

**IMPLEMENTATION_PLAN.md is the ONLY roadmap.**

- Do not create new plan files
- Do not add plans to IMPLEMENTATION_LOG.md
- Do not keep old roadmaps around
- Archive superseded plans to docs/archive/

### Rule 5: Single Work Item Per Session

Focus on one feature, one bug fix, or one verification task per development session. This makes:
- Changes atomic and reviewable
- Rollback simpler if needed
- Documentation updates cleaner
- Test results clear

### Rule 6: Update Documentation After Work

**After any implementation or verification, update in this order:**

1. **IMPLEMENTATION_PLAN.md** — Update task status as work progresses; only mark the task VERIFIED after successful verification
2. **VERIFICATION.md** — Add test results
3. **IMPLEMENTATION_LOG.md** — Record what was completed
4. **PROJECT_STATE.md** — Update current capabilities if needed
5. **BUGS.md** — Remove fixed bugs, add new ones if discovered
6. **CHANGELOG.md** — Add user-facing note if meaningful change

**Do not skip documentation updates.** They are as important as code.

---

## 🔍 Before Changing Anything: Inspection Checklist

```
[ ] Read PROJECT_STATE.md
[ ] Read IMPLEMENTATION_PLAN.md
[ ] Read BUGS.md
[ ] Check git status (any uncommitted changes?)
[ ] Read the relevant source files
[ ] Understand the current implementation
[ ] Identify what will change
[ ] Identify what won't change
[ ] Plan verification approach
[ ] Identify which documentation files you'll update
```

Never skip this checklist.

---

## 💻 During Development

### Branch Organization

Keep your changes focused:

```
Feature: Single, well-defined capability
Bug Fix: Single, specific issue
Verification: Single test or test suite
Documentation: Changes to docs only
```

### Code Quality Standards

1. **Maintain existing style** — Match the codebase style (not your personal preference)
2. **Preserve functionality** — Unless explicitly fixing a bug, don't change behavior
3. **Add comments** — Explain why, not what
4. **Handle errors** — Fail gracefully, never crash
5. **Test before finishing** — Run your feature before claiming it works

### Common Pitfalls to Avoid

❌ **Don't**:
- Modify unrelated files "while you're at it"
- Claim implementation without testing
- Mark a task complete in IMPLEMENTATION_PLAN.md before verification
- Leave resolved bugs in BUGS.md
- Create new documentation files when existing ones suffice
- Skip git commits with unclear messages
- Assume documentation is accurate

✅ **Do**:
- Make focused, atomic changes
- Test thoroughly before committing
- Update documentation after verification
- Remove fixed bugs immediately
- Reference actual files and line numbers
- Write clear git commit messages
- Verify documentation against code

---

## ✅ After Development: Mandatory Steps

### Step 1: Test Your Work

**Run verification tests for your feature:**

- Automated tests (if applicable)
- Manual tests (if automated not possible)
- Regression tests (ensure you didn't break existing features)

Document results in VERIFICATION.md before proceeding.

### Step 2: Update IMPLEMENTATION_PLAN.md

Mark your task as VERIFIED:

```markdown
### FEATURE-NNN — Feature Title

Status: VERIFIED

Feature fully implemented and tested on [DATE].
See IMPLEMENTATION_LOG.md for details.
```

### Step 3: Add Entry to IMPLEMENTATION_LOG.md

Record your work:

```markdown
### [DATE] — Feature Title (Phase X.Y)

* **Feature implemented**: Brief description
* **What Changed**: 
  * Change 1
  * Change 2
* **Related files**: 
  * file1.py
  * file2.js
* **Verification**: Test performed and passed
* **Result**: Feature now works as specified
```

### Step 4: Update VERIFICATION.md

Record test evidence:

```markdown
## FEATURE-NNN: Feature Title

**Test ID**: FEATURE-NNN-TEST-001
**Status**: PASS
**Date**: [DATE]
**Details**: [What you tested and result]
```

### Step 5: Update PROJECT_STATE.md if Needed

If your feature changes current capabilities:

```markdown
| Feature Name | Status | Details |
|---|---|---|
| New Feature | VERIFIED | Works as specified, tested [DATE] |
```

### Step 6: Update BUGS.md if Needed

If you discovered new bugs:

```markdown
## BUG-NNN: Bug Title

**Severity**: HIGH/MEDIUM/LOW
**Status**: OPEN
**First Observed**: [DATE]
**Description**: [Brief description]
```

If you fixed bugs, REMOVE them from BUGS.md entirely.

### Step 7: Update CHANGELOG.md if User-Facing

For meaningful user-visible changes:

```markdown
## [DATE] — Version X.X

### Added
- New feature description

### Fixed
- Fixed bug description
```

---

## 🧪 Testing Requirements

### What Must Be Tested

Every implementation must be verified. Use this matrix:

| Component | Test Type | Who Tests | When |
|-----------|-----------|-----------|------|
| **Backend Endpoint** | Manual HTTP test | Agent | Before VERIFICATION |
| **Frontend UI** | Manual browser test | Agent | Before VERIFICATION |
| **Voice Feature** | Manual voice test | Agent (if possible) | Before VERIFICATION |
| **System Control** | Manual OS test | Agent (if possible) | Before VERIFICATION |
| **Browser Automation** | Manual automation test | Agent (if possible) | Before VERIFICATION |

### Testing Approach

**Automated tests** (preferred):
- Unit tests for functions
- Integration tests for endpoints
- Regression tests for existing features

**Manual tests** (acceptable):
- Click buttons and verify behavior
- Speak commands and verify response
- Check logs for errors
- Verify state changes in HUD

**Destructive tests** (requires confirmation):
- Tests that suspend, lock, or modify system
- Tests that require user approval
- Tests of destructive browser actions

Document what you tested, expected result, and actual result in VERIFICATION.md.

---

## 📊 Documentation Update Checklist

After every implementation, verify you updated:

```
[ ] IMPLEMENTATION_PLAN.md — Status reflects actual progress; completed work is VERIFIED
[ ] IMPLEMENTATION_LOG.md — New entry with work details
[ ] VERIFICATION.md — Test results recorded
[ ] PROJECT_STATE.md — Current capabilities updated (if needed)
[ ] BUGS.md — Fixed bugs removed, new bugs added (if any)
[ ] CHANGELOG.md — User-facing note added (if meaningful)
[ ] Git commit — Clear message documenting what changed
```

Do not declare work "done" if any of these are unchecked.

---

## 🐛 When You Find a Bug

### If It's a Known Bug in BUGS.md

1. Inspect the actual problem
2. Verify it's still reproducible
3. If fixed, remove from BUGS.md
4. If still broken, optionally update severity/status
5. If related to your work, fix it and document in IMPLEMENTATION_LOG.md

### If It's a New Bug

1. Add to BUGS.md with:
   - Clear title
   - Reproduction steps
   - Expected vs. actual behavior
   - Affected files
   - Severity
2. Do NOT fix it unless it blocks your current task
3. If you fix it, remove from BUGS.md and document in IMPLEMENTATION_LOG.md

---

## 🚨 When You Discover Contradictions

**Documentation vs. Code Mismatch:**

1. Determine which is correct by inspecting actual implementation
2. Update documentation to match code
3. Record in your work summary: "Documentation inconsistency found and resolved"
4. Example: "README.md claimed port 8001, code uses 8002. Updated README.md."

**Status Claims vs. Actual State:**

1. If documentation claims something is VERIFIED but code has issues, update status
2. If code shows a feature is implemented but plan says it's NOT STARTED, update plan
3. Example: "IMPLEMENTATION_PLAN.md claimed Phase 3 not started, but code is 95% complete. Updated status to IN PROGRESS."

---

## 📁 File Organization

### Source Files You'll Modify

```
main.py                 — FastAPI server, routes, WebSocket
system_control.py       — OS interaction, hardware stats, shell commands
ai_provider.py          — AI Provider Abstraction (LocalOllamaProvider default, GeminiProvider optional)
ai_agent.py             — Action schema definitions (KarenAction, ApprovedAction)
browser_agent.py        — Playwright automation, DOM reading
static/app.js           — Frontend state, WebSocket, voice interface
static/hud.html         — Frontend structure
static/style.css        — Frontend styling
config.json             — Settings storage
personal_profile.json   — User data vault (never commit to git)
approved_apps.json      — App allowlist
jarvis.service          — systemd service definition
requirements.txt        — Python dependencies
```

### Documentation Files You'll Update

```
docs/PROJECT_STATE.md           — Current capabilities
docs/IMPLEMENTATION_PLAN.md     — Roadmap status
docs/IMPLEMENTATION_LOG.md      — Historical record
docs/VERIFICATION.md            — Test results
docs/BUGS.md                    — Active issues
docs/CHANGELOG.md               — User-visible changes
docs/ARCHITECTURE.md            — System design
docs/DECISIONS.md               — Why choices were made
docs/AI_AGENT_GUIDE.md          — This file
docs/README.md                  — Documentation index
docs/TEST_PLAN.md               — Testing requirements
docs/UI_UX_PLAN.md              — Design specification
```

### Archive (Read-Only)

```
docs/archive/                   — Old plans, obsolete docs
```

---

## 🎓 Learning the Codebase

If you're new to KAREN, study in this order:

1. **README.md** (root) — High-level overview
2. **ARCHITECTURE.md** — System design and data flow
3. **main.py** — FastAPI server and routes (start of most requests)
4. **static/app.js** — Frontend controller (understand the HUD)
5. **system_control.py** — OS interactions (what actually happens)
6. **ai_provider.py** — AI Provider Abstraction (Local Ollama default, Gemini optional)
7. **ai_agent.py** — Action schemas and Butler guidelines
8. **browser_agent.py** — Browser automation (DOM-first reasoning)

Once you understand these, check IMPLEMENTATION_PLAN.md to see what's next.

---

## 🔗 Common Workflows

### Workflow 1: Implementing a New Feature

```
1. Read IMPLEMENTATION_PLAN.md, find next unstarted feature
2. Read PROJECT_STATE.md to understand current state
3. Read ARCHITECTURE.md to understand where it fits
4. Inspect relevant source files
5. Write code with clear scope
6. Test thoroughly
7. Update IMPLEMENTATION_LOG.md
8. Update VERIFICATION.md with test results
9. Update IMPLEMENTATION_PLAN.md with the verified status and evidence reference
10. Update PROJECT_STATE.md if user-facing
11. Update CHANGELOG.md if meaningful change
```

### Workflow 2: Fixing a Bug

```
1. Read BUGS.md, identify the bug
2. Inspect reproduction steps
3. Study relevant source files
4. Write fix with minimal scope
5. Test the fix works
6. Test you didn't break other things
7. Remove bug from BUGS.md
8. Update IMPLEMENTATION_LOG.md
9. Update VERIFICATION.md with fix verification
10. Update CHANGELOG.md (under "Fixed")
```

### Workflow 3: Verifying a Feature

```
1. Read IMPLEMENTATION_PLAN.md, find feature to verify
2. Read PROJECT_STATE.md to understand what should work
3. Read VERIFICATION.md to see past test evidence
4. Manually test the feature works as specified
5. Document test results in VERIFICATION.md
6. If tests fail, update BUGS.md
7. If tests pass, update IMPLEMENTATION_PLAN.md (mark VERIFIED)
8. Update PROJECT_STATE.md if status changed
```

### Workflow 4: Documenting a Discovery

```
1. Identify what you discovered (architecture, constraint, pattern)
2. Determine which documentation file should contain it
3. Add clear, concise explanation
4. Reference relevant source files
5. Include dates and context
6. Avoid duplicating information elsewhere
```

---

## 🆘 When You Get Stuck

**Check this order**:

1. **BUGS.md** — Is there a known issue?
2. **ARCHITECTURE.md** — Is there a design doc?
3. **IMPLEMENTATION_LOG.md** — Has this been done before?
4. **DECISIONS.md** — Was there a reason for the current design?
5. **Source code comments** — What do the developers say?
6. **Git history** — What changed recently?

**If still stuck**:
- Add a new bug to BUGS.md with "BLOCKED" status
- Document what you tried
- Wait for human developer guidance

---

## ✨ Excellence Standards

Write code that would make the original developers proud:

- **Clarity**: Code is readable and self-documenting
- **Safety**: Errors are caught and handled gracefully
- **Efficiency**: No unnecessary operations or API calls
- **Maintainability**: Future agents can understand it
- **Testing**: Changes are verified before commit
- **Documentation**: Every feature is documented
- **Consistency**: Follows the codebase style

Remember: **Writing documentation is part of development**, not something to do after.

---

## 📋 Final Checklist Before Finishing

```
Code Quality:
[ ] Code is readable and follows style
[ ] Error handling is complete
[ ] No unnecessary changes
[ ] Related code reviewed

Testing:
[ ] Feature tested and working
[ ] No regressions introduced
[ ] Edge cases considered
[ ] Test results documented

Documentation:
[ ] IMPLEMENTATION_PLAN.md updated
[ ] IMPLEMENTATION_LOG.md updated
[ ] VERIFICATION.md updated
[ ] PROJECT_STATE.md updated (if needed)
[ ] BUGS.md cleaned up
[ ] CHANGELOG.md updated
[ ] Code comments clear

Git:
[ ] Changes committed with clear message
[ ] No personal_profile.json in commit
[ ] No config.json with real API keys committed

Handoff:
[ ] Next task identified
[ ] Documentation complete
[ ] No work left undocumented
```

Do not skip this checklist.

---

**Good luck. Build something great. Update your documentation.**
