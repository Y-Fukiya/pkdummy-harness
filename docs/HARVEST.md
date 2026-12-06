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

次のコマンドは `--repo` に指定した作業コピーから登録情報を読み取ります。対象薬のジョブを `jobs.yml` に保存し、作業コピーの直下で実行してください。

```bash
uv run --with requests --with lxml --with pyyaml python tools/harvest_and_generate.py \
  --jobs jobs.yml --repo .
```

- 新規薬でCL・Vの単位と定義が明確なときは、`drugs/<slug>/pk.yml`、実行用spec、`targets.yml` を生成します。
- 登録薬の再調査では、出典・候補値・根拠を `reports/harvest_report.json` に記録します。定義を確認できた候補の状態は `review_only` です。現在の採用値、保留理由、登録薬の台帳を保持するため、採用する変更は出典と比較して個別に反映します。
- 単位不足（`MISSING_CLEARANCE` など）やCL・Vの定義の未確認・不一致（`UNRESOLVED_PK_BASIS`）は終了コード2となります。登録薬は再調査結果のみ、新規薬は除外台帳にも理由を記録します。

SPL表は人数（N）、標準偏差、信頼区間と、平均・中央値などの推定値を区別します。対象集団や薬剤名の列がある場合は、同じ行で対象成人・対象薬を確認します。`Mean (SD)` の `5 (0.5)` は平均値5として採用します。群間差や算出不能な欄は原表を確認してください。用量別の表では、単位が明示された投与量をジョブ用量と照合します。試験日、併用薬、治療群などで区分された表からは、同じ条件に一意なCL・Vの組がある場合に限って採用します。本文の「10 mg」や「10-mg dose」のような用量もジョブ用量と照合します。別用量の本文があっても、指定用量の表に整合するCL・Vがある場合はその組を使います。同じ試験日でも単剤・併用群や成人男性・女性の異なる集団からCLとVを組み合わせることはできません。Sex/Gender列のM・Fや試験日列の値は表の行から抽出し、別出典のFを選ぶときにも照合します。一文中で試験日が食い違う値は保留します。判定できない場合は `UNRESOLVED_STUDY_CONDITIONS` として記録します。単位は分母まで読み取り、例えば `2 L/h per kg` は総体重70 kg換算で140 L/hです。除脂肪体重や理想体重で正規化された値は、その体重指標と原典を個別に確認してください。採用した数値の表記とその近くの定義を `evidence` に、解析した出典のテキストを `pk_raw.text` に保持します。

絶対Fに用量や性別の指定がある場合、ジョブ用量およびCL・Vを測定した集団と照合します。ベースラインに対する比は相対値として原典確認に回します。

経口・舌下の全身CL/Vから曝露を計算するには、対象経路の絶対バイオアベイラビリティの記述が必要です。別経路、代謝物、別の対象集団、基準製剤に対する増減率、複数の矛盾する推定値には原典確認が必要です。点推定に95%信頼区間が併記されている場合は点推定を採用し、区間を含む元の文を保持します。別薬のFや製剤間の比は原典確認の対象です。対象経路に採用できるFが不足すると `UNCONFIRMED_BIOAVAILABILITY` が記録されます。

### 3.1) `EXCLUDED.csv`（取りこぼし一覧）

`clearance` / `volume` が埋まらなかった、または生成に失敗した新規薬は、リポジトリ直下の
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
  - CLまたはVの一方と半減期から求めた一室モデルの推定値は、使用した式とともに確認候補に記録します。
- CLとVの単位は値の欄、対応する行名、または列見出しから読み取ります。正規化単位はCLが `L/h`・`L/h/kg`、Vが `L`・`L/kg` です。
- CL/F・V/Fやsystemicの明示、該当値に結び付いた静注試験の記述を根拠に、CLとVを個別に分類します。経口製剤にも静注試験由来のCL・Vが載ります。`param_basis: auto` と `any` は投与経路による優先順位を付けません。`apparent` と `systemic` は該当する定義がある候補を優先します。
- 腎クリアランスなど臓器別のCL、およびVp・V2（末梢）、Vc・V1（中心）・組織の区画容積は確認候補として記録します。一室モデルに採用する分布容積は、試験と推定モデルの定義に照らして確認します。
- 経口・舌下テンプレートでCL/F・V/Fを使う場合はF1=1です。systemic CL・Vを使う場合は出典のFを指定します。両者の定義または投与試験が曖昧な場合は、候補の原典と算出法を確認してください。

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
