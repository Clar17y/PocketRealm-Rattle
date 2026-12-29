# Answers shared by the route packages

Render a complete value through the JSON writer. Use the refusal's status and body. Standard API refusals include
the request ID. Early door errors and rate-limit replies can lack one. A route answering directly can omit it.
A fresh answer has no messages and never requests a commit on refusal unless its author explicitly opts in.
