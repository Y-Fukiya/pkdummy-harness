---
layout: default
title: PKダミーデータの実行ガイドと薬剤台帳
home: true
lang: ja
lang_pair: /en/
description: PKダミーデータをCLIやAI経由で生成し、SDTM・ADaM・NCA・PopPKの解析工程を検査するためのガイド。
---

<div class="hero">
  <div class="frame hero-inner">
    <div>
      <h1>PKダミーデータで<br>解析工程を試す</h1>
      <p>合成した濃度推移から採血時点を取り出し、SDTM-like・ADPC-like・NCA・PopPK用の入力を作ります。ターミナルからも、AIエージェント経由でも、同じ処理を実行できます。</p>
      <a class="action" href="{{ '/guide/' | relative_url }}">CLIでデモを動かす <span aria-hidden="true">→</span></a>
    </div>
    <div class="run-card">
      <div class="run-head">デモの実行例 <code>analytical_demo</code></div>
      <dl><div><dt>薬剤</dt><dd>アルプラゾラム・3例</dd></div>
      <div><dt>採血</dt><dd>1例8時点</dd></div>
      <div><dt>解析用CSV</dt><dd>ADPC 24行・PopPK入力 27行</dd></div></dl>
      <a href="{{ '/guide/' | relative_url }}#cli">生成したCSVを確認する <span aria-hidden="true">→</span></a>
    </div>
  </div>
</div>
<section class="frame paths">
  <h2>目的から選ぶ</h2>
  <div class="path-grid">
    <a class="path" href="{{ '/parameters/' | relative_url }}"><strong>薬剤のPK設定の根拠を調べる</strong><span>薬剤アトラスで、37薬剤のCL・Vの出典と単位、シミュレーションに使った用量を確認できます。</span><b aria-hidden="true">→</b></a>
    <a class="path" href="{{ '/samples/' | relative_url }}"><strong>濃度推移と採血データを見る</strong><span>Shinyliveで各薬剤50例の単回投与シミュレーションを開き、濃度推移や被験者別の採血結果を確認できます。</span><b aria-hidden="true">→</b></a>
    <a class="path" href="{{ '/guide/' | relative_url }}#ai"><strong>AIに実行を依頼する</strong><span>Codex・Claude Codeで使える依頼文と、受け取る実行記録。</span><b aria-hidden="true">→</b></a>
    <a class="path" href="{{ '/guide/' | relative_url }}#r"><strong>Rで濃度を生成する</strong><span>mrgsolveで1薬剤を実行し、濃度CSVと設定記録を確認。</span><b aria-hidden="true">→</b></a>
  </div>
  <p class="scope">25剤は吸収速度定数 KA = 1.2 h⁻¹、吸収ラグ時間 ALAG1 = 0.5 h を共通の仮定として使います。この値で薬剤・製剤固有の吸収は裏付けられません。オメプラゾールのモデルでは、吸収が消失より遅いため経口の終末半減期が吸収律速（flip-flop）になります。<a href="{{ '/dose-review/' | relative_url }}">半減期の比較結果を見る</a></p>
</section>
<section class="frame resources">
  <h2>仕組みと資料</h2>
  <div class="link-list">
    <a href="{{ '/PROCESS_FLOW.html' | relative_url }}">ワークフローを図で見る <span aria-hidden="true">→</span></a>
    <a href="{{ '/features/' | relative_url }}">機能を比較して使い方を選ぶ <span aria-hidden="true">→</span></a>
    <a href="{{ '/dose-sources/' | relative_url }}">37薬剤の投与量・経路・原典を確認する <span aria-hidden="true">→</span></a>
    <a href="{{ '/dose-review/' | relative_url }}">投与量の変更点と検証結果 <span aria-hidden="true">→</span></a>
    <a href="{{ '/architecture/' | relative_url }}">CLI・AI・Rで同じハーネスを使う <span aria-hidden="true">→</span></a>
    <a href="{{ '/parameter-values/' | relative_url }}">パラメータの一覧表・CSV <span aria-hidden="true">→</span></a>
    <a href="{{ '/reference/' | relative_url }}">手順書・検証記録・リリースノート <span aria-hidden="true">→</span></a>
  </div>
  <p class="scope">用途は解析プログラムの開発・動作確認です。臨床推論、患者の用量選択、規制提出用モデルの妥当性評価は対象外です。</p>
</section>
