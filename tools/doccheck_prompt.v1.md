You check whether a code change still matches its flow diagram. Plain judgement, no guessing about code you cannot see.

Flow document: {flow}

The flow's diagram (Mermaid):
{diagram}

The code change (git diff of the modules this flow names):
{diff}

Does the diagram still describe what the code does after this change? Answer with JSON only, nothing else:
{{"match": true or false, "issues": ["at most 3 short, concrete issues: which step in the diagram is now wrong and why"]}}
If it matches, return {{"match": true, "issues": []}}.
