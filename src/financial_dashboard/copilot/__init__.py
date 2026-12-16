"""The co-pilot: plain questions answered from the dashboard's own numbers.

    question -> guard -> router -> agent -> lines, streamed

- guard.py   refuses help with market abuse and other financial crime, and turns "should I buy
             or sell" into facts. Pure rules, under a millisecond, no model.
- router.py  picks one agent from the words each agent declares for itself.
- agents/    one file per agent. It calls the same read functions the pages use and yields lines,
             so an answer can never show a number the dashboard does not.
- service.py ties them together and never raises: an agent that fails becomes a plain sentence.

Adding an agent is two files: agents/<name>.py (found by itself) and its test.
"""
