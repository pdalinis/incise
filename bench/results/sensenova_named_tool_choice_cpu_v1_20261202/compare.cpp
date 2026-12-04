#include "parsers/parsers.h"
#include <fstream>
#include <iostream>
#include <stdexcept>

common_chat_params incise_probe_qwen3_coder_patched(const common_chat_template &, const autoparser::generation_params &);

int main(int argc, char ** argv) {
    if (argc != 4) return 2;
    std::ifstream ps(argv[1]), pn(argv[2]);
    json props = json::parse(std::string(std::istreambuf_iterator<char>(ps), {}));
    json plan = json::parse(std::string(std::istreambuf_iterator<char>(pn), {}));
    common_chat_template tmpl(props.at("chat_template").get<std::string>(), props.at("bos_token").get<std::string>(), props.at("eos_token").get<std::string>());
    json rows = json::array();
    for (const auto & mode : {"named-alpha", "named-beta", "auto", "required", "none"}) {
        autoparser::generation_params in;
        in.messages = json::array({{{"role", "user"}, {"content", "Call report_beta with no arguments."}}});
        in.tools = plan.at("tools");
        in.parallel_tool_calls = false;
        in.enable_thinking = false;
        in.reasoning_format = COMMON_REASONING_FORMAT_NONE;
        in.add_generation_prompt = true;
        std::string name(mode);
        in.tool_choice.mode = name == "auto" ? COMMON_CHAT_TOOL_CHOICE_AUTO : name == "none" ? COMMON_CHAT_TOOL_CHOICE_NONE : COMMON_CHAT_TOOL_CHOICE_REQUIRED;
        if (name == "named-alpha") in.tool_choice.allowed = {"report_alpha"};
        if (name == "named-beta") in.tool_choice.allowed = {"report_beta"};
        const auto before = common_chat_params_init_qwen3_coder(tmpl, in);
        const auto after = incise_probe_qwen3_coder_patched(tmpl, in);
        auto has = [](const std::string & g, const char * n) { return g.find(n) != std::string::npos; };
        const bool named = !in.tool_choice.allowed.empty();
        const bool before_a = has(before.grammar, "report_alpha"), before_b = has(before.grammar, "report_beta");
        const bool after_a = has(after.grammar, "report_alpha"), after_b = has(after.grammar, "report_beta");
        bool pass = named ? (before_a && before_b && after_a == (name == "named-alpha") && after_b == (name == "named-beta")) : before.grammar == after.grammar;
        if (name == "none") pass = pass && before.grammar.empty() && after.grammar.empty();
        else pass = pass && !before.grammar.empty() && !after.grammar.empty();
        std::ofstream(std::string(argv[3])+"/"+name+"-before.gbnf") << before.grammar;
        std::ofstream(std::string(argv[3])+"/"+name+"-after.gbnf") << after.grammar;
        rows.push_back({{"mode", name}, {"before_alpha", before_a}, {"before_beta", before_b}, {"after_alpha", after_a}, {"after_beta", after_b}, {"grammar_bytes_identical", before.grammar == after.grammar}, {"pass", pass}});
        if (!pass) { std::cout << rows.dump(2) << '\n'; return 1; }
    }
    std::cout << rows.dump(2) << '\n';
}
