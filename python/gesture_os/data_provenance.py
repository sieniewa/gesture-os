"""Research/product data separation and checkpoint provenance (M9).

check_manifests() enforces:
  - every manifest dataset exists in spec/datasets.json;
  - product manifest: licence in the product allow-list, an attribution string, an approval record; the dataset is not also
    listed in the research (non-commercial) manifest; its datasets.json entry does not declare commercial use "NO"/"unknown";
  - research manifest: environment is isolated; any 'usage' requires a 'permission' record (no use without permission);
  - checkpoints: every training/validation dataset is in a manifest; environment 'product' may only reference product-manifest
    datasets; anything trained on research data must carry transfer_restricted = true and environment 'research-noncommercial'.
"""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(root: Path = ROOT):
    rd = lambda p: json.loads((root / p).read_text())
    return (rd("spec/datasets.json"), rd("spec/data_manifests/product.json"), rd("spec/data_manifests/research.json"),
            rd("spec/data_manifests/checkpoints.json"))


def check_manifests(registry: dict, product: dict, research: dict, checkpoints: dict) -> list[str]:
    errs = []
    reg = registry["datasets"]
    pids = {d["id"] for d in product["datasets"]}; rids = {d["id"] for d in research["datasets"]}
    if product.get("environment") != "product" or research.get("environment") != "research-noncommercial":
        errs.append("manifest environments must be 'product' and 'research-noncommercial'")
    for d in product["datasets"]:
        i = d["id"]
        if i not in reg:
            errs.append(f"product: {i} not registered in spec/datasets.json")
            continue
        if d.get("licence_spdx") not in product["allowed_licences"]:
            errs.append(f"product: {i} licence {d.get('licence_spdx')} not allowed for product use")
        if not d.get("attribution"):
            errs.append(f"product: {i} has no attribution")
        if not d.get("approved_by"):
            errs.append(f"product: {i} has no approval record")
        cu = str(reg[i].get("commercial_use", "")).lower()
        if cu.startswith("no") or cu.startswith("unknown"):
            errs.append(f"product: {i} is declared commercial_use={reg[i].get('commercial_use')!r} in the registry")
        if i in rids:
            errs.append(f"{i} is listed in both product and research manifests")
    if not research.get("requires_isolated_environment"):
        errs.append("research manifest must require an isolated environment")
    for d in research["datasets"]:
        if d["id"] not in reg:
            errs.append(f"research: {d['id']} not registered in spec/datasets.json")
        if d.get("usage") and not d.get("permission"):
            errs.append(f"research: {d['id']} has usage records without a permission record")
    for c in checkpoints.get("checkpoints", []):
        used = set(c.get("training_data", [])) | set(c.get("validation_data", []))
        unknown = used - pids - rids
        if unknown:
            errs.append(f"checkpoint {c.get('id')}: datasets not in any manifest: {sorted(unknown)}")
        research_used = used & rids
        if c.get("environment") == "product" and research_used:
            errs.append(f"checkpoint {c.get('id')}: product checkpoint uses research-only data {sorted(research_used)}")
        if research_used and not (c.get("transfer_restricted") and c.get("environment") == "research-noncommercial"):
            errs.append(f"checkpoint {c.get('id')}: trained on research-only data but not marked transfer_restricted / research-noncommercial")
        for k in ("id", "created", "code_commit", "environment"):
            if not c.get(k):
                errs.append(f"checkpoint {c.get('id')}: missing {k}")
    return errs


def allowed_for_product(dataset_id: str, root: Path = ROOT) -> bool:
    reg, prod, res, ck = load(root)
    return dataset_id in {d["id"] for d in prod["datasets"]} and not check_manifests(reg, prod, res, ck)
