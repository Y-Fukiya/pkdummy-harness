---
layout: page
title: CLI・AI・Rで同じハーネスを使う
permalink: /architecture/
lang: ja
lang_pair: /en/architecture/
---

# CLI・AI・Rで同じハーネスを使う

このリポジトリの実行入口は `python3 -m tools.pk_fixture_cli` です。ターミナルから直接使うことも、CodexやClaude Codeに同じコマンドの実行を頼むこともできます。Rで濃度を生成するときは、同梱のmrgsolve runnerを使います。

| やりたいこと | 入口 | 確かめるもの |
| --- | --- | --- |
| 薬剤を選んで解析用CSVを作る | `simulate` で薬剤と例数を指定。Pythonの解析式で実行します。 | 採血データ、SDTM-like・ADPC-like・NCA・PopPK用のCSV、薬剤別の実行結果。[CLIの手順]({{ '/guide/' | relative_url }}#cli) |
| 設定ファイルのデモを再現する | `run` にYAMLのパスを渡します。エンジンや投与・採血条件は設定に従います。 | 実行設定、生成物、検査結果を記録したmanifest。[Quickstart](QUICKSTART.md) |
| R/mrgsolveで計算する | `Rscript --vanilla scripts/first_pk.R` で初回実習。薬剤を指定する場合は `tools/mrgsolve_runner.R` に実行用specを渡します。 | 濃度時系列CSVと実行記録。単回投与の結果はCLIの `workflow` に渡すと検証・採血・変換まで行えます。[Rの手順]({{ '/guide/' | relative_url }}#r) |
| AIに同じ作業を任せる | 薬剤・例数・出力先を指定して実行を依頼します。AIは `AGENTS.md` を参照し、人と同じCLIを使います。 | 実行したコマンド、入力YAML、出力場所、検査結果。[依頼例]({{ '/guide/' | relative_url }}#ai) |

## 入力と結果をたどる

各薬剤の `pk.yml` に出典・原文・採用値、`spec_pk1_*.yml` に実行パラメータと投与条件、`targets.yml` に比較目標を記録しています。CL・Vを読むときは、原典の試験デザインと算出方法から、全身値か見かけ値（CL/F・V/F）かを確認します。[薬剤アトラス]({{ '/parameters/' | relative_url }})・[設定ファイルの仕様](SCHEMA.md)

AI経由で設定を変更した場合も、ターミナルで `make harness-check` を実行して、薬剤情報の整合性とハーネスの動作を検査します。別配布のSkillsは任意です。公開本体だけで、このページのCLI・AI・Rの手順を使えます。[共通の作業ルール](https://github.com/Y-Fukiya/pkdummy-harness/blob/main/AGENTS.md)
