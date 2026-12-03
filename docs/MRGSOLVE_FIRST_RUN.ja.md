---
layout: page
title: PKDUMMYとmrgsolveで読む、4つの濃度曲線
permalink: /MRGSOLVE_FIRST_RUN.ja.html
lang: ja
lang_pair: /en/mrgsolve-first-run/
---

# PKDUMMYとmrgsolveで読む、4つの濃度曲線

薬剤を選ぶと、PKDUMMYが投与量とモデルの設定を読み、Rのmrgsolveが時間ごとの濃度を計算します。今回の単回投与教材では、静注にアルフェンタニル、経口投与にトリアゾラムを使います。

## 最初に4つの図を出す

Rで `install.packages(c("yaml", "mrgsolve"))` を一度実行します。mrgsolveのモデルをコンパイルできるC++環境も必要です。リポジトリのルートで次を実行すると、4枚を並べた図と、それぞれの元データができます。[mrgsolveのインストール](https://mrgsolve.org/user-guide/install.html)

```sh
Rscript --vanilla scripts/first_pk.R
```

![左上は静注、右上は経口。左下では個人ごとに予測曲線が分かれ、右下では同じ人の予測曲線の周りに観測点が散らばる。](assets/mrgsolve-first-pk.png)

横軸は投与後の時間、縦軸は濃度（ng/mL）です。静注と経口では薬剤も用量も異なるので、最初の2枚は投与直後の**曲線の形**を読みます。右上・左下・右下は同じ経口薬を同じ量だけ使い、縦軸の範囲も揃えています。

## 1　静脈内ボーラス投与でVとCLをつかむ

体を、インクがすぐ均一に混ざる水槽と考えます。**1人の水槽の水量は観察中ずっと一定**です。色の濃さは「水槽にあるインクの量 ÷ 水量」で決まります。この水量に当たるのが分布容積 **V**（L）です。体内でのVは、薬の量と濃度を結ぶ見かけの容積です。

静注は水槽にインクを直接入れます。排出側では、水槽の水の一部を循環させ、そこに含まれるインクを完全に取り除いて、透明になった水を戻すと考えます。1時間に何L分をきれいにするかがクリアランス **CL**（L/h）です。水量が一定でも、インクが減れば色は薄くなります。

この教材の静注量は **5 µg/kg × 70 kg = 350 µg = 0.35 mg**。典型値はV = 70 L、CL = 21 L/hです。投与直後の計算値は0.35 mg ÷ 70 L = 0.005 mg/L = **5 ng/mL**。この濃度なら、投与直後にインクを取り除く速さは21 L/h × 0.005 mg/L = 0.105 mg/hです。色が薄くなると同じ21 L分を処理しても取れるインクは減ります。

図の時刻0の白丸は計算上の投与直後（0+）、黒に近い塗り丸は投与前です。CSVの時刻0の観測行は `DOSE_PHASE=PREDOSE` で、投与直後の個体予測は同じ行の `IPRED_0PLUS` 列に記録します。投与行のDVは空欄です。

## 2　経口投与でKAを加える

飲んだ薬は、まず水槽の外にある「吸収待ちの袋」に入ります。袋と水槽の間に**インクを通しにくいフィルター**があると考えてください。水槽に届くのはインクで、水量Vは一定です。

<link rel="stylesheet" href="{{ '/assets/first-pk-flow.css' | relative_url }}">

<figure class="pk-flow" aria-label="投与・除去と予測濃度">
  <div class="pk-step"><strong>静脈内ボーラス</strong><small>薬を直接入れる</small></div>
  <div class="pk-step"><strong>経口投与・吸収待ちの袋 GUT</strong><small>吸収速度 = KA × 袋に残った量</small></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step pk-wide pk-main"><strong>中央コンパートメント</strong><small>一定の水量 V の中に薬の量 CENT がある</small></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step"><strong>除去</strong><small>速度 = CL × 濃度</small></div>
  <div class="pk-step"><strong>予測濃度</strong><small>IPRED = 薬の量 ÷ V</small></div>
</figure>

**KA**（1/h）は、残っているインクの量に対する通りやすさです。KAが同じなら、袋に多く残っているときほど、単位時間に多く通ります。水槽に入る速さが除去する速さを上回る間は濃度が上がり、逆になると下がります。

経口例のトリアゾラムは **0.25 mg**。モデルでは吸収開始まで0.5時間待ち（ALAG1）、その後はKA = 1.2 /hで吸収します。この薬剤の設定は見かけのCL/FとV/Fを使い、モデルのF1を1に置きます。KA、待ち時間、変動の大きさには教材用の仮定があります。[各薬剤の設定と出典](SOURCE_REFERENCED_DOSES.md)

## 3　個人差（IIV、ETA）で「人ごとの線」を作る

同じ0.25 mgを飲んでも、水槽の大きさ、除去能力、フィルターの通りやすさに個人差があるとします。mrgsolveは、各人のCL、V、KAについて個人差 **ETA** を引き、その人では採血時点が変わっても同じ値を使います。たとえば `CL_I = CL × exp(ETA_CL)` です。図の左下では1人につき1本の線ができます。

設定ファイルの `iiv.eta.CL: 0.09` はETAの**分散**です。標準偏差は√0.09 = 0.30です。`--no-iiv` を付けると、全員が同じ典型値を使います。

## 4　残差誤差（EPS）で「線の周りの点」を作る

同じ人の予測曲線を固定し、採血ごとの模擬観測値にばらつきを加えます。その人の予測濃度が **IPRED**、観測を模した点が **DV** です。右下の線は左下のID 1と同じです。

トリアゾラムの設定は比例誤差0.25、加算誤差0です。各観測で標準正規分布からEPSを引き、`DV = IPRED × (1 + 0.25 × EPS)` として、負のDVは0にします。`--no-residual` を付けた実行では観測行のDVとIPREDが一致します。[mrgsolveのモデル指定](https://mrgsolve.org/user-guide/specification.html)

| seed 42、ID 1、投与1時間後 | IPRED（ng/mL） | DV（ng/mL） |
| --- | ---: | ---: |
| 経口、個人差・残差なし | 0.671 | 0.671 |
| 同じ経口、個人差あり | 0.639 | 0.639 |
| 同じ個人、残差もあり | 0.639 | 0.611 |

## 投与量から出力までを追う

<figure class="pk-flow" aria-label="薬剤の設定からCSV出力まで">
  <div class="pk-step pk-wide pk-main"><strong>薬剤の設定ファイル</strong></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step"><strong>投与条件</strong><small>1回量・経路・出典</small></div>
  <div class="pk-step"><strong>典型パラメータ</strong><small>CL・V・経口ならKA</small></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step"><strong>投与イベント</strong><small>設定された量を投与</small></div>
  <div class="pk-step"><strong>個人のパラメータ</strong><small>CL・V・KAにETAを適用</small></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step pk-wide pk-main"><strong>mrgsolve</strong><small>時間ごとの濃度を計算</small></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step"><strong>IPRED</strong><small>個人の予測濃度</small></div>
  <div class="pk-step"><strong>DV</strong><small>IPREDにEPSを適用</small></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step pk-wide pk-main"><strong>CSVの観測行</strong><small>IPREDとDVを記録</small></div>
</figure>

1薬剤だけ試すときは、下のコマンドを使います。この例は個人差あり、残差なしです。`--no-iiv` を追加すると典型値のみ、`--no-residual` を外すと残差ありに切り替わります。

```sh
Rscript tools/mrgsolve_runner.R --drug triazolam --n-subjects 3 --seed 42 --no-residual --out outputs/triazolam/raw/sim_full.csv
```

4段階の実習結果は `outputs/first_pk/` にあります。図は `first-pk.png`、CSVは `iv.csv`、`oral.csv`、`iiv.csv`、`eps.csv` です。Rでは投与行の `AMT` で投与量を、観測行の `IPRED` と `DV` で濃度を確認します。

```r
x <- read.csv("outputs/first_pk/eps.csv")
subset(x, EVID == 1, c(ID, time, AMT, DOSE_UNIT))
subset(x, EVID == 0 & time == 1, c(ID, CL_I, V_I, KA_I, IPRED, DV))
```

各CSVの隣にある `.manifest.yml` は実行記録です。`fixture_context.dose_reference` に出典・投与条件、`settings.iiv_enabled` と `settings.residual_enabled` に今回のスイッチ、`parameters` に薬剤の元設定を記録します。
