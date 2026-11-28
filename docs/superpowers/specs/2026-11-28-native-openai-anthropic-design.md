# Native OpenAI and Anthropic providers

## Intent

Make OpenAI and Anthropic models selectable in AChat, with every user supplying their own provider API key. Preserve existing local Qwen, DevOps-Agent, Gemini, and marketplace-agent options.

## Approaches

- **Native LibreChat endpoints (selected):** use the built-in OpenAI and Anthropic integrations, per-user `user_provided` API keys, and expose both through `modelSpecs.addedEndpoints`. This fits the existing LibreChat model picker and key management.
- **Custom OpenAI-compatible endpoints:** flexible for gateways, but adds configuration and is less direct for the providers requested.

## Scope and constraints

- Configure explicit model IDs for both native endpoints so they appear for users supplying their own keys.
- Do not put users' API keys in the shared `.env` or Docker configuration.
- Keep the current model specs, providers, and LibreChat theme unchanged.
- Users need API access and billing enabled with OpenAI or Anthropic; a ChatGPT or Claude consumer subscription does not substitute for API credentials.

## Implementation choice

Add native endpoint model lists in LibreChat's YAML configuration, set `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` to `user_provided` in the LibreChat container environment, and expose both providers through `modelSpecs.addedEndpoints` alongside every existing custom endpoint and the agents endpoint. Restart the LibreChat service and verify the Compose configuration and service health.

## Alternatives considered

Native endpoints were selected over custom compatible endpoints because they provide the direct vendor integrations and built-in per-user API-key flow the request calls for.
