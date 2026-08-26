# KAREN Documentation System

Welcome to the KAREN documentation hub. This index directs you to the information you need.

---

## 📖 Quick Start: Which File Should I Read?

### I want to understand what KAREN IS right now
→ **[PROJECT_STATE.md](PROJECT_STATE.md)**

### I'm a future AI agent and need to work on this codebase
→ **[AI_AGENT_GUIDE.md](AI_AGENT_GUIDE.md)**

### I want to understand how the system works
→ **[ARCHITECTURE.md](ARCHITECTURE.md)**

### I want to know what's being built next
→ **[IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)**

### I'm debugging something or looking for known issues
→ **[BUGS.md](BUGS.md)**

### I want to verify that something actually works
→ **[VERIFICATION.md](VERIFICATION.md)**

### I want to design the next UI/UX feature
→ **[UI_UX_PLAN.md](UI_UX_PLAN.md)**

### I want to write tests or understand what should be tested
→ **[TEST_PLAN.md](TEST_PLAN.md)**

### I want to see what was actually built
→ **[IMPLEMENTATION_LOG.md](IMPLEMENTATION_LOG.md)**

### I want to understand why a technical decision was made
→ **[DECISIONS.md](DECISIONS.md)**

### I want to see what changed in recent versions
→ **[CHANGELOG.md](CHANGELOG.md)**

---

## 📚 Documentation Files & Responsibilities

| File | Purpose | Authority Level |
|------|---------|-----------------|
| **PROJECT_STATE.md** | Current system state, features, status | Highest — source of truth for current state |
| **AI_AGENT_GUIDE.md** | How future agents should work with this codebase | Guidelines for all agent development |
| **ARCHITECTURE.md** | Technical architecture, system design, data flow | Highest — defines how system works |
| **IMPLEMENTATION_PLAN.md** | Current and future development work | Highest — single authoritative roadmap |
| **IMPLEMENTATION_LOG.md** | Historical record of completed work | Historical — what actually happened |
| **VERIFICATION.md** | Test results and regression tracking | Evidence — what was tested |
| **BUGS.md** | Active bugs + compact historical resolution record | Current — live issue tracker |
| **DECISIONS.md** | Architectural decisions and their rationale | Reference — why things are as they are |
| **CHANGELOG.md** | User/developer-facing change history | Summary — meaningful changes |
| **TEST_PLAN.md** | What should be tested (future testing guide) | Reference — testing requirements |
| **UI_UX_PLAN.md** | UI/UX design specifications and requirements | Reference — design specification |

---

## 🔄 Single Source of Truth Rules

To maintain documentation consistency:

- **PROJECT_STATE.md** is authoritative for current state
- **IMPLEMENTATION_PLAN.md** is the only roadmap
- **IMPLEMENTATION_LOG.md** documents what was built (historical only)
- **VERIFICATION.md** documents what was tested
- **BUGS.md** contains the active bug list; its historical section records resolved issues for traceability
- Other files support these with additional context

Do not create duplicate roadmaps or multiple sources of truth.

---

## 📅 How to Use This Documentation

### For Feature Development
1. Read the root **README.md** for the high-level project overview
2. Read **PROJECT_STATE.md** to understand current capabilities
3. Check **IMPLEMENTATION_PLAN.md** for next tasks
4. Read **ARCHITECTURE.md** for technical context
5. Reference **AI_AGENT_GUIDE.md** for workflow rules
6. After completion, update **IMPLEMENTATION_LOG.md**, **VERIFICATION.md**, and **PROJECT_STATE.md**

### For Debugging
1. Check **BUGS.md** for known issues
2. Search **VERIFICATION.md** for related tests
3. Review **IMPLEMENTATION_LOG.md** for recent changes
4. Consult **ARCHITECTURE.md** for system design

### For Understanding History
1. Read **IMPLEMENTATION_LOG.md** for what was built when
2. Reference **DECISIONS.md** for why key choices were made
3. Check **CHANGELOG.md** for meaningful project changes

### For Testing
1. Use **TEST_PLAN.md** to understand what should be tested
2. Update **VERIFICATION.md** when tests are run
3. Report any failures to **BUGS.md**

---

## 📁 Archive

Historical documentation that is no longer actively maintained:

- `archive/` — Obsolete plans, old UI notes, temporary documentation

The archive preserves useful history without cluttering active development.

---

## 🎯 Key Principles

- **Concise**: Information is concise and to the point
- **Structured**: Clear sections and hierarchy
- **Current**: Status information is kept up to date
- **Verified**: Claims are verified against actual code
- **Non-Duplicative**: No information appears in multiple active files
- **AI-Friendly**: Designed to be parsed by coding agents
- **Human-Readable**: Easy for humans to understand and maintain

---

## 📝 Maintenance

This documentation system is maintained collaboratively:

- Update **PROJECT_STATE.md** whenever major development occurs
- Update **IMPLEMENTATION_PLAN.md** to track current/future work
- Update **IMPLEMENTATION_LOG.md** only after verification
- Update **VERIFICATION.md** when tests are run
- Update **BUGS.md** when issues are found or resolved
- Keep **CHANGELOG.md** current for meaningful changes

Never claim work is "implemented" without code. Never claim code is "verified" without tests.

---

## ✅ Last Updated

August 24, 2026

Documentation System Generated: Documentation redesign and generation task
