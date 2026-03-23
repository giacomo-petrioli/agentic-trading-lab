# Workflow

Use this working order:

1. inspect relevant modules and outputs
2. make the smallest coherent architecture change
3. run or update tests
4. preserve output contract stability unless intentionally versioned
5. document any new assumptions

For strategy work:

1. keep strategy logic readable
2. avoid adding filters without rationale
3. review trade count, drawdown, out-of-sample behavior, complexity, and fragility together
4. do not present a parameter tweak as evidence of robustness
