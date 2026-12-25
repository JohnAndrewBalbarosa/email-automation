"""Outlook has two ways in. Both are listed here, so the rest sees one vendor."""
from adapters.providers.outlook_graph import OutlookGraph
from adapters.providers.outlook_imap import OutlookImap

OUTLOOK = {"outlook": OutlookGraph, "outlook-imap": OutlookImap}
