# Mellum 2.1 Instruct Q8 developer preview

## Status and scope

**Experimental developer preview, not a qualified beta or release candidate.** Version `0.10.0-preview.2` adds opt-in Mellum support for exact model ID `mellum21-instruct-q8` with `INCISE_PROFILE=safe-routed`. Pi is the primary development target; Hermes remains a preview with unfinished full current-source actual-model qualification. Mellum is not selected by `auto`.

The preceding-source exposed Pi diagnostic passed **24/28** strict workflows, with **two incorrect changed documents** and **three false completion reports**. One pass used a predeclared punctuation-only permission correction. A fourth failure was our guard misreading the plain item Check as a checkbox command. That guard was separately corrected, and one actual post-fix regression passes. This does not refresh the old rate or establish general accuracy. The planned final-source 200-workflow qualification is incomplete.

Known failures include interpreting reopen as adding a new task,changing an unrequested parent heading while missing the requested descendant change, and reporting success after a refused or partially completed operation. Review actual diffs and operation receipts on disposable notes or a version-controlled copy. A clean structural check does not prove the requested content is correct. Keep these limitations when sharing results.

## Local server

Use an OpenAI-compatible endpoint at `http://127.0.0.1:8081/v1` serving exact model ID `mellum21-instruct-q8`. The recorded stock llama.cpp runtime is `b12770-21d37994c`, with context65536, one GPU slot, Q8 K/V cache and flash attention. The checkpoint fingerprint is retained in `bench/results/mellum_checkpoint_before_full_v1_20261204.json`.

The measured recipe uses thinking off, output cap2048, temperature0.6, top-p0.95, top-k20, min-p0, repeat penalty1 and presence penalty0. Pi defaults `parallel_tool_calls` to false when the caller has not chosen a value; Hermes uses the explicit false launch control below. Actual observed backend responses can contain multiple calls despite that flag, and one forced-read choice produced a plain text response. These controls are advisory in the observed runtime; hash guards remain authoritative. A refused or unexecuted operation is incomplete. Incise does not restart the server or silently raise the response or turn caps.

Original Atlas regression uses seeds0/1 and Studio4/5. Current exposed focus76 uses16/17 and remaining-task diagnosis16. Earlier independent cohorts are exposed and cannot qualify as fresh content. A new independent cohort must be sealed after final-source entry success;none is currently qualified. Provider examples use seed0.

## Pi provider and launch

Install the explicit preview with `pi install npm:pi-incise@0.10.0-preview.2`. The package includes the matching platform binary. Merge the provider configuration below into your existing Pi settings, and select `mellum21-instruct-q8` with `INCISE_PROFILE=safe-routed`. Start a fresh conversation after upgrading. Stable npm defaults do not select this preview.

The source launch below isolates the same Incise/read/edit/write composition for reproduction;the installed SDK runs do not establish an interactive CLI accuracy qualification.

Merge the provider entry from [the Pi example](plugins/pi/examples/mellum-models.json) into your existing Pi model configuration, preserving other providers. This exact example has been loaded by the installed Pi SDK and checked at its provider wire without model inference.

```json
{
  "$schema": "https://pi.dev/schemas/models.schema.json",
  "providers": {
    "mellum-local": {
      "baseUrl": "http://127.0.0.1:8081/v1",
      "api": "openai-completions",
      "apiKey": "local",
      "models": [
        {
          "id": "mellum21-instruct-q8",
          "name": "Mellum 2.1 Instruct Q8",
          "reasoning": false,
          "contextWindow": 65536,
          "maxTokens": 2048,
          "samplingParams": {
            "temperature": 0.6,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0.0,
            "repeat_penalty": 1.0,
            "presence_penalty": 0.0,
            "parallel_tool_calls": false,
            "seed": 0
          },
          "compat": {
            "supportsDeveloperRole": false,
            "supportsReasoningEffort": false,
            "maxTokensField": "max_tokens",
            "supportsUsageInStreaming": true
          },
          "input": [
            "text"
          ],
          "cost": {
            "input": 0,
            "output": 0,
            "cacheRead": 0,
            "cacheWrite": 0
          }
        }
      ]
    }
  }
}
```

With the candidate source and CLI already built, launch from the knowledge-base project directory. Replace the absolute source paths with your own checkout paths.

```bash
INCISE_BIN=/absolute/path/to/incise/target/debug/incise \
INCISE_PROFILE=safe-routed \
pi --no-extensions \
  --extension /absolute/path/to/incise/plugins/pi/extension/index.ts \
  --no-skills --no-prompt-templates --exclude-tools bash \
  --provider mellum-local --model mellum21-instruct-q8 --thinking off
```

The installed Pi CLI help confirms that `--tools` applies to extension tools as well as builtins. A `--tools read,edit,write` allowlist can therefore disable Incise. The source launch above loads the Incise extension explicitly and excludes bash. Keep project instructions enabled. Use `/incise-doctor` to inspect the chosen binary and effective profile.

The measured Pi composition uses the installed SDK with Incise and read/edit/write tools. The command above is a source setup recipe, not a new completed interactive CLI accuracy qualification. Additional extensions, tools and model identities need their own evidence.

## Hermes provider and launch

