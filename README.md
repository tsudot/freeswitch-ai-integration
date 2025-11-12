# freeswitch-ai-integration

Connecting FreeSWITCH to OpenAI for voice AI on SIP calls. WIP.

## Codec notes

G.711 ulaw (PCMU) is the safe default. Had issues with G.722 not being supported
by the SIP trunk - wasted half a day debugging why audio was garbled.
Lock to PCMU in dialplan and don't look back.

## First live test (Nov 12)

First real call went through the full loop. Issues found:
- TTS playback sometimes cut off - need to calculate wait time based on audio length
- Background noise in reception causing STT confidence issues
- sox not installed on test server - added to setup notes
