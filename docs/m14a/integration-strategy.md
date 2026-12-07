# PR ancestry and proposed integration strategy (M14a, audit finding E)

**Nothing has been merged and nothing has been pushed to `main`.** Every step below needs the owner's explicit approval.

## Observed ancestry (checked 2026-12-07 via the GitHub REST API and `git merge-base --is-ancestor`)

| PR | head → base | head commit | state |
|---|---|---|---|
| #1–#10 | M1 … M6 and two CI fixes → `main` | – | merged (`main` = cd36f06, the M6 merge) |
| #11 | `m7-chirality-uncertainty` → `main` | 9c81a9a | open; based on `main`; **not part of the M8–M14 stack** |
| #12 | `m8-sensing-feasibility` → `main` | e62add0 | open |
| #13 | `m9-semg-rig-design` → `m8-sensing-feasibility` | 165f666 | open |
| #14 | `m10-acquisition-verification` → `m9-semg-rig-design` | 8ef71bb | open |
| #15 | `m11-b1-bench-readiness` → `m10-acquisition-verification` | bdeaae3 | open |
| #16 | `m11b-unknown-rejection` → `m11-b1-bench-readiness` | cfbdec1 | open |
| #17 | `m12-acquisition-prep` → `m11b-unknown-rejection` | 8569b18 | open |
| #18 | `m13-bench-outreach` → `m12-acquisition-prep` | 55ef0c7 | open |
| #19 | `m14-vision-physical` → `m13-bench-outreach` | 0650560 | open |
| #20 M14a | `m14a-fail-closed-audit` → `m14-vision-physical` | see PR | open |

- Every link `main ⊂ m8 ⊂ m9 ⊂ … ⊂ m14` was verified as an ancestor relation.
- `m7` and `m14` share only `main` (merge base cd36f06).

## M7 vs the stack (local trial merge with `git merge-tree`, nothing written)

**Overlap:** only five files are changed on both sides:

- `CHANGELOG.md`;
- `CLAUDE.md`;
- `ROADMAP.md`, which auto-merges;
- `docs/DECISIONS.md`;
- `spec/datasets.json`.

**No code overlap.** M7's code changes are `datasets/bham_handside.py`, `datasets/bham_thumb.py` and its tools; the hand
model is unchanged. M7 renames three M6 outputs (`*_M6_PRE_CHIRALITY_AUDIT`). The stack does not edit the tools that refer
to them.

**Conflicts:**

- The four documentation files: entries added on both sides; resolve by keeping both, in milestone order.
- `spec/datasets.json`: M7 also re-serialised the file with literal Unicode characters instead of `\u` escapes. Resolve
  semantically: a union of the BHaM `committed_derivatives` and `downloaded` entries plus the stack's new GRABMyo and other
  entries, then one consistent serialisation. Validate with the registry tests.

**Step-by-step checklist:** `integration-checklist.md`. It also records one blocker found on 2026-12-07: CI on #12 alone is
red because of a known fixture float-noise flake whose fix is only on M9 and above.

## Proposed order (owner approval for every merge)

1. **Review and merge the stack bottom-up with merge commits:** #12 → `main`, then retarget #13 to `main` and merge, and so
   on up to #19, then this M14a PR.
   - Wait for CI after each retarget.
   - **Do not squash or rebase.** Squashing rewrites the commits that the next PR in the stack contains, which forces a
     rebase of every later branch.
   - *Alternative with the same final tree:* retarget #19 (or the M14a PR) to `main`, merge once, and close #12–#18 as
     "merged via #19". This is faster, but each milestone loses its own merge commit on `main`.
2. **Then reconcile M7 once:**
   - merge the new `main` into `m7-chirality-uncertainty` on a separate branch;
   - resolve the five files as above;
   - run `pytest`, `gen_fixtures.py --check` and the web suite;
   - open the result as an update to #11 and merge after CI.
   - Doing M7 last means one conflict resolution instead of one per stacked branch.
3. **After each merge:** confirm CI on `main`, delete merged branches only on request, and record the merge in
   `docs/DECISIONS.md`.

**Merging is not physical progress.** It changes no gate state.
