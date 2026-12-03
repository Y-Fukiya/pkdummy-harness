---
layout: page
title: PKダミーデータの実行ガイド
permalink: /guide/
---

# PKダミーデータの実行ガイド

[CLIで動かす](#cli) · [薬剤を選ぶ](#select) · [AIに依頼する](#ai) · [実行結果を読む](#results) · [Rで濃度を生成する](#r)

薬剤と例数を自分で選ぶときは [`simulate`](#cli)、保存したYAMLの条件を再現するときは [`run`](#five-drugs)、手元の単回投与の `sim_full.csv` から採血・解析用CSVを作るときは [`workflow`](#r) を使います。`doctor` で実行環境を、`python3 -m tools.pk_fixture_cli --help-all` で個別処理や外部連携のコマンドを確認できます。

## 最初に用意するもの
{: #setup}

Python 3.10以上とGitを用意します。以下はmacOS・Linuxのターミナル用です。Windowsでは[PowerShellの手順](WINDOWS_POWERSHELL.md)を参照してください。

```sh
git clone https://github.com/Y-Fukiya/pkdummy-harness.git
cd pkdummy-harness
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
```

## 1剤で最初の解析用CSVを作る
{: #cli}

[環境の準備](#setup)が済んだら、アルプラゾラム3例をPythonで生成します。

```sh
python3 -m tools.pk_fixture_cli simulate --drugs alprazolam --n-subjects 3 --out-dir outputs/first_pk
```

`outputs/first_pk/alprazolam/workflow/analysis_inputs/` の `ADPC.csv` と `NCA_INPUT.csv` は各24行（3例×8採血時点）、`POPPK_INPUT.csv` は投与3行を加えた27行です。数値検査は `outputs/first_pk/summary.md` で確認できます。この例では Workflow と Validation は OK、Clinical は `not_assessed` です。もう一度実行するときは新しい出力先を指定してください。

半減期の照合には、経口1 mg投与後に文献で報告された9～16 hの中点12.5 hを使います。CL・Vは別に設定しており、この半減期を逆算に使っていません。この設定では `targets.t_half.summary: arithmetic_mean` に従い、個人別の半減期の算術平均を目標値と比較します。初回コマンドは個体間変動と残差誤差が0なので、3例とも10.01 h、算術平均も10.01 hです。AUCは投与量とクリアランスから計算した値との整合を確認します。臨床評価は未実施です。[原典のPK要約](https://pubmed.ncbi.nlm.nih.gov/8513649/)・[薬剤別の比較根拠](DOSE_REGIMEN_REVIEW.md)

## 50例のDM・EX・PCを作る
{: #fifty-subjects}

```sh
python3 -m tools.pk_fixture_cli run harness_examples/demo_alprazolam_50.yml
```

`outputs/demo_alprazolam_50/alprazolam/workflow/` にDM・EX各50行、PC・ADPC・NCA入力各400行、PopPK入力450行を生成します。個体間変動と残差誤差を加えたこの50例では、半減期の算術平均 **10.30 h** を目標12.5 hと比較します（相対差17.6%、OK）。同じ50例の中央値は9.99 hで、AUC外挿率は最大2.18%です。半減期の検査に失敗したときに処理を止める例は、従来のアピキサバンの設定で再現できます。[50例の仕様と失敗例](DEMO_DM_EX_PC_50_SPEC.md)

ビューアは同じ薬剤をmrgsolveで別に50例生成し、比較方法を中央値に指定しています。アルプラゾラムのビューアで照合する半減期は10.98 hです。上のPythonデモとはエンジン・個体差の設定・集計方法が異なります。[ビューアの比較条件と検証結果]({{ '/dose-review/' | relative_url }}#sample-validation)

## 5剤で警告と失敗の読み方を試す
{: #five-drugs}

[初回の環境準備](#setup)を済ませ、リポジトリのルートで次の2行を実行します。設定ファイルが対象薬剤、採血時点、出力先を指定します。このデモではPythonの解析式（`analytical_demo`）が濃度を計算します。

```sh
python3 -m tools.pk_fixture_cli doctor
python3 -m tools.pk_fixture_cli run harness_examples/demo_set.yml
```

`doctor` は環境を点検します。任意のRパッケージが未導入でも、このPythonデモは実行できます。出力先は `outputs/demo_set_config/` です。再実行には、設定をコピーして新しい `out_dir` を指定してください。

## 薬剤と投与条件を選ぶ
{: #select}

対象を絞る場合は、同梱CLIの `simulate` に薬剤名と仮想被験者数を渡します。次の例では薬剤ごとに3例の濃度CSVを生成します。

```sh
python3 -m tools.pk_fixture_cli simulate --drugs triazolam,tizanidine \
  --n-subjects 3 --out-dir outputs/source_dose_demo
```

投与量は各薬剤のspecの `regimen.arms.A.dose_mg` で確認できます。実行前に、どの製剤・経路・対象集団で使われた量か、原典の反復投与や併用のうちどこまでを計算するかを確認してください。[37薬剤の投与条件・出典](SOURCE_REFERENCED_DOSES.md)

## AIに同じデモを依頼する
{: #ai}

ターミナルを使えるCodexまたはClaude Codeで、このリポジトリを開きます。別配布のSkillsのインストールは任意です。[初回の環境準備](#setup)を済ませたら、次の依頼文を使えます。

```text
AGENTS.mdを読み、make validateを実行してください。
Pythonの統一CLIでdoctorを実行し、harness_examples/demo_set.ymlをrunしてください。
薬剤別にWorkflow、Validation、Clinicalの列を示し、WARN・FAILEDの理由を
summary.mdと各薬剤の検証レポートから説明してください。
使ったコマンド、設定、出力先を示し、薬剤のPK値は変更しないでください。
```

`CLAUDE.md` も共通の作業ルールである `AGENTS.md` を参照します。AIが選択したコマンドと入力設定は人がターミナルでも再実行できます。[CLI・AI・Rの入口](HARNESS_ARCHITECTURE.md)

## 実行結果を読む
{: #results}

最初に `outputs/demo_set_config/summary.md` で対象薬剤の行を確認します。次に同じ出力先の `<薬剤名>/workflow/reports/simulation_validation.md` で、観測値・比較対象・警告理由を確認します。

| 確認する場所 | 分かること |
| --- | --- |
| `HARNESS_STATUS.json` の `status` | 実行全体の状態と警告。デモ設定は `validation.allow_failed: true` なので、一部の数値検査が失敗しても後続処理が続きます。 |
| `summary.md` の Workflow / Validation | 薬剤ごとの処理状態と、生成濃度から再計算した指標の検査結果。 |
| 同じ表の Clinical / Clinical use / Dose purpose | 臨床モデルの評価状態、用途、投与設定の位置づけ。用量は計算用で、患者の用量選択には使えません。 |

同梱の5薬剤設定を実行すると、終了コードは0で、全体は **WARN** でした。薬剤別の `Validation` はアルブテロールとアルプラゾラムが **OK**、アシクロビルが **WARN**、アブシキシマブとフェロジピンが **FAILED** でした。後者2剤では、1-コンパートメントモデルの終末半減期が出典値から外れました。全薬剤で採血データと解析用CSVを出力しています。

アシクロビル200 mgでは、全身クリアランスとFを使ったAUC比較（F × Dose / CL）はOK、出典の半減期との比較はWARNでした。見かけのクリアランスCL/Fを使う設定ではDose / (CL/F)を使います。いずれも計算上の整合性を検査します。

12月2日の37剤の照合では、各エンジン74件の投与イベントと、投与後の共通時刻の予測濃度をPythonとRで比較しました。半減期を含むPK数値検査の24剤OK・7剤WARN・6剤FAILEDはPythonの判定です。OKの24剤のうち、半減期の比較が設定値の自己整合になるのは16剤で、残る8剤は採用した文献値との照合です。R単独のPK数値検査は全37剤で未実施（`NOT_RUN`）です。[37剤の検証結果と6剤の半減期](DOSE_REGIMEN_REVIEW.md)

生成した採血データは `<薬剤名>/workflow/raw/clinical_samples.csv`、解析用CSVは `<薬剤名>/workflow/analysis_inputs/` を開きます。SDTM-likeとADPC-likeは解析工程を試すための合成データです。[詳しい出力仕様](USER_GUIDE.md)

## Rで1薬剤の濃度を生成する
{: #r}

[リポジトリとPython環境](#setup)に加えて、R、Rパッケージの `yaml`・`mrgsolve`、C++コンパイラを用意します。初回はRコンソールで `install.packages(c("yaml", "mrgsolve"))` を実行します。次にターミナルで、アシクロビル200 mgを仮想被験者4例に1回経口投与する計算を行います。米国添付文書の初発性器ヘルペスに対する反復投与から、1回分を取り出した例です。[アシクロビルの投与根拠](SOURCE_REFERENCED_DOSES.md)

```sh
Rscript --vanilla tools/mrgsolve_runner.R \
  --spec drugs/aciclovir/spec_pk1_oral.yml \
  --out outputs/first_r/raw/sim_full.csv \
  --n-subjects 4 --seed 20260217
```

同じフォルダの `sim_full.csv.manifest.yml` で `engine: mrgsolve`、症例数、seedを確認します。CSVでは `IPRED` が個人別予測濃度、`DV` が残差誤差を含む濃度です。生成成功と数値検査の結果は別々に記録します。

```sh
python3 -m tools.pk_fixture_cli workflow \
  --sim-full outputs/first_r/raw/sim_full.csv --drug aciclovir \
  --times 0,1,2,4,8,12,24 --out-dir outputs/first_r/workflow
```

この4例の実行では、RでCSVを生成し、後段のworkflowも終了コード0で採血データと解析用CSVを出力しました。数値検査は **WARN** です。AUCの幾何平均は1,347.13 ng·h/mL、F × Dose / CLの目標は1,019.37 ng·h/mLで、差は約32%でした。半減期は各被験者の推定値をまとめ、原典の2.5 hと比較します。比較値は `outputs/first_r/workflow/reports/simulation_validation.md` に記録されています。4例は操作確認用の設定です。反復投与はイベントの扱いが異なるため、[R runnerの反復投与手順](MRGSOLVE_RUNNER.md)を使います。個体間変動と残差誤差を順に加えて曲線を比べる例は、[同梱のR初回実習](MRGSOLVE_FIRST_RUN.ja.md)にあります。
