---
description: "Task list for expanding sample DOCX corpus size"
---

# Tasks: Expand Sample DOCX Corpus for Meaningful BM25 & Hybrid Retrieval

**Input**: Design documents from `/specs/003-sample-data-corpus-size/`
**Prerequisites**: `plan.md`, `spec.md`

## Phase 1: Tests

- [ ] T001 Add retrieval quality test verifying seeded sample DOCX documents produce non-trivial chunk counts and distinct BM25 scores in `tests/`

## Phase 2: Implementation

- [ ] T002 Expand sample DOCX content in the seed/sample data management command with multi-paragraph Persian and English domain text
- [ ] T003 Re-run seed command and verify `pytest` passes
