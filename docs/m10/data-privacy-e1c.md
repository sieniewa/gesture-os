# M10 data-collection and privacy prerequisites before E1c

E1a (bench/phantom) and E1b (interaction prototype) are **developer-only**. No volunteer is recruited before the appropriate
review (directive §7). E1c (multi-participant feasibility, `docs/m9/e1-protocols.md`) starts only when every item below is
closed and signed off by the project owner. These are requirements; no review has been requested or obtained.

| # | prerequisite (directive §7) | what must exist | owner | status |
|---|---|---|---|---|
| D1 | applicable institutional ethics requirements confirmed | written determination from an ethics committee / IRB (or documented exemption) for the jurisdiction and host institution; reference number | project owner (+ host lab if A-lab) | OPEN |
| D2 | informed participation and consent process | participant information sheet and consent form covering purpose, procedures (electrodes, band, camera), risks (skin irritation, electrical-safety controls), voluntariness, compensation, contact; consent recorded per participant | project owner | OPEN |
| D3 | data ownership, authorised uses and withdrawal | data-use statement: who controls the data, permitted uses (research only vs product training: separate, explicit consent), withdrawal procedure and what happens to derived models after withdrawal | project owner | OPEN |
| D4 | direct identifiers separated from signal data | pseudonymous participant codes in all recordings; identity key stored separately with restricted access | project owner | software ready: recordings carry only `participant_code`; non-`DEV` codes require an ethics reference (recorder) |
| D5 | secure video and sensor recordings | encrypted storage outside the repository, access list, no cloud upload without consent; video faces avoided or blurred unless consented | project owner | software ready: the recorder refuses repository paths; recordings never committed |
| D6 | retention and deletion policy | retention period per data type (raw EMG, video, derived features, models); deletion procedure and log | project owner | OPEN |
| D7 | dataset and derived-model licences documented | licence for recordings and derived models; manifests for product vs research use | project owner + engineering | software ready: `spec/data_manifests/`, `gesture_os.data_provenance.check_manifests`; non-commercial data never feeds product assets |

Also required before E1c (from M9/M10):

- the independent electrical-safety sign-off must cover **participant** use (not only developer use) for the exact device
  configuration (`safety_gate.wear_permitted`);
- a registered observation plan must exist for any A1/A2 claim (`e1-statistical-evaluation.md`).
