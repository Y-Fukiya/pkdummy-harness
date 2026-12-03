# PK Fixture Harness Process Flow

このページは、ハーネスの処理プロセスを説明するための図表ガイドです。

draw.io / diagrams.net で編集できる図は次のファイルです。

```text
docs/assets/pk-harness-process.drawio
docs/assets/pk-fixture-end-to-end-workflow.drawio
```

`pk-harness-process.drawio` は処理詳細、`pk-fixture-end-to-end-workflow.drawio` はCLI/PowerShell入口、下流検証、release/feedbackまで含めた全体像です。

## 図の読み方

このハーネスは、`sim_full.csv` を起点にして、下流ワークフロー検証用の synthetic fixture を作ります。

### 1. 設定から採血時点の濃度まで

設定ファイルで実行経路を選びます。濃度曲線の検証が終わると、採血予定に沿って濃度を取り出します。

```mermaid
flowchart TD
    accTitle: 設定から濃度の検証・採血まで
    A["実行設定（YAML）"] --> B["run_harness.py"]
    B --> C["解析式デモで濃度を生成"]
    D["mrgsolve などで生成した濃度"] --> E["sim_full.csv"]
    C --> E
    B --> F["run_workflow.py"]
    E --> F
    F --> G["濃度の検証"]
    G --> H["検証レポート"]
    G -->|後処理へ進む場合| I["採血時点の濃度を抽出"]
    I --> J["clinical_samples.csv"]
```

### 2. 採血データから解析入力・レポートまで

```mermaid
flowchart TD
    accTitle: 採血データから解析入力・レポートまで
    A["clinical_samples.csv"] --> B["SDTM-like DM / VS / LB / EX / PC"]
    B --> C["ADPC / NCA_INPUT / POPPK_INPUT"]
    C --> D["下流ツール向けのCSV"]
    C --> E["NCA・PopPKの読み込み試験"]
    C --> F["Rで要約統計と濃度図を作成"]
    F --> G["任意のQuarto Wordレポート"]
    H["実行時のMANIFEST.yml"] --> I["静的HTMLで実行記録を確認"]
```

## 重要な境界

| Area | Role |
| --- | --- |
| `run_harness.py` | YAML config からデモまたはpost-simulation workflowを起動する共通入口 |
| `run_workflow.py` | `sim_full.csv` 後の validate、採血点抽出、SDTM-like生成、analysis input生成 |
| `run_downstream_smoke.py` | ADPC/NCA/PopPK入力からadapter生成、簡易NCA、PopPK parser template作成まで確認 |
| `report_pk_fixture.R` | ADPC-likeから被験者背景、濃度統計、ggplotを含む記述統計レポートを作成 |
| `render_pk_fixture_quarto.R` | Word共有用の任意DOCXをQuartoで作成 |
| `render_manifest_viewer.py` | manifest/status確認用の静的HTML viewerを作成 |
| `MANIFEST.yml` / `trace.log` | 入力、出力、警告、処理順序の監査用artifact |

## Guardrails

- `run_workflow.py` は `pk.yml`, `targets.yml`, `spec_pk1_*.yml` を更新しません。
- `validate_simulation.py` は `OK/WARN/FAILED` を出すだけで、自動最適化しません。
- 文献値更新は `harvest_and_generate.py` とreview経路に限定します。
- calibration結果やデモ補正値は canonical `pk.yml` に混ぜません。
- 生成物は workflow fixture であり、臨床薬理モデル妥当化や submission-ready SDTM/ADaM ではありません。
