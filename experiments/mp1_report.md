# Mini-Project 1 — report

Write every section in your own words. Each section needs at least a few real sentences: replace every line that
starts with `TODO`. The checker reads this file, and at the demo you explain any section the instructor picks.

## 1. Me, and how I used AI
TODO: your name and GitHub username. Then an honest AI-use log: which tool (ChatGPT, Copilot, Claude...), for which
task, and ONE suggestion you rejected or corrected, and why. Using AI is allowed; not understanding your own code
is not. (Never paste your .env or a key into any AI tool.)

## 2. How a request flows
TODO: follow ONE message, e.g. "Can I return the shoes in ORD-10231?", from `POST /chat/stream` to the last SSE
event. Name the functions it passes through, where memory, the system prompt and the tools come in, and the hop
through the gateway (which container calls which, on which URL).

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

For ShopAssist, I use `KEEP_TURNS=4` to retain the latest four conversation turns. This is a practical trade-off between context retention and token efficiency. The memory probe is used to verify that the order number remains available in the short conversation being tested.

**Limitation:** Sliding-window memory does not provide reliable long-term recall. A future improvement could use retrieval-based memory to retrieve relevant older customer details when needed.

## 4. Tools and validation
TODO: your three tools and what you validate (order id format, pincode, speed, reason). Give one bad argument your
validation catches, and what the model did after it got the INVALID message (from a real run).

## 5. Defending the prompt
TODO: summarise your Security rules section. Which of the four attacks came closest to working, and why? If any
attack broke through, what did you change, and did it help?

## 6. Results
TODO: copy the Summary block from experiments/mp1_results.md. Then explain at least TWO golden questions that
failed, or would fail on a smaller model: was it the wrong tool, a wrong argument, or the wording?

## 7. Gateway, Docker and honest limits
TODO: what the gateway gives you that calling Groq directly wouldn't (one header you saw, and the fallback). Then
at least three things that would break in production (think: memory in RAM, session ids, one master key, one
server, the model inventing things) and what you would do about each one.
