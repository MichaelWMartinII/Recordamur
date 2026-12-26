"""What both MCP servers tell the AI."""

# What to save, for this server and the team's. It has to name plain facts and say they come in passing:
# told only to save "decisions", an AI answers "uploads are capped at 20 MB, so how many..." and saves nothing.
WHAT_TO_SAVE = (
    "when the user mentions something that will still matter next month, save it in the same turn: "
    "a decision, a change of plan, a value, limit, price, date or address, which tool or supplier is used, "
    "who owns something, a rule to follow, the cause of a problem. "
    "People mention these in passing on the way to a question (\"uploads are capped at 20 MB, what is that in bytes?\"): "
    "save the fact as well as answering. Keep the reason in the same fact as what it explains. "
)
# Claude Code hides a server's tools behind a search unless they carry this. The few used in every session should not be.
ALWAYS_LOAD = {"anthropic/alwaysLoad": True}
