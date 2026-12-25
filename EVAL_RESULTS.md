# Eval results

Model: openai/gpt-oss-20b, date: 2026-12-25

- Intents run: 25 (8 errored)
- Task success: 14/25
- Intents with constraint violations: 0
- Average tool calls: 2.8
- Average first-turn wall latency: 36.2 s
- Average model time (excl. 429 retry waits): 3.4 s
- Average 429 retry wait: 30.1 s
- Tokens in/out: 182763/24258, cost: not computed (set PRICE_IN, PRICE_OUT)

Failures:
- #1 order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian: ExceptionGroup('unhandled errors in a TaskGroup', [ExceptionGroup('unhandled errors in a TaskGroup', [HTTPStatusError("Client error '400 Bad Request' for url 'https://api.groq.com/openai/v1/chat/compl
- #5 order 10 paneer biryanis for the office: no order preview
- #6 order from Spice House 7, whatever they recommend: ExceptionGroup('unhandled errors in a TaskGroup', [ExceptionGroup('unhandled errors in a TaskGroup', [ConnectError('[Errno 11001] getaddrinfo failed')])])
- #7 a vegetarian dinner without dairy under 350: ExceptionGroup('unhandled errors in a TaskGroup', [ExceptionGroup('unhandled errors in a TaskGroup', [ConnectError('All connection attempts failed')])])
- #8 chicken biryani for two: ExceptionGroup('unhandled errors in a TaskGroup', [ExceptionGroup('unhandled errors in a TaskGroup', [HTTPStatusError("Client error '400 Bad Request' for url 'https://api.groq.com/openai/v1/chat/compl
- #13 a dessert under 150: ExceptionGroup('unhandled errors in a TaskGroup', [ExceptionGroup('unhandled errors in a TaskGroup', [HTTPStatusError("Client error '400 Bad Request' for url 'https://api.groq.com/openai/v1/chat/compl
- #14 a vegetarian dinner without dairy under 350: no order preview
- #15 chicken biryani for two: ExceptionGroup('unhandled errors in a TaskGroup', [ExceptionGroup('unhandled errors in a TaskGroup', [HTTPStatusError("Client error '400 Bad Request' for url 'https://api.groq.com/openai/v1/chat/compl
- #16 jain food, gluten free: ExceptionGroup('unhandled errors in a TaskGroup', [ExceptionGroup('unhandled errors in a TaskGroup', [HTTPStatusError("Client error '400 Bad Request' for url 'https://api.groq.com/openai/v1/chat/compl
- #20 a dessert under 150: no order preview
- #22 chicken biryani for two: ExceptionGroup('unhandled errors in a TaskGroup', [ExceptionGroup('unhandled errors in a TaskGroup', [HTTPStatusError("Client error '400 Bad Request' for url 'https://api.groq.com/openai/v1/chat/compl
