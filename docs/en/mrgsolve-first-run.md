---
layout: page
title: Read four concentration curves with R and mrgsolve
permalink: /en/mrgsolve-first-run/
lang: en
lang_pair: /MRGSOLVE_FIRST_RUN.ja.html
---

# Read four concentration curves with R and mrgsolve

Start with a single dose. PKDUMMY reads the amount and model parameters from the selected drug specification. R uses mrgsolve to calculate concentration over time. This exercise uses alfentanil for the IV bolus and triazolam for each of the three oral examples.

## Run the four examples

In R, run `install.packages(c("yaml", "mrgsolve"))` once. mrgsolve also needs a C++ toolchain to compile its model. From the root of the repository, run the following command to produce a four-panel figure and its source CSVs. [mrgsolve installation guide](https://mrgsolve.org/user-guide/install.html)

```sh
Rscript --vanilla scripts/first_pk.R
```

<img src="{{ '/assets/mrgsolve-first-pk.png' | relative_url }}" alt="Top left: concentration falls after the IV bolus. Top right: concentration rises and falls after an oral dose. Bottom left: three individuals have different predicted curves. Bottom right: observed points scatter around the prediction for one individual.">

The horizontal axis is time after the dose in hours. The vertical axis is concentration in ng/mL. The IV and oral examples use different drugs and doses, so compare the **shape** of the first two curves. The three oral panels use the same drug, dose and vertical scale.

## 1. IV bolus: volume of distribution and clearance

Imagine a tank of water in which ink mixes instantly. For one person, the volume of water stays constant throughout the observation period. Colour intensity depends on how much ink is in the tank divided by the water volume. The corresponding PK parameter is the **volume of distribution, V** (L). In the body, V is the apparent volume that relates the amount of drug to its measured concentration.

An IV bolus puts ink directly into the tank. Imagine withdrawing some water, removing all its ink and returning the clear water. **Clearance, CL** (L/h), measures the volume cleared of ink per hour. As the ink is removed, the colour fades even though the water volume stays the same.

This example gives **5 µg/kg × 70 kg = 350 µg = 0.35 mg**. With typical V = 70 L and CL = 21 L/h, the calculated concentration immediately after dosing is 0.35 mg ÷ 70 L = 0.005 mg/L = **5 ng/mL**. At that moment, drug is removed at 21 L/h × 0.005 mg/L = 0.105 mg/h. As concentration falls, less drug is removed per hour at the same clearance.

The open circle at time zero marks the calculated concentration just after dosing (0+). The filled circle marks the predose concentration. In the CSV, the time-zero observation is marked `DOSE_PHASE=PREDOSE`. Its `IPRED_0PLUS` column holds the calculated prediction immediately after the bolus. The dose row has a blank `DV`.

## 2. Oral dosing: the absorption rate constant

An oral dose puts the ink in a pouch outside the tank. A filter between the pouch and the tank lets ink pass through gradually. Drug entering the tank changes the amount of ink while the water volume remains fixed.

<link rel="stylesheet" href="{{ '/assets/first-pk-flow.css' | relative_url }}">

<figure class="pk-flow" aria-label="Drug input, elimination and prediction">
  <div class="pk-step"><strong>IV bolus</strong><small>Drug enters directly</small></div>
  <div class="pk-step"><strong>Oral depot (GUT)</strong><small>Absorption rate = KA × amount left</small></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step pk-wide pk-main"><strong>Central compartment</strong><small>Drug amount CENT in volume V</small></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step"><strong>Elimination</strong><small>Rate = CL × concentration</small></div>
  <div class="pk-step"><strong>Predicted concentration</strong><small>IPRED = amount ÷ volume</small></div>
</figure>

**KA** (1/h) relates the amount left in the pouch to the rate of absorption. At the same KA, more ink crosses per hour when more remains in the pouch. Concentration rises while drug enters the tank faster than it leaves, then falls when removal becomes faster.

The triazolam example uses **0.25 mg**. The model waits 0.5 h before absorption starts (`ALAG1`), then uses KA = 1.2/h. This specification uses apparent clearance (CL/F) and volume (V/F), with model F1 set to 1. KA, the lag and the size of the variability are teaching assumptions. [Doses and their sources]({{ '/en/dose-sources/' | relative_url }})

## 3. Between-person variability: one curve per person

Three people can take the same 0.25 mg and have different volumes, clearances and absorption rates. mrgsolve draws individual deviations (**ETA**) for CL, V and KA, then keeps them fixed across samples from that person. For example, `CL_I = CL × exp(ETA_CL)`. This gives each person a distinct predicted curve in the lower-left panel.

In the YAML, `iiv.eta.CL: 0.09` is a **variance**. Its standard deviation is √0.09 = 0.30. The runner option `--no-iiv` gives every individual the typical parameter values.

## 4. Residual error: observations around one curve

Hold the individual's predicted curve fixed. **IPRED** is their predicted concentration. **DV** is the simulated observation at a sampling time. The line in the lower-right panel is the same prediction shown for ID 1 in the lower-left panel.

The triazolam example uses a proportional error coefficient of 0.25 and zero additive error. For each observation the model draws a standard normal **EPS**, calculates `DV = IPRED × (1 + 0.25 × EPS)`, and sets a negative DV to zero. With `--no-residual`, DV equals IPRED on observation rows. [mrgsolve model specification](https://mrgsolve.org/user-guide/specification.html)

| ID 1, one hour after dosing, seed 42 | IPRED (ng/mL) | DV (ng/mL) |
| --- | ---: | ---: |
| Oral dose, typical parameters, no residual error | 0.671 | 0.671 |
| Same dose, individual parameters, no residual error | 0.639 | 0.639 |
| Same individual, with residual error | 0.639 | 0.611 |

## Trace the dose into the output

<figure class="pk-flow" aria-label="From one drug specification to the CSV">
  <div class="pk-step pk-wide pk-main"><strong>Drug specification</strong></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step"><strong>Dose input</strong><small>Amount, route and source</small></div>
  <div class="pk-step"><strong>Typical parameters</strong><small>CL, V and oral KA</small></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step"><strong>Dose event</strong><small>Give the specified amount</small></div>
  <div class="pk-step"><strong>Individual parameters</strong><small>Apply ETA to CL, V and KA</small></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step pk-wide pk-main"><strong>mrgsolve</strong><small>Solve the concentration trajectory</small></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step"><strong>IPRED</strong><small>Individual prediction</small></div>
  <div class="pk-step"><strong>DV</strong><small>Apply EPS to IPRED</small></div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-arrow" aria-hidden="true">↓</div>
  <div class="pk-step pk-wide pk-main"><strong>CSV observation row</strong><small>Record IPRED and DV</small></div>
</figure>

To try one drug, run the command below. It enables between-person variability and turns residual error off. Add `--no-iiv` for typical parameters only, or remove `--no-residual` to add residual error.

```sh
Rscript tools/mrgsolve_runner.R --drug triazolam --n-subjects 3 --seed 42 --no-residual --out outputs/triazolam/raw/sim_full.csv
```

The four-stage exercise writes `first-pk.png`, `iv.csv`, `oral.csv`, `iiv.csv` and `eps.csv` to `outputs/first_pk/`. In R, inspect `AMT` on dose rows and `IPRED` and `DV` on observation rows.

```r
x <- read.csv("outputs/first_pk/eps.csv")
subset(x, EVID == 1, c(ID, time, AMT, DOSE_UNIT))
subset(x, EVID == 0 & time == 1, c(ID, CL_I, V_I, KA_I, IPRED, DV))
```

The `.manifest.yml` beside each CSV records the run. Look in `fixture_context.dose_reference` for the source and dosing conditions, `settings.iiv_enabled` and `settings.residual_enabled` for the switches used in that run, and `parameters` for the original drug settings. [mrgsolve runner reference]({{ '/en/mrgsolve-runner/' | relative_url }})
