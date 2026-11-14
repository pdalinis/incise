// CPU-only template -> parser round trips against the pinned llama.cpp common library.
#include "chat.h"
#include "json.h"
#include "nlohmann/json.hpp"

#include <fstream>
#include <iostream>
#include <stdexcept>

int main(int argc, char ** argv) {
    if (argc != 2) return 2;
    nlohmann::ordered_json config;
    std::ifstream input(argv[1]);
    input >> config;
    auto templates = common_chat_templates_init(nullptr, config.at("chat_template"),
                                                config.at("bos_token"), config.at("eos_token"));
    nlohmann::ordered_json records = nlohmann::ordered_json::array();
    for (const auto & mode : {"typed", "standard", "safe-small"}) {
        for (const auto & test : config.at("cases")) {
            nlohmann::ordered_json record = {{"mode", mode}, {"case", test.at("name")},
                                             {"expected_value", test.at("value")}};
            try {
                nlohmann::ordered_json schema;
                nlohmann::ordered_json args;
                if (std::string(mode) == "typed") {
                    schema = {{"name", "probe"}, {"description", "Return one typed value."},
                        {"parameters", {{"type", "object"}, {"properties", {{"value", test.at("schema")}}},
                                        {"required", {"value"}}}}};
                    args = {{"value", test.at("value")}};
                } else {
                    schema = config.at("schemas").at(mode);
                    args = {{"path", "probe.md"}, {"key", "title"}, {"value", test.at("value")}};
                    if (std::string(mode) == "standard") args["action"] = "set";
                }
                if (config.value("required_first", false)) {
                    auto reordered = nlohmann::ordered_json::object();
                    for (const auto & key : schema.at("parameters").at("required")) {
                        const auto name = key.get<std::string>();
                        if (args.contains(name)) reordered[name] = args.at(name);
                    }
                    for (const auto & item : args.items()) {
                        if (!reordered.contains(item.key())) reordered[item.key()] = item.value();
                    }
                    args = std::move(reordered);
                }
                const std::string name = schema.at("name");
                common_chat_templates_inputs inputs;
                common_chat_msg user;
                user.role = "user";
                user.content = "Call the provided tool with the requested value.";
                inputs.messages.push_back(user);
                inputs.tools.push_back({name, schema.at("description"), schema.at("parameters").dump()});
                inputs.enable_thinking = true;
                inputs.reasoning_format = COMMON_REASONING_FORMAT_DEEPSEEK;
                inputs.chat_template_kwargs["enable_thinking"] = "true";
                inputs.chat_template_kwargs["preserve_thinking"] = "true";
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
                if (start == std::string::npos || end == std::string::npos) {
                    throw std::runtime_error("template did not serialize the canonical tool call");
                }
                const auto xml = rendered.substr(start, end + std::string("</tool_call>").size() - start);
                record["serialized_call"] = xml;
                record["generation_prompt"] = params.generation_prompt;
                common_chat_parser_params parser(params);
                parser.parser = params.parser;
                const auto raw = (params.generation_prompt.find("<think>") != std::string::npos
                                    ? "probe\n</think>\n" : "") + xml;
                const auto parsed = common_chat_parse(common_chat_input(raw), false, parser);
                record["parsed_call_count"] = parsed.tool_calls.size();
                bool matched = parsed.tool_calls.size() == 1;
                if (matched) {
                    const auto actual = nlohmann::ordered_json::parse(parsed.tool_calls[0].arguments);
                    record["parsed_arguments"] = actual;
                    record["expected_type"] = test.at("value").type_name();
                    record["actual_type"] = actual.contains("value") ? actual.at("value").type_name() : "missing";
                    // Object member order is not part of function-argument semantics.
                    matched = parsed.tool_calls[0].name == name &&
                              nlohmann::json::parse(actual.dump()) == nlohmann::json::parse(args.dump()) &&
                              actual.at("value").type() == test.at("value").type();
                }
                common_chat_msg tool_result;
                tool_result.role = "tool";
                tool_result.tool_name = name;
                tool_result.tool_call_id = "probe-call";
                tool_result.content = "probe-ok";
                rendered_inputs.messages.push_back(tool_result);
                rendered_inputs.add_generation_prompt = true;
                const auto replay = common_chat_templates_apply(templates.get(), rendered_inputs).prompt.str();
                record["tool_result_replay"] = replay.find("probe-ok") != std::string::npos;
                record["pass"] = matched && record["tool_result_replay"].get<bool>();
            } catch (const std::exception & error) {
                record["pass"] = false;
                record["error"] = error.what();
            }
            records.push_back(record);
        }
    }
    std::cout << records.dump(2) << '\n';
    return 0;
}