**Preview only.** Install `incise-cli` with `cargo install incise-cli --version 0.10.0-preview.2 --locked`, or use the matching prebuilt CLI archive. Extract the matching Hermes plugin asset from [this prerelease](https://github.com/pdalinis/incise/releases/tag/v0.10.0-preview.2) into your Hermes plugins directory as `incise`, preserving existing configuration. Follow the normal [Hermes installation instructions](plugins/hermes/README.md#installation). Full current-source actual-model qualification remains unfinished.

The JSON example below matches [the Hermes provider example](plugins/hermes/examples/mellum-models.json) and has been loaded and structurally validated by the installed Hermes snapshot. Merge the provider and model settings into your existing configuration, preserving unrelated providers and entries in `plugins.enabled`. JSON is also valid YAML, but replacing an existing config file wholesale can discard other settings. The example disables auxiliary title generation and external login adoption for the isolated recipe.

```json
{
  "model": {
    "default": "mellum21-instruct-q8",
    "provider": "mellum-local",
    "base_url": "http://127.0.0.1:8081/v1",
    "api_key": "local"
  },
  "providers": {
    "mellum-local": {
      "base_url": "http://127.0.0.1:8081/v1",
      "api_key": "local",
      "default_model": "mellum21-instruct-q8",
      "transport": "chat_completions",
      "extra_body": {
        "temperature": 0.6,
        "top_p": 0.95,
        "top_k": 20,
        "min_p": 0.0,
        "repeat_penalty": 1.0,
        "reasoning_effort": "none",
        "max_tokens": 2048,
        "parallel_tool_calls": false,
        "seed": 0
      }
    }
  },
  "plugins": {
    "enabled": [
      "incise"
    ],
    "auto_update_check_hours": 0
  },
  "agent": {
    "context_length": 65536,
    "reasoning_effort": "none"
  },
  "auxiliary": {
    "title_generation": {
      "enabled": false
    }
  },
  "auth": {
    "adopt_external_logins": false
  }
}
```

Install or enable the matching candidate Incise plugin, then run `hermes plugins doctor --ci incise` in the same environment. The measured launch includes these controls in addition to provider settings:

```bash
INCISE_BIN=/absolute/path/to/incise/target/debug/incise \
INCISE_PROFILE=safe-routed \
INCISE_HERMES_MAX_TOKENS=2048 \
INCISE_HERMES_PARALLEL_TOOL_CALLS=false \
hermes chat --provider mellum-local --model mellum21-instruct-q8 \
  --toolsets incise,file,terminal,skills,todo
```

The environment cap and parallel-call control are part of the measured recipe. A provider `extra_body` setting alone does not establish the actual wire values. Configuration parsing and CPU dispatch proofs are retained separately from model accuracy.

## Markdown edits and receipts

Ask for targets by heading path, column values, item text or frontmatter keys. Incise resolves structured addresses through its readers and guards edits with the inspected hash. A stale hash refusal requires fresh inspection; it is not permission to fall back to a raw rewrite.

The candidate typed frontmatter operation distinguishes boolean `true`, string `"true"`, an empty string, YAML null and deletion of the key. Hosts route exact-Mellum assignments to the matching typed operation; legacy default setter semantics remain unchanged.

After a mutation, inspect its actual operation result and final-hash `incise-check` receipt. Status `info` can retain an explicit alignment finding and does not mean clean. The structural checker does not prove that requested content values are correct. Read actual diffs and results when assessing completion; the qualification also compares entire documents and reviews final replies.

Use a safe fix only for automatic findings. Apply an explicit finding's named semantic operation only when that matches the requested edit; report manual findings. Recheck after a repair and stop if there is no progress.

## Evidence and current limits

The current implementation passes 292 Pi tests,five integration checks,type checking and69 scripted ordinary SDK sessions with zero model inference. Those are implementation checks, not model-accuracy results. The exposed diagnostic 24/28 and one post-fix actual regression have separate frozen records in [the development report](bench/MELLUM_20261204.md).

The model qualification gate remains false. This developer preview was explicitly requested for early testing with known failures disclosed;it does not waive the 95% overall / 90% family-and-seed floors,zero incorrect documents and truthful-completion requirements for a future qualified release. Hermes full actual qualification remains unfinished. Older timing results and package checks retain their original source/population scopes.

Historical Pi Studio timing uses62 editing workflows and70 requested mutations:8696 output tokens,11.429 mean child seconds,140.258 output tokens per editing workflow and124.229 per requested mutation. Those source-specific figures are retained in `bench/results/mellum_pi_studio_metrics_v1_20261204.json`; they do not qualify current-source accuracy or speed. An earlier focused10 averages4.272 child seconds and35.6 output tokens per workflow, but it is a small selected population of complete host-bound requests, so it is not a fair comparison with the full Studio cohort.

Historical Hermes v18 has181 provider responses across72 turns, including retries. Its62 editing turns requested70 atomic mutations, averaging44.806 host seconds and95.161 output tokens per editing turn, or84.286 per requested mutation. Weighted server decode speed was35.049 tokens/second. These are earlier-source descriptive figures. Host time includes startup, prompt processing and tools, excludes parent review waits, and is not a controlled comparison between hosts or models. CPU and I/O preparation may overlap current model runs.

Hermes uses normal Incise, file, terminal, skills and todo tools in disposable evaluation projects. Evaluation operating-system confinement is not a universal terminal-write interceptor shipped by the plugin. In this Mellum profile, unmatched or ambiguous raw Markdown replacement locators refuse before host fuzzy fallback. Opaque non-replace patch mode is blocked, including for code; exact code replacement remains available. Pi's recorded composition excludes bash.

A future qualified release requires all final-source 200 actual Pi workflows, at least95% overall and90% per family/seed, every policy and factual review correct, zero incorrect changed documents, correct typed semantic dispatch and actual final-hash checks. An incomplete or stopped cohort cannot qualify. Final matching-version packages, platform CI, accurate documentation and website publication remain required. Full Hermes actual qualification remains unfinished; a preview label must state that limit.
