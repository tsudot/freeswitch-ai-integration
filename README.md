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

## STT confidence tuning

Using `nova-2-phonecall` model which handles 8kHz telephone audio well.
Dropping transcripts below 0.5 confidence. In a busy reception environment
with background noise, this filters ~15% of turns but avoids garbage responses
from the LLM.

If you're seeing too many "Scusa, non ho capito" responses, try lowering to 0.4.

## Security

**Change the default ESL password** (`ClueCon`) before deploying.
Edit `/etc/freeswitch/autoload_configs/event_socket.conf.xml` and set a strong password.
Update `FS_ESL_PASSWORD` in your `.env` to match.
