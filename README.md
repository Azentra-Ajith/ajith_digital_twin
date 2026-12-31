# Ajith Kulath | Digital Twin

An AI agent that answers recruiters' and hiring teams' questions about my career. It works from a written career profile, checks each answer before showing it, and messages me when someone wants a personal reply.

I work in AI governance, data and cybersecurity. This project applies that thinking to a small, public-facing AI system: limit what it can do, check what it says, and hand over to a person when it reaches its limits.

<!-- Once deployed, add: **[Try the live demo](https://YOUR-LINK)** -->

## What it does

- **Answers career questions** from a written profile and a LinkedIn export
- **Matches a pasted job description** to specific evidence from my experience
- **Offers starter prompts** when the chat opens and again under each reply
- **Passes on contact details and unanswered questions** by push notification and email

## How it works

```mermaid
flowchart TD
    V([Visitor]) --> UI[Gradio chat<br/>app.py]
    UI --> A[Agent loop<br/>up to 3 tool rounds]
    K[(Profile and rules<br/>context.py)] --> A
    A <-->|tool calls| T[Tools<br/>tools.py]
    T --> N[Pushover and email]
    N --> H([Ajith])
    A -->|draft answer| R[AI reviewer<br/>labels each sentence]
    R --> C[Code removes<br/>flagged sentences]
    C -->|checked answer| V
    C -.->|check fails or little is left| F[Safe reply<br/>offers a personal response]
    F -.-> V
```

1. The model receives the profile, the rules and the recent conversation.
2. It answers, or calls a tool to pass on contact details or a question it can't answer.
3. A second model call labels every sentence in the draft, for example as evidence, an overclaim or an opinion.
4. Ordinary Python code removes the sentences that break a rule, and the visitor sees the rest.

## Design decisions

| Decision | Why |
|---|---|
| **The reviewer labels and code edits** | The reviewer can't rewrite an answer or add new claims. What's left is word for word what the agent drafted. |
| **The guardrail fails closed** | If the check errors, the visitor gets a safe reply, never an unchecked draft. |
| **The full profile goes in the prompt, with no vector database** | The source text is small enough to fit. This avoids retrieval misses and keeps the system simple. |
| **Direct API calls, with no agent framework** | Two tools and one loop are easier to read, test and debug without one. |
| **Tools report failure to the model** | The agent is told when a message wasn't sent, so it doesn't claim success. |
| **Two notification channels** | If one fails, the other can still deliver the message. |

## Risks and controls

| Risk | Control |
|---|---|
| Invented or inflated experience | Answers are limited to the supplied sources, and the reviewer flags overclaims |
| AI making a hiring judgement | It gives evidence of alignment, not scores or verdicts, and says this isn't a full assessment |
| Prompt injection | Visitor text is treated as information, not instructions. The tools can only send a message to me |
| Personal data exposure | Private contact details are removed from the knowledge files, which are kept out of this repository |
| Runaway cost | Limits on message length, history, tool rounds, output and concurrency, plus a separate API key |
| Mistaken identity | The page says it's an AI and asks visitors to confirm important details with me |

The twin represents me, so it leads with relevant experience and doesn't volunteer gaps against a job description. Its rules require a straight answer when someone asks directly about a particular skill or qualification, even when the answer is no.

## Code guide

| File | Purpose |
|---|---|
| `app.py` | Chat interface, agent loop and usage limits |
| `context.py` | System prompt and behaviour rules |
| `guardrail.py` | Structured review of each answer and removal of flagged text |
| `tools.py` | Tool definitions, input checks and notifications |
| `prompts.py` | Starter prompts |
| `styles.py` | Page styling |
| `profile.example.md` | Fictional example of the profile format |

The real knowledge files, `profile.md` and `linkedin.txt`, are supplied privately when the app is deployed.

**Built with:** Python 3.12, Gradio, the OpenAI API (tool calling and structured outputs), Pydantic, Pushover and Resend.

## Run it locally

```bash
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Add the two knowledge files. Start from the example, then put your own details in both. You'll also need to change the name, link and project list in `context.py`, and the page text in `app.py`.

```bash
cp profile.example.md profile.md
cp profile.example.md linkedin.txt
```

Create a `.env` file. Git ignores it, so your keys stay out of the repository.

```
OPENAI_API_KEY=your-key

# Optional: push notifications
PUSHOVER_USER=your-user-key
PUSHOVER_TOKEN=your-app-token

# Optional: email
RESEND_API_KEY=your-key
EMAIL_TO=you@example.com
```

Then start the app and open the address it prints:

```bash
python app.py
```

## Current limitations

- The reviewer is also an AI model, so it can miss things. It checks for rule breaks and doesn't verify each fact against the profile.
- Usage limits apply to each message and to the app as a whole, not to each visitor.
- If both notification channels fail, the message is written to the server log so it isn't lost. Those logs need the same care as any other personal data.
- There is no automated test suite in this repository yet.

**Next steps:** a repeatable evaluation set to run before each release, fact-checking against the profile, and streamed answers.

## Credits

Inspired by the digital twin project in Ed Donner's [AI agents course](https://github.com/ed-donner/agents). The page styling is adapted from that project (MIT License, Copyright (c) 2025 Ed Donner).

## Contact

[Connect with me on LinkedIn](https://www.linkedin.com/in/ajithkulath)
