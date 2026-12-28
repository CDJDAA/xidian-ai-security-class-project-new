"""Versioned author-reviewed claims. Structural checks never grant support."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

VERSION = "verified-claims-v1"
VERDICTS = {"supported", "partial", "insufficient", "conflict"}

def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()

def create_catalog(ledger, report_hash, bundle_hash):
    units = {u["id"]: u for u in ledger["evidence_units"]}
    claims = []
    for claim in ledger["claims"]:
        basis = {"claim": claim, "evidence": [units[e] for e in claim["evidence_ids"] if e in units],
                 "sources": ledger["sources"]}
        claims.append({"claim_id": claim["claim_id"], "basis": basis,
                       "basis_hash": fingerprint(basis), "review": None})
    return {"version": VERSION, "report_sha256": report_hash, "bundle_sha256": bundle_hash,
            "claims": claims, "history": [], "notice": "支持仅指保存的摘录；PDF核验范围必须由作者注明。"}

def record_review(catalog, claim_id, verdict, reviewer, reason, verification_scope):
    if verdict not in VERDICTS or not all(str(x).strip() for x in (reviewer, reason, verification_scope)):
        raise ValueError("需填写有效结论、核验人、理由与核验范围")
    claim = next((c for c in catalog["claims"] if c["claim_id"] == claim_id), None)
    if claim is None:
        raise ValueError("主张不存在")
    if fingerprint(claim["basis"]) != claim["basis_hash"]:
        raise ValueError("主张或证据已变化，必须重新创建清单并核验")
    if verdict == "supported" and (claim["basis"]["claim"]["link_issues"] or not claim["basis"]["evidence"]):
        raise ValueError("链接问题未解决或没有证据，不能标记支持")
    review = {"verdict": verdict, "reviewer": reviewer.strip(), "reason": reason.strip(),
              "verification_scope": verification_scope.strip(), "basis_hash": claim["basis_hash"],
              "timestamp": datetime.now(timezone.utc).isoformat()}
    catalog["history"].append({"claim_id": claim_id, "previous": claim["review"], "review": review})
    claim["review"] = review
    return catalog

def chapter_material(catalog, claim_ids, bundle_hash):
    if catalog.get("version") != VERSION or catalog.get("bundle_sha256") != bundle_hash:
        raise ValueError("主张清单版本或证据包已变化，需重新核验")
    if not claim_ids or len(set(claim_ids)) != len(claim_ids):
        raise ValueError("需明确选择不重复的章节主张编号")
    rows = []
    for cid in claim_ids:
        item = next((c for c in catalog["claims"] if c["claim_id"] == cid), None)
        if item is None:
            raise ValueError(f"{cid} 不存在")
        basis, review = item["basis"], item.get("review")
        if (fingerprint(basis) != item["basis_hash"] or not review
                or review.get("basis_hash") != item["basis_hash"] or review.get("verdict") != "supported"
                or basis["claim"]["link_issues"] or not basis["evidence"]):
            raise ValueError(f"{cid} 未通过核验或证据已变化，禁止进入章节输入")
        if "假设" in basis["claim"]["evidence_type"] or "建议" in basis["claim"]["evidence_type"]:
            raise ValueError(f"{cid} 为假设或建议，不能进入已验证事实清单")
        rows.append({"claim_id": cid, "basis": basis, "review": review})
    # Source registries and large PDF excerpts are shared across many claims.
    # Deduplicate after verifying each full immutable basis, not before hashing.
    sources=rows[0]['basis']['sources']
    units={}
    compact_claims=[]
    for row in rows:
        if row['basis']['sources']!=sources:
            raise ValueError('来源注册表不一致，需重新核验编号身份')
        for unit in row['basis']['evidence']:
            if unit['id'] in units and units[unit['id']]!=unit:
                raise ValueError('同一证据编号内容冲突')
            units[unit['id']]=unit
        compact_claims.append({'claim_id':row['claim_id'],'claim':row['basis']['claim'],
                               'review':row['review']})
    packet={'sources':sources,'evidence_units':list(units.values()),'claims':compact_claims}
    return ("请仅使用下列已记录核验的主张与证据起草章节。核验者及支持范围以 review 和 verification_scope 为准，"
            "笔记分析或二手转引必须保留归属，不得升级为原论文验证结果。"
            "每段标注 C/E 编号；不能支持的内容标记证据不足；不得新增数字、实验或事实。\n"
            + json.dumps(packet, ensure_ascii=False, separators=(',',':')))
