---
layout: page
title: DailyMed・PubMedからPKパラメータ候補を収集する
lang: ja
lang_pair: /en/harvest/
permalink: /HARVEST.html
---

# DailyMed・PubMedからPKパラメータ候補を収集する

現在の `INDEX.csv` には37剤が登録され、リポジトリの `EXCLUDED.csv` はヘッダーのみ（除外0件）です。登録薬の値・単位・出典は[薬剤別パラメータ台帳]({{ '/parameters/' | relative_url }})、データ生成の手順は[実行ガイド]({{ '/guide/' | relative_url }})から確認できます。

新しい出典を調べるときは、対象薬のジョブを作成します。収集ツールはDailyMedのSPLやPubMedの抄録・利用可能なPMC本文からCL、V、半減期、Fの候補を抽出し、薬剤別のテンプレートを生成します。更新を採用する前に、各値を原典の該当箇所と照合してください。

## 1) 依存関係

最小限で動かすなら `requests, lxml, pyyaml` が必要です。
`uv` を使うなら例：

```bash
uv run --with requests --with lxml --with pyyaml python tools/harvest_and_generate.py --help
```

PubMed/PMCも使うなら追加は不要です（同じ依存で動きます）。

## 2) jobs.yml 形式

`jobs.yml` は **配列**、または `{jobs: [...]}` 形式。

```yaml
jobs:
  - name: aciclovir
    route: oral        # oral | iv
    # dose_mg を省略すると、この薬剤に登録された出典付き投与量を使います
    weight_ref_kg_for_abs: 70
    param_basis: auto  # auto | apparent | systemic | any
    dailymed: true     # true なら drug_name で検索して最新っぽいSPLを選びます
    pubmed: false      # PubMed/PMCも回すなら true
```

DailyMedのSETIDを固定したい場合：

```yaml
- name: simvastatin
  route: oral
  dailymed:
    setid: fdbfe194-b845-42c5-bb87-a48118bc72e7
  pubmed: false
```

PubMed側をPMID指定したい場合：

```yaml
- name: rifampin
  route: oral
  pubmed:
    pmid: "12345678"
  dailymed: true
```

検索クエリを指定したい場合：

```yaml
- name: caffeine
  pubmed:
    query: 'caffeine[Title/Abstract] AND (clearance OR "volume of distribution")'
  dailymed: true
```

## 3) 実行

次のコマンドは `--repo` に指定した作業コピーの薬剤ファイルと除外台帳を更新します。対象薬のジョブを `jobs.yml` に保存し、作業コピーの直下で実行してください。

```bash
uv run --with requests --with lxml --with pyyaml python tools/harvest_and_generate.py \
  --jobs jobs.yml --repo .
```

- 成功すると `drugs/<slug>/pk.yml`, `spec_*.yml`, `targets.yml` が生成されます
- 成果は `reports/harvest_report.json` に出ます

### 3.1) `EXCLUDED.csv`（取りこぼし一覧）

`clearance` / `volume` が埋まらなかった、または生成に失敗した薬剤は、リポジトリ直下の
`EXCLUDED.csv` に行として出力されます。

列:

- `drug`, `slug`, `route_inferred`, `status`, `missing`
- `reason`: `;` 区切りの理由コード（例: `MISSING_CLEARANCE;CLEARANCE_KEYWORDS_BUT_NO_CANDIDATES;PUBMED_ABSTRACT_ONLY`）
- `reason_json`: 詳細（sources / pk / diagnostics / codes）を JSON 文字列で格納
- `remediation_hint`: 機械的な対処ヒント

生成後に `INDEX.csv` を更新するには：

```bash
python tools/rebuild_index.py
```

## 4) 抽出ロジックの注意点（重要）

- DailyMedはSPL XMLの `CLINICAL PHARMACOLOGY` / `PHARMACOKINETICS` などのセクションを優先してテキスト化し、そこから抽出します
  - v0.5 から **tableを行単位で整形**して付加し、値+単位が崩れにくくなりました
  - v0.6 から **表のヘッダ推定（列名→単位列の対応）**を軽量に行い、`PKROW: Clearance 5.2 L/h` のような“抽出向け正規化行”を追加します
  - v0.8 から **`PKROW:` を直接パースする救済パス**を追加し、フラット化された表で正規表現が外れるケースを拾いやすくしています
  - v0.8 から **t1/2 と片方(CL/V)が取れたときに、もう片方を導出**する救済パスを追加しています（`ke=ln2/t1/2` を仮定）
  - v0.5 から **PKセクション→全セクション**の2段階抽出で、CL/Vが別セクションにあるケースを拾いやすくしています
