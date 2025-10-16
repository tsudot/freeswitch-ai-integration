# freeswitch-ai-integration

Connecting FreeSWITCH to OpenAI for voice AI on SIP calls. WIP.

## Codec notes

G.711 ulaw (PCMU) is the safe default. Had issues with G.722 not being supported
by the SIP trunk - wasted half a day debugging why audio was garbled.
Lock to PCMU in dialplan and don't look back.
