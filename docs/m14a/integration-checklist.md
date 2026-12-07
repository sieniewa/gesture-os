# Integration checklist #12 → #20, and the separate M7 plan (prepared, not executed)

**Nothing here has been executed.**

- Every merge, retarget, push to a PR branch or branch deletion needs the owner's explicit authorization, one step at a time.
- No history is rewritten: no squash, no rebase, no force-push.
- The architect review (2026-12-07) recommends bottom-up merge commits, which keep CI and each milestone's history.

## State checked 2026-12-07 (GitHub REST API)

| PR | head → base | head | CI on head | GitHub merge state |
|---|---|---|---|---|
| #12 M8 | `m8-sensing-feasibility` → `main` | e62add0 | **failure** (see blocker below) | unstable |
| #13 M9 | `m9-semg-rig-design` → `m8-sensing-feasibility` | 165f666 | success | clean |
| #14 M10 | `m10-acquisition-verification` → `m9-semg-rig-design` | 8ef71bb | success | clean |
| #15 M11 | `m11-b1-bench-readiness` → `m10-acquisition-verification` | bdeaae3 | success | clean |
| #16 M11b | `m11b-unknown-rejection` → `m11-b1-bench-readiness` | cfbdec1 | success | clean |
| #17 M12 | `m12-acquisition-prep` → `m11b-unknown-rejection` | 8569b18 | success | clean |
| #18 M13 | `m13-bench-outreach` → `m12-acquisition-prep` | 55ef0c7 | success | clean |
| #19 M14 | `m14-vision-physical` → `m13-bench-outreach` | 0650560 | success | clean |
| #20 M14a | `m14a-fail-closed-audit` → `m14-vision-physical` | latest commit of this PR | success (recorded in the handoff) | clean |
| #11 M7 | `m7-chirality-uncertainty` → `main` | 9c81a9a | – | separate (plan below) |

`main` = cd36f06 (M6 merge), CI success.

## Blocker found: #12 is red on its own

**What fails:** on the M8 head, `test_fixtures_are_fresh` fails because of floating-point noise. The differences are about
1.5e-8 rad in acos-derived normal-opposition angles in `spec/fixtures/opposition_contact_cases.json`: a last-bit
difference between CPU types. It is not a model change. The M8 handoff already recorded it as a pre-existing flake.

**Where the fix is:**

- The fix is commit 77052fc (`tools/fixture_compare.py`: 1e-7 tolerance for these two fields only; fixture values
  unchanged).
- It lives on `m9-semg-rig-design` and every branch above it, but **not** on `m8-sensing-feasibility`.
- Merging #12 alone would therefore leave `main` with failing CI.

**Options (owner decides):**

1. **Recommended:** with the owner's authorization, push one small commit to `m8-sensing-feasibility`. It carries only the
   `fixture_compare.py` hunk of 77052fc.
   - `fixture_compare.py` is byte-identical on `main`, M8 and the parent of 77052fc (blob 1bdf9b1), so the hunk applies
     cleanly.
   - The identical change on both sides makes the later #13 merge conflict-free.
   - Wait for green CI on #12, then merge.
   - This adds a commit; it rewrites nothing.
2. Merge #12 and then #13 immediately afterwards. `main` is red between the two merges.
3. Retarget #20 to `main` and merge once. CI is green, but the per-milestone merge commits the review recommends are lost.

## Ordered checklist (each line needs the owner's go-ahead)

For every step *k* = #12 … #20:

- [ ] Owner reviews PR *k* (diff against its base; handoff in `docs/handoffs/`).
- [ ] Base of PR *k* is `main` (retarget with the GitHub UI "Edit" base, or
      `gh api -X PATCH repos/sieniewa/gesture-os/pulls/<k> -f base=main`). This applies from #13 on, after the previous PR is
      merged.
- [ ] CI on PR *k* green **after** the retarget (pytest, `gen_fixtures.py --check`, typecheck, vitest, build).
- [ ] GitHub shows no conflicts. None are expected inside the linear stack.
- [ ] Merge with **"Create a merge commit"**. Do not squash or rebase: squashing rewrites the commits that PR *k*+1 contains.
- [ ] CI on `main` green after the merge.
- [ ] Record the merge in `docs/DECISIONS.md` (date, PR, merge commit). Delete the merged branch only if the owner asks.

**Order:**

1. **#12 M8:** first resolve the blocker above (option 1 recommended).
2. **#13 M9.**
3. **#14 M10.**
4. **#15 M11.**
5. **#16 M11b.**
6. **#17 M12.**
7. **#18 M13.**
8. **#19 M14.**
9. **#20 M14a:** contains the review corrections.

Merging is not physical progress. It changes no gate state.

## Separate plan: M7 (#11) and the dataset-registry reconciliation

M7 is based on `main` (cd36f06) and shares nothing with the stack except `main`. It is reconciled **once, after #20**, on a
separate branch.

1. Create `m7-reconcile` from the updated `main`, then merge `m7-chirality-uncertainty` into it (merge commit, no rebase).
2. **Expected conflicts** (from a local `git merge-tree` trial; nothing written):
   - `CHANGELOG.md`, `CLAUDE.md`, `docs/DECISIONS.md`: entries added on both sides. Keep both, in milestone order (M7
     between M6 and M8).
   - `ROADMAP.md` auto-merges. Re-read it anyway for ordering.
3. **`spec/datasets.json` (semantic reconciliation, not a text merge).** M7 also re-serialised the file with literal Unicode
   characters instead of `\u` escapes.
   - Load both versions as JSON.
   - Take the stack's version as the base. It holds the GRABMyo and other M8–M14 entries.
   - Apply M7's changes: BHaM `committed_derivatives` and `downloaded` entries, and the three renamed M6 outputs
     (`*_M6_PRE_CHIRALITY_AUDIT`) in `dependent_outputs`.
   - Write one consistent serialisation, with the same `json.dumps` settings the registry tests use.
   - Check that no entry, licence field or lineage link was dropped. Diff the key sets of both inputs against the result.
4. **Validate:** `python -m pytest -q` (registry, dataset and BHaM tests), `python tools/gen_fixtures.py --check`, and the web
   suite.
5. **Open the result as an update to #11** (push `m7-reconcile` and retarget, or push it to #11's branch with the owner's
   authorization). Merge with a merge commit after green CI.
6. M7's code (`datasets/bham_handside.py`, `datasets/bham_thumb.py`, tools) does not overlap the stack. The hand model is
   unchanged.
