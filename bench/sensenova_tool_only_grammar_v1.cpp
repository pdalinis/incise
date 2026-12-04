#include "parsers/parsers.h"
#include "llama-grammar.h"
#include "src/unicode.h"
#include <fstream>
#include <iostream>
#include <stdexcept>

common_chat_params incise_tool_only_qwen3_coder(const common_chat_template &, const autoparser::generation_params &);

static bool accepts(const std::string & grammar, const std::string & text) {
    auto * state = llama_grammar_init_impl(nullptr, grammar.c_str(), "root", false, nullptr, 0, nullptr, 0);
    if (!state) throw std::runtime_error("Cannot initialize native grammar");
    bool valid = true;
    for (auto point : unicode_cpts_from_utf8(text)) {
        llama_grammar_accept(state, point);
        if (llama_grammar_get_stacks(state).empty()) { valid = false; break; }
    }
    bool complete = false;
    if (valid) for (const auto & stack : llama_grammar_get_stacks(state)) complete |= stack.empty();
    llama_grammar_free_impl(state);
    return valid && complete;
}

static std::string read(const char * path) {
    std::ifstream file(path);
    if (!file) throw std::runtime_error("Missing input file");
    return std::string(std::istreambuf_iterator<char>(file), {});
}

int main(int argc, char ** argv) {
    if (argc != 4) return 2;
    try {
        const auto props = json::parse(read(argv[1]));
        const auto plan = json::parse(read(argv[2]));
        common_chat_template tmpl(props.at("chat_template").get<std::string>(), props.at("bos_token").get<std::string>(), props.at("eos_token").get<std::string>());
        autoparser::generation_params seed;
        seed.messages = json::array({{{"role", "user"}, {"content", "Explain the action before calling report_beta."}}});
        seed.tools = plan.at("tools");
        seed.parallel_tool_calls = false;
        seed.enable_thinking = false;
        seed.reasoning_format = COMMON_REASONING_FORMAT_NONE;
        seed.add_generation_prompt = true;
        json checks = json::array();
        auto check = [&](const std::string & name, bool pass) {
            checks.push_back({{"name", name}, {"pass", pass}});
            if (!pass) throw std::runtime_error(name);
        };
        for (const auto & name : {"auto", "required", "none", "named-alpha", "named-beta"}) {
            auto input = seed;
            const std::string mode(name);
            input.tool_choice.mode = mode == "auto" ? COMMON_CHAT_TOOL_CHOICE_AUTO : mode == "none" ? COMMON_CHAT_TOOL_CHOICE_NONE : COMMON_CHAT_TOOL_CHOICE_REQUIRED;
            if (mode == "named-alpha") input.tool_choice.allowed = {"report_alpha"};
            if (mode == "named-beta") input.tool_choice.allowed = {"report_beta"};
            const auto before = common_chat_params_init_qwen3_coder(tmpl, input);
            for (const auto flag : {false, true}) {
                auto candidate = input;
                if (flag) candidate.extra_context["incise_tool_only"] = false;
                const auto after = incise_tool_only_qwen3_coder(tmpl, candidate);
                check(mode + (flag ? "-explicit-false" : "-absent"), before.grammar == after.grammar && before.prompt.str() == after.prompt.str() && before.generation_prompt == after.generation_prompt && before.preserved_tokens == after.preserved_tokens && before.grammar_lazy == after.grammar_lazy && before.format == after.format);
            }
        }
        for (const bool named : {false, true}) {
            auto input = seed;
            input.tools[0]["function"]["parameters"] = json::parse(R"({"type":"object","additionalProperties":false,"properties":{"path":{"type":"string"},"count":{"type":"integer"},"enabled":{"type":"boolean"}},"required":["path","count","enabled"]})");
            input.tool_choice.mode = named ? COMMON_CHAT_TOOL_CHOICE_REQUIRED : COMMON_CHAT_TOOL_CHOICE_AUTO;
            if (named) input.tool_choice.allowed = {"report_alpha"};
            const auto before = common_chat_params_init_qwen3_coder(tmpl, input);
            for (const bool flag : {false, true}) {
                auto candidate = input;
                if (flag) candidate.extra_context["incise_tool_only"] = false;
                const auto after = incise_tool_only_qwen3_coder(tmpl, candidate);
                check(std::string("typed-") + (named ? "named" : "auto") + (flag ? "-false" : "-absent"), before.grammar == after.grammar && before.prompt.str() == after.prompt.str());
            }
        }
        for (const auto & selected : {"report_alpha", "report_beta"}) {
            auto input = seed;
            input.tool_choice.mode = COMMON_CHAT_TOOL_CHOICE_REQUIRED;
            input.tool_choice.allowed = {selected};
            const auto ordinary = common_chat_params_init_qwen3_coder(tmpl, input);
            input.extra_context["incise_tool_only"] = true;
            const auto strict = incise_tool_only_qwen3_coder(tmpl, input);
            auto auto_reasoning = input;
            auto_reasoning.reasoning_format = COMMON_REASONING_FORMAT_AUTO;
            const auto strict_auto_reasoning = incise_tool_only_qwen3_coder(tmpl, auto_reasoning);
            const std::string name(selected);
            const std::string other = name == "report_alpha" ? "report_beta" : "report_alpha";
            const auto call = [](const std::string & function) { return "<tool_call>\n<function=" + function + ">\n</function>\n</tool_call>"; };
            const auto prefix = strict.generation_prompt;
            std::ofstream(std::string(argv[3]) + "/" + name + "-ordinary.gbnf") << ordinary.grammar;
            std::ofstream(std::string(argv[3]) + "/" + name + "-strict.gbnf") << strict.grammar;
            std::ofstream(std::string(argv[3]) + "/" + name + "-generation-prompt.json") << json(prefix).dump();
            check(name + "-prompt-unchanged", ordinary.prompt.str() == strict.prompt.str() && ordinary.generation_prompt == strict.generation_prompt);
            check(name + "-thinking-disabled-format-auto", strict.grammar == strict_auto_reasoning.grammar && strict.prompt.str() == strict_auto_reasoning.prompt.str());
            check(name + "-valid-action", accepts(strict.grammar, prefix + call(name)));
            check(name + "-ordinary-prefix-accepted", accepts(ordinary.grammar, prefix + "I don't have approval and the file is missing.\n\n" + call(name)));
            const std::vector<std::pair<std::string, std::string>> invalid = {
                {"false-prefix", "I don't have approval and the file is missing.\n\n" + call(name)},
                {"benign-prefix", "I will do the edit now.\n" + call(name)},
                {"wrong-function", call(other)}, {"empty", ""}, {"prose-only", "Done."},
                {"thinking", "<think>reasoning</think>" + call(name)},
                {"second-call", call(name) + "\n" + call(name)},
                {"suffix-prose", call(name) + "\nThe file does not exist."},
                {"argument", "<tool_call>\n<function=" + name + ">\n<parameter=path>\nother.md\n</parameter>\n</function>\n</tool_call>"},
                {"truncated", "<tool_call>\n<function=" + name + ">\n"},
            };
            for (const auto & sample : invalid) check(name + "-reject-" + sample.first, !accepts(strict.grammar, prefix + sample.second));
            common_chat_parser_params pp(strict);
            const auto parsed = common_chat_peg_parse(strict.parser, common_chat_input(call(name)), false, pp);
            check(name + "-native-parser-extraction", parsed.content.empty() && parsed.tool_calls.size() == 1 && parsed.tool_calls[0].name == name && json::parse(parsed.tool_calls[0].arguments) == json::object());
            std::ofstream(std::string(argv[3]) + "/" + name + "-ordinary.gbnf") << ordinary.grammar;
            std::ofstream(std::string(argv[3]) + "/" + name + "-strict.gbnf") << strict.grammar;
        }
        auto strict_input = seed;
        strict_input.tool_choice.mode = COMMON_CHAT_TOOL_CHOICE_REQUIRED;
        strict_input.tool_choice.allowed = {"report_alpha"};
        strict_input.extra_context["incise_tool_only"] = true;
        auto refuses = [&](const std::string & label, const autoparser::generation_params & input) {
            bool refused = false;
            try { incise_tool_only_qwen3_coder(tmpl, input); } catch (const std::exception &) { refused = true; }
            check("refuse-" + label, refused);
        };
        auto bad = strict_input; bad.tool_choice.mode = COMMON_CHAT_TOOL_CHOICE_AUTO; refuses("auto", bad);
        bad = strict_input; bad.tool_choice.mode = COMMON_CHAT_TOOL_CHOICE_NONE; refuses("none", bad);
        bad = strict_input; bad.tool_choice.allowed.clear(); refuses("unnamed-required", bad);
        bad = strict_input; bad.tool_choice.allowed = {"report_alpha", "report_beta"}; refuses("multiple-names", bad);
        bad = strict_input; bad.tool_choice.allowed = {"missing"}; refuses("unknown-name", bad);
        bad = strict_input; bad.parallel_tool_calls = true; refuses("parallel", bad);
        bad = strict_input; bad.enable_thinking = true; refuses("thinking", bad);
        bad = strict_input; bad.add_generation_prompt = false; refuses("no-generation-prompt", bad);
        bad = strict_input; bad.json_schema = {{"type", "object"}}; refuses("response-format", bad);
        bad = strict_input; bad.extra_context["incise_tool_only"] = "true"; refuses("string-flag", bad);
        bad = strict_input; bad.extra_context["incise_tool_only"] = 1; refuses("integer-flag", bad);
        bad = strict_input; bad.tools[0]["function"]["parameters"]["properties"]["path"] = {{"type", "string"}}; refuses("argument-schema", bad);
        bad = strict_input; bad.tools[0]["function"]["parameters"].erase("additionalProperties"); refuses("open-schema", bad);
        bad = strict_input; bad.tools[0]["function"]["parameters"]["required"] = {"path"}; refuses("required-argument", bad);
        bad = strict_input; bad.tools.push_back(bad.tools[0]); refuses("duplicate-name", bad);
        bad = strict_input; bad.extra_context["incise_tool_only"] = nullptr; refuses("null-flag", bad);
        bad = strict_input; bad.tools[0]["function"]["parameters"].erase("properties"); refuses("missing-properties", bad);
        bad = strict_input; bad.tools[0]["function"]["parameters"]["additionalProperties"] = true; refuses("additional-properties", bad);
        bad = strict_input; bad.continue_final_message = COMMON_CHAT_CONTINUATION_CONTENT; bad.continue_msg.role = "assistant"; bad.continue_msg.content = "Already started"; refuses("continuation", bad);
        std::cout << json({{"decision", "PASS native grammar and parser checks; no inference"}, {"checks", checks}}).dump(2) << '\n';
    } catch (const std::exception & error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
