# Shared targets for every demo. A demo's Makefile is just:  include ../../engine/demo.mk
KIT  := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))/..)
DEMO := $(CURDIR)
RUN  := $(KIT)/bin/demo --demo $(DEMO)

.PHONY: help config doctor fetch up down reset voice audition verify rehearse record render still sheet all

## help: show the targets
help:
	@grep -E '^## ' $(KIT)/engine/demo.mk | sed 's/^## //'

## config: validate demo.yaml and show the stage layout
config:
	@$(RUN) config

## doctor: check the recording environment for this demo
doctor:
	@$(RUN) doctor

## fetch: download plugin releases and source checkouts the demo names (also done by up and the filming targets)
fetch:
	$(RUN) fetch

## up: start the demo stack at pre-roll (fails if it is already up)
up:
	$(RUN) up

## down: remove the demo stack
down:
	$(RUN) down

## reset: fresh pre-roll (down, then up)
reset:
	$(RUN) reset

## voice: render narration (SCENES="s1 s2" for a subset)
voice:
	$(RUN) voice $(SCENES)

## audition: render the longest scene in several voices (VOICES=a,b SCENE=id)
audition:
	$(RUN) audition $(if $(VOICES),--voices $(VOICES)) $(if $(SCENE),--scene $(SCENE))

## verify: fresh pre-roll, then browser checks and screenshots in out/verify/
verify:
	$(RUN) verify

## rehearse: fresh pre-roll, then an unpaced run asserting every beat (ONLY=s1,s2)
rehearse:
	$(RUN) rehearse $(if $(ONLY),--scenes $(ONLY))

## record: fresh pre-roll, then a filmed take paced to the narration (out/takes/<stamp>/)
record:
	$(RUN) record

## render: assemble out/final/ from the newest recorded take (TAKE=out/takes/<stamp>; DRAFT=1 for a quick 720p/30 cut)
render:
	$(RUN) render $(TAKE) $(if $(DRAFT),--draft)

## still: frames of the captioned cut for review (make still T="12 95.5") into out/stills/
still:
	$(RUN) still $(T)

## sheet: one contact sheet of the cut in out/stills/sheet.png (every join and segment middle; T="..." for chosen times)
sheet:
	$(RUN) sheet $(T)

## all: voice, record, render
all: voice record render
