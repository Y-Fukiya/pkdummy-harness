"""Build the human-readable dose evidence and CSV from the executable specifications."""
from __future__ import annotations

import argparse
import csv
import hashlib
from io import StringIO
from pathlib import Path

import yaml


KINDS = {
    "US_label_regimen": "米国添付文書の用法・用量",
    "label_PK_study": "添付文書に掲載されたPK試験",
    "human_PK_study": "ヒトPK試験の原著",
    "product_component": "配合錠中の成分量",
}
ROUTES = {"oral": "経口", "sublingual": "舌下", "iv_bolus": "静注ボーラス", "iv_infusion": "静注（有限時間）"}
DURATION_BASIS = {
    "reported_duration": "原典に記載された時間",
    "selected_label_minimum": "添付文書が示す最短時間を採用",
    "derived_from_rate_limit": "添付文書の速度上限から算出",
}


def projections(root: Path) -> dict[Path, str]:
    records = []
    sections = []
    for spec_path in sorted((root / "drugs").glob("*/spec_pk1_*.yml")):
        spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
        regimen = spec["regimen"]
        ref = regimen.get("dose_reference") or {}
        if ref.get("citation_version") != 1:
            continue
        slug = spec_path.parent.name
        targets = yaml.safe_load(spec_path.with_name("targets.yml").read_text(encoding="utf-8"))
        for arm, settings in regimen["arms"].items():
            amount = settings["dose_mg"]
            weight = ref.get("reference_weight_kg")
            minutes = 60 * float(ref["infusion_h"])
            rate = amount / ref["infusion_h"] if minutes else None
            basis = ref.get("infusion_duration_basis", "not_applicable")
            if (minutes and basis not in DURATION_BASIS) or (not minutes and basis != "not_applicable"):
                raise ValueError(f"{slug}: invalid or missing infusion_duration_basis for this route")
            records.append(dict(
                drug=slug, arm=arm, dose_per_event_mg=amount, route=ref["route"],
                source_dose=ref["source_dose"], source_unit=ref["source_unit"],
                reference_weight_kg=weight, infusion_minutes=f"{minutes:g}" if minutes else None,
                infusion_rate_mg_per_h=f"{rate:g}" if rate else None,
                source_population=ref["source_population"], model_group=targets["scenario"]["population"]["group"],
                evidence_kind=ref["evidence_kind"], source_title=ref["source_title"], source_locator=ref["source_locator"],
                source_quote=ref["source_quote"], source_url=ref["source_url"], context_ja=ref["context_ja"],
                checked_date=ref["checked_date"], infusion_duration_basis=basis,
            ))
            conversion = f"{ref['source_dose']:g} {ref['source_unit'].replace('ug', 'µg')}"
            if weight:
                conversion += f" × {weight:g} kg"
            route = ROUTES[ref["route"]]
            if minutes:
                route += f"、{minutes:g}分（{DURATION_BASIS[basis]}）"
            title = ref["source_title"].replace("[", r"\[").replace("]", r"\]")
            sections.extend([
                f"### {slug} · {amount:g} mg/回", "",
                f"{KINDS[ref['evidence_kind']]}。原資料の量は **{conversion}**。モデルの入力は{route}。", "",
                f"> {ref['source_quote']}", "",
                ref["context_ja"], "",
                f"出典集団　{ref['source_population']}", "",
                f"[{title}](<{ref['source_url']}>) — {ref['source_locator']}", "",
            ])
    if not records:
        raise ValueError("No versioned dose citations found")
    drug_count = len({row["drug"] for row in records})
    weight_count = len({row["drug"] for row in records if row["reference_weight_kg"] is not None})
    csv_out = StringIO(newline="")
    writer = csv.DictWriter(csv_out, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    csv_text = csv_out.getvalue()
    digest = hashlib.sha256(csv_text.encode("utf-8")).hexdigest()
    page = [
        "---", "layout: page", f"title: {drug_count}薬剤の投与量と原典", "permalink: /dose-sources/", "---", "",
        f"# {drug_count}薬剤の投与量と原典", "",
        "各薬剤の見出しに、PythonとRが使う**1投与イベント当たりの量（mg）**を示しました。製品・適応・集団が同じ条件かを、短い原文引用と該当箇所から確認できます。", "",
        '<a href="{{ \'/parameters/DOSE_CITATIONS.csv\' | relative_url }}">薬剤別の投与量・換算・引用をCSVで開く</a> · [新旧の比較と検証範囲](DOSE_REGIMEN_REVIEW.md) · [実行ガイド](RUN_GUIDE.md)', "",
        f"このCSVのSHA-256は `{digest}` です。"
        '<a href="{{ \'/parameters/DOSE_CITATIONS.csv.sha256\' | relative_url }}">照合用ファイル</a>も同じフォルダに保存すると、'
        "`shasum -a 256 -c DOSE_CITATIONS.csv.sha256` で確認できます。", "",
        "## 読み方", "",
        "米国ラベルでは具体的な適応・投与段階を選び、ヒトPK研究では対象群と投与経路を選びました。配合剤では対象成分だけを入力しています。原典の反復レジメンから1回を取り出した薬剤では、後続投与や定常状態の曝露まで再現することはできません。", "",
        f"体重当たり量の{weight_count}件は、引用に付した基準体重から絶対量へ換算し、実行時の体重も同じ値に固定します。出典の対象集団と、モデルが生成する合成被験者は別項目です。合成被験者には原典の疾患、食事、臓器機能や製剤特性がすべて組み込まれているわけではありません。", "",
        "CSVの `evidence_kind` は用量の出典の種類です。`infusion_duration_basis` は点滴時間の根拠を示します。", "",
        "| infusion_duration_basis | 読み方 |", "| --- | --- |",
        *(f"| `{code}` | {label} |" for code, label in DURATION_BASIS.items()),
        "| `not_applicable` | 点滴時間を設定しない投与経路 |", "",
        "## 薬剤別の引用", "",
        *sections,
    ]
    return {Path("docs/parameters/DOSE_CITATIONS.csv"): csv_text,
            Path("docs/parameters/DOSE_CITATIONS.csv.sha256"): f"{digest}  DOSE_CITATIONS.csv\n",
            Path("docs/SOURCE_REFERENCED_DOSES.md"): "\n".join(page)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail on an outdated projection")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    for relative, content in projections(root).items():
        dest = root / relative
        data = content.encode("utf-8")
        if args.check:
            if not dest.is_file() or dest.read_bytes() != data:
                raise SystemExit(f"{relative} differs from the registered dose citations")
        else:
            dest.write_bytes(data)


if __name__ == "__main__":
    main()
