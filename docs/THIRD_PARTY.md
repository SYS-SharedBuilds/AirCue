# Third-Party Software & Licensing

## VoiceStudio (`debpalash/VoiceStudio`)
- **License:** GNU Affero General Public License v3.0 (AGPL-3.0).
- **Integration Boundary:** AirCue does **not** copy, vendor, or link any VoiceStudio source code into this repository. VoiceStudio runs only on the author's laptop or school hub as a separate local process (`http://127.0.0.1:3900`, configurable via `OMNIVOICE_PORT`).
- **Communication:** AirCue interacts with VoiceStudio strictly over its local HTTP API (`GET /health`, `GET /v1/models`, `GET /v1/audio/voices`, `POST /v1/audio/speech`, `POST /v1/audio/transcriptions`, `POST /profiles`, `POST /profiles/{id}/consent`, `POST /profiles/{id}/attestation`, `GET /profiles/{id}`, `DELETE /profiles/{id}`).
- **Edge Deployment:** The school Raspberry Pi edge device does not run VoiceStudio; it plays only pre-rendered, PA-normalized WAV clips synced from the hub (`aircue clips sync`).
