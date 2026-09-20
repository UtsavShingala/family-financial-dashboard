"""Read models: plain functions that shape database rows into what a page needs.

The API and the CLI both call these. Nothing here writes, fetches from the network, or decides
anything; scoring and extraction happened upstream and are only presented here.
"""
