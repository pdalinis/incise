import assert from "node:assert/strict";
import test from "node:test";

import { isMiniCpm5MoeModel, modelFamily, requestedProfile, selectProfile } from "../extension/profiles.ts";

test("profile names preserve the measured alias and reject typos", () => {
	assert.equal(requestedProfile(undefined), "standard");
	assert.equal(requestedProfile("measured"), "standard");
	assert.equal(requestedProfile("safe-routed"), "safe-routed");
	assert.throws(() => requestedProfile("lfm3-routed"), /Unknown INCISE_PROFILE/);
	assert.throws(() => requestedProfile("gemma"), /Unknown INCISE_PROFILE/);
});

test("model families are inferred from model identity or an explicit override", () => {
	assert.equal(modelFamily({ id: "google/gemma-4-26b" }), "gemma");
	assert.equal(modelFamily({ name: "OpenBMB MiniCPM5-2B" }), "minicpm");
	assert.equal(modelFamily({ id: "ornith-1.5-9b-q8" }), "ornith");
	assert.equal(modelFamily({ name: "ornith-ai/Ornith-1.5-9B" }), "ornith");
	assert.equal(modelFamily({ id: "local" }), "unknown");
	assert.equal(modelFamily({ id: "local" }, "gemma"), "gemma");
	assert.equal(modelFamily({ id: "local" }, "ornith"), "ornith");
	assert.throws(() => modelFamily(undefined, "other"), /Unknown INCISE_MODEL_FAMILY/);
});

test("auto enables only capabilities backed by a passing model-family evaluation", () => {
	assert.equal(selectProfile("auto", { id: "gemma4-direct-q8" }).effective, "safe-routed");
	const ornith = selectProfile("auto", { id: "ornith-1.5-9b-q8" });
	assert.equal(ornith.effective, "safe-routed");
	assert.match(ornith.reason, /measured Ornith/);
	const minicpm = selectProfile("auto", { id: "openbmb/MiniCPM5-2B" });
	assert.equal(minicpm.effective, "safe-routed");
	assert.match(minicpm.reason, /measured MiniCPM/);
	assert.equal(selectProfile("auto", { id: "some-future-model" }).effective, "standard");
	assert.equal(selectProfile("safe-routed", { id: "some-future-model" }).effective, "safe-routed");
	assert.equal(selectProfile("auto", { id: "LiquidAI/LFM3-1.7B" }).effective, "standard");
});

test("Inkling auto selects guarded routing only for the qualified 2 Mini line", () => {
	for (const identity of [
		{ id: "inkling-2-mini-q3" },
		{ name: "Inkling 2 Mini" },
		{ id: "inkling/Inkling-2-Mini-UD-Q3_K_XL.gguf" },
		{ id: "INKLING_2_MINI_Q3" },
	]) {
		assert.equal(modelFamily(identity), "inkling");
		const decision = selectProfile("auto", identity);
		assert.equal(decision.effective, "safe-routed");
		assert.match(decision.reason, /measured Inkling 2 Mini/);
	}
	for (const id of ["inkling-1-mini", "inkling-2", "inkling-2-minimax", "inkling-3-mini"]) {
		assert.equal(modelFamily({ id }), "unknown");
	}
	assert.equal(modelFamily({ id: "local" }, "inkling"), "inkling");
	assert.equal(selectProfile("auto", { id: "local" }, "inkling").effective, "safe-routed");
	assert.equal(selectProfile("safe-routed", { id: "inkling-2-mini-q3" }).effective, "safe-routed");
	assert.equal(selectProfile("standard", { id: "inkling-2-mini-q3" }).effective, "standard");
});

test("MiniCPM5 MoE has explicit identity diagnostics and respects profile overrides", () => {
	for (const id of ["MiniCPM5-15B-A2.5B", "openbmb/MiniCPM5-15B-A2.5B"]) {
		assert.equal(isMiniCpm5MoeModel({ id }), true);
		assert.equal(modelFamily({ id }), "minicpm");
		assert.equal(selectProfile("auto", { id }).effective, "safe-routed");
		assert.match(selectProfile("auto", { id }).reason, /MiniCPM5-15B-A2.5B/);
		assert.equal(selectProfile("standard", { id }).effective, "standard");
		assert.equal(selectProfile("auto", { id }, "unknown").effective, "standard");
	}
	for (const id of ["MiniCPM5-2B", "MiniCPM5-15B-A2.5B-Base", "MiniCPM5-15B-A2.5B-SFT", "MiniCPM5-15B-A2.5B-Midtrain", "MiniCPM5-15B-A2.5B-DSpark", "local"]) {
		assert.equal(isMiniCpm5MoeModel({ id }), false);
	}
	assert.equal(isMiniCpm5MoeModel({ name: "MiniCPM5-15B-A2.5B" }), false);
});
