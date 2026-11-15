// Replay captured pre-parser generations, without model inference or document edits.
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
        nlohmann::ordered_json record = {{"id", test.at("id")}};
        try {
            const auto & payload = test.at("payload");
            common_chat_templates_inputs inputs;
            inputs.messages = common_chat_msgs_parse_oaicompat(common_json::parse(payload.at("messages").dump()));
            inputs.tools = common_chat_tools_parse_oaicompat(common_json::parse(payload.at("tools").dump()));
            inputs.enable_thinking = true;
            inputs.reasoning_format = COMMON_REASONING_FORMAT_DEEPSEEK;
            inputs.parallel_tool_calls = payload.value("parallel_tool_calls", false);
            for (const auto & item : payload.at("chat_template_kwargs").items()) {
                inputs.chat_template_kwargs[item.key()] = item.value().dump();
            }
            const auto params = common_chat_templates_apply(templates.get(), inputs);
            common_chat_parser_params parser(params);
            parser.parser = params.parser;
            const auto parsed = common_chat_parse(common_chat_input(test.at("raw").get<std::string>()), false, parser);
            auto calls = nlohmann::ordered_json::array();
            for (const auto & call : parsed.tool_calls) {
                calls.push_back({{"name", call.name}, {"arguments", nlohmann::json::parse(call.arguments)}});
            }
            record["tool_calls"] = calls;
            record["content"] = parsed.content;
            record["reasoning_content"] = parsed.reasoning_content;
            record["same_calls_as_delivered"] = nlohmann::json::parse(calls.dump()) ==
                                                nlohmann::json::parse(test.at("delivered_calls").dump());
            record["raw_has_tool_marker"] = test.at("raw").get<std::string>().find("<tool_call>") != std::string::npos;
        } catch (const std::exception & error) {
            record["error"] = error.what();
        }
        records.push_back(record);
    }
    std::cout << records.dump() << '\n';
}
