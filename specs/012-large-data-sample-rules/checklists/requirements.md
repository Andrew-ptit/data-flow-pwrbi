# Specification Quality Checklist: 012 · Dữ liệu lớn: đo trên file, xem trên mẫu, sửa bằng quy tắc

**Created**: 2026-12-10 · **Feature**: [spec.md](../spec.md)

- [x] Focused on user value; the problem is stated as one business scenario with its current blockers
- [x] Business decisions LD-D01..D22 confirmed with the user (D22 on 2026-12-11)
- [x] Workflow contradictions of the draft notes resolved (one pass, one button, sample before problem, sample sheet used as a source)
- [x] Scope bounded; six out-of-scope items listed, two of them excluded by the user
- [x] Invariants stated, including the single new path that sends cell values to AI
- [ ] Requirements testable: acceptance criteria name the behaviour, but fixture `F012` sizes and expected values are left to the plan
- [ ] No implementation details: names existing routes, error codes and contracts, following specs 006–011
- [ ] No open items: no decision is pending, but four points in spec §9 are unverified
