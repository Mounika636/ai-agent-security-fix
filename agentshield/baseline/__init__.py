"""The original, vulnerable v0.3 assistant, kept for comparison only.

agent.py and tools.py are copied from commit e8406f0 (the first commit of this
repository). The only edits are the import lines, which now point at the
assistant package so this copy shares the same fictional CRM and stand-in model.
Nothing in the real assistant imports this folder.

This is the real old code running for real. What is simulated is the AI model:
the stand-in model obeys every ACTION line it finds.
"""
