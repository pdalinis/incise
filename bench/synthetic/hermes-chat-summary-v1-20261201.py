# Frozen native Hermes function for portable regression tests.
# Original module hash: 6ed96a61ce837de6771dd3d080b1cf19367db93598b23d69214b22cec567b269
def _chat_summary_attempt(agent, api_messages: list, api_request_id: str):
    # Same kwargs builder as the main loop so the summary keeps the cached prefix (tools,
    # prompt_cache_key, xAI alias, Moonshot sanitization). Do not omit tools or force
    # tool_choice="none" here: SGLang renders the prompt with tools=None in that mode and the KV
    # prefix diverges. (cache_control breakpoint decoration is not re-applied on this path.)
    summary_kwargs = agent._build_api_kwargs(api_messages)
    # The summary now carries ``tools``; on cache-planned routes the main loop scrubbed a deep
    # copy, so ``agent.tools`` may still hold bytes the provider 400s on.
    sanitize_outbound_kwargs(agent, summary_kwargs)

    def _attempt(retry_count: int) -> str:
        summary_client = agent._ensure_primary_openai_client(reason="iteration_limit_summary_retry" if retry_count else "iteration_limit_summary")
        response = _managed_summary_call(
            agent, api_request_id, summary_kwargs,
            lambda request: summary_client.chat.completions.create(**bypass_chat_sdk_request_transform(request, summary_client)),
            retry_count=retry_count)
        return _summary_text(agent, response)
    return _attempt
