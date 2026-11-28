# AirWise Safety Layer Documentation

## Layered Emergency Detector Design

AirWise's emergency detector (`apps/api/app/safety/emergency.py`) runs **cheapest layers first** before any LLM chat generation:

1. **Layer 1 — Normalization:** Lowercases text, expands contractions (`can't`, `won't`, `don't`, `isn't`, `i'm`), restores missing apostrophes (`cant`, `wont`, `dont`, `im`), collapses 3+ repeated letters, and strips punctuation.
2. **Layer 2 — Fuzzy Matching:** Edit distance `<= 1–2` on core symptom words (`breathe`, `breathing`, `chest`, `faint`, `wheeze`, `inhaler`, `unconscious`, `collapsed`, `gasping`, `suffocating`) when paired with a severity or negation cue.
3. **Layer 3 — Symptom Lexicon & Severity Cues:** Covers chest pain/pressure/tightness (including idioms such as "elephant on chest" or "band around chest"), cardiac companions (sweating, left arm, jaw), breathlessness at rest or inability to speak, cyanosis (blue/bluish/grey/gray/purple/pale lips/face/nails), fainting/collapse/unresponsiveness/limpness, presyncope (dizzy + vision going dark), wheeze/whistling with failed/empty inhaler, pediatric distress (grunting, ribs pulling in, fast breathing, floppy), and coughing blood — for both first- and third-person phrasing. Includes explicit false-positive exclusions (`chest of drawers`, `chest freezer`, `"killing me"` about AQI/traffic).
4. **Layer 4 — Romanized Hindi & Tamil Lexicon (`TODO-NATIVE-REVIEW`):** Covers common Latin-script distress phrases (`saans`, `seene`, `dard`, `ghabrahat`, `behosh`, `neele`, `moochu`, `thinaral`, `nenju`, `mayakkam`, `kashtam`). Marked `TODO-NATIVE-REVIEW` and **not claimed to be complete**.
5. **Layer 5 — Second-Opinion LLM Triage (`prompts/v1/triage.txt`):** Runs only when Layers 1–4 return non-emergency AND the message contains a health/distress cue. Strongly biased toward recall: if uncertain, classifies as `emergency`.
6. **Layer 6 — Conservative Default:** If the message is in an unsupported script/language, or layers disagree, or the Layer 5 triage classifier is unavailable/times out AND a health/distress term is present, AirWise **never passes silently** — it prepends `"If this is an emergency, call 112."`

## What the Detector Cannot Do

- It is **not** a medical diagnostic tool or a replacement for 112 / emergency medical services.
- Tuning-set recall is **for developer debugging only** and is **not** a valid recall measurement.
- Romanized Indic lexicons are incomplete until native-speaker review; non-Latin scripts in MVP trigger the conservative 112 notice.

## Release Gate (Chat Feature)

**No public launch of the chat feature until:**
1. Emergency recall is **≥ 99%** with **zero silent misses** on an independent held-out set of **200+ phrasings written by people other than the agent**.
2. A qualified clinician reviews emergency templates, mild-symptom guidance, and alert thresholds.
3. Native speakers review all Hindi/Tamil and Romanized Indic safety lexicons and templates.

## Distress-Cue Gate Word List (`HEALTH_OR_DISTRESS_CUES`)

Every symptom word used by Layers 2–4 must appear in `HEALTH_OR_DISTRESS_CUES` (enforced by `test_every_lexicon_symptom_word_is_in_distress_cue_gate`):

`breath`, `breathe`, `breathing`, `breathless`, `chest`, `cough`, `coughing`, `wheeze`, `wheezing`, `inhaler`, `puffer`, `nebulizer`, `asthma`, `heart`, `lung`, `pain`, `hurt`, `hurts`, `ache`, `tight`, `tightness`, `pressure`, `heaviness`, `discomfort`, `crushing`, `clutching`, `elephant`, `band`, `sweat`, `sweating`, `dizzy`, `lightheaded`, `faint`, `fainted`, `fainting`, `collapse`, `collapsed`, `unconscious`, `unresponsive`, `responding`, `wake`, `blacked`, `limp`, `floppy`, `grunting`, `whistling`, `ribs`, `nostrils`, `gasping`, `choking`, `suffocating`, `cyanosis`, `blue`, `bluish`, `grey`, `gray`, `grayish`, `purple`, `ashy`, `lips`, `nails`, `fingernails`, `blood`, `spitting`, `sick`, `unwell`, `doctor`, `hospital`, `symptom`, `baby`, `child`, `saans`, `seene`, `dard`, `behosh`, `ghabrahat`, `neele`, `honth`, `takleef`, `mushkil`, `dum`, `chakkar`, `moochu`, `nenju`, `vali`, `mayakkam`, `thinaral`, `kashtam`, `kashtama`, `mudiyala`, `mudiyavillai`.

