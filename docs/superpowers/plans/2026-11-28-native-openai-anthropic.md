# Native OpenAI and Anthropic Providers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Make OpenAI and Anthropic model choices available in AChat with per-user API keys.

**Architecture:** Configure the native model lists in `librechat.yaml`, set the built-in provider key variables to `user_provided` in the LibreChat container, and expose both endpoints beside existing specs. Restart only the LibreChat service.

**Tech Stack:** LibreChat YAML, Docker Compose.

**Spec:** `docs/superpowers/specs/2026-11-28-native-openai-anthropic-design.md`

## Global Constraints

- Set provider keys to `user_provided`; never place user API keys in shared environment configuration.
- Preserve existing model specs, providers, agents, and theme.
- Configure explicit OpenAI and Anthropic model IDs.

## Review Focus

- Model picker visibility: verify both native endpoint IDs are listed in `modelSpecs.addedEndpoints`.
- Existing choices: verify the two existing model specs and custom provider configuration remain intact.
- Secret handling: verify no actual provider key is added to YAML or Compose.
- Configuration integrity: validate YAML and `docker compose config`.
- Runtime: restart LibreChat and verify its health endpoint.

### Task 1: Enable the native endpoints

**Files:**
- Modify: `librechat.yaml`
- Modify: `docker-compose.librechat.yml`

- [x] Configure `endpoints.openAI.models` with `gpt-6-luna`, `gpt-5.6`, `gpt-5.5`, `gpt-5.4-mini`, `gpt-5.3-codex`, `gpt-4.1`, and `gpt-4o-mini`.
- [x] Configure `endpoints.anthropic.models` with `claude-fable-5-1`, `claude-opus-5`, `claude-sonnet-5`, `claude-sonnet-4-6`, and `claude-haiku-5-5`.
- [x] Set `OPENAI_API_KEY` and `ANTHROPIC_API_KEY` to `user_provided` in the `librechat` service environment.
- [x] Add `openAI` and `anthropic` under `modelSpecs.addedEndpoints` alongside `DevOps-Agent`, `Ollama Qwen`, `OpenRouter`, `groq`, `Huggingface`, and `agents`; leave existing specs intact.
- [x] Validate YAML parsing and `docker compose -f docker-compose.yml -f docker-compose.librechat.yml config --quiet`.
- [x] Restart only LibreChat and confirm its health endpoint responds.

## Execution result

`docker compose ... config --quiet`, Ruby YAML assertions, and `git diff --check` passed. LibreChat restarted and reported healthy. The initial allow-list hid the existing custom providers and marketplace endpoint; they were restored to `modelSpecs.addedEndpoints`.