- CL/Vの単位はできる範囲で `L/h` or `L/h/kg`, `L` or `L/kg` へ変換します
  - 変換した場合は `pk.yml:derived.notes` に記録されます
- **oralのCL/VはCL/F, V/Fとして載っていることが多い**ため、テンプレ生成では `theta.F1=1.0` をデフォルトにしています
  - CL/Vのbasisは元の試験デザイン・算出法・出典の定義で確認してください。経口製剤のラベルに静注由来のsystemic CL/Vが記載されることもあります。根拠が不明なら未確認として残します。
  - v0.6 では `param_basis` により **CL と CL/F（V と V/F）の優先順位**を指定できます
    - `auto` (デフォルト): `route: oral` → apparent（CL/F, V/F）を優先 / `route: iv` → systemic（CL, V）を優先
    - `apparent`: 常に CL/F, V/F を優先（両方あるとき）
    - `systemic`: 常に CL, V を優先（両方あるとき）
    - `any`: 優先なし（距離やセクション重みで選択）

## 5) うまくいかない時の定石

- `reports/harvest_report.json` で `missing: ["clearance"]` 等になっている場合は、原典に記載があるか、抽出が失敗したかを確認する
  - v0.8 では `reason_codes` と `EXCLUDED.csv:reason_json` に「なぜ拾えなかったか」が残ります
  - DailyMedの別SETIDを試す（brand/genericで差がある）
  - PubMed/PMCの別論文（PMCIDがあるもの）を指定する
  - 手入力する場合も元の数値・単位・根拠を記録する


## 6) v0.1で除外された22件の再調査

v0.1の入力CSVでは、当時の抽出条件で15件を採用し、22件を除外しました。保存済みの22件のジョブのうち、19件は現在の37剤に含まれています。以下の手順は当時の候補を再調査するときに使います。

元CSVの変換と除外結果の集計には pandas が必要です（`python -m pip install -e ".[harvest,jobs]"`）。元の `all_pk_parameters_combined.csv` はリポジトリに同梱していません。手元に元CSVがある場合は次のコマンドでジョブを再生成できます。元CSVがない場合は同梱の `jobs/jobs_excluded22_v01.yml` を次の収集コマンドの `--jobs` に指定してください。

### 6.1 元CSVから当時のジョブを作る

```bash
python tools/make_jobs_from_csv_v01.py --in all_pk_parameters_combined.csv --out jobs_excluded22.yml
```

生成された `jobs_excluded22.yml` をそのまま使うか、既に用意済みの
`jobs/jobs_excluded22_v01.yml` を使えます。収載済みの19件では薬剤別の登録量・経路を読みます。
S-Mephenytoin、dAb2、BAY794620 の3件は登録量がありません。既定では `UNRESOLVED_REGIMEN` として記録し、後続の薬剤を処理します。1件でも未解決なら終了コードは2です。
未登録の薬剤を生成する際はジョブに根拠を確認した `dose_mg` を指定します。明示的な `--default-dose-mg` は用量未指定の全ジョブへの一括指定です。

### 6.2 当時の候補を再収集して結果を集計する

```bash
uv run --with requests --with lxml --with pyyaml python tools/harvest_and_generate.py \
  --jobs jobs_excluded22.yml --repo .

python tools/rebuild_index.py

python tools/summarize_excluded.py --excluded EXCLUDED.csv --out-md reports/excluded_summary.md
```

- `EXCLUDED.csv` には **理由コード（reason）** と **詳細JSON（reason_json）** が入ります
- `reports/excluded_summary.md` に **理由コード集計** と **次のパーサ強化候補** がまとまります


### 6.3 元CSVから一括実行する

収集が終了コード2で止まった場合は `reports/harvest_report.json` と `EXCLUDED.csv` に理由が残ります。一括コマンドは、その時点で後続のインデックス再作成・集計を終了します。

```bash
python tools/run_excluded22_flow.py --csv all_pk_parameters_combined.csv --repo .
```
