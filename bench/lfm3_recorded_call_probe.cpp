// CPU-only reconstruction, not replay of unavailable pre-parser model tokens.
#include "chat.h"
#include "json.h"
#include "nlohmann/json.hpp"
#include <fstream>
#include <iostream>

int main(int argc, char ** argv) {
    if (argc != 2) return 2;
    nlohmann::ordered_json config;
    std::ifstream input(argv[1]);
    input >> config;
    auto templates = common_chat_templates_init(nullptr, config.at("chat_template"),
                                                config.at("bos_token"), config.at("eos_token"));
    auto records = nlohmann::ordered_json::array();
    for (const auto & test : config.at("cases")) {
        for (const bool required_first : {false, true}) {
            nlohmann::ordered_json record = {{"id", test.at("id")}, {"required_first", required_first}};
            try {
                common_chat_templates_inputs inputs;
                common_chat_msg user;
                user.role = "user";
                user.content = "Reconstruct the recorded call.";
                inputs.messages.push_back(user);
                inputs.enable_thinking = true;
                inputs.reasoning_format = COMMON_REASONING_FORMAT_DEEPSEEK;
                inputs.chat_template_kwargs["enable_thinking"] = "true";
                inputs.chat_template_kwargs["preserve_thinking"] = "true";
                auto args = test.at("arguments");
                const std::string name = test.at("name");
                for (const auto & tool : test.at("tools")) {
                    const auto & schema = tool.at("function");
                    inputs.tools.push_back({schema.at("name"), schema.at("description"), schema.at("parameters").dump()});
                    if (required_first && schema.at("name") == name) {
                        auto reordered = nlohmann::ordered_json::object();
                        for (const auto & key : schema.at("parameters").value("required", nlohmann::ordered_json::array())) {
                            const auto k = key.get<std::string>();
                            if (args.contains(k)) reordered[k] = args.at(k);
                        }
                        for (const auto & item : args.items()) if (!reordered.contains(item.key())) reordered[item.key()] = item.value();
                        args = std::move(reordered);
                    }
                }
                auto params = common_chat_templates_apply(templates.get(), inputs);
                common_chat_msg assistant;
                assistant.role = "assistant";
                assistant.reasoning_content = "probe";
                assistant.tool_calls.push_back({name, args.dump(), "probe-call"});
                auto rendered_inputs = inputs;
                rendered_inputs.messages.push_back(assistant);
                rendered_inputs.add_generation_prompt = false;
                const auto rendered = common_chat_templates_apply(templates.get(), rendered_inputs).prompt.str();
                const auto start = rendered.rfind("<tool_call>");
                const auto end = rendered.find("</tool_call>", start);
                if (start == std::string::npos || end == std::string::npos) throw std::runtime_error("missing serialized call");
                const auto xml = rendered.substr(start, end + 12 - start);
                common_chat_parser_params parser(params);
                parser.parser = params.parser;
                const auto parsed = common_chat_parse(common_chat_input("probe\n</think>\n" + xml), false, parser);
                record["serialized_call"] = xml;
                record["parsed_call_count"] = parsed.tool_calls.size();
                record["pass"] = false;
                if (parsed.tool_calls.size() == 1) {
                    const auto actual = nlohmann::json::parse(parsed.tool_calls[0].arguments);
                    record["actual_arguments"] = actual;
                    record["pass"] = parsed.tool_calls[0].name == name && actual == nlohmann::json::parse(args.dump());
                }
            } catch (const std::exception & error) {
                record["pass"] = false;
                record["error"] = error.what();
            }
            records.push_back(record);
        }
    }
    std::cout << records.dump() << '\n';
}
