// Offline exact-vocabulary grammar sampler checks. No weights, context, logits
// from model evaluation, sampling or server inference is performed.
#include "chat.h"
#include "json.h"
#include "sampling.h"
#include "nlohmann/json.hpp"
#include <algorithm>
#include <cmath>
#include <fstream>
#include <iostream>
#include <memory>
#include <stdexcept>

using json = nlohmann::ordered_json;
static std::string diagnostics;
static void log_capture(ggml_log_level, const char * text, void *) { diagnostics += text; }

static std::vector<llama_token> tokenize(const llama_vocab * vocab, const std::string & text) {
    int size = llama_tokenize(vocab, text.data(), text.size(), nullptr, 0, false, true);
    if (size > 0) throw std::runtime_error("unexpected token sizing result");
    std::vector<llama_token> tokens(-size);
    size = llama_tokenize(vocab, text.data(), text.size(), tokens.data(), tokens.size(), false, true);
    if (size < 0) throw std::runtime_error("tokenization failed");
    tokens.resize(size);
    return tokens;
}
static std::string piece(const llama_vocab * vocab, llama_token token) {
    std::string result(256, '\0');
    int n = llama_token_to_piece(vocab, token, result.data(), result.size(), 0, true);
    if (n < 0) { result.resize(-n); n = llama_token_to_piece(vocab, token, result.data(), result.size(), 0, true); }
    if (n < 0) throw std::runtime_error("token piece failed");
    result.resize(n); return result;
}
static bool allowed(llama_sampler * sampler, llama_token token) {
    llama_token_data data = { token, 0.0f, 1.0f };
    llama_token_data_array array = { &data, 1, -1, false };
    llama_sampler_apply(sampler, &array);
    return std::isfinite(data.logit);
}

