"""Exact-ID auto selection for the isolated, not-yet-qualified candidate."""
from pathlib import Path
from sensenova_hermes_continuation_v1 import replace_once


def apply_pi(directory):
    directory=Path(directory);file=directory/'profiles.ts';source=file.read_text()
    source=replace_once(source,'"ornith" | "inkling" | "unknown"','"ornith" | "inkling" | "sensenova" | "unknown"')
    source=replace_once(source,'normalized === "inkling" || normalized === "unknown"','normalized === "inkling" || normalized === "sensenova" || normalized === "unknown"')
    source=replace_once(source,'Use gemma, minicpm, ornith, inkling, or unknown.','Use gemma, minicpm, ornith, inkling, sensenova, or unknown.')
    source=replace_once(source,'\tconst identity = `${model?.provider',
        '\tif (model?.id === "sensenova-loop-9b-q8") return "sensenova";\n\tconst identity = `${model?.provider')
    source=replace_once(source,'family === "ornith" || family === "inkling")','family === "ornith" || family === "inkling" || family === "sensenova")')
    source=replace_once(source,': "auto selected the measured Inkling 2 Mini routing capabilities",',
        ': family === "sensenova"\n\t\t\t\t\t\t\t? "auto selected the SenseNova Loop 9B Q8 routing capabilities"\n\t\t\t\t\t\t\t: "auto selected the measured Inkling 2 Mini routing capabilities",')
    file.write_text(source)
    file=directory/'index.ts';source=file.read_text()
    source=replace_once(source,'\tif (profile === "auto" || profile === "safe-routed") installSenseNovaWorkflow(pi, binary);',
        '\tconst senseNovaWorkflow = profile === "safe-routed" || (profile === "auto" &&\n\t\t(!process.env.INCISE_MODEL_FAMILY || process.env.INCISE_MODEL_FAMILY.toLowerCase() === "sensenova"));\n\tif (senseNovaWorkflow) installSenseNovaWorkflow(pi, binary);')
    source=replace_once(source,'registerTool(pi, binary, schema, profile === "auto" || profile === "safe-routed");',
        'registerTool(pi, binary, schema, senseNovaWorkflow);')
    needle='\t\tconst familyOverride = profile === "auto" ? process.env.INCISE_MODEL_FAMILY : undefined;\n'
    source=replace_once(source,needle,needle+'\t\tconst senseNovaModel = (ctx: { model?: { id?: string } }) => senseNovaWorkflow && ctx.model?.id === "sensenova-loop-9b-q8";\n')
    at=source.index('\t\tinstallSafeRoutedProfile(pi, binary, {')
    source=source[:at]+source[at:].replace('ctx.model?.id === "sensenova-loop-9b-q8"','senseNovaModel(ctx)').replace('ctx.model?.id !== "sensenova-loop-9b-q8"','!senseNovaModel(ctx)')
    file.write_text(source)


def apply_hermes(directory):
    file=Path(directory)/'safe_routed.py';source=file.read_text()
    source=replace_once(source,'("gemma", "minicpm", "ornith", "inkling", "unknown")','("gemma", "minicpm", "ornith", "inkling", "sensenova", "unknown")')
    source=replace_once(source,'Use gemma, minicpm, ornith, inkling, or unknown.','Use gemma, minicpm, ornith, inkling, sensenova, or unknown.')
    source=replace_once(source,'    identity = (model or "").lower()','    if model == "sensenova-loop-9b-q8":\n        return "sensenova"\n    identity = (model or "").lower()')
    source=replace_once(source,'            "gemma", "minicpm", "ornith", "inkling",\n','            "gemma", "minicpm", "ornith", "inkling", "sensenova",\n')
    source=replace_once(source,'or (self.requested_profile == "safe-routed" and model == "sensenova-loop-9b-q8")','or self._sense_nova(model)')
    source=replace_once(source,'        return self.requested_profile == "safe-routed" and model == "sensenova-loop-9b-q8"',
        '        return (model == "sensenova-loop-9b-q8" and self.requested_profile in {"auto", "safe-routed"}\n                and (self.requested_profile == "safe-routed" or\n                     os.environ.get("INCISE_MODEL_FAMILY", "").lower() in {"", "sensenova"}))')
    compile(source,str(file),'exec');file.write_text(source)


def pi_test_contract(package):
    file=Path(package)/'test/sensenova-prompt.test.ts';source=file.read_text()
    source=replace_once(source,'{ profile: "auto", model: "sensenova-loop-9b-q8", framing: "standard" }',
        '{ profile: "auto", model: "sensenova-loop-9b-q8", framing: "structured" },\n\t{ profile: "auto", model: "sensenova-loop-9b-q4", framing: "standard" }')
    source=source.replace('scenario.profile === "safe-routed" && scenario.model === "sensenova-loop-9b-q8"',
        'scenario.framing === "structured" && scenario.model === "sensenova-loop-9b-q8"')
    file.write_text(source)


def hermes_test_contract(directory):
    file=Path(directory)/'test_plugin.py';source=file.read_text()
    source=replace_once(source,'"SenseNova auto remains unqualified standard fallback",\n              auto.pre_llm_call(user_message=prompt, **context) is None',
        '"SenseNova exact-ID auto candidate resolves its guarded route",\n              auto.pre_llm_call(user_message=prompt, **context) is not None')
    source=replace_once(source,'        auto = adapter("auto")\n        check("SenseNova exact-ID auto candidate',
        '        shutil.copy2(os.path.join(ROOT, "corpus/lists/nested-mixed.md"), path)\n        auto = adapter("auto")\n        check("SenseNova exact-ID auto candidate')
    source=replace_once(source,'and not auto._uses_discovery_bridge("sensenova-loop-9b-q8")',
        'and auto._uses_discovery_bridge("sensenova-loop-9b-q8")')
    source=replace_once(source,'SenseNova bridge matching excludes other identities and profiles',
        'SenseNova bridge includes exact-ID auto and excludes other identities')
    file.write_text(source)
