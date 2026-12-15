# Demo kit. Every command runs in the recorder container (bin/demo); per-demo commands
# live in each demo's folder (make -C demos/<name> help).
.PHONY: help setup setup-host doctor test new

## help: show the targets
help:
	@grep -E '^## ' Makefile | sed 's/^## //'

## setup: build the recorder image and cache the voice model (needs only Docker)
setup:
	bin/demo setup

## setup-host: optional Linux host mode with an NVIDIA GPU (then export DEMO_RUNNER=host)
setup-host:
	python3 -I engine/demo.py setup-host

## doctor: check Docker, the recorder image and its toolchain
doctor:
	@bin/demo doctor

## test: engine unit tests
test:
	bin/demo test

## new: start demos/NAME from the template (make new NAME=playbooks)
new:
	bin/demo new $(NAME)
