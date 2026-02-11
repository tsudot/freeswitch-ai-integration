# freeswitch-ai-integration

Connects FreeSWITCH inbound SIP calls to an AI voice agent (STT + LLM + TTS) via the Event Socket Library (ESL). Built for production telephony deployments — handles real 8kHz audio, SIP edge cases, and multi-turn conversations reliably.

## Architecture

```
SIP Trunk (PSTN / VoIP provider)
        │
        ▼
  FreeSWITCH PBX
  ┌──────────────────────────────┐
  │  Dialplan: 10_ai_receptionist│
  │  Codec: PCMU G.711 @ 8kHz   │
  │  Jitter buffer: 60-120ms     │
  └──────────────────────────────┘
        │ ESL socket (async)
        ▼
  bridge.py (this repo)
  ┌──────────────────────────────┐
  │  CHANNEL_ANSWER → run_call() │
  │  record() → WAV @ 8kHz      │
  │  Deepgram nova-2-phonecall   │
  │  OpenAI gpt-4o-mini          │
  │  OpenAI TTS → sox resample   │
  │  playback() → caller         │
  └──────────────────────────────┘
```

## Files

- `bridge.py` — main ESL event loop and call handler
- `stt.py` — Deepgram REST transcription
- `llm.py` — OpenAI chat completion with timeout
- `tts.py` — OpenAI TTS with sox 8kHz resampling
- `dialplan/10_ai_receptionist.xml` — FreeSWITCH dialplan
- `fs-ai-bridge.service` — systemd unit file

## Setup

```bash
# System deps
apt install freeswitch sox

# Python deps
pip install -r requirements.txt

# Config
cp .env.example .env
# fill in ESL password, OpenAI key, Deepgram key

# Dialplan
cp dialplan/10_ai_receptionist.xml /etc/freeswitch/dialplan/default/
fs_cli -x "reloadxml"

# Run
python bridge.py

# Or as a service
cp fs-ai-bridge.service /etc/systemd/system/
systemctl enable --now fs-ai-bridge
```

## Why G.711 / 8kHz

SIP trunks over PSTN default to G.711. Using wideband codecs requires end-to-end
support from the carrier — not guaranteed. Lock to PCMU and use Deepgram's
`nova-2-phonecall` model which is optimized for 8kHz telephony audio.

## Debugging

```bash
# Check active channels
fs_cli -x "show channels"

# Live logs
journalctl -u fs-ai-bridge -f

# Test STT audio quality
sox /tmp/fs-ai/<uuid>/turn_01.wav -n stat
```

## Security

Change the default ESL password (`ClueCon`) in FreeSWITCH config before deploying.

## Production checklist

- [ ] SIP trunk codec negotiation locked to PCMU
- [ ] sox installed and 8kHz resample verified
- [ ] ESL password rotated from default
- [ ] systemd service enabled with restart policy
- [ ] Test with real PSTN number before go-live

## Known limitations

- No concurrent call limit (relies on server resources)
- TTS playback timing is estimated, not exact (using word count heuristic)
- FreeSWITCH `record` app blocks ESL until silence detected — consider `uuid_record` for non-blocking