int main(int argc, char ** argv) {
    if (argc != 4) return 2;
    try {
        llama_log_set(log_capture, nullptr);
        std::ifstream input(argv[1]); json config; input >> config;
        auto mp = llama_model_default_params(); mp.vocab_only = true; mp.n_gpu_layers = 0;
        std::unique_ptr<llama_model, decltype(&llama_model_free)> model(llama_model_load_from_file(argv[2], mp), llama_model_free);
        if (!model) throw std::runtime_error("vocabulary-only model load failed");
        const auto * vocab = llama_model_get_vocab(model.get());
        std::vector<llama_token> eog_tokens;
        for (llama_token t = 0; t < llama_vocab_n_tokens(vocab); ++t) if (llama_vocab_is_eog(vocab, t)) eog_tokens.push_back(t);
        if (eog_tokens.empty()) throw std::runtime_error("no end-of-generation tokens found");
        auto templates = common_chat_templates_init(nullptr, config.at("chat_template"), config.at("bos_token"), config.at("eos_token"));
        json rows = json::array();
        for (const auto & test : config.at("cases")) {
            const auto & payload = test.at("payload");
            common_chat_templates_inputs inputs;
            inputs.messages = common_chat_msgs_parse_oaicompat(common_json::parse(payload.at("messages").dump()));
            inputs.tools = common_chat_tools_parse_oaicompat(common_json::parse(payload.at("tools").dump()));
            inputs.enable_thinking = true; inputs.reasoning_format = COMMON_REASONING_FORMAT_DEEPSEEK;
            inputs.parallel_tool_calls = payload.at("parallel_tool_calls");
            for (const auto & item : payload.at("chat_template_kwargs").items()) inputs.chat_template_kwargs[item.key()] = item.value().dump();
            const auto params = common_chat_templates_apply(templates.get(), inputs);
            common_params_sampling sampling; sampling.grammar_lazy = params.grammar_lazy;
            common_sampling_add_preserved_tokens(sampling, vocab, params.preserved_tokens);
            common_sampling_add_grammar_triggers(sampling, vocab, params.grammar_triggers);
            std::vector<std::string> patterns;
            std::vector<llama_token> trigger_tokens;
            json triggers = json::array();
            for (const auto & trigger : sampling.grammar_triggers) {
                triggers.push_back({{"type", trigger.type}, {"value", trigger.value}, {"token", trigger.token}});
                switch (trigger.type) {
                    case COMMON_GRAMMAR_TRIGGER_TYPE_TOKEN: trigger_tokens.push_back(trigger.token); break;
                    case COMMON_GRAMMAR_TRIGGER_TYPE_PATTERN: patterns.push_back(trigger.value); break;
                    case COMMON_GRAMMAR_TRIGGER_TYPE_PATTERN_FULL: {
                        auto p = trigger.value;
                        patterns.push_back(p.empty() ? "^$" : (p.front() == '^' ? "" : "^") + p + (p.back() == '$' ? "" : "$")); break;
                    }
                    default: throw std::runtime_error("unexpected multi-token WORD trigger; qualification not implemented");
                }
            }
            std::vector<const char *> pattern_ptrs; for (const auto & p : patterns) pattern_ptrs.push_back(p.c_str());
            for (const auto & raw : test.at("raw_cases")) {
                for (const std::string prefix : { "", "Planning text before the tool.\n", "\n" }) {
                    auto text = prefix + raw.at("raw").get<std::string>();
                    std::unique_ptr<llama_sampler, decltype(&llama_sampler_free)> sampler(
                        params.grammar_lazy ? llama_sampler_init_grammar_lazy_patterns(vocab, params.grammar.c_str(), "root", pattern_ptrs.data(), pattern_ptrs.size(), trigger_tokens.data(), trigger_tokens.size())
                                            : llama_sampler_init_grammar(vocab, params.grammar.c_str(), "root"), llama_sampler_free);
                    if (!sampler) throw std::runtime_error("grammar sampler initialization failed");
                    auto tokens = tokenize(vocab, text);
                    std::string roundtrip; for (auto t : tokens) roundtrip += piece(vocab, t);
                    if (roundtrip != text) throw std::runtime_error("raw spelling did not roundtrip exact vocabulary");
                    size_t accepted = 0, consumed_bytes = 0, early_eog_checks = 0, early_eog_unmasked = 0;
                    bool activated = false;
                    // These are fixed canonical spellings, not an authority
                    // parser. Check all EOG IDs before the outer closing tag.
                    auto closing_tag = text.rfind("</tool_call>");
                    size_t complete_at = closing_tag == std::string::npos ? text.size() + 1 : closing_tag + std::string("</tool_call>").size();
                    for (auto token : tokens) {
                        if (activated && consumed_bytes < complete_at) for (auto eog : eog_tokens) {
                            ++early_eog_checks;
                            if (allowed(sampler.get(), eog)) ++early_eog_unmasked;
                        }
                        if (!allowed(sampler.get(), token)) break;
                        llama_sampler_accept(sampler.get(), token); ++accepted;
                        consumed_bytes += piece(vocab, token).size();
                        if (std::find(trigger_tokens.begin(), trigger_tokens.end(), token) != trigger_tokens.end()) activated = true;
                    }
                    const bool all = accepted == tokens.size();
                    const bool eos_allowed = all && allowed(sampler.get(), llama_vocab_eos(vocab));
                    rows.push_back({{"case", test.at("id")}, {"raw", raw.at("id")}, {"prefix", prefix}, {"tokens", tokens.size()}, {"accepted", accepted},
                                    {"all_tokens_allowed", all}, {"eos_allowed", eos_allowed}, {"grammar_lazy", params.grammar_lazy}, {"triggers", triggers}, {"trigger_token_seen", activated}, {"early_eog_checks", early_eog_checks}, {"early_eog_unmasked", early_eog_unmasked}});
                }
            }
        }
        std::ofstream(argv[3], std::ios::binary).write(diagnostics.data(), diagnostics.size());
        std::cout << json({{"vocab_only", true}, {"model_evaluations", 0}, {"vocab_tokens", llama_vocab_n_tokens(vocab)}, {"eog_tokens", eog_tokens}, {"rows", rows}, {"diagnostic_bytes", diagnostics.size()}}).dump() << '\n';
    } catch (const std::exception & error) {
        std::cerr << error.what() << '\n'; return 3;
    }
}
