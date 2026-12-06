# pkdummy-harness PK template schema (v0.1–v0.2)

このフォルダは **「薬剤ごとの PopPK サマリ（ラベル/論文）」→「1-compartment mrgsolve テンプレ」** を最短で回すための、軽量スキーマです。

実行手順を先に見たい場合は [QUICKSTART.md](QUICKSTART.md) を参照してください。この文書は、`pk.yml`, `targets.yml`, `spec_pk1_*.yml` の構造とツール対応を確認するためのリファレンスです。

## `drugs/<slug>/pk.yml`

- `id` / `name`
- `route_inferred`: `po` or `iv`
- `sources`: 参照元 URL
- `pk_raw`: 元の文字列（レンジ・単位込み）
- `pk_parsed`: パース済み
  - `half_life_h` (+ optional range)
  - `clearance`: `{value, unit}`（基本 `L/h`）
  - `volume`: `{value, unit}`（`L/kg` or `L`）
  - `bioavailability_frac`: 0–1
  - `bioavailability_for_basis_conversion: false` を指定すると、Fを参考値として保持し、CL・Vの見かけ値と全身値の間の換算には使いません。
- `derived`:
  - `ke_1_per_h = CL_abs / V_abs` は、モデルで採用するCL・Vの比です。1-compartmentモデルの暗黙の半減期は `ln(2)/ke`。出典の半減期は別に保持して照合します。
  - `CL_abs_L_per_h_at_70kg`
  - `V_abs_L_at_70kg`
  - `CL_systemic_L_per_h_at_70kg` / `V_systemic_L_at_70kg`
- `value_provenance`: warning薬剤の主要fixture値について、値の由来、正規化、変換、review状態を機械可読に記録します

クラリスロマイシンでは、出典のCLの定義が未確認のため `pk_parsed.clearance_basis: unknown` と記録しています。V/Fは別試験から確認できた値です。臨床採用を保留した教材に限って既存の経口モデルの仮定を `model.fixture_clearance_basis: apparent` と明示し、F1=1での計算結果を検査します。原典のCL/Fや全身CLを確定する根拠としてこの仮定を使うことはできません。

> `*_abs` は絶対単位（L/h、L）にそろえた値です。CLとVのbasisは各値を求めた試験と算出法から確認します。静注などで求めた全身のCL・Vは直接使えます。経口データからの見かけ値を全身値へ換算するときは、対応する絶対バイオアベイラビリティFの根拠を示し、CL = (CL/F) × F、V = (V/F) × F とします。見かけ値のまま使う経口モデルのF1 = 1は計算上の規約です。未確認のbasisは未確認として扱います。

### `value_provenance`

`value_provenance` はPK真値を主張するものではなく、fixture generator が使う値を監査しやすくするためのメタデータです。Phase 1 scope は、1-compartment attainability warningが出る13薬剤です。まずは次の3フィールドを必須にしています。

- `CL_abs_L_per_h_at_70kg`
- `V_abs_L_at_70kg`
- `t_half_h`

```yaml
value_provenance:
  CL_abs_L_per_h_at_70kg:
    source_id: null
    source_field: pk_parsed.clearance
    value_basis: derived_from_reported
    raw_value: 19.62
    raw_unit: L/h
    normalized_value: 19.62
    normalized_unit: L/h
    conversion:
      method: direct
      formula: pk_parsed.clearance.value
      assumptions: {}
    role: simulation_parameter
    source_review_status: needs_source_review
    fixture_limitation_status: not_applicable
    reviewer_status: needs_source_review
    reviewer_note: >
      Clearance is used as a deterministic fixture model parameter.
```

Enumは `tools/check_value_provenance.py` で検証します。

