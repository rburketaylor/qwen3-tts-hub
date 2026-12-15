SHELL := /usr/bin/env bash

.PHONY: setup install-flash-attn probe check-updates download-custom download-design download-clone speakers smoke-custom smoke-design smoke-clone benchmark

setup:
	./scripts/setup_env.sh

install-flash-attn:
	./scripts/install_flash_attn.sh

probe:
	./scripts/run_in_env.sh python scripts/qwen_tts_hub.py probe

check-updates:
	./scripts/run_in_env.sh python scripts/check_updates.py

download-custom:
	./scripts/run_in_env.sh python scripts/qwen_tts_hub.py download \
		--model Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice

download-design:
	./scripts/run_in_env.sh python scripts/qwen_tts_hub.py download \
		--model Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign

download-clone:
	./scripts/run_in_env.sh python scripts/qwen_tts_hub.py download \
		--model Qwen/Qwen3-TTS-12Hz-1.7B-Base

speakers:
	./scripts/run_in_env.sh python scripts/qwen_tts_hub.py list-speakers \
		--model models/Qwen3-TTS-12Hz-1.7B-CustomVoice

smoke-custom:
	./scripts/run_in_env.sh python scripts/qwen_tts_hub.py custom \
		--model models/Qwen3-TTS-12Hz-1.7B-CustomVoice \
		--text "$$(cat prompts/custom_smoke.txt)" \
		--speaker serena \
		--output outputs/custom-smoke.wav

smoke-design:
	./scripts/run_in_env.sh python scripts/qwen_tts_hub.py design \
		--model models/Qwen3-TTS-12Hz-1.7B-VoiceDesign \
		--text "$$(cat prompts/design_smoke.txt)" \
		--instruct "Middle-aged male with a calm voice, speaking slowly and clearly." \
		--output outputs/design-smoke.wav

smoke-clone:
	@test -f samples/reference.wav || (echo "Missing samples/reference.wav (add a short reference voice clip first)." && exit 1)
	./scripts/run_in_env.sh python scripts/qwen_tts_hub.py clone \
		--model models/Qwen3-TTS-12Hz-1.7B-Base \
		--text "$$(cat prompts/clone_smoke.txt)" \
		--reference-audio samples/reference.wav \
		--reference-text "$$(cat samples/reference.txt)" \
		--output outputs/clone-smoke.wav

benchmark:
	./scripts/run_in_env.sh python scripts/qwen_tts_hub.py benchmark \
		--model models/Qwen3-TTS-12Hz-1.7B-CustomVoice \
		--text "$$(cat prompts/custom_smoke.txt)" \
		--speaker serena \
		--runs 5 \
		--warmup 1 \
		--summary-json outputs/benchmark-summary.json \
		--save-last-audio outputs/benchmark-last.wav
