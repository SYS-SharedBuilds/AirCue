# AirCue Diagrams

Each diagram has an editable Mermaid source in `src/` and rendered `.svg` (scalable) and `.png` files here.
They were drawn from the code in `src/aircue/`, `web/` and `firmware/`.

| Type | Diagram | What it shows |
|---|---|---|
| Architecture | [01_architecture](01_architecture.png) | Layered components: field hardware, web UI, services, domain logic, adapters, storage, external services, outputs |
| Sequence | [02a_sequence_telemetry_to_announcement](02a_sequence_telemetry_to_announcement.png) | One sensor reading to a spoken or suppressed announcement |
| Sequence | [02b_sequence_wording_agent](02b_sequence_wording_agent.png) | `ScenarioAgent`: bank, cache, live LLM with retry, template fallback |
| Sequence | [02c_sequence_web_app_request](02c_sequence_web_app_request.png) | React, Express and the Python bridge: review, playback, chat, save settings |
| Sequence | [02d_sequence_voice_enrollment](02d_sequence_voice_enrollment.png) | Consent-gated voice cloning: quality gates, consent check, audit |
| Activity | [03a_activity_aqi_monitor](03a_activity_aqi_monitor.png) | `AQIMonitor.update()` decision logic: confirm, hysteresis, reminders |
| Activity | [03b_activity_end_to_end](03b_activity_end_to_end.png) | Full runtime flow in five stages |
| Activity | [03c_activity_offline_pipeline](03c_activity_offline_pipeline.png) | Data fetch, message bank, review, clip rendering, deploy |
| Class | [04a_class_core_runtime](04a_class_core_runtime.png) | Service, monitors, scenario, agent, bank, player |
| Class | [04b_class_llm_validation](04b_class_llm_validation.png) | LLM clients and validators |
| Class | [04c_class_voice_tts_setup](04c_class_voice_tts_setup.png) | Voice registry, VoiceStudio, TTS, setup wizard |
| Class | [04d_class_configuration](04d_class_configuration.png) | Pydantic configuration model |
| Data flow | [05a_dfd_level0_context](05a_dfd_level0_context.png) | Level 0: system and external entities |
| Data flow | [05b_dfd_level1](05b_dfd_level1.png) | Level 1: processes P1-P10, data stores D1-D10 |
| Data flow | [05c_dfd_data_lineage](05c_dfd_data_lineage.png) | How one reading becomes an audit record |

## Re-rendering

Sources are standard [Mermaid](https://mermaid.js.org). Paste a `.mmd` file into <https://mermaid.live>,
or use `@mermaid-js/mermaid-cli`:

```
npx -p @mermaid-js/mermaid-cli mmdc -i src/01_architecture.mmd -o 01_architecture.svg
```

Flowchart diagrams other than the architecture were laid out with Mermaid's ELK engine; the plain CLI
output may be arranged slightly differently.