- `value_basis`: `label_reported`, `literature_reported`, `derived_from_reported`, `fixture_policy`, `unknown_needs_review`
- `conversion.method`: `direct`, `unit_conversion`, `body_weight_scaled`, `derived_formula`, `not_applicable`, `unknown_needs_review`
- `role`: `simulation_parameter`, `check_only`, `consistency_check`, `derived_output`, `metadata_only`
- `source_review_status`: `checked`, `needs_source_review`, `needs_unit_review`, `not_applicable`
- `fixture_limitation_status`: `acknowledged`, `not_applicable`
- `reviewer_status`: `checked`, `acknowledged_fixture_limitation`, `needs_source_review`, `needs_unit_review`, `not_applicable`

`source_id` が `null` でない場合は `sources[].id` に解決できる必要があります。既存source URLから値ごとの直接出典を特定できない場合は、出典を推測せず `source_id: null` として `fields_needing_review` に残します。
公開sourceを確認しても exact value match が取れない場合は、任意の `source_verification` を付けられます。これは `source_id` を解決済みにするための代替ではなく、どのsource/queryを確認し、なぜ未解決として残したかを machine-readable にするための監査メモです。
`source_verification` を付ける場合は、`status`、`blocker`、`next_action`、`reviewed_source_ids`、`fixture_value_decision`、`decision_reason` も validator で確認されます。`status: no_exact_public_source_match` の entry は、source を推測接続しないため `source_id: null` のままにする必要があります。
`reviewer_status` は後方互換の legacy summary です。新規レビューでは、値ごとのsource確認は `source_review_status`、1-compartment fixture limitation の確認は `fixture_limitation_status` に分けて記録します。validator や `--report` の集計も、この2つの分離フィールドを優先します。
CLI report の `resolved_entries` は `drug.field -> source_id`、`resolved_source_refs` は `drug.source_id` の一覧です。`unresolved_entries`、`unresolved_entry_details`、`unresolved_reason_counts`、`source_verification_status_counts`、`source_review_blocker_counts`、`fixture_value_decision_counts`、`fixture_value_decision_entries`、`unresolved_entries_missing_source_verification`、`source_verification_coverage`、`source_verification_coverage_by_priority`、`source_mapping_coverage`、`source_mapping_coverage_by_field`、`source_mapping_coverage_by_drug`、`next_review_entries`、`next_review_details`、`source_review_queue`、`source_review_action_counts`、`suggested_source_kind_counts`、`fully_mapped_warning_drugs` / `partially_mapped_warning_drugs` / `unmapped_warning_drugs` も併せて出力し、local source id だけでは区別しにくい cross-drug の source mapping と残レビューを監査しやすくします。`source_verification` がある未解決entryでは、`source_verification_status`、`source_review_blocker`、`next_source_review_action`、`fixture_value_decision` も `unresolved_entry_details` / `next_review_details` に出力します。`source_review_queue` は、薬剤ごとの未解決field、available/used/unused source id、source URL refs、coverage、highest priority、review action をまとめたレビュー作業用のqueueです。source refs には `source_kind` / `source_rank` を付け、`suggested_source_refs` は label, PubMed, journal, DrugBank, PubChem, Wikipedia, secondary の順で確認候補を並べます。

## `drugs/<slug>/spec_pk1_oral.yml` / `spec_pk1_iv.yml`

公開本体の `tools/mrgsolve_runner.R` が使う実行spec。別配布の `mrg-dummy` v4.4 は専用のspecを使います。このリポジトリの実行方法は[CLI・AI・Rの入口](HARNESS_ARCHITECTURE.md)を参照してください。

- `population`: 体重分布など
  - `subject_source`（任意）: `subjects.csv` のような外部被験者テーブルを使うための参照情報
- `regimen.route` と `regimen.arms.<arm>.dose_mg` は投与経路と1回分の絶対量（mg）です。
  - 同梱の37薬剤は `regimen.dose_reference` に原典の表記（`source_dose`、`source_unit`）、経路、対象集団、短い引用、出典URLと箇所を保持します。`evidence_kind` は米国添付文書の用法・用量（`US_label_regimen`）、添付文書中のPK試験（`label_PK_study`）、ヒトPK試験（`human_PK_study`）、製剤の成分量（`product_component`）を区別します。
  - 体重当たりの投与条件では `reference_weight_kg` と単位を確認します。同梱specでは70 kgに固定して絶対量へ換算しています。`source_population` は出典の対象集団、`context_ja` は原典のどの条件をモデルに取り入れたかを記載します。[薬剤別の投与条件・原典](SOURCE_REFERENCED_DOSES.md)
  - `arms.<arm>.infusion_h`（任意）: IV infusion duration in hours。`route: iv` または `iv_infusion` かつ `infusion_h > 0` の場合、demo generatorは注入式を使い、PopPK fixtureの投与行 `RATE = dose_mg / infusion_h` を出力します
