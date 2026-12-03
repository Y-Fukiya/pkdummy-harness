#!/usr/bin/env python3
"""Export parameter tables and downloads from the checked canonical snapshot."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

try:
    from build_docs_site import build_bundle
    from make_parameter_provenance_report import build_report
except ModuleNotFoundError:
    from tools.build_docs_site import build_bundle
    from tools.make_parameter_provenance_report import build_report


def parameter_table(bundle: dict, language: str) -> str:
    english = language == "en"
    path = "/en/" if english else "/"
    alternate = "/parameter-values/" if english else "/en/parameter-values/"
    site = "https://y-fukiya.github.io/pkdummy-harness"
    title = "Simulation parameters by drug" if english else "薬剤別シミュレーションパラメータ"
    lines = [
        "---", "layout: page", f"title: {title}", f"permalink: {path}parameter-values/",
        f"lang: {language}", f"lang_pair: {alternate}", "---", "", f"# {title}", "",
    ]
    models = [d["spec"]["model"]["theta"] for d in bundle["drugs"]]
    shared_count = sum(t.get("KA") == 1.2 and t.get("ALAG1") == 0.5 for t in models)
    if english:
        lines.extend([
            "These are the values used by the execution specifications. CL is in L/h, V in L, KA in 1/h and ALAG1 in hours. F1 is dimensionless. The basis column identifies systemic and apparent estimates. None of the 37 models has been qualified for clinical use.", "",
            f"{shared_count} fixtures use the same absorption assumptions, KA = 1.2 h⁻¹ and ALAG1 = 0.5 h. These settings supply no drug- or formulation-specific evidence for absorption. In the omeprazole model, KA is lower than CL/V, so absorption determines the oral terminal half-life (flip-flop). [Omeprazole comparisons]({site}/en/dose-review/)", "",
            "Theta and dose values are rounded to at most six significant digits for display. The execution YAML and CSV downloads retain the underlying values.", "",
            f"[Search the drug atlas]({site}/en/parameters/) · [Source corrections and limitations]({site}/en/parameter-corrections/)", "",
            "The last column gives the single administration used in the simulation. Each specification records the cited source amount, the conversion and the conditions it supports. The half-life ratio compares ln(2) × V/CL with the selected reference half-life.", "",
            "| Drug | Route | CL | V | KA | F1 | ALAG1 | CL basis / V basis | Clinical assessment | Half-life ratio and screen | Simulated dose |",
        ])
    else:
        lines.extend([
            "このコミットの正本YAMLから生成した採用値です。CLはL/h、VはL、KAは1/h、F1は無次元、ALAG1はhです。",
            "数値の整合性は臨床モデルの妥当性を意味しません。全37剤とも臨床モデルとしては未承認です。", "",
            f"{shared_count}剤は吸収速度定数 KA = 1.2 h⁻¹ と吸収ラグ時間 ALAG1 = 0.5 h を共通の仮定として使います。薬剤・製剤別の吸収の裏付けはありません。オメプラゾールのモデルでは KA が CL/V より小さいため、経口の終末半減期は吸収律速（flip-flop）です。[オメプラゾールの比較結果]({site}/dose-review/)", "",
            "モデルパラメータと用量の表示は最大6有効桁です。実行用YAMLとダウンロード用CSVには元の精度の値を格納しています。", "",
            f"[検索・詳細画面]({site}/parameters/) / [原典修正と残る制約]({site}/parameter-corrections/)", "",
            "薬剤資料に基づく1回分の投与条件を採用しています。各specのdose_referenceに出典・換算・対象条件を記録しています。", "",
            "| 薬剤 | 経路 | CL | V | KA | F1 | ALAG1 | CL basis / V basis | 臨床評価 | 半減期比・候補 | 実行用量・計算用 |",
        ])
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    unconfirmed = "unconfirmed" if english else "未確認"
    missing = "not evaluable" if english else "評価不能"
    for drug in bundle["drugs"]:
        theta = drug["spec"]["model"]["theta"]
        values = [format(theta[key], ".6g") if theta.get(key) is not None else "—"
                  for key in ("CL", "V", "KA", "F1", "ALAG1")]
        basis = " / ".join(str(drug["parsed"].get(key) or unconfirmed) for key in ("clearance_basis", "volume_basis"))
        check = drug["fixture_assessment"]["half_life_check"]
        screen = missing
        if check["evaluated"]:
            if check["hold_candidate"]:
                result = "hold candidate" if english else "保留候補"
            else:
                result = "within screening limits" if english else "判定基準内"
            screen = f"{check['ratio']:.3f} {result}"
        regimen = drug["spec"]["regimen"]
        route = (regimen.get("dose_reference") or {}).get("route") or regimen["route"]
        dose = "; ".join(f"{name}: {arm['dose_mg']:.6g} mg" for name, arm in regimen["arms"].items())
        if drug["fixture_assessment"]["dose_context"].get("dose_reference"):
            dose += " · cited single dose" if english else "・出典付き単回設定"
        else:
            dose += " · usual dose unverified" if english else "・常用量未確認"
        cells = [drug["slug"], route, *values, basis,
                 drug["simulation_validity"]["status"], screen, dose]
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(["", "## Sources, conversions and downloads" if english else "## 出典・変換・確認状態", ""])
    links = [
        (path + "fixture-governance/", "Assessment and dose selection policy", "評価・投与設定・値の選択方針"),
        ("/parameters/DOSE_CITATIONS.csv", "Source doses, excerpts and conversions (CSV)", "投与量・原文引用・換算CSV"),
        ("/parameters/FIXTURE_GOVERNANCE.csv", "Assessment and execution doses for all 37 drugs (CSV)", "全37剤の評価・投与設定CSV"),
        ("/parameters/PARAMETER_SELECTIONS.csv", "Parameter selection rules (CSV)", "全パラメータの選択ルールCSV"),
        ("/parameters/PARAMETER_PROVENANCE.csv", "Parameter provenance (CSV)", "全パラメータCSV"),
        ("/parameters/SOURCES.csv", "Source URLs (CSV)", "出典CSV"),
        (path + "parameters/PARAMETER_PROVENANCE.html", "Parameter-level evidence and status", "値の由来一覧"),
    ]
    for target, en, ja in links:
        lines.append(f"- [{en if english else ja}]({site}{target})")
    lines.extend(["", "For models using apparent CL/F and V/F, F1=1 is a model convention. Absolute bioavailability can differ from one."
                  if english else "F1=1は、apparent CL/F・V/Fを用いたモデルでは実際の利用率100%を主張しません。",
                  "Read the source mapping, derivations, fixture assumptions and outstanding review status together."
                  if english else "原典照合、導出、fixture仮定、未確認事項を区別して確認してください。", ""])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--out-dir", type=Path, default=Path("docs"))
    args = parser.parse_args(argv)
    root = args.root.resolve()
    destination = args.out_dir if args.out_dir.is_absolute() else root / args.out_dir
    bundle = build_bundle(root)
    inventory = destination / "parameters"
    english_inventory = destination / "en/parameters/PARAMETER_PROVENANCE.md"
    build_report(root, inventory, english_markdown=english_inventory)
    for filename in ("PARAMETER_PROVENANCE.csv", "SOURCES.csv"):
        path = inventory / filename
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
    for report, language, title, alternate in [
        (inventory / "PARAMETER_PROVENANCE.md", "ja", "全パラメータと出典", "/en/parameters/PARAMETER_PROVENANCE.html"),
        (english_inventory, "en", "Parameter provenance inventory", "/parameters/PARAMETER_PROVENANCE.html"),
    ]:
        header = f"---\nlayout: page\ntitle: {title}\nlang: {language}\nlang_pair: {alternate}\n---\n\n"
        report.write_text(header + report.read_text(encoding="utf-8"), encoding="utf-8")
    (inventory / "PARAMETER_PROVENANCE.yml").unlink()
    governance_rows = []
    selection_rows = []
    for drug in bundle["drugs"]:
        check = drug["fixture_assessment"]["half_life_check"]
        governance_rows.append({
            "drug": drug["slug"], "clinical_assessment": drug["simulation_validity"]["status"],
            "dose_purpose": drug["fixture_assessment"]["dose_context"]["purpose"],
            "clinical_dose_verified": False,
            "execution_arms": json.dumps(drug["spec"]["regimen"]["arms"], ensure_ascii=False),
            "dose_reference": json.dumps(drug["fixture_assessment"]["dose_context"].get("dose_reference"), ensure_ascii=False),
            "half_life_ratio": check["ratio"], "hold_candidate": check["hold_candidate"],
            "circular": check["circular"], "limitations": json.dumps(drug["fixture_limitations"], ensure_ascii=False),
        })
        for field, entry in drug["provenance"].items():
            selection = entry.get("selection") or {}
            selection_rows.append({"drug": drug["slug"], "parameter": field,
                "rule": selection.get("rule"), "rationale": selection.get("rationale"),
                "depends_on": json.dumps(selection.get("depends_on") or []),
                "raw_value": entry.get("raw_value"), "raw_unit": entry.get("raw_unit"),
                "normalized_value": entry.get("normalized_value"), "normalized_unit": entry.get("normalized_unit"),
                "source_id": entry.get("source_id")})
    for filename, rows in (("FIXTURE_GOVERNANCE.csv", governance_rows), ("PARAMETER_SELECTIONS.csv", selection_rows)):
        with (inventory / filename).open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    for language, directory in [("ja", destination), ("en", destination / "en")]:
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "PARAMETERS.md").write_text(parameter_table(bundle, language), encoding="utf-8")
    print(f"Parameter documents exported: {bundle['drug_count']} drugs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
