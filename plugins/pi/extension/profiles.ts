export type RequestedProfile =
	| "standard"
	| "safe-routed"
	| "auto"
	| "safe-small"
	| "minicpm-list"
	| "plan"
	| "consensus";

export type EffectiveProfile = Exclude<RequestedProfile, "auto">;
export type ModelFamily = "gemma" | "minicpm" | "ornith" | "inkling" | "sensenova" | "mellum" | "unknown";

export interface ModelIdentity {
	id?: string;
	name?: string;
	provider?: string;
}

export interface ProfileDecision {
	requested: RequestedProfile;
	effective: EffectiveProfile;
	family: ModelFamily;
	model: string;
	reason: string;
}

export function isMiniCpm5MoeModel(model: ModelIdentity | undefined): boolean {
	return ["minicpm5-15b-a2.5b", "openbmb/minicpm5-15b-a2.5b"].includes(
		(model?.id ?? "").toLowerCase(),
	);
}

export function requestedProfile(value: string | undefined): RequestedProfile {
	if (value === undefined || value === "" || value === "measured") return "standard";
	if (["standard", "safe-routed", "auto", "safe-small", "minicpm-list", "plan", "consensus"].includes(value)) {
		return value as RequestedProfile;
	}
	throw new Error(
		`Unknown INCISE_PROFILE ${JSON.stringify(value)}. ` +
		"Use standard, safe-routed, auto, safe-small, minicpm-list, plan, or consensus.",
	);
}

export function modelFamily(
	model: ModelIdentity | undefined,
	override?: string,
): ModelFamily {
	if (override !== undefined && override !== "") {
		const normalized = override.toLowerCase();
		if (normalized === "gemma" || normalized === "minicpm" || normalized === "ornith" || normalized === "inkling" || normalized === "sensenova" || normalized === "mellum" || normalized === "unknown") {
			return normalized;
		}
		throw new Error(
			`Unknown INCISE_MODEL_FAMILY ${JSON.stringify(override)}. Use gemma, minicpm, ornith, inkling, sensenova, mellum, or unknown.`,
		);
	}
	if (model?.id === "sensenova-loop-9b-q8") return "sensenova";
	if (model?.id === "mellum21-instruct-q8") return "mellum";
	const identity = `${model?.provider ?? ""} ${model?.id ?? ""} ${model?.name ?? ""}`.toLowerCase();
	if (/mini[-_ ]?cpm/.test(identity)) return "minicpm";
	if (/gemma/.test(identity)) return "gemma";
	if (/ornith/.test(identity)) return "ornith";
	if (/\binkling[-_ ]2[-_ ]mini(?:\b|[_-])/.test(identity)) return "inkling";
	return "unknown";
}

function modelLabel(model: ModelIdentity | undefined): string {
	if (!model) return "unavailable";
	return model.id || model.name || model.provider || "unknown";
}

export function selectProfile(
	requested: RequestedProfile,
	model: ModelIdentity | undefined,
	familyOverride?: string,
): ProfileDecision {
	const family = modelFamily(model, familyOverride);
	const label = modelLabel(model);
	if (requested !== "auto") {
		return {
			requested,
			effective: requested,
			family,
			model: label,
			reason: `explicit INCISE_PROFILE=${requested}`,
		};
	}
	if (family === "gemma" || family === "minicpm" || family === "ornith" || family === "inkling" || family === "sensenova") {
		return {
			requested,
			effective: "safe-routed",
			family,
			model: label,
			reason: family === "gemma"
				? "auto selected the measured Gemma routing capabilities"
				: family === "minicpm"
					? isMiniCpm5MoeModel(model)
						? "auto selected MiniCPM5-15B-A2.5B routing capabilities"
						: "auto selected the measured MiniCPM routing capabilities"
					: family === "ornith"
						? "auto selected the measured Ornith routing capabilities"
						: family === "sensenova"
							? "auto selected the SenseNova Loop 9B Q8 routing capabilities"
							: "auto selected the measured Inkling 2 Mini routing capabilities",
		};
	}
	return {
		requested,
		effective: "standard",
		family,
		model: label,
		reason: family === "mellum"
			? "Mellum 2.1 Instruct Q8 is still being qualified; select safe-routed explicitly to evaluate it"
			: "auto kept the model-agnostic standard profile for an unknown model family",
	};
}