- `sampling`: 観測スケジュール
- `model.theta`: 主に `CL`/`V`/（oral は `KA`/`F1`/`ALAG1`）
- `model.notes`: demo generatorで独立に採用するパラメータ対や、1-compartment attainability警告の扱いを記録します
- `assay.lloq`（任意）: 測定法に固有の定量下限。`value` と `unit` を持てます。top-level `lloq` も後方互換の簡略指定として読めます。誤配置しやすい `model.assay.lloq` / `model.lloq` も互換フォールバックとして読みますが、新規specでは `assay.lloq` を推奨します

```yaml
assay:
  lloq:
    value: 50  # aciclovir, Yu et al., PMID 18540483
    unit: ng/mL
```

`iiv` と `residual` はmrgsolve等のPopPK runner向けのspec情報です。同梱の `tools/mrgsolve_runner.R` もこの契約を読み込みます。組み込みdemo generator単体では `model.theta` を主に消費し、薬剤固有のIIV/residual modelとしては消費しません。demo-only variabilityはCLI/config側の軽量オプションで別管理します。

demo generatorの対応経路は `oral`, `po`, `sublingual`, `sl`, `sc`, `subcutaneous`, `im`, `intramuscular`, `iv`, `iv_bolus`, `iv_infusion`, `intravenous` です。SC/IMは一次吸収式の軽量fixtureとして扱います。その他の未対応経路は吸収相の黙示的bolus化を避けるためエラーにします。

`sample_clinical_timepoints.py` の `method` は `linear`, `log-linear`, `exact`, `nearest` を受け付けます。`log-linear` は陽性濃度列のみlog-linear補間し、濃度以外の数値列は線形補間します。`sampling.predose_mdv1: true` またはCLI `--predose-mdv1` を使うと、時刻0の投与前観測をPopPK側で `MDV=1` として扱えます。新規の静注ボーラス出力は `DOSE_PHASE=PREDOSE` の時刻0観測と `IPRED_0PLUS`（直後の個体予測）を区別します。正時刻の補間は0+の予測値を境界に使います。時刻0に前後の標識がない外部CSVは通常 `0 h` と表示します。

採血予定の時刻は時間単位です。入力CSVで `time`／`TIME` の単位を `TIME_UNIT` または `TIMEU` に指定した場合、採血前に時間へ換算します（例：60分は1時間）。`TIME_H` は常に時間単位です。

`nearest` は `DOSE_PHASE`、`TPT`／`PCTPT` の投与前後ラベルと、記録された投与イベント（`EVID=1` または `4`）を使って候補を絞ります。予定時刻が投与と一致し、投与前後の指定を省略した場合は、採用した測定の元時刻をその回の投与と比較して前後を判定します。ジッターで指定の前後が逆転した場合や、許容範囲内に適合する候補がない場合は入力エラーになります。`linear` と `log-linear` で補間が必要な場合は、投与をまたがずに予定時刻を挟む点が必要です。

ワークフローでは、CSVに投与経路が指定されていない場合にspecの経路を参照します。リセットを伴う投与イベント（`EVID=4`）は補間区間の境界です。

