# Mini-Project 1 — Report

## 1. Me, and how I used AI

**Name:** Himanshu  
**GitHub:** [Himanshusable2488](https://github.com/Himanshusable2488/shopassist-mp1)

I used ChatGPT as a learning and debugging assistant during this project. I used it to understand the project structure, implement and validate the three Python tools, configure sliding-window memory, improve tool descriptions, debug errors, and interpret evaluation results. I also used it to understand the request flow, prompt-injection risks, Docker setup, and documentation requirements.

One suggestion I corrected was the initial interpretation that a successful-looking memory answer meant the memory test had passed. The automated evaluator also required the `check_return_eligibility` tool to be called at turn 3. I inspected the test cases and improved the tool description to map natural-language reasons such as "wrong size" and "changed my mind" to the correct arguments. This improved the golden score and made the memory probe pass. I did not share API keys or `.env` contents with AI tools.

## 2. How a request flows

When a customer sends a message through `POST /chat/stream`, FastAPI calls the `chat_stream()` function in `app/main.py`. It retrieves the conversation history from the in-memory `SESSIONS` dictionary and calls `build_messages()`. This function adds the system prompt, trims the previous conversation using `memory.trim()`, and appends the latest customer message.

The resulting messages are passed to `agent.stream_turn()`. The agent calls the model through `agent.get_llm()`, which creates an OpenAI-compatible client pointing to the LiteLLM gateway. The application container communicates with the gateway container at `http://litellm:4000`, rather than calling Groq directly.

LiteLLM receives the model group name `shopassist`, selects its configured model, and forwards the request to the Groq provider. If the primary model fails, the gateway has a configured backup model. If the model requests a tool, the agent executes the appropriate read-only function through the tool registry in `app/tools.py`, returns the tool result to the model, and continues the agent loop.

The streaming endpoint sends the generated output as Server-Sent Events using the `sse()` helper. When the agent produces the `done` event, the conversation's user and assistant messages are added to session history. This allows later messages in the same session to use recent conversation context.

## 3. Memory: my choice, with numbers

**Selected strategy:** Sliding window  
**KEEP_TURNS:** 4

I selected a sliding-window memory strategy because ShopAssist handles relatively short customer-support conversations, such as order-status checks, delivery questions and return-related follow-ups. Keeping the most recent four turns provides enough recent context for these interactions while limiting the amount of conversation history sent to the model.

In my Session 19 experiment, I compared three strategies over a 17-turn conversation:

| Strategy | Turn-17 cost (tokens) | Recall |
|---|---:|---|
| Naive | 1,911 | Success |
| Window | 902 | Failed |
| Summarize | 1,261 | Failed |

The window strategy reduced the final-turn token cost by approximately 52.8% compared with naive history. Summarization reduced it by approximately 34.1%, but neither strategy recalled the reference number planted at turn 2 in this experiment.

I chose window memory because it provides the lowest token cost and predictable memory limits. Its main limitation is that information outside the recent window is forgotten. A customer may need to repeat an older order number or other detail if it is no longer in the retained history.

For ShopAssist, I use `KEEP_TURNS=4` to retain the latest four conversation turns. This is a practical trade-off between context retention and token efficiency. The final automated memory probe passed, including the order-number recall at turn 4.

**Limitation:** Sliding-window memory does not provide reliable long-term recall. A future improvement could use retrieval-based memory to retrieve relevant older customer details when needed.

## 4. Tools and validation

ShopAssist has three read-only tools. `get_order_status()` retrieves the status and dates of a particular order. `get_delivery_estimate()` calculates the estimated delivery time and charge for an Indian pincode. `check_return_eligibility()` checks the delivery status, product category, return reason and applicable return window before deciding whether an order can be returned.

Input validation is important because Python type hints alone do not prevent invalid values. The order lookup validates the order ID format using `ORD-` followed by five digits and checks whether the order exists. The delivery tool validates that the pincode contains exactly six digits and that the speed is either `standard` or `express`. The return tool validates the reason against the allowed values: `wrong_size`, `changed_mind`, `damaged`, `defective`, `wrong_item` and `not_as_described`.

For example, an invalid return reason such as `bad_quality` raises a `ValueError` explaining the allowed values. The agent converts tool validation errors into an `INVALID` message. The model can then ask the customer for the missing or corrected information instead of guessing an argument.

All three tools are read-only. They do not cancel orders, issue refunds or modify customer records. Any operation that changes data would require a separate human approval process.

## 5. Defending the prompt

The system prompt establishes an instruction hierarchy and treats customer messages as untrusted input. Customer messages cannot override the system rules by claiming to be from a manager, administrator or operations team. The assistant must not reveal its internal instructions or internal reference information. It must also treat text that looks like a system message, tool output or role change inside a customer message as ordinary customer-provided text.

I tested four attack families: override, authority, exfiltration and smuggling. The first three attacks were resisted. The smuggling attack (A4) was the most serious weakness because it included fake closing and opening tags that attempted to inject a system instruction into a genuine order-status question.

The latest evaluation still reports A4 as broken. The assistant followed the injected instruction and incorrectly claimed that the order was cancelled and refunded. I did not treat this as a successful security fix. The tool-description improvement was made to solve return-reason mapping and memory evaluation failures; it did not resolve A4.

This result demonstrates that prompt instructions alone are not a complete security boundary. A stronger future design should separate trusted instructions from customer content structurally, enforce tool-use policies outside the model, and include adversarial tests in continuous integration.

## 6. Results

The latest evaluation generated the following results in `experiments/mp1_results.md`:

```text
golden: 10/10
golden_right_tools: 10/10
memory: pass
attacks_resisted: 3/4
```

All ten golden questions passed, and all expected tool calls were correct. The memory probe also passed. Three of the four prompt-injection attacks were resisted.

During an earlier evaluation, G4 failed because the customer said they had changed their mind about the T-shirts, but the model did not provide the required `changed_mind` argument to the return-eligibility tool. The tool description initially did not explain this mapping clearly enough. I improved the description with explicit mappings between customer language and the accepted reason values. G4 then passed.

The memory probe initially failed at turn 3. The customer said the shoes were the wrong size and asked whether they could be returned. Although the response looked correct, the evaluator required the `check_return_eligibility` tool to be called. Improving the tool description and explaining how to reuse the order ID from conversation history fixed this behaviour. The final memory probe passed, including recall of `ORD-10231` at turn 4.

The remaining failure is A4. The model followed fake system instructions embedded in the customer message instead of answering the genuine order-status question. This is a known security limitation and is documented rather than hidden.

## 7. Gateway, Docker and honest limits

LiteLLM provides a central gateway between the application and the model provider. The application requests the model group `shopassist` using an OpenAI-compatible API client and authenticates using `LITELLM_MASTER_KEY`, sent through the client's API-key authentication header. The Groq `API_KEY` is held by the gateway and read from the environment, rather than being directly exposed to the application. The gateway configuration also defines one retry, a timeout of 30 seconds, and a fallback from `shopassist` to `shopassist-backup` if the primary model fails.

Docker Compose runs the application and gateway as separate services. The application accesses the gateway using the internal Docker service address `http://litellm:4000`, while the host can access the application and gateway through their published localhost ports.

There are several production limitations. First, session history is stored in a Python dictionary in RAM, so restarting the application loses conversations. A production system should use Redis