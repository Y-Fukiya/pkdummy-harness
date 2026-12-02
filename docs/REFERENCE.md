---
layout: page
title: 資料一覧
permalink: /reference/
---

# 資料一覧

## 実行とデータの流れ

- [実行ガイド（CLI・AI・R）](RUN_GUIDE.md)
- [CLI・AI・別配布Skillsの関係](HARNESS_ARCHITECTURE.md)
- [Quickstart](QUICKSTART.md)・[ユーザーマニュアル](USER_GUIDE.md)
- [処理フロー](PROCESS_FLOW.md)・<a href="{{ '/assets/pkdummy-workflow.drawio' | relative_url }}">編集用の図</a>・<a href="{{ '/assets/pkdummy-workflow.png' | relative_url }}">PNG</a>
- [DM・EX・PC 50例デモ](DEMO_DM_EX_PC_50_SPEC.md)・[反復投与とトラフ・定常状態NCAの50例デモ](DEMO_REPEATED_ORAL_TROUGH_SS_50_SPEC.md)
- [4段階のmrgsolve初回実習](MRGSOLVE_FIRST_RUN.ja.md)・[mrgsolve runner](MRGSOLVE_RUNNER.md)・[Windows PowerShell](WINDOWS_POWERSHELL.md)

## 薬剤情報と根拠

- [37薬剤の投与条件・原典・換算方法](SOURCE_REFERENCED_DOSES.md)
- <a href="{{ '/parameters/' | relative_url }}">薬剤別パラメータ台帳</a>
- [パラメータの一覧表・CSV](PARAMETERS.md)・[シミュレーションに必要なパラメータ](SIMULATION_PARAMETERS.md)
- [スキーマ](SCHEMA.md)・[DailyMed・PubMedからの収集手順](HARVEST.md)
- [薬剤別の評価・計算用投与設定](FIXTURE_GOVERNANCE_2026-10-28.md)・[原典に基づく修正記録](PARAMETER_CORRECTIONS_2026-10-28.md)

## 検証・開発・リリース

- [受け入れ試験](ACCEPTANCE_TEST.md)・[検証とリリースのチェックリスト](VALIDATION_AND_RELEASE_CHECKLIST.md)
- [下流の接続試験](DOWNSTREAM_E2E.md)・[外部ツール検証](EXTERNAL_TOOL_VALIDATION_GUIDE.md)・[施設別アダプター](SITE_ADAPTER_GUIDE.md)
- [CDISC APIの補助利用](CDISC_API_SUPPLEMENT.md)・[Codexの作業ルール](CODEX_HARNESS.md)・[ランチャーの入出力](LAUNCHER_CONTRACT.md)
- [リリースノートのテンプレート](RELEASE_NOTES_TEMPLATE.md)・[v0.10.2](releases/v0.10.2.md)・[v0.10.3](releases/v0.10.3.md)・[v0.10.4](releases/v0.10.4.md)

<details><summary>すべての文書をタイトル順で見る</summary>
<ul>
{% assign documents = site.pages | sort: 'title' %}
{% for doc in documents %}{% if doc.title and doc.path contains '.md' and doc.url != page.url %}
  <li><a href="{{ doc.url | relative_url }}">{{ doc.title | escape }}</a></li>
{% endif %}{% endfor %}
</ul>
</details>
