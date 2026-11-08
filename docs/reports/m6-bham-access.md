# M6: BHaM multi-participant study — access blocker (evidence)

**Status: RESOLVED (M6).** The owner stored a Kaggle token as an environment secret through the secure form; the proxy injects it, and the token was never seen, logged or committed. All 30 participants were then range-read. History of the blocker below.

**Former status: BLOCKED on credential storage, not on the data.** One participant (B002) was analysed in M5/M6. Extending to
B003–B030 needs authenticated Kaggle API access to produce signed URLs for HTTP range reads of
`BiomechanicsDataset.hdf5` (97.6 GB, never downloaded whole).

| attempt | outcome |
|---|---|
| M4: token pasted in chat (by the user) | worked for downloading RGB-HJK, the BHaM docs and the B002 subset (before the policy below was applied) |
| M5: re-use of a token shown in a chat image | refused by this session's permission check (the credential was supplied through chat content) |
| M6: secure credential form for `api.kaggle.com` (environment secret, proxy-injected) | declined by the user |
| M6: token sent again as a chat image | not used: the M6 directive requires credentials to stay in environment secrets or approved storage, never in messages; the token is now exposed in the transcript and should be revoked |

**How to unblock (no code change needed).** Add a new Kaggle token as an environment network secret: environment menu →
Edit → Network secrets, host `api.kaggle.com`, header `Authorization`, value `Bearer <token>`. Then start a new
session. `python/tools/m5_bham_thumb.py` and `m6_bham_bootstrap.py` run unchanged per participant; the range-read extractor
writes the per-participant subsets.

**Planned analysis once unblocked** (directive §3): for each participant, the hand-side check, marker identities and
availability, frames, effective MCP/IP axes, CMC coupling with the documented k convention, trial stability, held-out
tasks and the effect of soft-tissue motion and missing markers. Participant-level and trial-level bootstrap, with n
participants and n trials for every statistic. C, Bc_eff and Ec_eff, plus reduced models without coupling, compared on
identical observation sets.