この実習の測定済みBLQでは `PCORRES` と `PCSTRESC` に、それぞれの単位に対応する文字結果（両方ng/mLなら `<50`）、`PCLLOQ` に下限値を記録し、`PCSTRESN`、`PCSTAT`、`PCREASND` は空欄にします。`PCBLFL=Y` は被験者・測定項目別に、初回投与前の最後の測定結果に設定します。投与と同一時刻では投与前と確認できる結果が対象です。ADPCのAVAL、NCAのCONC、PopPKのDVは空欄で、BLQ観測には `MDV=1`、PopPKには `CENS=1`、`LIMIT=LLOQ` が付きます。M3推定には受け取り側モデルで打ち切り観測の採否・応答値・尤度を指定してください。[出典付きのアシクロビル実習]({{ '/features/' | relative_url }}#blq)

採血予定はPCとADPCの `NOMTIME_H` に、実採血時刻は `TIME_H` に保持します。NCAとPopPKは実採血時刻を使います。予定時刻を指定した空の既存PC行は、その被験者の予定時刻でサンプルと照合できます。予定列を持たない旧PCからADPCを作る場合、従来どおり実採血時刻を予定時刻欄にも記録します。

既存PCに濃度を補うとき、単位が入力済みなら `PCORRESU` と `PCSTRESU` のそれぞれがサンプルの濃度単位に一致する必要があります。この照合はLLOQの有無にかかわらず実行します。`--pc-conc-unit` も、サンプルに単位がある場合はその宣言と照合します。濃度を補う際、採血番号が一致しても、既存PCに明記された予定時刻・実採血時刻が対応する元時刻と異なれば入力エラーになります。複数の候補がある場合も一意の採血行を選べる必要があります。

入力の `CENS=1` または `BLQ=1` は、数値のプレースホルダーが入っていても打ち切りとして扱います。下限値が指定されていれば `<値`、不明なら `BLQ` をPCの文字結果に残し、NCAとPopPKの数値濃度を空欄にします。初回投与時刻が0時間以外の場合も、生成PCの `PCELTM` は初回投与からの経過時間を示します。

試料行に数値の定量下限があれば、`<値` の文字結果も含めて試料の下限を使います。同じ試料に複数の下限がある場合は、濃度単位をそろえて一致を確認します。BLQの原結果と標準結果で単位が異なる場合は、`PCORRES` と `PCORRESU` に原表記を保持し、`PCSTRESC` と `PCLLOQ` は標準単位で記録します。試料の下限がない場合は `assay.lloq` を使います。定量下限と等しい数値結果は定量値として扱います。単回投与の検証では、定量値がない被験者のCmaxとTmaxを欠測とします。

既存PCの `PCELTM` は時間・分・秒で読み取ります。たとえば `-PT15M` は参照時刻の15分前です。反復投与では `PCRFTDTC` の日時、または `DOSESEQ_REF` と一意に一致する被験者内の `EXSEQ` から参照時刻を求めます。既存の測定結果で参照時刻を特定できない場合は解析時刻とベースラインフラグを空欄にします。空欄の濃度を補うときに `PCELTM` の参照が解決できなければ、入力エラーになります。

### `population.subject_source`（任意）

`simPop` などで作った被験者属性テーブルを、テンプレートから参照するための任意ブロックです。既存の `population.covariates` はフォールバックとして残します。

```yaml
population:
  n: 100
  covariates:
    wt_kg:
      dist: lognormal
      median: 70.0
      cv: 0.25
      min: 40
      max: 120
  subject_source:
    type: external_csv
    path: subjects/aciclovir_subjects.csv
    generator: simPop
    required_columns: [ID, ARM, DOSE_MG, WT, AGE, SEX]
    optional_columns: [USUBJID, STUDYID, HEIGHT_CM]
```

このブロックは **人口属性の入力** だけを表します。`simPop` は `CL`、`V`、`KA`、`F`、`ETA` などのPK個人差を生成しません。PK個人差は `model` / `iiv` 側で定義してください。

`HEIGHT_CM` は任意列です。存在する場合はSDTM-like `VS` の `HEIGHT`, `BMI`, `BSA` 作成に使い、存在しない場合は後処理ツール側でworkflow fixture用の身長を生成します。

## `drugs/<slug>/targets.yml`

`pk-targets`（想定）に渡すためのターゲット定義。

- `targets.auc.value` は計算目標または原典の報告値です。全身CLでの静注はDose/CL、全身CLを用いる経口・舌下投与はF×Dose/CL、見かけのCL/FではDose/(CL/F)を使います。
- `targets.auc.basis`: `dose_over_cl` など、AUC targetの由来を機械可読に示します
- `targets.auc.independent_literature_target` は、設定したAUCが計算式によらず資料中に報告されているかを表します。スフェンタニルでは同じ米国ラベルにAUCとCL/Fが掲載されています。このフラグから別集団での外部検証の有無は判断できません。
- `targets.auc.source_value`: `CL_abs_L_per_h_at_70kg` など、Dose/CL計算に使う入力値の識別子です
- `targets.auc.role`: `consistency_check` など、targetの用途を示します
- `targets.t_half.role`: `check_only` など、t_half targetの用途を示します
- `targets.t_half.used_to_calibrate_cl_v`: `false` の場合、t_halfはCL/Vを自動再較正しません
- `targets.t_half.structural_mismatch.acknowledged`: `true` の場合、CL/Vとt_halfの不一致をfixture limitationとして確認済みです
- `provenance_review`: warning薬剤では、CL/V/t_halfをjoint calibrationしない理由を短く記録します
- `notes` には、人間向けの補足として、AUCの出所と単位変換、CL・V・半減期のどの値を用いて他を導出したか、1-コンパートメントモデルの制約を記録します

AUCがpassしても臨床妥当性の証拠にはなりません。文献AUCで検証したい場合は、`targets.auc.value/unit/summary` を文献値に差し替え、source/raw/parsed/derived の対応と単位変換式を notes に残してください。

<a id="poppk-cmt"></a>

半減期の目標には `targets.t_half.summary` で集団の統計量（`arithmetic_mean`、`geometric_mean`、`harmonic_mean`、`median`）を指定します。比較に別の統計量を使う場合は、同じ階層に `comparison_statistic: median` などを設定します。実行時の `--half-life-comparison-statistic` が最優先です。集団統計の指定がなく、原典の記述（`range_midpoint_fixture`、`reported_approximate`）だけがある場合や欄がない場合は中央値を使い、報告書にその旨を記録します。

## PopPK入力の区画番号（CMT）

`POPPK_INPUT.csv` の既定値は、全投与経路で投与行（`EVID=1`）が1、血中濃度の観測行（`EVID=0`）が2です。解析に使うモデルの区画定義を確認し、投与先と観測先を指定します。

| 投与経路 | 解析モデルの区画 | `--dose-cmt` | `--observation-cmt` |
| --- | --- | ---: | ---: |
| 経口 | 吸収区画1、中央区画2 | 1 | 2 |
| 静注ボーラス・点滴 | 吸収区画1、中央区画2 | 2 | 2 |
| 静注ボーラス・点滴 | 中央区画1のみ | 1 | 1 |

Rランナーの `sim_full.csv` はモデル自身の区画番号を持ちます。一方、`workflow` と `make-analysis` は指定された番号で別のPopPK入力を生成します。`simulate` やYAMLの `run` で作った結果も、薬剤の `sdtm_like/` から `make-analysis` を使って別の出力先に変換できます。たとえば、同梱の静注CSVを中央区画1のみのモデルに渡すには、リポジトリ直下で次を実行します。

```sh
python3 -m tools.pk_fixture_cli make-analysis \
  --sdtm-like-dir examples/minimal_albuterol_iv/sdtm_like \
  --dose-cmt 1 --observation-cmt 1 --out-dir outputs/albuterol_central1
```

## workflow `MANIFEST.yml`

`run_workflow.py` が出す run-level `MANIFEST.yml` は、入力・出力・件数に加えて、
ターゲットの由来と1-compartment上の制約を機械可読に残します。次の例は以前の版の説明用の値です。現在のアシクロビルの値は[パラメータ一覧](PARAMETERS.md)を参照してください。

```yaml
target_metadata:
  parameter_pair_policy: spec_theta_uses_pk_yml_derived_cl_v_abs
  clearance_basis: systemic
  volume_basis: systemic
  auc:
    basis: dose_over_cl
    target_basis: dose_over_cl_not_literature_auc
    independent_literature_target: false
    value: 5096.83995922528
    unit: ng*h/mL
    summary: geometric_mean
  t_half:
    basis: literature_target_retained_as_check
    value: 2.5
    unit: h
    summary: arithmetic_mean
    pk_parsed_half_life_h: 2.5
    target_half_life_h: 2.5
    cl_v_implied_half_life_h: 1.4838
    relative_error: 0.406
    warning_threshold: 0.25
    attainability_status: WARN
    detected_structural_mismatch: true
    acknowledged_structural_mismatch: true
    structural_mismatch_reason: one_compartment_fixture_approximation
```

- `target_metadata.auc.basis: dose_over_cl` は、AUC target が積分整合性チェックであり、独立した文献AUC検証ではないことを示します。
- `target_metadata.t_half.detected_structural_mismatch: true` は、採用したCL/Vペアと `t_half` を1-compartmentで同時達成できないことを計算上検出した状態です。
- `target_metadata.t_half.acknowledged_structural_mismatch: true` は、その不一致をfixture limitationとして人間が確認済みであることを示します。
- これらは実行artifactの監査情報であり、`pk.yml`、`targets.yml`、`spec_pk1_*.yml` を自動更新しません。

生成物の監査用に、run-level manifest は出力CSV/レポートartifactごとの SHA-256 も持ちます。
manifest自身、trace log、下位tool manifestは自己参照やtimestamp差分を避けるため対象外です。

```yaml
output_checksums:
  clinical_samples_csv: 75b0...
  simulation_validation_md: f319...
  dm_csv: 9c2e...
  pc_csv: 5d44...
  adpc_csv: 8805...
  nca_input_csv: 03aa...
  poppk_input_csv: c75c...
```

`run_workflow.py --reproducible` を使うと、`created_at` と `trace.log` のtimestampは
`SOURCE_DATE_EPOCH` 由来の固定UTC時刻になります。`SOURCE_DATE_EPOCH` が未設定の場合はUnix epochを使います。

run-level manifestには full provenance ではなく summary だけを出します。

```yaml
value_provenance_summary:
  scope: value_provenance_present
  provenance_required: true
  required_fields:
    - CL_abs_L_per_h_at_70kg
    - V_abs_L_at_70kg
    - t_half_h
  metadata_present_fields:
    - CL_abs_L_per_h_at_70kg
    - V_abs_L_at_70kg
    - t_half_h
  source_checked_fields:
    - t_half_h
  checked_fields:  # legacy alias for metadata_present_fields; validator requires it to match
    - CL_abs_L_per_h_at_70kg
    - V_abs_L_at_70kg
    - t_half_h
  fields_needing_review:
    - CL_abs_L_per_h_at_70kg
  source_ids: []
  mismatch_acknowledged_fields:
    - t_half_h
```

非warning薬剤など、現段階で value-level provenance を必須対象にしていない薬剤では、summary は次のように空の対象範囲を明示します。

```yaml
value_provenance_summary:
  scope: warning_drugs_only
  provenance_required: false
  required_fields: []
  metadata_present_fields: []
  source_checked_fields: []
  checked_fields: []
  fields_needing_review: []
  source_ids: []
  mismatch_acknowledged_fields: []
```

## ツール

- `python tools/validate_library.py <root>`: 整合性チェック。`CL/V` から暗黙に決まる半減期と `pk_parsed.half_life_h` が大きく矛盾する場合は `1-compartment attainability warnings` を表示する。これは `pk.yml` の自動修正ではなく、1-compartment fixtureとして同時達成できないtargetを見える化する警告
- `python tools/rebuild_index.py <root>`: INDEX.csv 再生成
- `python tools/validate_subjects_csv.py subjects.csv`: 外部被験者CSVの列・行数・基本値を検証
- `python -m tools.pk_fixture_cli --help`: standalone CLI入口。`doctor`, `run`, `workflow` などから既存ツールへdispatchする
- `python tools/run_harness.py harness_examples/demo_set.yml`: YAML configから複数薬剤デモまたはpost-simulation workflowを起動する共通入口。Shiny Cloud/Tauri/CLIから同じconfigを使うための薄いdispatcher
- `python tools/run_workflow.py --sim-full outputs/<run>/raw/sim_full.csv --drug <slug> --times 0,0.5,1,2,4,8,12,24 --out-dir outputs/<run>/workflow`: 生成済み `sim_full.csv` から検証、採血時点抽出、SDTM-like CSV生成、ADPC-like/NCA/PopPK入力生成、run-level manifest/trace作成を一括実行する。必要に応じて `--pc-conc-unit`, `--dose-cmt`, `--observation-cmt` で濃度単位とPopPK CMT conventionを明示できる。監査用に timestamp を固定したい場合は `--reproducible` と `SOURCE_DATE_EPOCH` を使う
- `python tools/run_demo_set.py --drugs albuterol,alprazolam,aciclovir,abciximab,felodipine --out-dir outputs/demo_set_milestone7`: 複数薬剤のデモ用 `sim_full.csv` を既存spec thetaから解析式で作成し、各薬剤に `run_workflow.py` を適用する。これはworkflow smoke demo用で、mrgsolve runnerの代替ではない
- `python tools/validate_simulation.py outputs/<run>/raw/sim_full.csv --pk drugs/<slug>/pk.yml --targets drugs/<slug>/targets.yml`: 生成済み濃度データから AUC/Cmax/Tmax/t1/2 を単回で再計算して比較する。入力CSVに単位列があればレポートとCL由来AUC換算に使う。検証は決定論的な1回の計算であり、最適化やcalibrationは行わない
- `python tools/sample_clinical_timepoints.py outputs/<run>/raw/sim_full.csv --times 0,0.5,1,2,4,8,12,24 --out outputs/<run>/raw/clinical_samples.csv`: 密なシミュレーション出力を臨床試験の名目採血時点に合わせて疎化する
- `python tools/make_sdtm_like_domains.py --clinical-samples outputs/<run>/raw/clinical_samples.csv --spec drugs/<slug>/spec_pk1_oral.yml --out-dir outputs/<run>/sdtm_like`: 限定版の `DM.csv`, `VS.csv`, `LB.csv`, `EX.csv`, `PC.csv`, `MANIFEST.yml` を生成する。濃度単位は入力単位列から引き継ぎ、必要なら `--pc-conc-unit` で明示する。`--strict-subject-match` を付けると `subjects.csv` とPC側の被験者ID不一致で停止する
- 既存ドメインを使う場合は `--dm-csv`, `--vs-csv`, `--lb-csv`, `--ex-csv`, `--pc-csv` を指定できる。`--pc-csv` は濃度なしPC skeletonとして扱い、`USUBJID + PCTPTNUM/PCTPT/PCELTM` で `clinical_samples.csv` と照合して `PCORRES/PCSTRESN` を埋める
- `python tools/make_analysis_inputs.py --sdtm-like-dir outputs/<run>/workflow/sdtm_like --out-dir outputs/<run>/workflow/analysis_inputs`: 限定版SDTM-like `DM/VS/LB/EX/PC` から `ADPC.csv`, `NCA_INPUT.csv`, `POPPK_INPUT.csv`, `MANIFEST.yml` を生成する。`--dose-cmt`, `--observation-cmt` でPopPK fixtureのCMT conventionを明示できる。これらは下流workflow smoke test用で、submission-ready ADaMやモデル固有NONMEM datasetではない
- `python tools/make_downstream_adapters.py --analysis-dir outputs/<run>/workflow/analysis_inputs --out-dir outputs/<run>/workflow/adapters`: `ADPC.csv` と `POPPK_INPUT.csv` から `nca_r.csv`, `nca_phoenix.csv`, `poppk_nonmem.csv`, `poppk_nlmixr2.csv` を生成する。これはparser/control-stream smoke test用adapterで、各ツールの正式dataset仕様を保証しない
- `python tools/make_site_adapters.py --analysis-dir outputs/<run>/workflow/analysis_inputs --spec-yml external_validation/site_adapter_template.yml --out-dir outputs/<run>/workflow/site_adapters`: 施設ごとの列名、固定値、必須非空欄をYAMLで定義し、site-specific CSV adapterと `SITE_ADAPTER_MANIFEST.yml` を生成する
- `python tools/validate_downstream_adapters.py outputs/<run>/workflow/adapters`: adapter CSVのrepository-owned contractを検証する。外部ツール公式仕様の認証ではない
- `python tools/run_downstream_smoke.py --analysis-dir outputs/<run>/workflow/analysis_inputs --out-dir outputs/<run>/workflow/downstream_smoke`: adapter生成、簡易NCA、PopPK parser template作成をまとめて行うfixture-level E2E smoke check
- `python tools/run_external_tool_validation.py --downstream-dir outputs/<run>/workflow/downstream_smoke --out-dir outputs/<run>/workflow/external_tool_validation --tools nonmem,nlmixr2 --execute`: 同じrepo内のprofileから外部Phoenix/NONMEM/nlmixr2環境を任意実行する。外部ツール本体やライセンスは同梱しない
- `python tools/validate_harness_config.py harness_examples/demo_set.yml`: `run_harness.py` 用configの必須項目、mode、sampling、validation、demo variability設定を検証する
- `python tools/check_examples.py examples`: Git管理された `examples/minimal_*` を一時ディレクトリで再生成し、CSVとmanifestの安定項目が期待出力からずれていないか確認する
- `python tools/doctor.py`: Python/R/Quarto/simPopなどのローカル環境をpreflight確認する。必須依存不足はFAILED、任意依存不足はWARN
- `python tools/validate_manifest.py outputs/<run>/workflow/MANIFEST.yml`: run-levelまたはtool-level `MANIFEST.yml` の必須field、status、mapping/list型を確認する
- `python tools/render_manifest_viewer.py outputs/<run>/workflow/MANIFEST.yml --out-html outputs/<run>/workflow/manifest_viewer.html`: `MANIFEST.yml` を薄い静的HTML viewerに変換する。UI/cloud runnerの代替ではなく、manifest閲覧用
- `Rscript tools/report_pk_fixture.R --analysis-dir outputs/<run>/workflow/analysis_inputs --out-dir outputs/<run>/workflow/reports/pk_fixture_report --title "<slug> PK fixture report"`: `ADPC.csv` から被験者背景の要約統計、時点別濃度統計、ggplot2のlinear/log濃度プロット、Markdownレポートを生成する。これはfixture確認用の記述統計で、臨床薬理モデル妥当化ではない
- `Rscript tools/make_adnca.R --analysis-dir outputs/<run>/workflow/analysis_inputs --out-dir outputs/<run>/workflow/adnca --mode auto --title "<slug> ADNCA fixture"`: 単回は `ADPC.csv` からNCA-likeパラメータを再計算し、反復は `NCA_SS_SUMMARY.csv` / `TROUGH_SUMMARY.csv` を取り込む。`ADNCA.csv` / `ADNCA_WIDE.csv`、linear/log濃度プロット、反復時の定常状態区間プロット、report/manifestを生成する。submission-ready ADaMや実NCAエンジンの代替ではない
- `Rscript tools/render_pk_fixture_quarto.R --analysis-dir outputs/<run>/workflow/analysis_inputs --out-dir outputs/<run>/workflow/reports/pk_fixture_quarto --title "<slug> PK fixture report"`: `templates/pk_fixture_report.qmd` を使って、軽量レポートの内容をQuarto docxへ変換する任意ステップ。Word style referenceを使う場合は `--reference-doc reference.docx` を指定する
- `Rscript tools/make_simpop_subjects.R --out subjects.csv --n 100 --dose-mg 100`: 任意の `simPop` ベース被験者CSV生成
